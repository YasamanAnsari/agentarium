"""Schema rules for the core CSVs, checked on small hand-written rows and on the real files."""

import csv
from pathlib import Path

import pytest

from agentarium import ROOT, onet, schema

AGENT_ID = schema.new_agent_id("github:1")
PUBLISHER_ID = schema.new_publisher_id("github_owner", "9919")
RUN_ID = "r20261207T060000Z"
REPO_URL = "https://github.com/example/example"
SERVICE, CONTACTS, MARKETING, MARKETS = "20085", "10379", "10004", "10101"  # PCF 6.0, 6.2, 3.0 and 3.1


SOFTWARE_DEVELOPERS, CUSTOMER_SERVICE = "15-1252.00", "43-4051.00"
CUSTOMER_TASK = next(task for task, soc in onet.task_occupation().items() if soc == CUSTOMER_SERVICE)


def process_row(pcf_id: str, level: str, role: str, confidence: str, task_no: str) -> schema.Row:
    return {"agent_id": AGENT_ID, "pcf_id": pcf_id, "level": level, "role": role, "confidence": confidence,
            "task_no": task_no, "source_url": REPO_URL}


def occupation_row(soc: str, onet_task_id: str, task_no: str, role: str) -> schema.Row:
    return {"agent_id": AGENT_ID, "onet_soc_code": soc, "onet_task_id": onet_task_id, "task_no": task_no,
            "role": role, "source_url": REPO_URL}


