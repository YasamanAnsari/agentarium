"""Stage 3, Resolve: what one saved record says about its listing, its publisher and its numbers,
and which agent a listing belongs to. Fixed rules only; nothing here is decided by a model."""

from __future__ import annotations

import hashlib
from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, datetime
from fnmatch import fnmatchcase
from itertools import combinations
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from agentarium import schema
from agentarium.sources import MANIFEST, RAW_DIR, address, is_product_link, web_key
from agentarium.sources.aws_marketplace import use_cases

LEFT_OUT = "left out: "
MERGE_COLUMNS = ("agent_id_a", "name_a", "url_a", "agent_id_b", "name_b", "url_b", "reason")
API_ADDRESS = LEFT_OUT + "an API address that follows from the owner and name"
SETTING = LEFT_OUT + "a repository setting, not a fact about the agent"
LABEL = LEFT_OUT + "the display label of the type that is published"

# Every field a source returns, with the column that publishes it or the reason it is left out.
# A key may be a pattern. unaccounted_fields() reports a field that is not listed, so a field a
# source adds later is noticed. Fields that are left out stay in the raw snapshot.
FIELDS: dict[str, dict[str, str]] = {
    "github": {
        "id": "listings.listing_key",
        "name": "agents.name",
        "html_url": "listings.url",
        "description": "agents.description",
        "homepage": "github_repos.homepage",
        "owner.login": "github_repos.owner_login",
        "owner.id": "github_repos.owner_id",
        "owner.type": "github_repos.owner_type",
        "created_at": "github_repos.created_on",
        "pushed_at": "github_repos.pushed_on",
        "archived": "github_repos.archived",
        "fork": "github_repos.fork",
        "language": "github_repos.language",
        "license": "github_repos.license",
        "license.spdx_id": "github_repos.license",
        "topics[]": "github_repos.topics",
        "stargazers_count": "agent_metrics.value as stars",
        "forks_count": "agent_metrics.value as forks",
        "open_issues_count": "agent_metrics.value as open_issues",
        "full_name": LEFT_OUT + "the owner and name, already in listings.url",
        "node_id": LEFT_OUT + "the same repository ID in GitHub's other format",
        "license.*": LEFT_OUT + "other names for the license in license.spdx_id",
        "owner.*": LEFT_OUT + "the owner's avatar, flags and API addresses",
        "organization*": LEFT_OUT + "repeats owner for organization accounts",
        "forks": LEFT_OUT + "repeats forks_count",
        "open_issues": LEFT_OUT + "repeats open_issues_count",
        "watchers": LEFT_OUT + "repeats stargazers_count",
        "watchers_count": LEFT_OUT + "repeats stargazers_count",
        "subscribers_count": LEFT_OUT + "returned only for a repository fetched alone, so search results lack it",
        "network_count": LEFT_OUT + "returned only for a repository fetched alone, so search results lack it",
        "updated_at": LEFT_OUT + "changes with every star; pushed_at is the date of the last work",
        "score": LEFT_OUT + "the search's relevance score",
        "permissions*": LEFT_OUT + "describes the account that asked, not the repository",
        "temp_clone_token": LEFT_OUT + "describes the account that asked, not the repository",
        "template_repository*": LEFT_OUT + "describes another repository",
        "custom_properties*": LEFT_OUT + "the owner's internal labels",
        "url": API_ADDRESS,
        "*_url": API_ADDRESS,
        "private": LEFT_OUT + "always false: only public repositories are searched",
        "visibility": LEFT_OUT + "always public: only public repositories are searched",
        "size": SETTING,
        "default_branch": SETTING,
        "disabled": SETTING,
        "is_template": SETTING,
        "allow_forking": SETTING,
        "has_*": SETTING,
        "web_commit_signoff_required": SETTING,
        "pull_request_creation_policy": SETTING,
    },
    "aws": {
        "listingId": "listings.listing_key",
        "listingName": "agents.name",
        "shortDescription": "agents.description",
        "longDescription": "agent_tasks.statement, read as the listing's text",
        "highlights[]": "agent_tasks.statement, read as the listing's text",
        "useCases[]*": "agent_tasks.statement, taken as given with origin source_list",
        "publisher.sellerProfileId": "aws_listings.seller_id",
        "publisher.displayName": "aws_listings.seller_name",
        "associatedEntities[].product.productId": "aws_listings.product_id",
        "fulfillmentOptionSummaries[].fulfillmentOptionType": "aws_listings.fulfillment_types",
        "pricingModels[]": "aws_listings.pricing_models",
        "pricingModels[].pricingModelType": "aws_listings.pricing_models",
        "pricingUnits[]": "aws_listings.pricing_units",
        "pricingUnits[].pricingUnitType": "aws_listings.pricing_units",
        "categories[].displayName": "aws_listings.categories",
        "badges[]": "aws_listings.badges",
        "badges[].badgeType": "aws_listings.badges",
        "reviewSummary.reviewSourceSummaries[].sourceId": "agent_metrics.metric",
        "reviewSummary.reviewSourceSummaries[].totalReviews": "agent_metrics.value as reviews.<source>",
        "reviewSummary.reviewSourceSummaries[].averageRating": "agent_metrics.value as rating.<source>",
        "reviewSummary.reviewSourceSummaries[].sourceUrl": "agent_metrics.source_url",
        "reviewSummary.reviewSourceSummaries[].sourceName": LEFT_OUT + "the display name of sourceId",
        "associatedEntities[].product.productName": LEFT_OUT + "repeats listingName",
        "associatedEntities[].product.manufacturer.*": LEFT_OUT + "repeats publisher",
        "associatedEntities[].offer.*": LEFT_OUT + "names the public offer; its terms and prices have no table yet",
        "fulfillmentOptionSummaries[].displayName": LABEL,
        "pricingModels[].displayName": LABEL,
        "pricingUnits[].displayName": LABEL,
        "badges[].displayName": LABEL,
        "categories[].categoryId": LEFT_OUT + "AWS's internal ID of the category name",
        "catalog": LEFT_OUT + "AWSMarketplace in every record",
        "locale": LEFT_OUT + "en-US in every record",
        "logoThumbnailUrl": LEFT_OUT + "an image address",
        "promotionalMedia[]*": LEFT_OUT + "images and videos",
        "resources[]*": LEFT_OUT + "support contacts and links; the links are used to match listings",
        "sellerEngagements[]*": LEFT_OUT + "purchase and demo links that open only after sign-in",
    },
    "web": {
        "source_url": "listings.url",
        "title": "agents.name",
        "site_name": "agents.name",
        "description": "agents.description",
        "text": "agent_tasks.statement, read as the page's text",
        "requested_url": LEFT_OUT + "the address before redirects",
        "html": LEFT_OUT + "the page's markup; its visible text is read",
        "retrieved_at": "listings.last_seen",
    },
}


