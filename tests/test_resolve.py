"""Resolve rules: what a saved record becomes, which agent a listing joins, and the source-field accounting."""

import json
from pathlib import Path

import pytest
from test_schema import AGENT_ID, PUBLISHER_ID, small_catalog

from agentarium import resolve, schema
from agentarium.sources import RAW_DIR

OBSERVED = json.loads((Path(__file__).parent / "source_fields.json").read_text(encoding="utf-8"))
AWS_URL = "https://aws.amazon.com/marketplace/pp/prodview-qizrc6sk6fb7a"
GITHUB_RAW = {
    "retrieved_at": "2026-11-28T06:20:00+00:00",
    "source_url": "https://github.com/example/example",
    "text": "It answers customer tickets.",
    "record": {
        "id": 1, "name": "example", "html_url": "https://github.com/example/example", "description": " Answers tickets. ",
        "homepage": "https://www.Example.com/", "owner": {"login": "example", "id": 9919, "type": "Organization"},
        "created_at": "2024-03-01T10:00:00Z", "pushed_at": "2026-11-27T10:00:00Z", "archived": False, "fork": False,
        "language": "Python", "license": {"spdx_id": "MIT"}, "topics": ["ai-agents", "agent"],
        "stargazers_count": 1200, "forks_count": 80, "open_issues_count": 7,
    },
}
AWS_RAW = {
    "retrieved_at": "2026-11-12T06:20:00+00:00",
    "source_url": AWS_URL,
    "text": "Deploy agents.\n\nIt files tickets.\n\nSupport: Answers customers.",
    "record": {
        "listingId": "prodview-qizrc6sk6fb7a",
        "listingName": "AI Agent Starter Pack",
        "publisher": {"displayName": "Tech 42", "sellerProfileId": "seller-1"},
        "shortDescription": " Deploy agents. ",
        "longDescription": "It files tickets.",
        "useCases": [{"useCase": {"displayName": "Support", "description": "Answers customers.", "value": "x"}}],
        "associatedEntities": [{"product": {"productId": "prod-2"}}, {"product": {"productId": "prod-1"}},
                               {"offer": {"offerId": "offer-1"}}],
        "fulfillmentOptionSummaries": [{"fulfillmentOptionType": "SAAS"}],
        "pricingModels": [{"pricingModelType": "USAGE"}, {"pricingModelType": "CONTRACT"}],
        "categories": [{"displayName": "AI Agents & Tools"}],
        "resources": [{"contentType": "LINK", "value": "https://example.com"},
                      {"contentType": "OTHER", "value": "Write to help@example.com"}],
        "reviewSummary": {"reviewSourceSummaries": [
            {"sourceId": "G2", "sourceUrl": "https://www.g2.com/products/x/reviews", "averageRating": "4.6", "totalReviews": 183},
        ]},
    },
}


@pytest.mark.parametrize("source", ["github", "aws", "web"])
def test_every_source_field_is_published_or_left_out_by_name(source: str) -> None:
    unlisted = [path for path in OBSERVED[source]
                if resolve.unaccounted_fields(source, {path: 0} if source == "web" else {"record": {path: 0}})]
    assert not unlisted, f"{source} fields that resolve.FIELDS does not account for: {unlisted}"
    for disposition in resolve.FIELDS[source].values():
        if not disposition.startswith(resolve.LEFT_OUT):
            table, column = disposition.split(",")[0].split()[0].split(".")
            assert column in next(t for t in schema.TABLES if t.name == table).columns, disposition


def test_a_field_the_source_adds_is_reported() -> None:
    raw = {"record": AWS_RAW["record"] | {"integrationGuide": {"steps": ["Install it."]}}}
    assert resolve.unaccounted_fields("aws", raw) == ["integrationGuide.steps[]"]
    assert resolve.unaccounted_fields("aws", AWS_RAW) == []


@pytest.mark.parametrize("source", ["github", "aws", "web"])
def test_saved_snapshots_carry_no_unlisted_field(source: str) -> None:
    days = sorted(path.name for path in (RAW_DIR / source).glob("*") if any(path.glob("*-*.json")))
    if not days:
        pytest.skip(f"no raw {source} snapshots on disk")
    for path in sorted((RAW_DIR / source / days[-1]).glob("*-*.json"))[:500]:
        raw = json.loads(path.read_text(encoding="utf-8"))
        assert resolve.unaccounted_fields(source, raw) == [], path.name


