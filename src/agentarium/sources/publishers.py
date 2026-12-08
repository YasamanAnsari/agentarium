"""Publisher pages: an AWS seller's public profile, and a GitHub user's profile with its LICENSE copyright lines.

Saves one raw file per publisher in data/raw/publishers/. The publisher's own words are kept in
`sections`, one per page with its address and the type basis a passage of it gives, so the judge
model's passage can be traced to the page it was copied from.
"""

from __future__ import annotations

import base64
import http.client
import logging
import re
import urllib.error
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any
from urllib.parse import quote

from agentarium import schema
from agentarium.sources import SkipRecord, get_json, github_repo, request, save_raw
from agentarium.sources.github import API, _headers
from agentarium.sources.web import MAX_BYTES, _check_robots, _decode, _PageParser

SELLER_URL = "https://aws.amazon.com/marketplace/seller-profile?id={}"
SELLER_TITLE = " Seller Profile | AWS Marketplace"  # AWS answers 200 with a bare title for a seller it does not show
# ponytail: a line that starts with a copyright mark and a year, such as "Copyright (c) 2024 Example Inc.".
# It skips the template line "Copyright [yyyy] [name of copyright owner]" and license prose that wraps onto
# a line starting with "copyright", and misses the rarer "Copyright Example Inc. 2024"; widen it if the
# publisher audit finds a missed company.
COPYRIGHT_LINE = re.compile(r"^[ \t]*(?:copyright|\(c\)|©)[ \t]*(?:\(c\)|©)?[ \t]*\d{4}.*$", re.IGNORECASE | re.MULTILINE)
PROFILE_FIELDS = (("Name", "name"), ("Company", "company"), ("Bio", "bio"), ("Website", "blog"))
FETCH_ERRORS = (OSError, http.client.HTTPException, SkipRecord)

log = logging.getLogger(__name__)


def seller_profile(seller_id: str) -> Path:
    """Save an AWS Marketplace seller's public profile page; its text is the seller's own description."""
    url = SELLER_URL.format(quote(seller_id))
    _check_robots(url)
    body, headers, final_url = request(url, max_bytes=MAX_BYTES)
    html = _decode(body, headers.get_content_charset())
    page = _PageParser()
    page.feed(html)
    page.close()
    if not page.title.endswith(SELLER_TITLE):
        raise SkipRecord(f"the seller page does not show seller {seller_id}: {url}")
    description = page.meta.get("description", "")
    payload = {
        "source_url": final_url, "scheme": "aws_seller", "value": seller_id, "title": page.title, "html": html,
        "sections": [{"basis": "seller_profile_text", "url": final_url, "text": description}] if description else [],
    }
    return save_raw("publishers", f"aws_seller_{seller_id}", payload)


def copyright_lines(license_text: str) -> list[str]:
    """The copyright lines of a license file, stripped, each once."""
    return list(dict.fromkeys(line.strip() for line in COPYRIGHT_LINE.findall(license_text)))


def _license(full_name: str) -> dict[str, Any] | None:
    """The repository's license file as GitHub's API returns it, or None if it has none."""
    try:
        return get_json(f"{API}/repos/{quote(full_name)}/license", _headers())
    except urllib.error.HTTPError as err:
        if err.code == 404:
            return None
        raise


def github_user(owner_id: str, repositories: list[str]) -> Path:
    """Save a GitHub user account's profile and the copyright lines of its repositories' LICENSE files."""
    user = get_json(f"{API}/user/{quote(owner_id)}", _headers())
    profile = "\n".join(
        f"{label}: {' '.join(str(user[key]).split())}" for label, key in PROFILE_FIELDS if (user.get(key) or "").strip()
    )
    sections = [{"basis": "github_profile_text", "url": user["html_url"], "text": profile}] if profile else []
    for full_name in repositories:
        found = _license(full_name)
        if found and found.get("encoding") == "base64":
            text = base64.b64decode(found["content"]).decode("utf-8", errors="replace")
            if lines := copyright_lines(text):
                sections.append({"basis": "license_copyright", "url": found["html_url"], "text": "\n".join(lines)})
    payload = {"source_url": user["html_url"], "scheme": "github_owner", "value": owner_id, "record": user,
               "sections": sections}
    return save_raw("publishers", f"github_owner_{owner_id}", payload)


def collect(catalog: schema.Catalog) -> Counter[str]:
    """Save the pages of every AWS seller and GitHub user account that publishes an agent in the catalog.

    A GitHub organization account is typed by its account, so its pages are not fetched.
    """
    by_account = {row["publisher_id"] for row in catalog["publishers"] if row["type_basis"] == "github_organization_account"}
    urls = {row["listing_key"]: row["url"] for row in catalog["listings"]}
    repositories: dict[str, list[str]] = defaultdict(list)
    for row in catalog["github_repos"]:
        if full_name := github_repo(urls.get(row["listing_key"], "")):
            repositories[row["owner_id"]].append(full_name)
    counts: Counter[str] = Counter()
    for row in sorted(catalog["publisher_ids"], key=lambda row: (row["scheme"], row["value"])):
        if row["publisher_id"] in by_account or row["scheme"] not in ("aws_seller", "github_owner"):
            continue
        try:
            if row["scheme"] == "aws_seller":
                seller_profile(row["value"])
            else:
                github_user(row["value"], sorted(repositories[row["value"]]))
            counts[f"saved: {row['scheme']}"] += 1
        except FETCH_ERRORS as err:
            log.warning("failed %s %s: %s", row["scheme"], row["value"], err)
            counts[f"failed: {row['scheme']}"] += 1
    return counts
