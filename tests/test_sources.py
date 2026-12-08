"""URL routing, link extraction, star-range splitting and request retries, checked with literal values."""

import io
import json
import time
import urllib.request
import urllib.response
from email.message import Message
from pathlib import Path

import pytest

from agentarium import cli, sources
from agentarium.sources import (
    address,
    gaia,
    github_repo,
    is_product_link,
    publishers,
    web_key,
    write_manifests,
)
from agentarium.sources.awesome_lists import extract_links
from agentarium.sources.aws_marketplace import is_public, listing_text
from agentarium.sources.github import SEARCH_CAP, star_ranges
from agentarium.sources.packages import add_once
from agentarium.sources.publishers import copyright_lines
from agentarium.sources.swe_bench import resolved_count


def test_a_package_in_several_channels_is_one_entry() -> None:
    packages: dict[tuple[str, str], int | None] = {}
    for name, downloads in (("pentestgpt", None), ("pentestgpt", None), ("other", 5)):
        add_once(packages, ("nixpkgs", name), downloads)
    assert packages == {("nixpkgs", "pentestgpt"): None, ("nixpkgs", "other"): 5}
    with pytest.raises(ValueError, match="different downloads"):
        add_once(packages, ("nixpkgs", "pentestgpt"), 5)


def test_resolved_is_a_list_of_instances_or_a_count() -> None:
    assert resolved_count(["django__django-1", "astropy__astropy-2"], "x") == 2
    assert resolved_count(48, "x") == 48  # the October 2024 multimodal submissions
    for malformed in (None, True, "48"):
        with pytest.raises(ValueError, match="neither"):
            resolved_count(malformed, "x")


def test_submission_sites_compare_as_addresses() -> None:
    assert address("http://www.Kodu.ai/") == address("https://kodu.ai") == "https://kodu.ai"
    assert address("https://github.com/bytedance/trae-agent.git") == "https://github.com/bytedance/trae-agent"
    assert address("https://refact.ai/blog") != address("https://refact.ai")


def test_aws_listing_text_is_the_sellers_own_words() -> None:
    listing = {
        "shortDescription": " Deploy agents. ",
        "longDescription": "It files tickets.",
        "highlights": ["Pre-built agent templates", " "],
        "useCases": [{"useCase": {"displayName": "Support", "description": "Answers customers.", "value": "x"}}],
    }
    assert listing_text(listing) == (
        "Deploy agents.\n\nIt files tickets.\n\nPre-built agent templates\n\nSupport: Answers customers."
    )


def test_an_aws_page_is_public_only_when_it_shows_the_listing(monkeypatch: pytest.MonkeyPatch) -> None:
    pages = {
        "shown": (b'<title data-rh="true">Tech 42 &amp; Co Agent | AWS Marketplace</title>', "https://aws.amazon.com/marketplace/pp/shown"),
        "missing": (b"<title>AWS Marketplace</title>", "https://aws.amazon.com/marketplace/pp/missing"),
        "login": (b"<title>Tech 42 &amp; Co Agent</title>", "https://signin.aws.amazon.com/signin"),
    }
    monkeypatch.setattr("agentarium.sources.aws_marketplace.request",
                        lambda url: (*pages[url.rsplit("/", 1)[1]][:1], Message(), pages[url.rsplit("/", 1)[1]][1]))
    assert is_public("shown", "Tech 42 & Co Agent")
    assert not is_public("missing", "Tech 42 & Co Agent")
    assert not is_public("login", "Tech 42 & Co Agent")


def test_a_license_gives_its_copyright_lines_and_not_its_template() -> None:
    mit = "MIT License\n\nCopyright (c) 2024 Example Inc.\nCopyright (c) 2024 Example Inc.\n\nPermission is hereby granted"
    apache = ("      copyright notice that is included in or attached to the work\n"
              "   Copyright [yyyy] [name of copyright owner]\n")
    assert copyright_lines(mit) == ["Copyright (c) 2024 Example Inc."]
    assert copyright_lines(apache) == []
    assert copyright_lines("© 2023 Sam Lee\n(c) 2021-2025 Lab X") == ["© 2023 Sam Lee", "(c) 2021-2025 Lab X"]


