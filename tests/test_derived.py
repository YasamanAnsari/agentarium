"""Occupation coverage, computed from hand-written activity links over the real O*NET 29.2 files."""

import re

import pytest

from agentarium import aei, derived, schema


def test_an_activity_claims_tasks_through_onet() -> None:
    catalog = schema.load()
    links = [{"agent_id": agent["agent_id"], "dwa_id": "4.A.3.b.1.I01.D03", "source_url": "https://example.com",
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


def test_activity_shares_set_agent_claims_beside_published_claude_use() -> None:
    catalog = schema.load()
    code, proposals, unpublished = "4.A.3.b.1.I01.D03", "4.A.3.b.6.I07.D01", "4.A.1.a.1.I01.D02"
    agents = [agent["agent_id"] for agent in catalog["agents"][:3]]
    links = [{"agent_id": agent, "dwa_id": dwa, "source_url": "https://example.com", "evidence_quote": "It does this."}
             for agent, dwa in [(agents[0], code), (agents[1], code), (agents[2], code), (agents[0], unpublished)]]
    rows = {row["dwa_id"]: row for row in derived.activity_usage(catalog | {"agent_activities": links})}
    month, claude = derived._claude_usage()
    assert re.fullmatch(r"\d{4}-\d{2}", month) and unpublished not in claude
    assert rows[code] == {"dwa_id": code, "title": "Write computer programming code.", "agents": "3",
                          "agent_share": "75.00", "claude_share": claude[code], "claude_month": month}
    assert (rows[unpublished]["agent_share"], rows[unpublished]["claude_share"]) == ("25.00", ""), "not published is not zero"
    assert (rows[proposals]["agents"], rows[proposals]["agent_share"], rows[proposals]["claude_share"]) == ("0", "0.00", claude[proposals])
    assert set(rows) == set(claude) | {unpublished}


def test_economic_index_extract_copies_only_the_global_activity_shares() -> None:
    on_file = aei.latest_extract().read_bytes()
    header, first, second = on_file.splitlines(keepends=True)[:3]
    other_place = first.replace(b",GLOBAL,global,", b",US,country,")
    other_metric = first.replace(b",pct,", b",count,")
    assert other_place != first and other_metric != first
    assert aei.extract(header + other_place + first + other_metric + second) == header + first + second
    assert aei.extract(on_file) == on_file, "the rows on file are the rows the filter keeps"
    for changed in (header.replace(b"value", b"share") + first,  # another layout
                    header + other_place,  # no row kept
                    header + first + first,  # two values for one activity and month
                    header + first.replace(first.rsplit(b",", 1)[1], b"4.A.9.z.9.I99.D99\n")):  # not an O*NET activity
        with pytest.raises(ValueError):
            aei.extract(changed)
