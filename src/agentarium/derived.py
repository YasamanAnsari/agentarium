"""Tables computed from the catalog and the reference files; never edited by hand.

    uv run python -m agentarium.derived   # rewrites every file in data/derived/
"""

from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

from agentarium import ROOT, aei, onet, schema

DERIVED_DIR = ROOT / "data" / "derived"
BLS_PATH = ROOT / "data" / "reference" / "bls" / "oews_national_m2025.csv"
BLS_SECTOR_PATH = ROOT / "data" / "reference" / "bls" / "oews_sector_m2025.csv"
# ponytail: a fixed bar that keeps one mistaken link from claiming a task; it is not a measured error rate.
# Set it from the reviewed accuracy sample once that exists.
MIN_AGENTS = 5
USAGE_COLUMNS = (
    "agents", "agent_share",
    "claude_month", "claude_share", "claude_automation", "claude_augmentation", "claude_autonomy",
    "api_month", "api_share", "api_automation", "api_augmentation", "api_autonomy",
)
COLUMNS = {
    "occupation_coverage": (
        "soc_code", "title", "job_zone", "tasks", "tasks_claimed", "tasks_matched", "agents",
        "annual_mean_wage", "employment",
    ),
    "agent_occupation_labels": (
        "agent_id", "occupation_primary", "occupations_secondary",
        "job_zone_primary", "job_zone_min", "job_zone_max", "annual_mean_wage_primary",
    ),
    "agent_industries": ("agent_id", "soc_code", "naics", "naics_title", "employment_share"),
    "agent_process_labels": ("agent_id", "l1_primary", "l2_primary", "l1_secondary", "l2_secondary"),
    "process_coverage": ("pcf_id", "hierarchy_id", "level", "name", "agents_primary", "agents_secondary"),
    "activity_usage": ("dwa_id", "title", *USAGE_COLUMNS),
    "task_usage": ("onet_task_id", "statement", "onet_soc_code", *USAGE_COLUMNS),
}
# The Economic Index metric behind each column suffix of activity_usage and task_usage.
INDEX_METRICS = {
    "share": "pct",
    "automation": "collaboration_bucket_automation_pct",
    "augmentation": "collaboration_bucket_augmentation_pct",
    "autonomy": "ai_autonomy_mean",
}
INDEX_SOURCES = {"claude": "claude_ai", "api": "1p_api"}  # column prefix: the Index's source_id


def _bls() -> dict[str, dict[str, str]]:
    """BLS rows by SOC code; '*' (not published) is read as empty, never estimated."""
    with BLS_PATH.open(encoding="utf-8", newline="") as f:
        return {row["OCC_CODE"]: {k: "" if v == "*" else v for k, v in row.items()} for row in csv.DictReader(f)}