def small_catalog() -> schema.Catalog:
    return {
        "agents": [
            {
                "agent_id": AGENT_ID,
                "name": "Example",
                "url": "https://example.com",
                "description": 'Says "hello", then waits',
                "publisher_id": PUBLISHER_ID,
                "first_seen": "2026-11-10",
                "run_id": RUN_ID,
            }
        ],
        "listings": [
            {"listing_key": "github:1", "agent_id": AGENT_ID, "channel": "github", "url": REPO_URL,
             "first_seen": "2026-11-10", "last_seen": "2026-11-28", "match_rule": "identity"},
        ],
        "github_repos": [
            {"listing_key": "github:1", "owner_login": "example", "owner_id": "9919", "owner_type": "Organization",
             "created_on": "2024-03-01", "pushed_on": "2026-11-27", "archived": "false", "fork": "false",
             "language": "Python", "license": "MIT", "topics": "agent;ai-agents", "homepage": "https://example.com"},
        ],
        "aws_listings": [],
        "publishers": [
            {"publisher_id": PUBLISHER_ID, "name": "example", "type": "organization",
             "type_basis": "github_organization_account", "evidence_quote": "", "source_url": ""},
        ],
        "publisher_ids": [{"publisher_id": PUBLISHER_ID, "scheme": "github_owner", "value": "9919"}],
        "processes": [
            {"pcf_id": SERVICE, "hierarchy_id": "6.0", "level": "1", "name": "Manage Customer Service",
             "parent_pcf_id": "", "definition": "Managing interactions with customers.", "includes": ""},
            {"pcf_id": CONTACTS, "hierarchy_id": "6.2", "level": "2", "name": "Plan and manage customer service contacts",
             "parent_pcf_id": SERVICE, "definition": "Planning customer contacts.", "includes": "Plan contacts"},
            {"pcf_id": MARKETING, "hierarchy_id": "3.0", "level": "1", "name": "Market and Sell Products and Services",
             "parent_pcf_id": "", "definition": "Marketing and selling.", "includes": ""},
            {"pcf_id": MARKETS, "hierarchy_id": "3.1", "level": "2", "name": "Understand markets, customers, and capabilities",
             "parent_pcf_id": MARKETING, "definition": "Understanding markets.", "includes": "Analyze markets"},
        ],
        "agent_tasks": [
            {"agent_id": AGENT_ID, "task_no": "1", "statement": "It answers customer tickets.", "origin": "extracted",
             "source_url": REPO_URL},
            {"agent_id": AGENT_ID, "task_no": "2", "statement": "It surveys the market.", "origin": "source_list",
             "source_url": REPO_URL},
        ],
        "agent_processes": [
            process_row(SERVICE, "1", "primary", "0.90", "1"),
            process_row(CONTACTS, "2", "primary", "", "1"),
            process_row(MARKETING, "1", "secondary", "0.40", "2"),
            process_row(MARKETS, "2", "secondary", "", "2"),
        ],
        "attributes": [
            {"attribute": "autonomy", "value": "approver", "definition": "Asks before risky actions."},
            {"attribute": "autonomy", "value": "observer", "definition": "Acts alone."},
            {"attribute": "tool_class", "value": "browser", "definition": "Opens web pages."},
        ],
        "agent_attributes": [
            {"agent_id": AGENT_ID, "attribute": "autonomy", "value": "approver", "source_url": REPO_URL,
             "evidence_quote": "It asks before it pushes."},
        ],
        "agent_activities": [
            {"agent_id": AGENT_ID, "dwa_id": "4.A.3.b.1.I01.D03", "task_no": "1", "source_url": REPO_URL,
             "evidence_quote": "It answers customer tickets."},
        ],
        "agent_occupations": [
            occupation_row(SOFTWARE_DEVELOPERS, "21662", "1", "primary"),
            occupation_row(SOFTWARE_DEVELOPERS, "21661", "2", "primary"),
            occupation_row(CUSTOMER_SERVICE, CUSTOMER_TASK, "1", "secondary"),
        ],
        "agent_packages": [
            {"agent_id": AGENT_ID, "ecosystem": "pypi", "package": "example",
             "source_url": "https://packages.ecosyste.ms/api/v1/packages/lookup?repository_url=x"},
        ],
        "agent_metrics": [
            {"agent_id": AGENT_ID, "metric": "stars", "month": "2026-11", "value": "1200", "source_url": REPO_URL},
            {"agent_id": AGENT_ID, "metric": "rating.g2", "month": "2026-11", "value": "4.6", "source_url": REPO_URL},
        ],
        "agent_results": [
            {"agent_id": AGENT_ID, "benchmark": "swe-bench-verified", "submission": "x", "metric": "resolved_instances", "value": "352",
             "date": "2025-05-15", "source_url": "https://github.com/SWE-bench/experiments/tree/main/evaluation/verified/x"},
        ],
        "publisher_metrics": [],
        "runs": [
            {"run_id": RUN_ID, "date": "2026-12-07", "model": "gpt-5.4-mini", "reasoning_effort": "low",
             "judge_model": "", "activity_mode": "", "pcf_version": "8.0",
             "onet_version": "29.2", **{f"{stage}_prompt": "0" * 64 for stage in
                                        ("screen", "tasks", "level1", "level2", "activities", "profile")},
             **dict.fromkeys(schema.LATER_PROMPTS, "")},
        ],
    }


def problems(catalog: schema.Catalog) -> str:
    with pytest.raises(schema.SchemaError) as err:
        schema.validate(catalog)
    return str(err.value)


def in_any_order(catalog: schema.Catalog) -> schema.Catalog:
    return {name: sorted(rows, key=lambda row: list(row.values())) for name, rows in catalog.items()}


def test_write_uses_csv_conventions(tmp_path: Path) -> None:
    catalog = small_catalog()
    catalog["agent_tasks"] += [catalog["agent_tasks"][0] | {"task_no": "10", "statement": "It waits."}]
    schema.write(catalog, tmp_path)
    raw = (tmp_path / "agent_tasks.csv").read_bytes()
    assert b"\r" not in raw
    assert [line.split(",")[1] for line in raw.decode("utf-8").splitlines()[1:]] == ["1", "2", "10"]
    agents = (tmp_path / "agents.csv").read_text(encoding="utf-8").splitlines()
    assert agents[1] == f'{AGENT_ID},Example,https://example.com,"Says ""hello"", then waits",{PUBLISHER_ID},2026-11-10,{RUN_ID}'
    assert in_any_order(schema.load(tmp_path)) == in_any_order(catalog)
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted(t.filename for t in schema.TABLES)


