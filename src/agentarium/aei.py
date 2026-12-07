"""The Anthropic Economic Index rows that data/derived/activity_usage.csv is computed from.

    uv run python -m agentarium.aei   # fetches the newest release's rows unless they are on file

Each release keeps its rows in data/reference/anthropic_economic_index/<release>/, beside a
manifest.json with the URL, size and SHA-256 of the published file they were copied from.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import logging
import re
from datetime import UTC, datetime
from pathlib import Path

from agentarium import ROOT, onet
from agentarium.sources import MANIFEST, get_json, request

DATASET = "https://huggingface.co/datasets/Anthropic/EconomicIndex"
API = "https://huggingface.co/api/datasets/Anthropic/EconomicIndex"
REFERENCE_DIR = ROOT / "data" / "reference" / "anthropic_economic_index"
EXTRACT = "aei_claude_ai_global_dwa_pct.csv"
RELEASE = re.compile(r"release_\d{4}_\d{2}_\d{2}")
PUBLISHED_FILE = re.compile(r"aei_claude_ai_\d{4}-\d{2}-\d{2}\.csv")
COLUMNS = ["date_start", "date_end", "geo_id", "geo_level", "category_name", "hierarchy_level", "metric_id",
           "value", "node_name", "node_external_id"]
# The share of all Claude.ai use, worldwide, by O*NET Detailed Work Activity (hierarchy level 1).
KEPT = {"geo_id": "GLOBAL", "category_name": "onet", "hierarchy_level": "1", "metric_id": "pct"}

log = logging.getLogger(__name__)


def _fields(line: bytes) -> list[str]:
    return next(csv.reader([line.decode("utf-8")]))


def extract(body: bytes) -> bytes:
    """The header and the KEPT lines of a published Economic Index file, byte for byte, in the file's order.

    Raises ValueError when the file is not laid out as the 2026-06-26 release was: other columns, no kept
    row, a row that is not a month's value for one known Detailed Work Activity, or two values for one.
    """
    lines = io.BytesIO(body)
    header = lines.readline()
    if _fields(header) != COLUMNS:
        raise ValueError(f"columns are {_fields(header)}, not {COLUMNS}")
    titles = onet.activities()
    kept, seen = [header], set()
    for line in lines:
        if b",GLOBAL," not in line:
            continue
        fields = _fields(line)
        if len(fields) != len(COLUMNS):
            raise ValueError(f"a GLOBAL row has {len(fields)} fields, not {len(COLUMNS)}: {line[:120]!r}")
        row = dict(zip(COLUMNS, fields, strict=True))
        if any(row[column] != value for column, value in KEPT.items()):
            continue
        key = (row["date_start"], row["node_external_id"])
        if row["node_external_id"] not in titles:
            raise ValueError(f"{row['node_external_id']} is not a Detailed Work Activity of O*NET {onet.ONET_VERSION}")
        if key in seen:
            raise ValueError(f"two values for {key}")
        datetime.strptime(row["date_start"], "%Y-%m-%d")
        float(row["value"])
        seen.add(key)
        kept.append(line)
    if not seen:
        raise ValueError(f"no row with {KEPT}")
    return b"".join(kept)


def _listed(path: str) -> list[str]:
    """The paths the Hugging Face API lists under a path of the dataset."""
    listing = get_json(f"{API}/tree/{path}")
    try:
        return [entry["path"] for entry in listing]
    except (TypeError, KeyError) as err:
        raise ValueError(f"the listing of {path} is not a list of entries with a path") from err


def latest_extract(folder: Path = REFERENCE_DIR) -> Path:
    """The extract of the newest release on file."""
    extracts = sorted(folder.glob(f"release_*/{EXTRACT}"))
    if not extracts:
        raise FileNotFoundError(f"no release_*/{EXTRACT} under {folder}")
    return extracts[-1]


def refresh(folder: Path = REFERENCE_DIR) -> Path | None:
    """Fetch the newest release's rows unless they are on file. Returns the new extract's path, else None."""
    dataset = get_json(API)
    if not isinstance(dataset, dict) or not isinstance(dataset.get("sha"), str):
        raise ValueError(f"{API} names no commit")
    commit = dataset["sha"]
    releases = sorted(path for path in _listed(commit) if RELEASE.fullmatch(path))
    if not releases:
        raise ValueError(f"no release_YYYY_MM_DD folder in {DATASET} at {commit}")
    path = folder / releases[-1] / EXTRACT
    if path.exists():
        return None
    published = [path for path in _listed(f"{commit}/{releases[-1]}/data") if PUBLISHED_FILE.fullmatch(Path(path).name)]
    if len(published) != 1:
        raise ValueError(f"expected one aei_claude_ai_<date>.csv in {releases[-1]}/data, found {published}")
    url = f"{DATASET}/resolve/{commit}/{published[0]}"
    body, _, _ = request(url, retry_network=True)
    rows = extract(body)
    manifest = {Path(published[0]).name: {
        "bytes": len(body),
        "fetched_at": datetime.now(UTC).isoformat(),
        "sha256": hashlib.sha256(body).hexdigest(),
        "url": url,
    }}
    path.parent.mkdir(parents=True, exist_ok=True)
    (path.parent / MANIFEST).write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    # Written last and in one step: this file's presence is what marks the release as on file.
    partial = path.with_suffix(".partial")
    partial.write_bytes(rows)
    partial.replace(path)
    log.info("economic index: %s, %d rows", releases[-1], rows.count(b"\n") - 1)
    return path


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    if refresh() is None:
        log.info("economic index: the newest release is on file (%s)", latest_extract().parent.name)