def occupation_coverage(catalog: schema.Catalog) -> list[dict[str, str]]:
    """One row per 6-digit SOC occupation with O*NET tasks: how many of its tasks agents claim or match.

    A task is matched when an agent task is paired with it in agent_occupations. A task is claimed when one of its Detailed Work Activities (O*NET's own Tasks to DWAs file) is in
    agent_activities for at least MIN_AGENTS agents. O*NET occupations such as 15-1252.00 and 15-1252.01
    are pooled under their SOC code so they join to BLS wages. Tasks with no activity link count in
    `tasks` and can never be claimed. `job_zone` lists the Job Zone of every pooled occupation, so a
    code whose occupations differ shows each zone, such as 3;4.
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
    zones_by_soc: dict[str, set[str]] = defaultdict(set)
    for row in onet.read("Job Zones"):
        zones_by_soc[row["O*NET-SOC Code"][:7]].add(row["Job Zone"])
    matched = {row["onet_task_id"] for row in catalog["agent_occupations"]}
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
            "job_zone": ";".join(sorted(zones_by_soc[soc])),
            "tasks": str(len(tasks)),
            "tasks_claimed": str(len(claimed)),
            "tasks_matched": str(len(tasks & matched)),
            "agents": str(len(agents)),
            "annual_mean_wage": wages.get("A_MEAN", ""),
            "employment": wages.get("TOT_EMP", ""),
        })
    return rows


def agent_occupation_labels(catalog: schema.Catalog) -> list[dict[str, str]]:
    """One row per agent a recorded run has read: its occupations, their Job Zones and the primary's wage.

    Occupations are O*NET-SOC codes; secondary ones are joined by ';'. The Job Zones are O*NET's, of the
    primary occupation and the lowest and highest of all the agent's occupations. The wage is the BLS
    annual mean of the primary occupation's 6-digit SOC code, empty where BLS publishes none. An agent
    whose text supports no occupation has empty cells.
    """
    zones = {row["O*NET-SOC Code"]: int(row["Job Zone"]) for row in onet.read("Job Zones")}
    bls = _bls()
    roles: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    for row in catalog["agent_occupations"]:
        roles[row["agent_id"]][row["role"]].add(row["onet_soc_code"])
    rows = []
    for agent in sorted(catalog["agents"], key=lambda row: row["agent_id"]):
        if not agent["run_id"]:
            continue
        found = roles[agent["agent_id"]]
        primary = "".join(found["primary"])
        occupations = found["primary"] | found["secondary"]
        agent_zones = [zones[code] for code in occupations]
        rows.append({
            "agent_id": agent["agent_id"],
            "occupation_primary": primary,
            "occupations_secondary": ";".join(sorted(found["secondary"])),
            "job_zone_primary": str(zones[primary]) if primary else "",
            "job_zone_min": str(min(agent_zones)) if agent_zones else "",
            "job_zone_max": str(max(agent_zones)) if agent_zones else "",
            "annual_mean_wage_primary": bls.get(primary[:7], {}).get("A_MEAN", ""),
        })
    return rows


def _sector_employment() -> dict[str, list[tuple[str, str, int]]]:
    """BLS employment of each SOC occupation in each NAICS sector, as (sector code, title, employment).

    A cell BLS does not publish ('**') is left out, never estimated.
    """
    sectors: dict[str, list[tuple[str, str, int]]] = defaultdict(list)
    with BLS_SECTOR_PATH.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            if row["TOT_EMP"] != "**":
                sectors[row["OCC_CODE"]].append((row["NAICS"], row["NAICS_TITLE"], int(row["TOT_EMP"])))
    return sectors


def agent_industries(catalog: schema.Catalog) -> list[dict[str, str]]:
    """One row per agent and NAICS sector that employs people in the agent's primary occupation.

    `employment_share` is the sector's percentage of the occupation's employment, over the sectors
    BLS publishes a figure for. An agent's rows are ordered from the largest share down, so its first
    row is the sector where most of that work is done. An agent with no primary occupation, or whose
    occupation BLS publishes no sector employment for, has no row.
    """
    sectors = _sector_employment()
    rows = []
    for label in agent_occupation_labels(catalog):
        soc = label["occupation_primary"][:7]
        employment = sectors.get(soc, [])
        total = sum(number for _, _, number in employment)
        rows += [
            {
                "agent_id": label["agent_id"], "soc_code": soc, "naics": naics, "naics_title": title,
                "employment_share": f"{number / total * 100:.2f}",
            }
            for naics, title, number in sorted(employment, key=lambda sector: -sector[2])
        ]
    return rows


def _in_pcf_order(hierarchy_ids: list[str]) -> str:
    return ";".join(sorted(hierarchy_ids, key=lambda value: [int(part) for part in value.split(".")]))


def agent_process_labels(catalog: schema.Catalog) -> list[dict[str, str]]:
    """One row per agent a recorded run has read, in the four label columns apqc-bp-classifier delivers.

    `l1_primary` is the number of the primary category (6 for 6.0). The other three columns hold
    hierarchy IDs joined by ';': the process groups under the primary category, then every other
    category and its process groups. An agent whose text supports no process has four empty cells.
    """
    hierarchy = {row["pcf_id"]: row["hierarchy_id"] for row in catalog["processes"]}
    labels: dict[str, dict[tuple[str, str], list[str]]] = defaultdict(lambda: defaultdict(list))
    for row in catalog["agent_processes"]:
        labels[row["agent_id"]][row["level"], row["role"]].append(hierarchy[row["pcf_id"]])
    rows = []
    for agent in sorted(catalog["agents"], key=lambda row: row["agent_id"]):
        if not agent["run_id"]:
            continue
        found = labels[agent["agent_id"]]
        rows.append({
            "agent_id": agent["agent_id"],
            "l1_primary": "".join(value.removesuffix(".0") for value in found["1", "primary"]),
            "l2_primary": _in_pcf_order(found["2", "primary"]),
            "l1_secondary": _in_pcf_order([value.removesuffix(".0") for value in found["1", "secondary"]]),
            "l2_secondary": _in_pcf_order(found["2", "secondary"]),
        })
    return rows


def process_coverage(catalog: schema.Catalog) -> list[dict[str, str]]:
    """One row per PCF category and process group: how many agents have it as a primary or a secondary label."""
    agents = Counter((row["pcf_id"], row["role"]) for row in catalog["agent_processes"])
    return [
        {
            "pcf_id": row["pcf_id"],
            "hierarchy_id": row["hierarchy_id"],
            "level": row["level"],
            "name": row["name"],
            "agents_primary": str(agents[row["pcf_id"], "primary"]),
            "agents_secondary": str(agents[row["pcf_id"], "secondary"]),
        }
        for row in sorted(catalog["processes"], key=lambda row: [int(part) for part in row["hierarchy_id"].split(".")])
    ]


def index_usage(source: str, level: str = "dwa") -> tuple[str, dict[tuple[str, str], str]]:
    """The latest month of one Economic Index source and level in the newest release on file, and its values.

    The values are keyed by DWA ID or task ID, and metric, and copied as published.
    """
    path = aei.latest_release() / aei.extract_name(source, level)
    with path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise ValueError(f"{path} has no rows")
    latest = max(row["date_start"] for row in rows)
    values = {(row["node_external_id"], row["metric_id"]): row["value"] for row in rows if row["date_start"] == latest}
    return latest[:7], values


def _beside_index(agents_by_node: dict[str, set[str]], level: str) -> dict[str, dict[str, str]]:
    """The USAGE_COLUMNS of every DWA or task that an agent claims or the Index publishes a value for.

    `agent_share` is the node's percentage of all agent links at that level. The Index columns are
    copied as published; an empty cell means the Index publishes no value, which does not mean zero.
    """
    claims = sum(len(agents) for agents in agents_by_node.values())
    usage = {prefix: index_usage(source, level) for prefix, source in INDEX_SOURCES.items()}
    published = {node for _, values in usage.values() for node, _ in values}
    return {node: {
        "agents": str(len(agents_by_node.get(node, ()))),
        "agent_share": f"{len(agents_by_node.get(node, ())) / claims * 100:.2f}" if claims else "",
        **{f"{prefix}_month": month for prefix, (month, _) in usage.items()},
        **{
            f"{prefix}_{column}": values.get((node, metric), "")
            for prefix, (_, values) in usage.items() for column, metric in INDEX_METRICS.items()
        },
    } for node in sorted(agents_by_node.keys() | published, key=int if level == "task" else None)}


def activity_usage(catalog: schema.Catalog) -> list[dict[str, str]]:
    """One row per Detailed Work Activity that an agent claims or the Economic Index publishes a value for."""
    agents_by_activity: dict[str, set[str]] = defaultdict(set)
    for row in catalog["agent_activities"]:
        agents_by_activity[row["dwa_id"]].add(row["agent_id"])
    titles = onet.activities()
    return [
        {"dwa_id": dwa, "title": titles[dwa], **columns}
        for dwa, columns in _beside_index(agents_by_activity, "dwa").items()
    ]


def task_usage(catalog: schema.Catalog) -> list[dict[str, str]]:
    """One row per O*NET task that an agent task is matched to or the Economic Index publishes a value for.

    A task the Index names that O*NET 29.2 does not have keeps its published values, with no statement
    and no occupation.
    """
    agents_by_task: dict[str, set[str]] = defaultdict(set)
    for row in catalog["agent_occupations"]:
        agents_by_task[row["onet_task_id"]].add(row["agent_id"])
    statements = {row["Task ID"]: row["Task"] for row in onet.read("Task Statements")}
    occupations = onet.task_occupation()
    return [
        {"onet_task_id": task, "statement": statements.get(task, ""), "onet_soc_code": occupations.get(task, ""), **columns}
        for task, columns in _beside_index(agents_by_task, "task").items()
    ]


def release(catalog: schema.Catalog) -> dict[str, object]:
    """What identifies this version of the dataset: its newest run, the reference versions and each table's size."""
    if not catalog["runs"]:
        raise ValueError("the catalog has no recorded run to date a release by")
    newest = max(catalog["runs"], key=lambda row: row["run_id"])
    return {
        "date": newest["date"],
        "run_id": newest["run_id"],
        "pcf_version": newest["pcf_version"],
        "onet_version": newest["onet_version"],
        "economic_index_release": aei.latest_release().name,
        "rows": {name: len(rows) for name, rows in sorted(catalog.items())},
    }


def write(catalog: schema.Catalog | None = None, folder: Path = DERIVED_DIR) -> None:
    catalog = catalog if catalog is not None else schema.load()
    schema.validate(catalog)
    folder.mkdir(parents=True, exist_ok=True)
    for table in (
        occupation_coverage, agent_occupation_labels, agent_industries, agent_process_labels, process_coverage,
        activity_usage, task_usage,
    ):
        with (folder / f"{table.__name__}.csv").open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=COLUMNS[table.__name__], lineterminator="\n")
            writer.writeheader()
            writer.writerows(table(catalog))
    (folder / "release.json").write_text(json.dumps(release(catalog), indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    write()