def test_load_rejects_a_changed_header(tmp_path: Path) -> None:
    schema.write(small_catalog(), tmp_path)
    (tmp_path / "runs.csv").write_text("run_id,date\n", encoding="utf-8")
    with pytest.raises(schema.SchemaError, match="header"):
        schema.load(tmp_path)


def test_duplicate_keys_are_rejected() -> None:
    catalog = small_catalog()
    catalog["agent_tasks"].append(dict(catalog["agent_tasks"][0]))
    catalog["publisher_ids"].append(catalog["publisher_ids"][0] | {"publisher_id": "pb_0000000000"})
    found = problems(catalog)
    assert "agent_tasks.csv row 3: duplicate key" in found
    assert "publisher_ids.csv row 2: duplicate key" in found, "one identifier belongs to one publisher"


def test_invalid_references_are_rejected() -> None:
    catalog = small_catalog()
    catalog["agent_tasks"][0]["agent_id"] = "ag_0000000000"
    catalog["agents"][0] |= {"publisher_id": "pb_0000000000", "run_id": "r20260101T000000Z"}
    catalog["agent_activities"][0]["dwa_id"] = "4.A.3.b.1.I01.D99"
    catalog["agent_processes"][1]["pcf_id"] = "99999"
    found = problems(catalog)
    for unknown in ("agent_id 'ag_0000000000'", "publisher_id 'pb_0000000000'", "run_id 'r20260101T000000Z'",
                    "dwa_id '4.A.3.b.1.I01.D99'", "pcf_id '99999'"):
        assert f"unknown {unknown}" in found
    catalog = small_catalog()
    catalog["publisher_ids"] = []
    assert f"{PUBLISHER_ID} has no row in publisher_ids.csv" in problems(catalog)


def test_an_agent_has_the_listing_its_id_was_made_from() -> None:
    catalog = small_catalog()
    catalog["listings"][0]["match_rule"] = "link"
    assert f"{AGENT_ID} has 0 identity listings" in problems(catalog)
    catalog = small_catalog()
    catalog["listings"][0]["listing_key"] = catalog["github_repos"][0]["listing_key"] = "github:2"
    assert "whose ID it does not give" in problems(catalog)
    catalog = small_catalog()
    catalog["github_repos"] = []
    assert "github:1 has no row in github_repos.csv" in problems(catalog)
    catalog = small_catalog()
    catalog["listings"][0]["channel"] = "web"
    assert "github:1 is not a web key" in problems(catalog)


def test_aws_links_open_without_login() -> None:
    catalog = small_catalog()
    listing = {"listing_key": "aws:prodview-abc", "agent_id": AGENT_ID, "channel": "aws",
               "url": "https://aws.amazon.com/marketplace/pp/prodview-abc", "first_seen": "2026-11-12",
               "last_seen": "2026-11-12", "match_rule": "link"}
    detail = {"listing_key": "aws:prodview-abc", "product_id": "prod-1", "seller_id": "seller-1", "seller_name": "Tech 42",
              "fulfillment_types": "SAAS", "pricing_models": "CONTRACT;USAGE", "pricing_units": "", "categories": "AI Agents & Tools",
              "badges": ""}
    catalog["listings"].append(listing)
    catalog["aws_listings"].append(detail)
    schema.validate(catalog)
    listing["url"] = "https://aws.amazon.com/marketplace/procurement?productId=prod-1"
    assert "is not the public listing page" in problems(catalog)
    for address in ("https://console.aws.amazon.com/marketplace/home", "https://us-east-1.console.aws.amazon.com/x",
                    "https://signin.aws.amazon.com/signin"):
        catalog = small_catalog()
        catalog["agents"][0]["url"] = address
        assert "agents.csv row 1: url is not valid" in problems(catalog), address


def test_one_primary_category_with_the_highest_confidence() -> None:
    catalog = small_catalog()
    catalog["agent_processes"][2]["role"] = catalog["agent_processes"][3]["role"] = "primary"
    assert "has 2 primary categories, not 1" in problems(catalog)
    catalog = small_catalog()
    catalog["agent_processes"][2]["confidence"] = "0.95"
    assert "primary category does not have its highest confidence" in problems(catalog)
    catalog["agent_processes"][2]["confidence"] = "0.90"
    schema.validate(catalog)  # a tie is allowed: the category the model listed first is primary


