"""Definition of the catalog tables, and the only module that writes data/core/*.csv."""

from __future__ import annotations

import csv
import hashlib
import io
import os
import re
import tempfile
from collections import defaultdict
from collections.abc import Callable, Collection
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

from agentarium import ROOT, onet

CORE_DIR = ROOT / "data" / "core"
PCF_VERSION = "8.0"
AWS_LISTING_URL = "https://aws.amazon.com/marketplace/pp/{}"

Row = dict[str, str]
Catalog = dict[str, list[Row]]


@dataclass(frozen=True)
class Table:
    """One CSV file: its columns, primary key and which columns may be empty."""

    name: str
    columns: tuple[str, ...]
    key: tuple[str, ...]
    optional: frozenset[str] = frozenset()

    @property
    def filename(self) -> str:
        return f"{self.name}.csv"


AGENTS = Table(
    "agents",
    ("agent_id", "name", "url", "description", "publisher_id", "first_seen", "run_id"),
    ("agent_id",),
    optional=frozenset({"run_id"}),  # empty until a recorded run has read the agent
)
LISTINGS = Table(
    "listings",
    ("listing_key", "agent_id", "channel", "url", "first_seen", "last_seen", "match_rule"),
    ("listing_key",),
)
GITHUB_REPOS = Table(
    "github_repos",
    (
        "listing_key", "owner_login", "owner_id", "owner_type", "created_on", "pushed_on",
        "archived", "fork", "language", "license", "topics", "homepage",
    ),
    ("listing_key",),
    optional=frozenset({"language", "license", "topics", "homepage"}),
)
AWS_LISTINGS = Table(
    "aws_listings",
    (
        "listing_key", "product_id", "seller_id", "seller_name", "fulfillment_types",
        "pricing_models", "pricing_units", "categories", "badges",
    ),
    ("listing_key",),
    optional=frozenset({"pricing_models", "pricing_units", "badges"}),
)
PUBLISHERS = Table(
    "publishers",
    ("publisher_id", "name", "type", "type_basis", "evidence_quote", "source_url"),
    ("publisher_id",),
    optional=frozenset({"evidence_quote", "source_url"}),  # filled only when a passage set the type
)
PUBLISHER_IDS = Table("publisher_ids", ("publisher_id", "scheme", "value"), ("scheme", "value"))
PROCESSES = Table(
    "processes",
    ("pcf_id", "hierarchy_id", "level", "name", "parent_pcf_id", "definition", "includes"),
    ("pcf_id",),
    optional=frozenset({"parent_pcf_id", "includes"}),  # a category has neither
)
AGENT_TASKS = Table(
    "agent_tasks",
    ("agent_id", "task_no", "statement", "origin", "source_url"),
    ("agent_id", "task_no"),
)
AGENT_PROCESSES = Table(
    "agent_processes",
    ("agent_id", "pcf_id", "level", "role", "confidence", "task_no", "source_url"),
    ("agent_id", "pcf_id"),
    optional=frozenset({"confidence"}),
)
ATTRIBUTES = Table("attributes", ("attribute", "value", "definition"), ("attribute", "value"))
AGENT_ATTRIBUTES = Table(
    "agent_attributes",
    ("agent_id", "attribute", "value", "source_url", "evidence_quote"),
    ("agent_id", "attribute", "value"),
)
AGENT_ACTIVITIES = Table(
    "agent_activities",
    ("agent_id", "dwa_id", "task_no", "source_url", "evidence_quote"),
    ("agent_id", "dwa_id"),
    optional=frozenset({"task_no"}),  # empty on links made before task lists were extracted
)
AGENT_OCCUPATIONS = Table(
    "agent_occupations",
    ("agent_id", "onet_soc_code", "onet_task_id", "task_no", "role", "source_url"),
    ("agent_id", "onet_soc_code", "task_no"),
)
AGENT_PACKAGES = Table(
    "agent_packages",
    ("agent_id", "ecosystem", "package", "source_url"),
    ("agent_id", "ecosystem", "package"),
)
AGENT_METRICS = Table(
    "agent_metrics",
    ("agent_id", "metric", "month", "value", "source_url"),
    ("agent_id", "metric", "month"),
)
AGENT_RESULTS = Table(
    "agent_results",
    ("agent_id", "benchmark", "submission", "metric", "value", "date", "source_url"),
    ("agent_id", "benchmark", "submission", "date", "metric"),
)
PUBLISHER_METRICS = Table(
    "publisher_metrics",
    ("publisher_id", "metric", "month", "value", "source_url"),
    ("publisher_id", "metric", "month"),
)
# Prompts added with the judges and the occupation step; runs from before them leave these empty.
LATER_PROMPTS = (
    "groups_prompt", "occupations_prompt", "occupation_prompt", "iwas_prompt", "dwas_prompt",
    "screen_judge_prompt", "process_judge_prompt", "activity_judge_prompt", "occupation_judge_prompt",
    "publisher_prompt",
)
RUNS = Table(
    "runs",
    (
        "run_id", "date", "model", "reasoning_effort", "judge_model", "activity_mode", "pcf_version",
        "onet_version", "screen_prompt", "tasks_prompt", "level1_prompt", "level2_prompt", "activities_prompt",
        "profile_prompt", *LATER_PROMPTS,
    ),
    ("run_id",),
    # reasoning_effort is empty when the model ran at its default
    optional=frozenset({"reasoning_effort", "judge_model", "activity_mode", *LATER_PROMPTS}),
)
TABLES = (
    AGENTS, LISTINGS, GITHUB_REPOS, AWS_LISTINGS, PUBLISHERS, PUBLISHER_IDS, PROCESSES, AGENT_TASKS,
    AGENT_PROCESSES, ATTRIBUTES, AGENT_ATTRIBUTES, AGENT_ACTIVITIES, AGENT_OCCUPATIONS, AGENT_PACKAGES,
    AGENT_METRICS, AGENT_RESULTS, PUBLISHER_METRICS, RUNS,
)
SINGLE_VALUED = frozenset({"autonomy", "audience"})  # attributes an agent has at most one value of
CHANNEL_DETAIL = {"github": GITHUB_REPOS, "aws": AWS_LISTINGS}  # channels whose listings have a detail row
# The type each basis allows. A basis in EVIDENCE_BASES rests on a quoted passage of the publisher's own page.
TYPE_BASES = {
    "github_organization_account": {"organization"},
    "github_user_account": {"individual"},
    "web_page_only": {"unknown"},
    "no_evidence": {"unknown"},
    "seller_profile_text": {"organization", "individual"},
    "github_profile_text": {"organization", "individual"},
    "license_copyright": {"organization", "individual"},
}
EVIDENCE_BASES = frozenset({"seller_profile_text", "github_profile_text", "license_copyright"})