def test_a_seller_page_counts_only_when_aws_shows_the_seller(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    pages = {
        "seller-1": b'<title>Tech 42 Seller Profile | AWS Marketplace</title><meta name="description" content="Tech 42 builds agents.">',
        "seller-x": b"<title>AWS Marketplace</title>",
    }
    html = Message()
    html["Content-Type"] = "text/html; charset=utf-8"
    monkeypatch.setattr("agentarium.sources.publishers._check_robots", lambda url: None)
    monkeypatch.setattr("agentarium.sources.publishers.request",
                        lambda url, max_bytes: (pages[url.rsplit("=", 1)[1]], html, url))
    monkeypatch.setattr("agentarium.sources.RAW_DIR", tmp_path)
    saved = json.loads(publishers.seller_profile("seller-1").read_text(encoding="utf-8"))
    assert saved["sections"] == [{"basis": "seller_profile_text", "url": publishers.SELLER_URL.format("seller-1"),
                                  "text": "Tech 42 builds agents."}]
    with pytest.raises(sources.SkipRecord):
        publishers.seller_profile("seller-x")


def test_github_repo_urls() -> None:
    assert github_repo("https://github.com/OpenHands/OpenHands") == "openhands/openhands"
    assert github_repo("https://www.github.com/a/b.git") == "a/b"
    assert github_repo("https://github.com/a/b/tree/main/docs#x") == "a/b"
    assert github_repo("https://github.com/topics/ai-agents") is None
    assert github_repo("https://github.com/openai") is None
    assert github_repo("https://gitlab.com/a/b") is None


def test_product_links() -> None:
    assert is_product_link("https://manus.im/")
    assert not is_product_link("https://github.com/a/b")
    assert not is_product_link("https://img.shields.io/badge/x.svg")
    assert not is_product_link("https://www.youtube.com/watch?v=1")
    assert not is_product_link("https://example.com/logo.PNG")
    assert not is_product_link("mailto:hi@example.com")


def test_web_key() -> None:
    assert web_key("https://WWW.Example.com/Agent/?ref=hn#top") == "web:example.com/agent"
    assert web_key("http://example.com") == "web:example.com"


def test_extract_links() -> None:
    markdown = (
        "- [Agent](https://example.com/agent). Also https://example.com/agent\n"
        "- <https://b.io/x>, see ![logo](https://b.io/logo.png)\n"
    )
    assert extract_links(markdown) == [
        "https://example.com/agent",
        "https://b.io/x",
        "https://b.io/logo.png",
    ]


def test_star_ranges_split_until_each_fits() -> None:
    stars = [5] * 600 + [6] * 600 + [7] * 300 + [900] * 10
    calls: list[tuple[int, int]] = []

    def count(low: int, high: int) -> int:
        calls.append((low, high))
        return sum(low <= s <= high for s in stars)

    ranges = star_ranges(5, 1000, count)
    assert all(count(low, high) <= SEARCH_CAP for low, high in ranges)
    assert sum(count(low, high) for low, high in ranges) == len(stars)
    assert ranges[0] == (5, 5)


def test_manifest_keeps_entries_for_files_no_longer_on_disk(tmp_path: Path) -> None:
    folder = tmp_path / "web" / "2026-11-10"
    folder.mkdir(parents=True)
    record = {"retrieved_at": "2026-11-10T06:20:00+00:00", "source_url": "https://example.com"}
    (folder / "a-1.json").write_text(json.dumps(record), encoding="utf-8")
    write_manifests(tmp_path)

    (folder / "a-1.json").unlink()
    (folder / "b-2.json").write_text(json.dumps(record | {"source_url": "https://b.io"}), encoding="utf-8")
    write_manifests(tmp_path)

    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    assert sorted(manifest) == ["a-1.json", "b-2.json"]
    assert manifest["b-2.json"]["url"] == "https://b.io"
    assert len(manifest["a-1.json"]["sha256"]) == 64


def test_star_ranges_refuse_a_single_value_over_the_cap() -> None:
    with pytest.raises(RuntimeError, match="exactly 5 stars"):
        star_ranges(5, 5, lambda low, high: SEARCH_CAP + 1)


def test_api_requests_retry_a_dropped_connection(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = []

    def urlopen(req, timeout):
        calls.append(req.full_url)
        if len(calls) == 1:
            raise ConnectionResetError(104, "Connection reset by peer")
        return urllib.response.addinfourl(io.BytesIO(b"[1, 2]"), Message(), req.full_url)

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(time, "sleep", lambda seconds: None)
    assert sources.get_json("https://example.com/api") == [1, 2]
    assert len(calls) == 2
    calls.clear()
    with pytest.raises(ConnectionResetError):
        sources.request("https://example.com/page")
    assert len(calls) == 1, "a product page is not retried"


def test_each_saved_record_is_logged_once_with_its_search(tmp_path: Path) -> None:
    log = tmp_path / "staging" / "discoveries.csv"
    for argv, saved in (
        (["collect", "github", "--query", "topic:ai-agents", "--min-stars", "500"], ["github:1", "github:2", "github:1"]),
        (["collect", "dependents", "--ecosystem", "pypi", "--package", "crewai", "--min-stars", "1000"], ["github:2"]),
        (["collect", "hackernews", "--query", "agent", "--since", "2026-11-01", "--min-points", "100"], ["web:example.com"]),
        (["collect", "awesome-list", "--repo", "e2b-dev/awesome-ai-agents"], []),
    ):
        cli.write_discoveries(cli._parser().parse_args(argv), saved, log)
    rows = [line.split(",")[1:] for line in log.read_text(encoding="utf-8").splitlines()]
    assert rows == [
        ["channel", "query", "listing_key"],
        ["github", "topic:ai-agents stars>=500", "github:1"],
        ["github", "topic:ai-agents stars>=500", "github:2"],
        ["dependents", "pypi:crewai stars>=1000", "github:2"],
        ["hackernews", "agent points>=100", "web:example.com"],
    ]


def test_a_gaia_row_is_a_result_only_by_address(monkeypatch: pytest.MonkeyPatch) -> None:
    def row(model: str, url: str, date: str = "2026-01-02") -> dict[str, object]:
        return {"model": model, "url": url, "date": date,
                "score": 0.5, "score_level1": 0.75, "score_level2": 0.5, "score_level3": 0.0}

    board = {"validation": [], "test": [
        row("Helper v2", "https://GitHub.com/acme/helper/"),
        row("Helper", ""),
        row("Other", "https://example.org"),
        row("Twice", "https://github.com/acme/helper"), row("Twice", "https://github.com/acme/helper"),
    ]}
    monkeypatch.setattr(gaia, "leaderboard", board.__getitem__)
    monkeypatch.setattr(gaia, "save_raw", lambda *args: None)
    rows, review, counts = gaia.results(
        [("ag_1", "https://github.com/acme/helper")], [("ag_1", "helper", "https://github.com/acme/helper")])
    assert rows == [
        {"agent_id": "ag_1", "benchmark": "gaia-test", "submission": "Helper v2", "metric": metric, "value": value,
         "date": "2026-01-02", "source_url": gaia.SOURCE_URL}
        for metric, value in (("score", "0.5"), ("score_level1", "0.75"), ("score_level2", "0.5"), ("score_level3", "0.0"))
    ]
    assert review == [{"agent_id_a": "ag_1", "name_a": "helper", "url_a": "https://github.com/acme/helper",
                       "agent_id_b": "", "name_b": "Helper", "url_b": "", "reason": "gaia_name"}]
    assert counts == {"matched": 1, "matched by name only, for review": 1, "unmatched": 1,
                      "left out: no name, or several rows with one name and date": 2}