def test_process_groups_follow_their_category() -> None:
    catalog = small_catalog()
    catalog["agent_processes"][3]["role"] = "primary"
    assert f"{MARKETS} is primary under a secondary category" in problems(catalog)
    catalog = small_catalog()
    del catalog["agent_processes"][3]
    assert f"category {MARKETING} has no process group under it" in problems(catalog)
    catalog = small_catalog()
    del catalog["agent_processes"][2]
    assert f"{MARKETS} lacks its category row" in problems(catalog)


def test_confidence_level_and_task_of_a_process_label() -> None:
    catalog = small_catalog()
    catalog["agent_processes"][0]["confidence"] = ""
    catalog["agent_processes"][1]["confidence"] = "0.50"
    catalog["agent_processes"][2]["level"] = "2"
    catalog["agent_processes"][3]["task_no"] = "7"
    found = problems(catalog)
    assert found.count("confidence belongs on level 1 rows only") == 3
    assert f"{MARKETING} is level 1 in PCF 8.0, not 2" in found
    assert f"{MARKETS} points at task 7, which the agent does not have" in found
    catalog = small_catalog()
    catalog["agent_processes"][0]["confidence"] = "1.5"
    assert "confidence is not valid: '1.5'" in problems(catalog)
    catalog = small_catalog()
    for name in ("agent_tasks", "agent_processes", "agent_activities", "agent_occupations"):
        catalog[name] = []
    schema.validate(catalog)  # an agent whose text states no task has no process or occupation labels


def test_an_activity_quotes_the_task_it_points_at() -> None:
    catalog = small_catalog()
    catalog["agent_activities"][0]["evidence_quote"] = "It writes code."
    assert "does not quote its task 1" in problems(catalog)
    catalog["agent_activities"][0]["task_no"] = ""
    schema.validate(catalog)  # links made before task lists were extracted carry their own quote


def test_one_primary_occupation_with_the_most_tasks() -> None:
    catalog = small_catalog()
    catalog["agent_occupations"][2]["role"] = "primary"
    assert "has 2 primary occupations, not 1" in problems(catalog)
    catalog = small_catalog()
    for row in catalog["agent_occupations"]:
        row["role"] = "secondary" if row["onet_soc_code"] == SOFTWARE_DEVELOPERS else "primary"
    assert "primary occupation does not have the most tasks" in problems(catalog)
    catalog = small_catalog()
    catalog["agent_occupations"][1]["role"] = "secondary"
    assert f"{SOFTWARE_DEVELOPERS} is both primary and secondary" in problems(catalog)
    catalog = small_catalog()
    catalog["agent_occupations"] = catalog["agent_occupations"][1:]
    schema.validate(catalog)  # a tie is allowed: code broke it before writing


def test_an_occupation_link_pairs_an_agent_task_with_a_task_of_that_occupation() -> None:
    catalog = small_catalog()
    catalog["agent_occupations"][2]["onet_task_id"] = "21661"
    catalog["agent_occupations"][1]["task_no"] = "7"
    found = problems(catalog)
    assert "O*NET task 21661 is not a task of that occupation" in found
    assert f"{SOFTWARE_DEVELOPERS} points at task 7, which the agent does not have" in found
    catalog = small_catalog()
    catalog["agent_occupations"][0]["onet_soc_code"] = "15-1252"
    assert "onet_soc_code is not valid" in problems(catalog)