@dataclass(frozen=True)
class Listing:
    """One saved record, reduced to the rows the catalog copies from it."""

    key: str
    channel: str
    name: str
    url: str  # the listing's own public page
    homepage: str  # the product's own address when the listing names a public one, else empty
    description: str
    retrieved_on: str
    text: str
    source_tasks: tuple[str, ...]  # tasks the source lists itself (AWS use cases); each is a passage of text
    detail: schema.Row  # the github_repos or aws_listings row; empty for a web page
    publisher: schema.Row  # the publishers row, without its ID
    publisher_identifier: tuple[str, str]  # scheme and value for publisher_ids
    metrics: dict[str, tuple[str, str]]  # metric name to its value and the address that reports it
    links: frozenset[str]  # addresses of product pages the listing points to

    @property
    def text_hash(self) -> str:
        return hashlib.sha256(self.text.encode()).hexdigest()


def field_paths(record: Any, prefix: str = "") -> Iterator[str]:
    """The dotted path of every value in a record; a list adds [] to its path."""
    if isinstance(record, dict):
        for name, value in record.items():
            yield from field_paths(value, f"{prefix}.{name}" if prefix else name)
    elif isinstance(record, list):
        if not record:
            yield f"{prefix}[]"
        for item in record:
            yield from field_paths(item, f"{prefix}[]")
    else:
        yield prefix