def _is_http_url(value: str) -> bool:
    parts = urlsplit(value)
    return parts.scheme in ("http", "https") and bool(parts.hostname)


def _is_public_url(value: str) -> bool:
    """An http(s) address that is not an AWS console or sign-in page, which only opens after login."""
    host = (urlsplit(value).hostname or "").lower()
    return _is_http_url(value) and not re.search(r"(^|\.)(console|signin)\.aws\.amazon\.com$", host)


def _is_iso_date(value: str) -> bool:
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return len(value) == 10


def _one_of(*values: str) -> Callable[[str], bool]:
    return frozenset(values).__contains__


def _list_of(item: str) -> Callable[[str], object]:
    """Several values in one cell, joined by ';'."""
    return re.compile(rf"{item}(;{item})*").fullmatch


_SLUG = re.compile(r"[a-z][a-z0-9]*(_[a-z0-9]+)*").fullmatch
_COUNT = re.compile(r"0|[1-9][0-9]*").fullmatch
_NUMBER = re.compile(r"(0|[1-9][0-9]*)(\.[0-9]+)?").fullmatch
_SHA256 = re.compile(r"[0-9a-f]{64}").fullmatch
_MONTH = re.compile(r"[0-9]{4}-(0[1-9]|1[0-2])").fullmatch
_UPPER = "[A-Z][A-Z0-9_]*"

