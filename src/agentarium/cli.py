"""Command line: collect candidate agents from sources into data/raw.

Every record a search saves is also written to data/staging/discoveries.csv with the search that
found it, so the share of each search's hits that are agents can be counted later.
"""

from __future__ import annotations

import argparse
import csv
import http.client
import logging
from collections import Counter
from collections.abc import Iterable
from datetime import UTC, date, datetime
from pathlib import Path

from agentarium import ROOT, schema
from agentarium.sources import (
    SkipRecord,
    awesome_lists,
    aws_marketplace,
    ecosystems,
    github,
    github_repo,
    hackernews,
    is_product_link,
    publishers,
    web,
    web_key,
    write_manifests,
)

FETCH_ERRORS = (OSError, http.client.HTTPException, SkipRecord)
DISCOVERIES_PATH = ROOT / "data" / "staging" / "discoveries.csv"
DISCOVERY_COLUMNS = ("date", "channel", "query", "listing_key")

log = logging.getLogger("agentarium")


def route(urls: Iterable[str], min_stars: int | None = None) -> tuple[Counter[str], list[str]]:
    """Fetch every candidate URL: GitHub repositories through the API, other pages as websites.

    Returns the counts and the listing key of each record saved.
    """
    repos: dict[str, str] = {}
    pages: dict[str, str] = {}
    counts: Counter[str] = Counter()
    saved: list[str] = []
    for url in urls:
        if full_name := github_repo(url):
            repos.setdefault(full_name, url)
        elif is_product_link(url):
            pages.setdefault(web_key(url), url)
        else:
            counts["skipped: not a repository or product page"] += 1
    log.info("%d repositories and %d web pages to fetch", len(repos), len(pages))

    for full_name in repos:
        try:
            record = github.repo(full_name)
            if record["fork"]:
                counts["skipped: fork"] += 1
            elif min_stars is not None and record["stargazers_count"] < min_stars:
                counts[f"skipped: under {min_stars} stars"] += 1
            else:
                github.fetch(record)
                saved.append(f"github:{record['id']}")
                counts["saved: github"] += 1
        except FETCH_ERRORS as err:
            log.warning("failed %s: %s", full_name, err)
            counts["failed: github"] += 1

    for url in pages.values():
        try:
            saved.append(web_key(web.fetch(url)))
            counts["saved: web"] += 1
        except FETCH_ERRORS as err:
            log.warning("failed %s: %s", url, err)
            counts["failed: web"] += 1
    return counts, saved


def collect(args: argparse.Namespace) -> tuple[Counter[str], list[str]]:
    """Run one search. Returns the counts and the listing key of each record saved."""
    if args.source == "github" and args.query:
        counts: Counter[str] = Counter()
        saved: list[str] = []
        records = github.search(args.query, args.min_stars)
        log.info("%d repositories match", len(records))
        for record in records:
            try:
                github.fetch(record)
                saved.append(f"github:{record['id']}")
                counts["saved: github"] += 1
            except FETCH_ERRORS as err:
                log.warning("failed %s: %s", record["full_name"], err)
                counts["failed: github"] += 1
        return counts, saved
    if args.source == "github":
        return route([f"https://github.com/{args.repo}"], args.min_stars)
    if args.source == "awesome-list":
        return route(awesome_lists.find(args.repo))
    if args.source == "dependents":
        return route(ecosystems.find(args.ecosystem, args.package, args.min_stars), args.min_stars)
    if args.source == "hackernews":
        return route(hackernews.find(args.query, args.since, args.min_points))
    if args.source == "aws-marketplace":
        return aws_marketplace.collect(args.category)
    if args.source == "publishers":
        return publishers.collect(schema.load()), []  # pages of known publishers, not new listings
    return route([args.url])


def search_text(args: argparse.Namespace) -> str:
    """The search as one line, the same on every day it runs, so its hits can be added up over time."""
    if args.source == "github":
        return f"{args.query} stars>={args.min_stars}" if args.query else args.repo
    if args.source == "dependents":
        return f"{args.ecosystem}:{args.package} stars>={args.min_stars}"
    if args.source == "hackernews":
        return f"{args.query} points>={args.min_points}"
    return getattr(args, {"awesome-list": "repo", "aws-marketplace": "category", "web": "url"}[args.source])


def write_discoveries(args: argparse.Namespace, listing_keys: list[str], path: Path = DISCOVERIES_PATH) -> None:
    """Append one row per saved record: the day, the channel, the search and the record's listing key."""
    path.parent.mkdir(parents=True, exist_ok=True)
    is_new = not path.exists()
    with path.open("a", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        if is_new:
            writer.writerow(DISCOVERY_COLUMNS)
        today = datetime.now(UTC).date().isoformat()
        writer.writerows((today, args.source, search_text(args), key) for key in dict.fromkeys(listing_keys))


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="agentarium", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    collect_parser = commands.add_parser("collect", help="fetch candidates into data/raw")
    sources = collect_parser.add_subparsers(dest="source", required=True)

    github_parser = sources.add_parser("github", help="repository search, or one repository")
    target = github_parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--query", help="GitHub search query, without a stars: qualifier")
    target.add_argument("--repo", help="one repository, as owner/name")
    github_parser.add_argument("--min-stars", type=int, help="required with --query")

    awesome = sources.add_parser("awesome-list", help="every link in a curated list's README")
    awesome.add_argument("--repo", required=True, help="the list repository, as owner/name")

    dependents = sources.add_parser("dependents", help="GitHub repositories depending on a package")
    dependents.add_argument("--ecosystem", required=True, help="e.g. pypi or npm")
    dependents.add_argument("--package", required=True)
    dependents.add_argument("--min-stars", type=int, required=True)

    hn = sources.add_parser("hackernews", help="links from Show HN stories")
    hn.add_argument("--query", required=True)
    hn.add_argument("--since", type=date.fromisoformat, required=True, help="YYYY-MM-DD")
    hn.add_argument("--min-points", type=int, required=True)

    aws = sources.add_parser("aws-marketplace", help="every listing in one AWS Marketplace category")
    aws.add_argument("--category", required=True, help="the category's display name, e.g. 'AI Agents & Tools'")

    page = sources.add_parser("web", help="one web page")
    page.add_argument("--url", required=True)

    sources.add_parser("publishers", help="profile pages of the catalog's AWS sellers and GitHub user accounts")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    if args.source == "github" and args.query and args.min_stars is None:
        parser.error("--min-stars is required with --query")
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    try:
        counts, saved = collect(args)
        write_discoveries(args, saved)
    finally:
        write_manifests()
    for label, number in sorted(counts.items()):
        print(f"{label}: {number}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