def unaccounted_fields(source: str, raw: dict[str, Any]) -> list[str]:
    """Fields of a saved record that FIELDS neither publishes nor leaves out by name."""
    record = raw if source == "web" else raw["record"]
    return sorted({path for path in field_paths(record) if not any(fnmatchcase(path, known) for known in FIELDS[source])})


def _joined(items: list[dict[str, Any]], field: str) -> str:
    """The distinct values of one field, in alphabetical order, joined by ';'."""
    return ";".join(sorted({item[field] for item in items}))


def _by_rule(name: str, publisher_type: str, basis: str) -> schema.Row:
    """A publishers row, without its ID, whose type a fixed rule set and no passage supports."""
    return {"name": name, "type": publisher_type, "type_basis": basis, "evidence_quote": "", "source_url": ""}


def listing(source: str, raw: dict[str, Any]) -> Listing:
    """Read a saved GitHub, AWS Marketplace or web record into the rows the catalog copies from it."""
    retrieved_on = datetime.fromisoformat(raw["retrieved_at"]).date().isoformat()
    if source == "github":
        record, owner = raw["record"], raw["record"]["owner"]
        key = f"github:{record['id']}"
        homepage = (record.get("homepage") or "").strip()
        organization = owner["type"] == "Organization"
        return Listing(
            key=key,
            channel="github",
            name=record["name"],
            url=record["html_url"],
            homepage=homepage if schema.FORMATS["url"](homepage) else "",
            description=(record.get("description") or "").strip(),
            retrieved_on=retrieved_on,
            text=raw["text"],
            source_tasks=(),
            detail={
                "listing_key": key,
                "owner_login": owner["login"],
                "owner_id": str(owner["id"]),
                "owner_type": owner["type"],
                "created_on": record["created_at"][:10],
                "pushed_on": record["pushed_at"][:10],
                "archived": str(record["archived"]).lower(),
                "fork": str(record["fork"]).lower(),
                "language": record.get("language") or "",
                "license": (record.get("license") or {}).get("spdx_id") or "",
                "topics": ";".join(sorted(record.get("topics") or [])),
                "homepage": homepage,
            },
            publisher=_by_rule(
                owner["login"], "organization" if organization else "individual",
                "github_organization_account" if organization else "github_user_account",
            ),
            publisher_identifier=("github_owner", str(owner["id"])),
            metrics={
                "stars": (str(record["stargazers_count"]), record["html_url"]),
                "forks": (str(record["forks_count"]), record["html_url"]),
                "open_issues": (str(record["open_issues_count"]), record["html_url"]),
            },
            links=frozenset({address(homepage)} if is_product_link(homepage) else ()),
        )
    if source == "aws":
        record, seller = raw["record"], raw["record"]["publisher"]
        key = f"aws:{record['listingId']}"
        metrics: dict[str, tuple[str, str]] = {}
        for summary in (record.get("reviewSummary") or {}).get("reviewSourceSummaries", []):
            review_source = summary["sourceId"].lower()
            metrics[f"reviews.{review_source}"] = (str(summary["totalReviews"]), summary["sourceUrl"])
            metrics[f"rating.{review_source}"] = (str(summary["averageRating"]), summary["sourceUrl"])
        return Listing(
            key=key,
            channel="aws",
            name=record["listingName"],
            url=raw["source_url"],
            homepage="",
            description=record.get("shortDescription", "").strip(),
            retrieved_on=retrieved_on,
            text=raw["text"],
            source_tasks=tuple(use_cases(record)),
            detail={
                "listing_key": key,
                "product_id": _joined([e["product"] for e in record["associatedEntities"] if "product" in e], "productId"),
                "seller_id": seller["sellerProfileId"],
                "seller_name": seller["displayName"],
                "fulfillment_types": _joined(record.get("fulfillmentOptionSummaries", []), "fulfillmentOptionType"),
                "pricing_models": _joined(record.get("pricingModels", []), "pricingModelType"),
                "pricing_units": _joined(record.get("pricingUnits", []), "pricingUnitType"),
                "categories": _joined(record.get("categories", []), "displayName"),
                "badges": _joined(record.get("badges", []), "badgeType"),
            },
            # Being a seller says nothing about the type; the seller's own profile page decides it.
            publisher=_by_rule(seller["displayName"], "unknown", "no_evidence"),
            publisher_identifier=("aws_seller", seller["sellerProfileId"]),
            metrics=metrics,
            links=frozenset(
                address(resource["value"]) for resource in record.get("resources", [])
                if resource["contentType"] == "LINK" and is_product_link(resource["value"])
            ),
        )
    host = (urlsplit(raw["source_url"]).hostname or "").lower().removeprefix("www.")
    return Listing(
        key=web_key(raw["source_url"]),
        channel="web",
        name=raw["site_name"] or raw["title"],
        url=raw["source_url"],
        homepage="",
        description=raw["description"].strip(),
        retrieved_on=retrieved_on,
        text=raw["text"],
        source_tasks=(),
        detail={},
        publisher=_by_rule(host, "unknown", "web_page_only"),
        publisher_identifier=("domain", host),
        metrics={},
        # ponytail: a page's own links are not read, since footers link to many repositories.
        # A page joins a repository only through the repository's homepage field.
        links=frozenset(),
    )