# Checked by column name; "table.column" overrides the plain name for that table.
FORMATS: dict[str, Callable[[str], object]] = {
    "agent_id": re.compile(r"ag_[0-9a-f]{10}").fullmatch,
    "publisher_id": re.compile(r"pb_[0-9a-f]{10}").fullmatch,
    "run_id": re.compile(r"r[0-9]{8}T[0-9]{6}Z").fullmatch,
    "listing_key": re.compile(r"github:[1-9][0-9]*|aws:[a-z0-9-]+|web:[^\s/]+\.[^\s/]+(/\S*)?").fullmatch,
    "channel": _one_of("github", "aws", "web"),
    "match_rule": _one_of("identity", "link", "review"),
    "url": _is_public_url,
    "source_url": _is_http_url,
    "first_seen": _is_iso_date,
    "last_seen": _is_iso_date,
    "created_on": _is_iso_date,
    "pushed_on": _is_iso_date,
    "date": _is_iso_date,
    "month": _MONTH,
    "owner_id": _COUNT,
    "owner_type": _one_of("Organization", "User"),
    "archived": _one_of("true", "false"),
    "fork": _one_of("true", "false"),
    "license": re.compile(r"[A-Za-z0-9.+-]+").fullmatch,  # GitHub's SPDX id, or its NOASSERTION
    "topics": _list_of("[a-z0-9][a-z0-9-]*"),
    "product_id": _list_of("[a-z0-9-]+"),  # prod-... or, on older listings, a UUID
    "seller_id": re.compile(r"[a-z0-9-]+").fullmatch,  # seller-... or, on older listings, a UUID
    "fulfillment_types": _list_of(_UPPER),
    "pricing_models": _list_of(_UPPER),
    "pricing_units": _list_of(_UPPER),
    "badges": _list_of(_UPPER),
    "type": _one_of("organization", "individual", "unknown"),
    "type_basis": _one_of(*TYPE_BASES),
    "onet_soc_code": re.compile(r"[0-9]{2}-[0-9]{4}\.[0-9]{2}").fullmatch,
    "onet_task_id": re.compile(r"[1-9][0-9]*").fullmatch,
    "activity_mode": _one_of("one_call", "two_step"),
    "scheme": _one_of("github_owner", "aws_seller", "domain"),
    "pcf_id": re.compile(r"[1-9][0-9]{4}").fullmatch,
    "parent_pcf_id": re.compile(r"[1-9][0-9]{4}").fullmatch,
    "hierarchy_id": re.compile(r"[1-9][0-9]*\.[0-9]+").fullmatch,
    "level": _one_of("1", "2"),
    "role": _one_of("primary", "secondary"),
    "confidence": re.compile(r"0\.[0-9]{2}|1\.00").fullmatch,
    "task_no": re.compile(r"[1-9][0-9]*").fullmatch,
    "origin": _one_of("extracted", "source_list"),
    "attribute": _SLUG,
    "agent_attributes.value": _SLUG,
    "attributes.value": _SLUG,
    "agent_metrics.value": _NUMBER,
    "agent_results.value": _NUMBER,
    "publisher_metrics.value": _NUMBER,
    "metric": re.compile(r"[a-z][a-z0-9]*([_.][a-z0-9]+)*").fullmatch,
    "ecosystem": re.compile(r"[a-z0-9][a-z0-9.-]*").fullmatch,
    "benchmark": re.compile(r"[a-z0-9]+(-[a-z0-9]+)*").fullmatch,
    "pcf_version": _one_of(PCF_VERSION),
    "onet_version": _one_of(onet.ONET_VERSION),
    "screen_prompt": _SHA256,
    "tasks_prompt": _SHA256,
    "level1_prompt": _SHA256,
    "level2_prompt": _SHA256,
    "activities_prompt": _SHA256,
    "profile_prompt": _SHA256,
    **dict.fromkeys(LATER_PROMPTS, _SHA256),
}


class SchemaError(ValueError):
    """The catalog breaks one or more schema rules; `problems` lists each one."""

    def __init__(self, problems: list[str]) -> None:
        self.problems = problems
        super().__init__("\n".join(problems))


def new_agent_id(listing_key: str) -> str:
    """Stable ID for an agent, derived from the key of the first listing it was found under."""
    return "ag_" + hashlib.sha256(listing_key.encode()).hexdigest()[:10]


def new_publisher_id(scheme: str, value: str) -> str:
    """Stable ID for a publisher, derived from the first identifier it was found under."""
    return "pb_" + hashlib.sha256(f"{scheme}:{value}".encode()).hexdigest()[:10]