def test_github_record_becomes_a_listing() -> None:
    found = resolve.listing("github", GITHUB_RAW)
    assert (found.key, found.channel, found.name, found.description) == ("github:1", "github", "example", "Answers tickets.")
    assert (found.url, found.homepage, found.retrieved_on) == (
        "https://github.com/example/example", "https://www.Example.com/", "2026-11-28")
    assert found.detail == small_catalog()["github_repos"][0] | {"homepage": "https://www.Example.com/"}
    assert found.publisher == {"name": "example", "type": "organization", "type_basis": "github_organization_account", "evidence_quote": "", "source_url": ""}
    assert found.publisher_identifier == ("github_owner", "9919")
    assert found.metrics == {name: (value, found.url) for name, value in
                             (("stars", "1200"), ("forks", "80"), ("open_issues", "7"))}
    assert found.links == {"https://example.com"}
    user = GITHUB_RAW | {"record": GITHUB_RAW["record"] | {"owner": {"login": "sam", "id": 7, "type": "User"},
                                                           "homepage": "see docs", "license": None, "topics": []}}
    personal = resolve.listing("github", user)
    assert personal.publisher == {"name": "sam", "type": "individual", "type_basis": "github_user_account", "evidence_quote": "", "source_url": ""}
    assert (personal.homepage, personal.detail["homepage"], personal.detail["license"], personal.links) == (
        "", "see docs", "", frozenset())


def test_aws_record_becomes_a_listing() -> None:
    found = resolve.listing("aws", AWS_RAW)
    assert (found.key, found.name, found.description, found.url) == (
        "aws:prodview-qizrc6sk6fb7a", "AI Agent Starter Pack", "Deploy agents.", AWS_URL)
    assert found.detail == {
        "listing_key": found.key, "product_id": "prod-1;prod-2", "seller_id": "seller-1", "seller_name": "Tech 42",
        "fulfillment_types": "SAAS", "pricing_models": "CONTRACT;USAGE", "pricing_units": "",
        "categories": "AI Agents & Tools", "badges": "",
    }
    assert found.publisher == {"name": "Tech 42", "type": "unknown", "type_basis": "no_evidence", "evidence_quote": "", "source_url": ""}, (
        "being a seller does not make a publisher an organization"
    )
    assert found.source_tasks == ("Support: Answers customers.",) and found.source_tasks[0] in found.text
    assert found.metrics == {"reviews.g2": ("183", "https://www.g2.com/products/x/reviews"),
                             "rating.g2": ("4.6", "https://www.g2.com/products/x/reviews")}
    assert found.links == {"https://example.com"}


def test_web_page_becomes_a_listing_with_an_unknown_publisher() -> None:
    found = resolve.listing("web", {
        "retrieved_at": "2026-11-10T06:20:00+00:00", "source_url": "https://www.Example.com/Agent/?ref=hn",
        "title": "Example Agent", "site_name": "", "description": " Files tickets. ", "text": "It files tickets.",
    })
    assert (found.key, found.name, found.description) == ("web:example.com/agent", "Example Agent", "Files tickets.")
    assert found.publisher == {"name": "example.com", "type": "unknown", "type_basis": "web_page_only", "evidence_quote": "", "source_url": ""}
    assert (found.publisher_identifier, found.detail, found.metrics) == (("domain", "example.com"), {}, {})


def test_newest_snapshot_of_each_record(tmp_path: Path) -> None:
    for name in ("2026-11-10/7-20261110T060000000000Z", "2026-11-12/7-20261112T060000000000Z",
                 "2026-11-11/7-20261111T060000000000Z", "2026-11-10/8-20261110T060000000000Z"):
        path = tmp_path / "github" / f"{name}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{}", encoding="utf-8")
    (tmp_path / "github" / "2026-11-12" / "manifest.json").write_text("{}", encoding="utf-8")
    newest = [path.relative_to(tmp_path / "github").as_posix() for _, path in resolve.latest_snapshots(tmp_path)]
    assert newest == ["2026-11-12/7-20261112T060000000000Z.json", "2026-11-10/8-20261110T060000000000Z.json"]


def test_a_listing_joins_the_agent_it_links_to() -> None:
    catalog = small_catalog()
    page = resolve.listing("web", {
        "retrieved_at": "2026-11-29T06:20:00+00:00", "source_url": "https://example.com/", "title": "Example",
        "site_name": "", "description": "Answers tickets.", "text": "It answers customer tickets.",
    })
    assert resolve.linked_agents(catalog, page) == {AGENT_ID}, "the repository names this page as its homepage"
    marketplace = resolve.listing("aws", AWS_RAW)
    assert resolve.linked_agents(catalog, marketplace) == set(), "example.com is not a listing yet"
    catalog = resolve.with_listing(catalog, page, AGENT_ID, "link")
    assert resolve.linked_agents(catalog, marketplace) == {AGENT_ID}, "the AWS listing links to the listed page"
    catalog = resolve.with_listing(catalog, marketplace, AGENT_ID, "link")
    schema.validate(catalog)
    assert resolve.linked_agents(catalog, resolve.listing("github", GITHUB_RAW)) == set(), "an agent does not join itself"
    assert {row["listing_key"]: row["match_rule"] for row in catalog["listings"]} == {
        "github:1": "identity", "web:example.com": "link", "aws:prodview-qizrc6sk6fb7a": "link"}