def test_a_publisher_type_rests_on_its_rule_or_on_a_passage() -> None:
    catalog = small_catalog()
    publisher = catalog["publishers"][0]
    publisher["type"] = "individual"
    assert "cannot be individual by github_organization_account" in problems(catalog)
    publisher |= {"type_basis": "github_profile_text"}
    assert "needs a passage and its address" in problems(catalog)
    publisher |= {"evidence_quote": "Built by Example Inc.", "source_url": "https://api.github.com/users/example"}
    publisher["type"] = "organization"
    schema.validate(catalog)
    publisher |= {"type": "unknown", "type_basis": "no_evidence"}
    assert "needs a passage and its address" in problems(catalog), "a type with no passage carries none"
    publisher |= {"evidence_quote": "", "source_url": ""}
    schema.validate(catalog)
    publisher["type_basis"] = "marketplace_seller"
    assert "type_basis is not valid" in problems(catalog), "a marketplace seller is no longer assumed to be an organization"


def test_attributes_must_be_known_and_single_valued() -> None:
    catalog = small_catalog()
    first = catalog["agent_attributes"][0]
    catalog["agent_attributes"] += [first | {"attribute": "tool_class", "value": "browser"}, first | {"value": "observer"}]
    assert "has more than one autonomy" in problems(catalog)
    catalog["agent_attributes"].pop()
    schema.validate(catalog)
    catalog["agent_attributes"][0]["value"] = "dictator"
    assert "unknown attribute value ('autonomy', 'dictator')" in problems(catalog)


def test_missing_and_bad_values_are_rejected() -> None:
    catalog = small_catalog()
    catalog["agent_tasks"][0] |= {"statement": "  ", "origin": "guessed"}
    catalog["agents"][0] |= {"url": "example.com", "first_seen": "20261110", "run_id": ""}
    catalog["agent_metrics"][0] |= {"month": "2026-13", "value": "many"}
    found = problems(catalog)
    for problem in ("statement is empty", "origin is not valid", "url is not valid", "first_seen is not valid",
                    "month is not valid", "value is not valid"):
        assert problem in found
    assert "run_id" not in found


def test_failed_write_leaves_existing_files_intact(tmp_path: Path, monkeypatch) -> None:
    schema.write(small_catalog(), tmp_path)
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}

    real_render = schema.render

    def render_then_fail(table: schema.Table, rows: list[schema.Row]) -> str:
        if table is schema.AGENT_TASKS:
            raise OSError("disk full")
        return real_render(table, rows)

    monkeypatch.setattr(schema, "render", render_then_fail)
    changed = small_catalog()
    changed["agents"][0]["name"] = "Changed"
    with pytest.raises(OSError, match="disk full"):
        schema.write(changed, tmp_path)
    assert {p.name: p.read_bytes() for p in tmp_path.iterdir()} == before


def test_invalid_catalog_is_never_written(tmp_path: Path) -> None:
    schema.write(small_catalog(), tmp_path)
    before = (tmp_path / "agent_tasks.csv").read_bytes()
    broken = small_catalog()
    broken["agent_tasks"][0]["statement"] = ""
    with pytest.raises(schema.SchemaError):
        schema.write(broken, tmp_path)
    assert (tmp_path / "agent_tasks.csv").read_bytes() == before


def test_real_catalog_is_valid_and_canonical() -> None:
    catalog = schema.load()
    schema.validate(catalog)
    for table in schema.TABLES:
        on_disk = (schema.CORE_DIR / table.filename).read_text(encoding="utf-8")
        assert on_disk == schema.render(table, catalog[table.name]), f"{table.filename} is not in canonical form"
    levels = [row["level"] for row in catalog["processes"]]
    assert (levels.count("1"), levels.count("2")) == (13, 74), "PCF 8.0 has 13 categories and 74 process groups"
    notice = (schema.CORE_DIR / "PCF_NOTICE.txt").read_text(encoding="utf-8")
    assert "provided that all copies of the PCF and any derivative works contain a copy of this notice" in notice


def test_declined_counts_are_well_formed() -> None:
    with (ROOT / "data" / "agent_declined.csv").open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
    assert reader.fieldnames == ["date", "reason", "count"]
    keys = [(row["date"], row["reason"]) for row in rows]
    assert keys == sorted(set(keys)), "rows must be unique and sorted by date, then reason"
    for row in rows:
        assert schema.FORMATS["first_seen"](row["date"]), row
        assert row["reason"] and row["count"].isdigit() and int(row["count"]) > 0, row
