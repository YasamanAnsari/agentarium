"""AWS Marketplace listings in one category, through the official Discovery API.

Needs the optional `pulls` extra (boto3) and credentials allowed by the AWSMarketplaceRead-only policy.
The search pages themselves are closed to crawlers by robots.txt, so the API is the only route.
"""

from __future__ import annotations

import html
import logging
import re
from collections import Counter
from typing import Any
from urllib.parse import urlsplit

from agentarium.schema import AWS_LISTING_URL
from agentarium.sources import request, save_raw

REGION = "us-east-1"
TITLE = re.compile(r"<title[^>]*>([^<]*)</title>")

log = logging.getLogger(__name__)


def use_cases(listing: dict[str, Any]) -> list[str]:
    """The use cases the seller lists, each as 'name: description'."""
    return [f"{u['useCase']['displayName']}: {u['useCase']['description']}".strip() for u in listing.get("useCases", [])]


def listing_text(listing: dict[str, Any]) -> str:
    """The seller's own words on the listing page: descriptions, highlights and use cases."""
    parts = [listing.get("shortDescription", ""), listing.get("longDescription", ""),
             *listing.get("highlights", []), *use_cases(listing)]
    return "\n\n".join(part.strip() for part in parts if part and part.strip())


def is_public(listing_id: str, name: str) -> bool:
    """Whether the listing's public page opens without credentials and shows this listing.

    AWS answers 200 for a listing it does not show, with a bare "AWS Marketplace" title, so the
    title has to name the listing. HTTP errors, rate limits included, are raised and not read as "no".
    """
    body, _, final_url = request(AWS_LISTING_URL.format(listing_id))
    final = urlsplit(final_url)
    if final.hostname != "aws.amazon.com" or not final.path.startswith("/marketplace/pp/"):
        return False
    title = TITLE.search(body.decode("utf-8", errors="replace"))
    return bool(title) and html.unescape(title.group(1)).strip().startswith(name.strip())


def offer_terms(client: Any, listing: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    """The terms of each public offer of the listing, by offer id. This is where AWS gives price amounts."""
    terms: dict[str, list[dict[str, Any]]] = {}
    for entity in listing.get("associatedEntities", []):
        if "offer" in entity:
            offer_id = entity["offer"]["offerId"]
            pages = client.get_paginator("get_offer_terms").paginate(offerId=offer_id)
            terms[offer_id] = [term for page in pages for term in page["offerTerms"]]
    return terms


def category_id(client: Any, name: str) -> str:
    """The id of the category with this display name, read from the API's own facet list."""
    facets: list[dict[str, Any]] = []
    token: str | None = None
    while True:
        page = client.search_facets(facetTypes=["CATEGORY"], **({"nextToken": token} if token else {}))
        facets += page["listingFacets"].get("CATEGORY", [])
        token = page.get("nextToken")
        if not token:
            break
    matches = [facet["value"] for facet in facets if facet["displayName"] == name]
    if len(matches) != 1:
        names = sorted({facet["displayName"] for facet in facets})
        raise ValueError(f"{len(matches)} AWS Marketplace categories are named {name!r}; the names are {names}")
    return matches[0]


def collect(category: str) -> tuple[Counter[str], list[str]]:
    """Save every listing in the category to data/raw/aws/; API failures become RuntimeError.

    Returns the counts and the listing key of each listing saved.
    """
    import boto3  # the optional `pulls` extra
    from botocore.config import Config
    from botocore.exceptions import BotoCoreError, ClientError

    counts: Counter[str] = Counter()
    saved: list[str] = []
    try:
        # The API throttles at about five listings a second; adaptive retries slow down instead of failing.
        config = Config(retries={"mode": "adaptive", "max_attempts": 10})
        client = boto3.client("marketplace-discovery", region_name=REGION, config=config)
        category_filter = [{"filterType": "CATEGORY", "filterValues": [category_id(client, category)]}]
        for page in client.get_paginator("search_listings").paginate(filters=category_filter):
            for summary in page["listingSummaries"]:
                listing_id = summary["listingId"]
                try:
                    listing = client.get_listing(listingId=listing_id)
                    terms = offer_terms(client, listing)
                except ClientError as err:
                    log.warning("failed %s: %s", listing_id, err)
                    counts["failed: aws"] += 1
                    continue
                listing.pop("ResponseMetadata", None)
                save_raw("aws", listing_id, {
                    "source_url": AWS_LISTING_URL.format(listing_id),
                    "record": listing,
                    "offer_terms": terms,
                    "text": listing_text(listing),
                })
                saved.append(f"aws:{listing_id}")
                counts["saved: aws"] += 1
    except (BotoCoreError, ClientError) as err:
        raise RuntimeError(f"AWS Marketplace: {err}") from err
    return counts, saved
