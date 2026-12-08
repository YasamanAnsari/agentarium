"""Registry packages that name an agent's repository, and their downloads, from ecosyste.ms."""

from __future__ import annotations

from urllib.parse import urlencode

from agentarium.sources import get_json, save_raw

LOOKUP_URL = "https://packages.ecosyste.ms/api/v1/packages/lookup"
PAGE_SIZE = 100


def lookup(agent_id: str, repository_url: str) -> tuple[list[dict[str, str]], int | None]:
    """agent_packages rows for every package whose registry entry names the repository, and their downloads.

    Third-party republished copies name the repository too and are kept: the lookup cannot tell them
    apart. The second value is the sum of last-month downloads over the packages whose registry
    reports them, or None when none does.
    """
    packages: dict[tuple[str, str], int | None] = {}
    first_url = ""
    for page in range(1, 1000):
        url = f"{LOOKUP_URL}?{urlencode({'repository_url': repository_url, 'page': page, 'per_page': PAGE_SIZE})}"
        first_url = first_url or url
        found = get_json(url)
        save_raw("packages", f"{agent_id}-p{page}", {"source_url": url, "record": found})
        if not isinstance(found, list):
            raise ValueError(f"{url}: expected a list of packages")
        try:
            for package in found:
                monthly = package.get("downloads_period") == "last-month" and package.get("downloads") is not None
                add_once(packages, (package["ecosystem"], package["name"]), package["downloads"] if monthly else None)
        except (KeyError, TypeError, AttributeError) as err:
            raise ValueError(f"{url}: a package entry lacks {err}") from err
        if len(found) < PAGE_SIZE:
            rows = [
                {"agent_id": agent_id, "ecosystem": ecosystem, "package": name, "source_url": first_url}
                for ecosystem, name in packages
            ]
            reported = [downloads for downloads in packages.values() if downloads is not None]
            return rows, sum(reported) if reported else None
    raise RuntimeError(f"more than 999 pages of packages for {repository_url}")


def add_once(packages: dict[tuple[str, str], int | None], key: tuple[str, str], downloads: int | None) -> None:
    """Keep one entry per package: the lookup lists a package once per registry of an ecosystem (each
    nixpkgs channel, for example), and those copies are identical. Copies that differ raise ValueError."""
    if packages.setdefault(key, downloads) != downloads:
        raise ValueError(f"{key} is listed twice with different downloads")
