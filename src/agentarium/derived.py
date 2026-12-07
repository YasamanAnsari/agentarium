"""Tables computed from the catalog and the reference files; never edited by hand.

    uv run python -m agentarium.derived   # rewrites every table in data/derived/
"""

from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path

from agentarium import ROOT, aei, onet, schema

DERIVED_DIR = ROOT / "data" / "derived"
BLS_PATH = ROOT / "data" / "reference" / "bls" / "oews_national_m2025.csv"
# ponytail: a fixed bar that keeps one mistaken link from claiming a task; it is not a measured error rate.
# Set it from the reviewed accuracy sample once that exists.
MIN_AGENTS = 5
COLUMNS = ("soc_code", "title", "tasks", "tasks_claimed", "agents", "annual_mean_wage", "employment")
ACTIVITY_COLUMNS = ("dwa_id", "title", "agents", "agent_share", "claude_share", "claude_month")


def _bls() -> dict[str, dict[str, str]]:
    """BLS rows by SOC code; '*' (not published) is read as empty, never estimated."""
    with BLS_PATH.open(encoding="utf-8", newline="") as f:
        return {row["OCC_CODE"]: {k: "" if v == "*" else v for k, v in row.items()} for row in csv.DictReader(f)}


def occupation_coverage(catalog: schema.Catalog) -> list[dict[str, str]]:
    """One row per 6-digit SOC occupation with O*NET tasks: how many of its tasks agents claim.

    A task is claimed when one of its Detailed Work Activities (O*NET's own Tasks to DWAs file) is in
    agent_activities for at least MIN_AGENTS agents. O*NET occupations such as 15-1252.00 and 15-1252.01
    are pooled under their SOC code so they join to BLS wages. Tasks with no activity link count in `tasks` and can never be claimed.
    """
    agents_by_activity: dict[str, set[str]] = defaultdict(set)
    for row in catalog["agent_activities"]:
        agents_by_activity[row["dwa_id"]].add(row["agent_id"])
    agents_by_dwa = {dwa: agents for dwa, agents in agents_by_activity.items() if len(agents) >= MIN_AGENTS}
    dwas_by_task: dict[str, set[str]] = defaultdict(set)
    for row in onet.read("Tasks to DWAs"):
        dwas_by_task[row["Task ID"]].add(row["DWA ID"])
    tasks_by_soc: dict[str, set[str]] = defaultdict(set)
    for row in onet.read("Task Statements"):
        tasks_by_soc[row["O*NET-SOC Code"][:7]].add(row["Task ID"])
    onet_titles = {row["O*NET-SOC Code"]: row["Title"] for row in onet.read("Occupation Data")}
    bls = _bls()

    rows = []
    for soc, tasks in sorted(tasks_by_soc.items()):
        claimed = {task for task in tasks if any(dwa in agents_by_dwa for dwa in dwas_by_task[task])}
        agents = set().union(*(agents_by_dwa.get(dwa, set()) for task in claimed for dwa in dwas_by_task[task]))
        wages = bls.get(soc, {})
        rows.append({
            "soc_code": soc,
            "title": onet_titles.get(f"{soc}.00") or wages.get("OCC_TITLE", ""),
            "tasks": str(len(tasks)),
            "tasks_claimed": str(len(claimed)),
            "agents": str(len(agents)),
            "annual_mean_wage": wages.get("A_MEAN", ""),
            "employment": wages.get("TOT_EMP", ""),
        })
    return rows


def _claude_usage() -> tuple[str, dict[str, str]]:
    """The latest month of the newest Economic Index release on file and its published share of Claude.ai use by DWA ID."""
    path = aei.latest_extract()
    with path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise ValueError(f"{path} has no rows")
    latest = max(row["date_start"] for row in rows)
    return latest[:7], {row["node_external_id"]: row["value"] for row in rows if row["date_start"] == latest}


def activity_usage(catalog: schema.Catalog) -> list[dict[str, str]]:
    """One row per Detailed Work Activity that an agent claims or the Economic Index publishes for Claude.ai.

    `agent_share` is the activity's percentage of all rows in agent_activities, so it sums to 100 as
    `claude_share` nearly does. `claude_share` is copied as published and is empty where the Index publishes
    no row for the activity, which does not mean zero.
    """
    agents_by_activity: dict[str, set[str]] = defaultdict(set)
    for row in catalog["agent_activities"]:
        agents_by_activity[row["dwa_id"]].add(row["agent_id"])
    claims = sum(len(agents) for agents in agents_by_activity.values())
    month, claude = _claude_usage()
    titles = onet.activities()
    return [{
        "dwa_id": dwa,
        "title": titles[dwa],
        "agents": str(len(agents_by_activity[dwa])),
        "agent_share": f"{len(agents_by_activity[dwa]) / claims * 100:.2f}" if claims else "",
        "claude_share": claude.get(dwa, ""),
        "claude_month": month,
    } for dwa in sorted(agents_by_activity.keys() | claude.keys())]


def _write_csv(path: Path, columns: tuple[str, ...], rows: list[dict[str, str]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def write(catalog: schema.Catalog | None = None, folder: Path = DERIVED_DIR) -> None:
    catalog = catalog if catalog is not None else schema.load()
    schema.validate(catalog)
    folder.mkdir(parents=True, exist_ok=True)
    _write_csv(folder / "occupation_coverage.csv", COLUMNS, occupation_coverage(catalog))
    _write_csv(folder / "activity_usage.csv", ACTIVITY_COLUMNS, activity_usage(catalog))


if __name__ == "__main__":
    write()
