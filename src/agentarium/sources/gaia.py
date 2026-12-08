"""GAIA leaderboard results whose listed address is an agent's, from the leaderboard's public results dataset."""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any

from agentarium.sources import address, get_json, save_raw

SOURCE_URL = "https://huggingface.co/datasets/gaia-benchmark/results_public"
ROWS_URL = (
    "https://datasets-server.huggingface.co/rows?dataset=gaia-benchmark%2Fresults_public"
    "&config=2023&split={split}&offset={offset}&length=100"
)
SPLITS = ("validation", "test")
METRICS = ("score", "score_level1", "score_level2", "score_level3")


def leaderboard(split: str) -> list[dict[str, Any]]:
    """Every row of one split of the leaderboard, in the dataset's order."""
    rows: list[dict[str, Any]] = []
    while True:
        page = get_json(ROWS_URL.format(split=split, offset=len(rows)))
        rows += [entry["row"] for entry in page["rows"]]
        if len(rows) >= page["num_rows_total"]:
            return rows
        if not page["rows"]:
            raise ValueError(f"gaia {split}: the dataset ended at row {len(rows)} of {page['num_rows_total']}")


def results(
    agent_urls: list[tuple[str, str]], agent_names: list[tuple[str, str, str]]
) -> tuple[list[dict[str, str]], list[dict[str, str]], Counter[str]]:
    """agent_results rows, name-only matches for review, and counts.

    A leaderboard row is a result of an agent when its address is one of the (agent_id, url) pairs:
    each agent's own address and the address of each of its listings. A row with another address or
    none, whose name is the name of an agent in (agent_id, name, url), is returned in the columns of
    the merge review list and is never a result.
    """
    by_address: dict[str, str] = {}
    for agent_id, url in agent_urls:
        by_address.setdefault(address(url), agent_id)
    by_name: dict[str, list[tuple[str, str, str]]] = defaultdict(list)
    for agent in agent_names:
        by_name[agent[1].strip().casefold()].append(agent)

    matched: dict[tuple[str, str, str, str], list[dict[str, Any]]] = defaultdict(list)
    review: dict[tuple[str, str, str], dict[str, str]] = {}
    counts: Counter[str] = Counter()
    for split in SPLITS:
        rows = leaderboard(split)
        save_raw("gaia", split, {"source_url": SOURCE_URL, "rows": rows})
        for row in rows:
            name, url = str(row["model"] or "").strip(), str(row["url"] or "").strip()
            if agent_id := by_address.get(address(url)) if url else None:
                matched[agent_id, f"gaia-{split}", name, row["date"]].append(row)
            elif name.casefold() in by_name:
                for agent_id, agent_name, agent_url in by_name[name.casefold()]:
                    review[agent_id, name, url] = {
                        "agent_id_a": agent_id, "name_a": agent_name, "url_a": agent_url,
                        "agent_id_b": "", "name_b": name, "url_b": url, "reason": "gaia_name",
                    }
                counts["matched by name only, for review"] += 1
            else:
                counts["unmatched"] += 1

    results_rows: list[dict[str, str]] = []
    for (agent_id, benchmark, name, day), rows in sorted(matched.items()):
        if not name or len(rows) > 1:
            # The leaderboard has no submission id, so its name and day are what tell two rows apart.
            counts["left out: no name, or several rows with one name and date"] += len(rows)
            continue
        counts["matched"] += 1
        results_rows += [{
            "agent_id": agent_id, "benchmark": benchmark, "submission": name, "metric": metric,
            "value": repr(float(rows[0][metric])), "date": day, "source_url": SOURCE_URL,
        } for metric in METRICS]
    return results_rows, list(review.values()), counts
