"""Derived tables, computed from hand-written links over the real O*NET 29.2 and PCF 8.0 files."""

import csv
import json
import re

import pytest
from test_schema import AGENT_ID, small_catalog

from agentarium import aei, derived, onet, schema


def test_an_activity_claims_tasks_through_onet() -> None:
    catalog = schema.load()
    links = [{"agent_id": agent["agent_id"], "dwa_id": "4.A.3.b.1.I01.D03", "task_no": "", "source_url": "https://example.com",
              "evidence_quote": "It writes code."} for agent in catalog["agents"][:derived.MIN_AGENTS]]
    rows = {row["soc_code"]: row for row in derived.occupation_coverage(catalog | {"agent_activities": links})}
    programmers = rows["15-1251"]
    assert programmers["title"] == "Computer Programmers"
    assert 0 < int(programmers["tasks_claimed"]) < int(programmers["tasks"])
    assert programmers["agents"] == str(derived.MIN_AGENTS)
    assert rows["29-1141"]["tasks_claimed"] == "0", "registered nurses do not write code"
    assert all(int(row["tasks_claimed"]) <= int(row["tasks"]) for row in rows.values())
    too_few = derived.occupation_coverage(catalog | {"agent_activities": links[1:]})
    assert all(row["tasks_claimed"] == "0" for row in too_few), "an activity with too few agents claims no task"


def test_job_zone_comes_from_onet_and_shows_every_pooled_zone() -> None:
    rows = {row["soc_code"]: row for row in derived.occupation_coverage(schema.load())}
    assert rows["11-1011"]["job_zone"] == "5", "chief executives and chief sustainability officers are both zone 5"
    assert rows["11-3013"]["job_zone"] == "3;4", "11-3013.00 is zone 3 and 11-3013.01 is zone 4"
    assert all(row["job_zone"] for row in rows.values())


def test_a_matched_task_is_one_an_agent_task_was_paired_with() -> None:
    rows = {row["soc_code"]: row for row in derived.occupation_coverage(small_catalog())}
    assert rows["15-1252"]["tasks_matched"] == "2"
    assert rows["43-4051"]["tasks_matched"] == "1"
    assert rows["29-1141"]["tasks_matched"] == "0"
    assert sum(int(row["tasks_matched"]) for row in rows.values()) == 3


def test_occupation_labels_carry_job_zones_and_the_primary_wage() -> None:
    catalog = small_catalog()
    [row] = derived.agent_occupation_labels(catalog)
    wage = derived._bls()["15-1252"]["A_MEAN"]
    assert row == {
        "agent_id": AGENT_ID, "occupation_primary": "15-1252.00", "occupations_secondary": "43-4051.00",
        "job_zone_primary": "4", "job_zone_min": "2", "job_zone_max": "4", "annual_mean_wage_primary": wage,
    }
    assert wage.isdigit()
    [unlabeled] = derived.agent_occupation_labels(catalog | {"agent_occupations": []})
    assert unlabeled == {column: "" for column in derived.COLUMNS["agent_occupation_labels"]} | {"agent_id": AGENT_ID}


def test_an_agents_industries_are_where_its_occupation_is_employed() -> None:
    rows = derived.agent_industries(small_catalog())
    assert {(row["agent_id"], row["soc_code"]) for row in rows} == {(AGENT_ID, "15-1252")}
    shares = [float(row["employment_share"]) for row in rows]
    assert shares == sorted(shares, reverse=True) and sum(shares) == pytest.approx(100, abs=0.2)
    assert rows[0]["naics"] == "54", "most software developers work in professional services"
    published = {naics: number for naics, _, number in derived._sector_employment()["15-1252"]}
    assert float(rows[0]["employment_share"]) == pytest.approx(published["54"] / sum(published.values()) * 100, abs=0.01)
    assert derived.agent_industries(small_catalog() | {"agent_occupations": []}) == []


def test_process_labels_use_the_classifier_columns() -> None:
    catalog = small_catalog()
    assert derived.agent_process_labels(catalog) == [
        {"agent_id": AGENT_ID, "l1_primary": "6", "l2_primary": "6.2", "l1_secondary": "3", "l2_secondary": "3.1"},
    ]
    unlabeled = catalog | {"agent_processes": []}
    assert derived.agent_process_labels(unlabeled) == [
        {"agent_id": AGENT_ID, "l1_primary": "", "l2_primary": "", "l1_secondary": "", "l2_secondary": ""},
    ]
    catalog["agents"][0]["run_id"] = ""
    assert derived.agent_process_labels(catalog) == [], "an agent no recorded run has read is left out"


def test_process_coverage_counts_agents_by_role() -> None:
    rows = {row["hierarchy_id"]: row for row in derived.process_coverage(small_catalog())}
    assert list(rows) == ["3.0", "3.1", "6.0", "6.2"]
    assert (rows["6.2"]["agents_primary"], rows["6.2"]["agents_secondary"]) == ("1", "0")
    assert (rows["3.0"]["agents_primary"], rows["3.0"]["agents_secondary"]) == ("0", "1")


def test_derived_files_have_their_columns(tmp_path) -> None:
    derived.write(small_catalog(), tmp_path)
    for name, columns in derived.COLUMNS.items():
        assert (tmp_path / f"{name}.csv").read_text(encoding="utf-8").splitlines()[0] == ",".join(columns)
    version = json.loads((tmp_path / "release.json").read_text(encoding="utf-8"))
    assert (version["date"], version["pcf_version"], version["rows"]["agents"]) == ("2026-12-07", "8.0", 1)
    with pytest.raises(ValueError):
        derived.release(small_catalog() | {"runs": []})


