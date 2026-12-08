"""O*NET 29.2 reference files, read as published (tab-separated, one header row)."""

from __future__ import annotations

import csv
from functools import cache

from agentarium import ROOT

ONET_VERSION = "29.2"
ONET_DIR = ROOT / "data" / "reference" / "onet" / ONET_VERSION
SOC_GROUPS_PATH = ROOT / "data" / "reference" / "bls" / "soc_2018_major_groups.csv"


def read(name: str) -> list[dict[str, str]]:
    """Every row of one O*NET file, e.g. read("Tasks to DWAs")."""
    with (ONET_DIR / f"{name}.txt").open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


@cache
def activities() -> dict[str, str]:
    """Detailed Work Activity titles by DWA ID."""
    return {row["DWA ID"]: row["DWA Title"] for row in read("DWA Reference")}


@cache
def iwas() -> dict[str, str]:
    """Intermediate Work Activity titles by IWA ID."""
    return {row["IWA ID"]: row["IWA Title"] for row in read("IWA Reference")}


@cache
def task_occupation() -> dict[str, str]:
    """The O*NET-SOC code, such as 15-1252.00, of each task statement, by Task ID."""
    return {row["Task ID"]: row["O*NET-SOC Code"] for row in read("Task Statements")}


@cache
def major_groups() -> dict[str, str]:
    """SOC 2018 major group titles by two-digit code, such as '43', for the groups with O*NET task statements.

    Of the 23 groups, 55 Military Specific Occupations has no task statements and is left out.
    """
    with SOC_GROUPS_PATH.open(encoding="utf-8", newline="") as f:
        titles = {row["Major Group"][:2]: row["Title"] for row in csv.DictReader(f)}
    with_tasks = {code[:2] for code in task_occupation().values()}
    if missing := with_tasks - titles.keys():
        raise ValueError(f"{SOC_GROUPS_PATH.name} has no title for major groups {sorted(missing)}")
    return {code: titles[code] for code in sorted(with_tasks)}