def latest_snapshots(
    raw_dir: Path = RAW_DIR, day: date | None = None, sources: tuple[str, ...] = ("github", "aws", "web")
) -> list[tuple[str, Path]]:
    """The source and path of the newest saved fetch of each record, on one day or across every day on disk.

    The default sources are the listing channels; pass ("publishers",) for the publishers' pages.
    """
    newest: dict[tuple[str, str], Path] = {}
    for source in sources:
        for path in (raw_dir / source).glob(f"{day.isoformat() if day else '*'}/*.json"):
            if path.name == MANIFEST:
                continue
            # Filenames are <record id>-<timestamp>.json, and the timestamp sorts as text.
            record_id, _, stamp = path.stem.rpartition("-")
            held = newest.get((source, record_id))
            if held is None or stamp > held.stem.rpartition("-")[2]:
                newest[source, record_id] = path
    return [(source, path) for (source, _), path in sorted(newest.items())]


def linked_agents(catalog: schema.Catalog, found: Listing) -> set[str]:
    """Agents with a listing this one points to, or with a repository whose homepage is this listing.

    ponytail: scans every listing for each call. That is fine while new listings per run are few
    and the catalog is under about 20,000 agents; keep an address index in the caller past that.
    """
    agent_of = {row["listing_key"]: row["agent_id"] for row in catalog["listings"]}
    pointed_to = {agent_of[row["listing_key"]] for row in catalog["listings"] if address(row["url"]) in found.links}
    here = address(found.url)
    pointing_here = {
        agent_of[row["listing_key"]] for row in catalog["github_repos"]
        if row["homepage"] and address(row["homepage"]) == here
    }
    return (pointed_to | pointing_here) - {agent_of.get(found.key)}


