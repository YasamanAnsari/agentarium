"""The Anthropic Economic Index rows that data/derived/activity_usage.csv is computed from.

    uv run python -m agentarium.aei   # fetches the newest release's rows unless they are on file

Each release keeps its rows in data/reference/anthropic_economic_index/<release>/, one file per
published file, beside a manifest.json with the URL, size and SHA-256 of each published file.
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
SOURCES = ("claude_ai", "1p_api")  # Claude chat and Cowork; Anthropic API calls without Claude Code
RELEASE = re.compile(r"release_\d{4}_\d{2}_\d{2}")
COLUMNS = ["date_start", "date_end", "geo_id", "geo_level", "category_name", "hierarchy_level", "metric_id",
           "value", "node_name", "node_external_id"]
# Worldwide O*NET rows, for the four metrics below, at each hierarchy level kept.
KEPT = {"geo_id": "GLOBAL", "category_name": "onet"}
LEVELS = {"dwa": "1", "task": "0"}  # extract name: the Index's hierarchy level (Detailed Work Activity, task)
METRICS = frozenset({
    "pct", "collaboration_bucket_automation_pct", "collaboration_bucket_augmentation_pct", "ai_autonomy_mean",
})

log = logging.getLogger(__name__)


def extract_name(source: str, level: str = "dwa") -> str:
    return f"aei_{source}_global_{level}.csv"


def _fields(line: bytes) -> list[str]:
    return next(csv.reader([line.decode("utf-8")]))


def extract(body: bytes, level: str = "dwa") -> bytes:
    """The header and the kept lines of one level of a published Economic Index file, byte for byte, in order.

    Raises ValueError when the file is not laid out as the 2026-06-26 release was: other columns, no kept
    row, a row that is not a month's value for one Detailed Work Activity of O*NET 29.2 or one numbered
    task, or two values for one. A task ID is not checked against O*NET 29.2: the 2026-06-26 release names
    a few tasks that version does not have, and their rows are kept as published.
    """
    lines = io.BytesIO(body)
    header = lines.readline()
    if _fields(header) != COLUMNS:
        raise ValueError(f"columns are {_fields(header)}, not {COLUMNS}")
    kept_level = KEPT | {"hierarchy_level": LEVELS[level]}
    titles = onet.activities()
    kept, seen = [header], set()
    for line in lines:
        if b",GLOBAL," not in line:
            continue
        fields = _fields(line)
        if len(fields) != len(COLUMNS):
            raise ValueError(f"a GLOBAL row has {len(fields)} fields, not {len(COLUMNS)}: {line[:120]!r}")
        row = dict(zip(COLUMNS, fields, strict=True))
        if row["metric_id"] not in METRICS or any(row[column] != value for column, value in kept_level.items()):
            continue
        key = (row["date_start"], row["metric_id"], row["node_external_id"])
        if level == "dwa" and row["node_external_id"] not in titles:
            raise ValueError(f"{row['node_external_id']} is not a Detailed Work Activity of O*NET {onet.ONET_VERSION}")
        if level == "task" and not row["node_external_id"].isdigit():
            raise ValueError(f"{row['node_external_id']!r} is not an O*NET task ID")
        if key in seen:
            raise ValueError(f"two values for {key}")
        datetime.strptime(row["date_start"], "%Y-%m-%d")
        float(row["value"])
        seen.add(key)
        kept.append(line)
    if not seen:
        raise ValueError(f"no row with {kept_level} and a metric in {sorted(METRICS)}")
    return b"".join(kept)


def _listed(path: str) -> list[str]:
    """The paths the Hugging Face API lists under a path of the dataset."""
    listing = get_json(f"{API}/tree/{path}")
    try:
        return [entry["path"] for entry in listing]
    except (TypeError, KeyError) as err:
        raise ValueError(f"the listing of {path} is not a list of entries with a path") from err


def latest_release(folder: Path = REFERENCE_DIR) -> Path:
    """The folder of the newest release on file."""
    releases = sorted(path.parent for path in folder.glob(f"release_*/{MANIFEST}"))
    if not releases:
        raise FileNotFoundError(f"no release_*/{MANIFEST} under {folder}")
    return releases[-1]


def refresh(folder: Path = REFERENCE_DIR) -> Path | None:
    """Fetch the newest release's rows unless they are on file. Returns the new release's folder, else None."""
    dataset = get_json(API)
    if not isinstance(dataset, dict) or not isinstance(dataset.get("sha"), str):
        raise ValueError(f"{API} names no commit")
    commit = dataset["sha"]
    releases = sorted(path for path in _listed(commit) if RELEASE.fullmatch(path))
    if not releases:
        raise ValueError(f"no release_YYYY_MM_DD folder in {DATASET} at {commit}")
    release = folder / releases[-1]
    names = [extract_name(source, level) for source in SOURCES for level in LEVELS]
    if (release / MANIFEST).exists() and all((release / name).exists() for name in names):
        return None
    published = _listed(f"{commit}/{releases[-1]}/data")
    extracts: dict[str, bytes] = {}
    manifest: dict[str, dict[str, object]] = {}
    for source in SOURCES:
        named = re.compile(rf"aei_{source}_\d{{4}}-\d{{2}}-\d{{2}}\.csv")
        files = [path for path in published if named.fullmatch(Path(path).name)]
        if len(files) != 1:
            raise ValueError(f"expected one aei_{source}_<date>.csv in {releases[-1]}/data, found {files}")
        url = f"{DATASET}/resolve/{commit}/{files[0]}"
        body, _, _ = request(url, retry_network=True)
        for level in LEVELS:
            name = extract_name(source, level)
            extracts[name] = extract(body, level)
            log.info("economic index: %s %s, %d rows", releases[-1], name, extracts[name].count(b"\n") - 1)
        manifest[Path(files[0]).name] = {
            "bytes": len(body),
            "fetched_at": datetime.now(UTC).isoformat(),
            "sha256": hashlib.sha256(body).hexdigest(),
            "url": url,
        }
    release.mkdir(parents=True, exist_ok=True)
    for name, rows in extracts.items():
        (release / name).write_bytes(rows)
    # Written last: the manifest's presence is what marks the release as on file.
    (release / MANIFEST).write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return release


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    if refresh() is None:
        log.info("economic index: the newest release is on file (%s)", latest_release().name)