def load(core_dir: Path = CORE_DIR) -> Catalog:
    """Read every table. Raises SchemaError if a header is not exactly as defined."""
    catalog: Catalog = {}
    for table in TABLES:
        with (core_dir / table.filename).open(encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            if tuple(reader.fieldnames or ()) != table.columns:
                raise SchemaError(
                    [f"{table.filename}: header {reader.fieldnames} != {list(table.columns)}"]
                )
            catalog[table.name] = list(reader)
    return catalog


def validate(catalog: Catalog) -> None:
    """Check columns, values, unique keys and references. Raises SchemaError listing every problem."""
    problems: list[str] = []
    for table in TABLES:
        rows = catalog.get(table.name)
        if rows is None:
            problems.append(f"{table.filename}: table is missing")
            continue
        problems += _row_problems(table, rows)
    if problems:  # the checks below read columns by name, so they need well-formed rows
        raise SchemaError(problems)

    problems += _reference_problems(catalog)
    problems += _listing_problems(catalog)
    problems += _process_problems(catalog)
    problems += _label_problems(catalog)
    if problems:
        raise SchemaError(problems)


def _row_problems(table: Table, rows: list[Row]) -> list[str]:
    problems: list[str] = []
    seen: set[tuple[str, ...]] = set()
    for number, row in enumerate(rows, start=1):
        where = f"{table.filename} row {number}"
        if set(row) != set(table.columns):
            problems.append(f"{where}: columns {sorted(row)} != {sorted(table.columns)}")
            continue
        for column in table.columns:
            value = row[column]
            check = FORMATS.get(f"{table.name}.{column}") or FORMATS.get(column)
            if not isinstance(value, str):
                problems.append(f"{where}: {column} is not text: {value!r}")
            elif not value.strip():
                if column not in table.optional:
                    problems.append(f"{where}: {column} is empty")
            elif check and not check(value):
                problems.append(f"{where}: {column} is not valid: {value!r}")
        key = tuple(row[column] for column in table.key)
        if key in seen:
            problems.append(f"{where}: duplicate key {key}")
        seen.add(key)
    return problems


def _reference_problems(catalog: Catalog) -> list[str]:
    """Every ID a row points at exists in the table that defines it."""
    problems: list[str] = []
    defined = {
        "agent_id": {row["agent_id"] for row in catalog["agents"]},
        "publisher_id": {row["publisher_id"] for row in catalog["publishers"]},
        "run_id": {row["run_id"] for row in catalog["runs"]},
        "pcf_id": {row["pcf_id"] for row in catalog["processes"]},
        "dwa_id": set(onet.activities()),
    }
    owners = {"agent_id": AGENTS, "publisher_id": PUBLISHERS, "run_id": RUNS, "pcf_id": PROCESSES}
    for table in TABLES:
        for column, known in defined.items():
            if column not in table.columns or owners.get(column) is table:
                continue
            for row in catalog[table.name]:
                if row[column] and row[column] not in known:
                    problems.append(f"{table.filename}: unknown {column} {row[column]!r}")

    with_ids = {row["publisher_id"] for row in catalog["publisher_ids"]}
    for row in catalog["publishers"]:
        if row["publisher_id"] not in with_ids:
            problems.append(f"publishers.csv: {row['publisher_id']} has no row in publisher_ids.csv")
        if row["type"] not in TYPE_BASES[row["type_basis"]]:
            problems.append(f"publishers.csv: {row['publisher_id']} cannot be {row['type']} by {row['type_basis']}")
        if (row["type_basis"] in EVIDENCE_BASES) != bool(row["evidence_quote"] and row["source_url"]):
            problems.append(f"publishers.csv: {row['publisher_id']} needs a passage and its address exactly when its type rests on one")

    vocabulary = {(row["attribute"], row["value"]) for row in catalog["attributes"]}
    single: set[tuple[str, str]] = set()
    for row in catalog["agent_attributes"]:
        pair = (row["attribute"], row["value"])
        if pair not in vocabulary:
            problems.append(f"agent_attributes.csv: unknown attribute value {pair}")
        if pair[0] in SINGLE_VALUED:
            once = (row["agent_id"], pair[0])
            if once in single:
                problems.append(f"agent_attributes.csv: {once[0]} has more than one {once[1]}")
            single.add(once)
    return problems


def _listing_problems(catalog: Catalog) -> list[str]:
    """Each agent has the listing its ID was made from, and each listing has its channel's detail row."""
    problems: list[str] = []
    identity: dict[str, int] = defaultdict(int)
    channels: dict[str, str] = {}
    for row in catalog["listings"]:
        key, channel = row["listing_key"], row["channel"]
        channels[key] = channel
        if key.split(":", 1)[0] != channel:
            problems.append(f"listings.csv: {key} is not a {channel} key")
        if channel == "aws" and row["url"] != AWS_LISTING_URL.format(key.removeprefix("aws:")):
            problems.append(f"listings.csv: {key} url {row['url']!r} is not the public listing page")
        if row["first_seen"] > row["last_seen"]:
            problems.append(f"listings.csv: {key} was last seen before it was first seen")
        if row["match_rule"] == "identity":
            identity[row["agent_id"]] += 1
            if new_agent_id(key) != row["agent_id"]:
                problems.append(f"listings.csv: {key} is the identity listing of {row['agent_id']}, whose ID it does not give")
    for row in catalog["agents"]:
        if identity[row["agent_id"]] != 1:
            problems.append(f"agents.csv: {row['agent_id']} has {identity[row['agent_id']]} identity listings, not 1")

    for channel, table in CHANNEL_DETAIL.items():
        detailed = {row["listing_key"] for row in catalog[table.name]}
        listed = {key for key, found in channels.items() if found == channel}
        problems += [f"{table.filename}: {key} is not a {channel} listing" for key in sorted(detailed - listed)]
        problems += [f"listings.csv: {key} has no row in {table.filename}" for key in sorted(listed - detailed)]
    return problems


def _process_problems(catalog: Catalog) -> list[str]:
    """processes.csv is a two-level tree: categories without a parent, process groups under a category."""
    problems: list[str] = []
    levels = {row["pcf_id"]: row["level"] for row in catalog["processes"]}
    for row in catalog["processes"]:
        parent = row["parent_pcf_id"]
        if row["level"] == "1" and parent:
            problems.append(f"processes.csv: category {row['pcf_id']} has a parent")
        elif row["level"] == "2" and levels.get(parent) != "1":
            problems.append(f"processes.csv: process group {row['pcf_id']} has no category as its parent")
    return problems


def _label_problems(catalog: Catalog) -> list[str]:
    """Process and activity labels point at a task statement, and follow the primary and secondary rule."""
    problems: list[str] = []
    statements = {(row["agent_id"], row["task_no"]): row["statement"] for row in catalog["agent_tasks"]}
    for row in catalog["agent_activities"]:
        stated = statements.get((row["agent_id"], row["task_no"]))
        if row["task_no"] and stated != row["evidence_quote"]:
            problems.append(
                f"agent_activities.csv: {row['agent_id']} {row['dwa_id']} does not quote its task {row['task_no']}"
            )

    process = {row["pcf_id"]: row for row in catalog["processes"]}
    by_agent: dict[str, list[Row]] = defaultdict(list)
    for row in catalog["agent_processes"]:
        where = f"agent_processes.csv: {row['agent_id']} {row['pcf_id']}"
        if (row["agent_id"], row["task_no"]) not in statements:
            problems.append(f"{where} points at task {row['task_no']}, which the agent does not have")
        known = process.get(row["pcf_id"])
        if known is None:
            continue  # reported as an unknown pcf_id
        if known["level"] != row["level"]:
            problems.append(f"{where} is level {known['level']} in PCF {PCF_VERSION}, not {row['level']}")
        if (row["level"] == "1") != bool(row["confidence"]):
            problems.append(f"{where}: confidence belongs on level 1 rows only")
        by_agent[row["agent_id"]].append(row)

    for agent_id, rows in by_agent.items():
        categories = {row["pcf_id"]: row for row in rows if row["level"] == "1"}
        primary = [row for row in categories.values() if row["role"] == "primary"]
        if len(primary) != 1:
            problems.append(f"agent_processes.csv: {agent_id} has {len(primary)} primary categories, not 1")
        elif primary[0]["confidence"] < max(row["confidence"] for row in categories.values()):
            problems.append(f"agent_processes.csv: {agent_id}'s primary category does not have its highest confidence")
        parents_used: set[str] = set()
        for row in rows:
            if row["level"] != "2":
                continue
            parent = categories.get(process[row["pcf_id"]]["parent_pcf_id"])
            if parent is None:
                problems.append(f"agent_processes.csv: {agent_id} {row['pcf_id']} lacks its category row")
                continue
            parents_used.add(parent["pcf_id"])
            if parent["role"] != row["role"]:
                problems.append(f"agent_processes.csv: {agent_id} {row['pcf_id']} is {row['role']} under a {parent['role']} category")
        for pcf_id in sorted(set(categories) - parents_used):
            problems.append(f"agent_processes.csv: {agent_id} category {pcf_id} has no process group under it")
    return problems + _occupation_problems(catalog, statements.keys())


def _occupation_problems(catalog: Catalog, tasks: Collection[tuple[str, str]]) -> list[str]:
    """Each occupation link pairs an agent task with a task of that O*NET occupation, and one occupation is primary.

    The primary occupation is one with the most agent tasks behind it.
    """
    problems: list[str] = []
    occupation_of = onet.task_occupation()
    roles: dict[tuple[str, str], set[str]] = defaultdict(set)
    agent_tasks: dict[tuple[str, str], set[str]] = defaultdict(set)
    for row in catalog["agent_occupations"]:
        where = f"agent_occupations.csv: {row['agent_id']} {row['onet_soc_code']}"
        if (row["agent_id"], row["task_no"]) not in tasks:
            problems.append(f"{where} points at task {row['task_no']}, which the agent does not have")
        if occupation_of.get(row["onet_task_id"]) != row["onet_soc_code"]:
            problems.append(f"{where}: O*NET task {row['onet_task_id']} is not a task of that occupation")
        roles[row["agent_id"], row["onet_soc_code"]].add(row["role"])
        agent_tasks[row["agent_id"], row["onet_soc_code"]].add(row["task_no"])
    by_agent: dict[str, dict[str, set[str]]] = defaultdict(dict)
    for (agent_id, soc), found in roles.items():
        if len(found) > 1:
            problems.append(f"agent_occupations.csv: {agent_id} {soc} is both primary and secondary")
        by_agent[agent_id][soc] = found
    for agent_id, occupations in by_agent.items():
        primary = [soc for soc, found in occupations.items() if "primary" in found]
        if len(primary) != 1:
            problems.append(f"agent_occupations.csv: {agent_id} has {len(primary)} primary occupations, not 1")
        elif len(agent_tasks[agent_id, primary[0]]) < max(len(agent_tasks[agent_id, soc]) for soc in occupations):
            problems.append(f"agent_occupations.csv: {agent_id}'s primary occupation does not have the most tasks")
    return problems


def _sort_value(value: str) -> tuple[int, int, str]:
    """Numbers sort by size, so task 2 comes before task 10; other text sorts after them, by character."""
    return (0, int(value), "") if value.isdigit() else (1, 0, value)


def render(table: Table, rows: list[Row]) -> str:
    """The canonical CSV text: header, rows sorted by primary key, minimal quoting, LF endings."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(table.columns)
    for row in sorted(rows, key=lambda r: tuple(_sort_value(r[column]) for column in table.key)):
        writer.writerow([row[column] for column in table.columns])
    return buffer.getvalue()


def write(catalog: Catalog, core_dir: Path = CORE_DIR) -> None:
    """Validate, then replace every CSV through temporary files in the same folder."""
    validate(catalog)
    staged: list[tuple[Path, Path]] = []
    try:
        for table in TABLES:
            fd, tmp = tempfile.mkstemp(dir=core_dir, prefix=f".{table.name}.", suffix=".tmp")
            staged.append((Path(tmp), core_dir / table.filename))
            with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
                f.write(render(table, catalog[table.name]))
                f.flush()
                os.fsync(f.fileno())
        # ponytail: several renames are not one atomic step; a crash between them can pair
        # tables from two writes. validate() on the next load reports any broken reference.
        for tmp, target in staged:
            os.replace(tmp, target)
    finally:
        for tmp, _ in staged:
            tmp.unlink(missing_ok=True)