def test_a_reread_listing_keeps_its_agent_and_adds_a_month_of_numbers() -> None:
    catalog = resolve.with_listing(small_catalog(), resolve.listing("github", GITHUB_RAW), "ag_0000000000", "link")
    listing = next(row for row in catalog["listings"] if row["listing_key"] == "github:1")
    assert (listing["agent_id"], listing["match_rule"]) == (AGENT_ID, "identity")
    assert (listing["first_seen"], listing["last_seen"]) == ("2026-11-10", "2026-11-28")
    december = GITHUB_RAW | {"retrieved_at": "2026-12-02T06:20:00+00:00",
                             "record": GITHUB_RAW["record"] | {"stargazers_count": 1300}}
    catalog = resolve.with_listing(catalog, resolve.listing("github", december), AGENT_ID, "identity")
    stars = {row["month"]: row["value"] for row in catalog["agent_metrics"] if row["metric"] == "stars"}
    assert stars == {"2026-11": "1200", "2026-12": "1300"}
    schema.validate(catalog)


def test_a_renamed_publisher_keeps_its_id() -> None:
    renamed = GITHUB_RAW | {"record": GITHUB_RAW["record"] | {"owner": {"login": "example-ai", "id": 9919, "type": "Organization"}}}
    catalog, publisher_id = resolve.with_publisher(small_catalog(), resolve.listing("github", renamed))
    assert publisher_id == PUBLISHER_ID
    assert [row["name"] for row in catalog["publishers"]] == ["example-ai"]
    assert len(catalog["publisher_ids"]) == 1
    catalog, seller_id = resolve.with_publisher(catalog, resolve.listing("aws", AWS_RAW))
    assert seller_id == schema.new_publisher_id("aws_seller", "seller-1") and len(catalog["publishers"]) == 2


def test_a_type_set_from_a_passage_survives_the_next_resolve() -> None:
    catalog, seller_id = resolve.with_publisher(small_catalog(), resolve.listing("aws", AWS_RAW))
    evidence = {"type": "organization", "type_basis": "seller_profile_text", "evidence_quote": "Tech 42 is a company",
                "source_url": "https://aws.amazon.com/marketplace/seller-profile?id=seller-1"}
    catalog["publishers"] = [row | evidence if row["publisher_id"] == seller_id else row for row in catalog["publishers"]]
    renamed = AWS_RAW | {"record": AWS_RAW["record"] | {"publisher": {"displayName": "Tech 42 AI", "sellerProfileId": "seller-1"}}}
    catalog, _ = resolve.with_publisher(catalog, resolve.listing("aws", renamed))
    seller = next(row for row in catalog["publishers"] if row["publisher_id"] == seller_id)
    assert seller == {"publisher_id": seller_id, "name": "Tech 42 AI", **evidence}
    schema.validate(catalog)

    personal = GITHUB_RAW | {"record": GITHUB_RAW["record"] | {"owner": {"login": "sam", "id": 7, "type": "User"}}}
    catalog, sam = resolve.with_publisher(catalog, resolve.listing("github", personal))
    company = evidence | {"type_basis": "github_profile_text", "source_url": "https://api.github.com/users/sam"}
    catalog["publishers"] = [row | company if row["publisher_id"] == sam else row for row in catalog["publishers"]]
    became = GITHUB_RAW | {"record": GITHUB_RAW["record"] | {"owner": {"login": "sam", "id": 7, "type": "Organization"}}}
    catalog, _ = resolve.with_publisher(catalog, resolve.listing("github", became))
    assert next(row for row in catalog["publishers"] if row["publisher_id"] == sam)["type_basis"] == (
        "github_organization_account"
    ), "an account that became an organization is typed by that"


def test_possible_duplicates_go_to_review_and_are_not_merged() -> None:
    catalog = small_catalog()
    for key, name, url in (("web:example.com", "Example site", "https://example.com/"),
                           ("web:example.com/app", "EXAMPLE ", "https://example.com/app")):
        agent_id = schema.new_agent_id(key)
        catalog["agents"].append(catalog["agents"][0] | {"agent_id": agent_id, "name": name, "url": url})
        catalog["listings"].append(catalog["listings"][0] | {"listing_key": key, "agent_id": agent_id, "channel": "web", "url": url})
    schema.validate(catalog)
    merges = {(row["name_a"], row["name_b"]): row["reason"] for row in resolve.proposed_merges(catalog)}
    assert set(merges.values()) == {"link", "same_name_and_publisher"} and len(merges) == 2
    assert len(catalog["agents"]) == 3