def with_publisher(catalog: schema.Catalog, found: Listing) -> tuple[schema.Catalog, str]:
    """A copy of the catalog that holds the listing's publisher, and that publisher's ID.

    A publisher is found by its identifier, so a renamed account keeps its ID and takes the new name.
    A type that a passage of the publisher's own page set is kept, unless the account has since
    become a GitHub organization, which the account type shows by itself.
    """
    scheme, value = found.publisher_identifier
    known = {(row["scheme"], row["value"]): row["publisher_id"] for row in catalog["publisher_ids"]}
    publisher_id = known.get((scheme, value)) or schema.new_publisher_id(scheme, value)
    identifiers = catalog["publisher_ids"]
    if (scheme, value) not in known:
        identifiers = [*identifiers, {"publisher_id": publisher_id, "scheme": scheme, "value": value}]
    previous = next((row for row in catalog["publishers"] if row["publisher_id"] == publisher_id), None)
    row = {"publisher_id": publisher_id, **found.publisher}
    if (
        previous and previous["type_basis"] in schema.EVIDENCE_BASES
        and found.publisher["type_basis"] != "github_organization_account"
    ):
        row = previous | {"name": found.publisher["name"]}
    publishers = [other for other in catalog["publishers"] if other["publisher_id"] != publisher_id] + [row]
    return catalog | {"publishers": publishers, "publisher_ids": identifiers}, publisher_id


def with_listing(catalog: schema.Catalog, found: Listing, agent_id: str, match_rule: str) -> schema.Catalog:
    """A copy of the catalog with the listing, its detail row and its numbers for the month it was read.

    A listing already in the catalog keeps its agent and match rule. A number read again in the
    same month replaces the earlier one, so agent_metrics holds the latest value of each month.
    """
    previous = next((row for row in catalog["listings"] if row["listing_key"] == found.key), None)
    if previous:
        agent_id, match_rule = previous["agent_id"], previous["match_rule"]
    row = {
        "listing_key": found.key,
        "agent_id": agent_id,
        "channel": found.channel,
        "url": found.url,
        "first_seen": min(previous["first_seen"], found.retrieved_on) if previous else found.retrieved_on,
        "last_seen": max(previous["last_seen"], found.retrieved_on) if previous else found.retrieved_on,
        "match_rule": match_rule,
    }
    updated = catalog | {"listings": [r for r in catalog["listings"] if r["listing_key"] != found.key] + [row]}
    if found.detail:
        table = schema.CHANNEL_DETAIL[found.channel].name
        updated[table] = [r for r in catalog[table] if r["listing_key"] != found.key] + [found.detail]
    month = found.retrieved_on[:7]
    replaced = {(agent_id, metric, month) for metric in found.metrics}
    updated["agent_metrics"] = [
        r for r in catalog["agent_metrics"] if (r["agent_id"], r["metric"], r["month"]) not in replaced
    ] + [
        {"agent_id": agent_id, "metric": metric, "month": month, "value": value, "source_url": source_url}
        for metric, (value, source_url) in found.metrics.items()
    ]
    return updated


def proposed_merges(catalog: schema.Catalog) -> list[schema.Row]:
    """Pairs of agents that may be one product, for a person to judge. Nothing here is merged by code.

    Two reasons: one agent's repository names the other's listing as its homepage, or both have the
    same name and the same publisher.
    """
    agent_of = {row["listing_key"]: row["agent_id"] for row in catalog["listings"]}
    by_address: dict[str, set[str]] = defaultdict(set)
    for row in catalog["listings"]:
        by_address[address(row["url"])].add(row["agent_id"])
    pairs: dict[tuple[str, str], str] = {}
    for row in catalog["github_repos"]:
        owner = agent_of[row["listing_key"]]
        for other in by_address.get(address(row["homepage"]), set()) - {owner}:
            pairs.setdefault((min(owner, other), max(owner, other)), "link")
    same: dict[tuple[str, str], list[str]] = defaultdict(list)
    for row in catalog["agents"]:
        same[row["publisher_id"], row["name"].casefold().strip()].append(row["agent_id"])
    for agent_ids in same.values():
        for pair in combinations(sorted(agent_ids), 2):
            pairs.setdefault(pair, "same_name_and_publisher")
    agents = {row["agent_id"]: row for row in catalog["agents"]}
    return [
        {
            "agent_id_a": first, "name_a": agents[first]["name"], "url_a": agents[first]["url"],
            "agent_id_b": second, "name_b": agents[second]["name"], "url_b": agents[second]["url"],
            "reason": reason,
        }
        for (first, second), reason in sorted(pairs.items())
    ]