def test_activity_usage_sets_agent_claims_beside_published_index_values() -> None:
    catalog = schema.load()
    code, unpublished = "4.A.3.b.1.I01.D03", "4.A.1.a.1.I01.D02"
    agents = [agent["agent_id"] for agent in catalog["agents"][:3]]
    links = [{"agent_id": agent, "dwa_id": dwa, "task_no": "", "source_url": "https://example.com",
              "evidence_quote": "It does this."}
             for agent, dwa in [(agents[0], code), (agents[1], code), (agents[2], code), (agents[0], unpublished)]]
    rows = {row["dwa_id"]: row for row in derived.activity_usage(catalog | {"agent_activities": links})}
    month, claude = derived.index_usage("claude_ai")
    api_month, api = derived.index_usage("1p_api")
    assert re.fullmatch(r"\d{4}-\d{2}", month) and not any(dwa == unpublished for dwa, _ in claude | api)
    assert rows[code] == {
        "dwa_id": code, "title": "Write computer programming code.", "agents": "3", "agent_share": "75.00",
        "claude_month": month, "claude_share": claude[code, "pct"],
        "claude_automation": claude[code, "collaboration_bucket_automation_pct"],
        "claude_augmentation": claude[code, "collaboration_bucket_augmentation_pct"],
        "claude_autonomy": claude[code, "ai_autonomy_mean"],
        "api_month": api_month, "api_share": api[code, "pct"],
        "api_automation": api[code, "collaboration_bucket_automation_pct"],
        "api_augmentation": api[code, "collaboration_bucket_augmentation_pct"],
        "api_autonomy": api[code, "ai_autonomy_mean"],
    }
    assert all(rows[code].values())
    assert (rows[unpublished]["agent_share"], rows[unpublished]["claude_share"]) == ("25.00", ""), "not published is not zero"
    assert set(rows) == {dwa for dwa, _ in claude | api} | {unpublished}


def test_the_economic_index_names_activities_by_their_onet_ids() -> None:
    titles = onet.activities()
    for source in derived.INDEX_SOURCES.values():
        with (aei.latest_release() / aei.extract_name(source, "dwa")).open(encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        assert rows and {row["category_name"] for row in rows} == {"onet"}
        assert all(titles[row["node_external_id"]] == row["node_name"] for row in rows), source


def test_economic_index_extract_copies_only_the_global_activity_rows() -> None:
    on_file = (aei.latest_release() / aei.extract_name("claude_ai")).read_bytes()
    header, first, second = on_file.splitlines(keepends=True)[:3]
    metric = first.split(b",")[6]
    other_place = first.replace(b",GLOBAL,global,", b",US,country,")
    other_metric = first.replace(b"," + metric + b",", b",use_case_work_pct,")
    assert other_place != first and other_metric != first
    assert aei.extract(header + other_place + first + other_metric + second) == header + first + second
    assert aei.extract(on_file) == on_file, "the rows on file are the rows the filter keeps"
    for changed in (header.replace(b"value", b"share") + first,  # another layout
                    header + other_place,  # no row kept
                    header + first + first,  # two values for one activity, metric and month
                    header + first.replace(first.rsplit(b",", 1)[1], b"4.A.9.z.9.I99.D99\n")):  # not an O*NET activity
        with pytest.raises(ValueError):
            aei.extract(changed)


def test_economic_index_task_extract_keeps_the_task_rows_as_published() -> None:
    on_file = (aei.latest_release() / aei.extract_name("claude_ai", "task")).read_bytes()
    header, first = on_file.splitlines(keepends=True)[:2]
    assert aei.extract(on_file, "task") == on_file
    with pytest.raises(ValueError):
        aei.extract(on_file, "dwa")  # no activity row: the levels are kept apart
    task_id = first.rstrip(b"\n").rsplit(b",", 1)[1]
    with pytest.raises(ValueError):
        aei.extract(header + first.replace(b"," + task_id + b"\n", b",T" + task_id + b"\n"), "task")


def test_task_usage_sets_matched_agents_beside_published_index_values() -> None:
    catalog = schema.load()
    occupation_of = onet.task_occupation()
    month, claude = derived.index_usage("claude_ai", "task")
    task = next(task for task, metric in sorted(claude) if metric == "pct" and task in occupation_of)
    links = [{"agent_id": catalog["agents"][0]["agent_id"], "onet_soc_code": occupation_of[task], "onet_task_id": task,
              "task_no": "1", "role": "primary", "source_url": "https://example.com"}]
    rows = {row["onet_task_id"]: row for row in derived.task_usage(catalog | {"agent_occupations": links})}
    assert rows[task]["agents"] == "1" and rows[task]["agent_share"] == "100.00"
    assert (rows[task]["onet_soc_code"], rows[task]["claude_month"], rows[task]["claude_share"]) == (
        occupation_of[task], month, claude[task, "pct"])
    outside = [task for task in rows if task not in occupation_of]
    assert outside, "the 2026-06-26 release names tasks O*NET 29.2 does not have"
    assert all(rows[task]["statement"] == rows[task]["onet_soc_code"] == "" and (rows[task]["claude_share"] or rows[task]["api_share"])
               for task in outside), "a task outside O*NET 29.2 keeps its published values"
    assert list(rows) == sorted(rows, key=int)
