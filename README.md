# Agentarium

A CSV catalog of AI agents: where each is published and by whom, the tasks its own text says it performs, the business processes (APQC PCF 8.0) and work activities (O*NET 29.2) those tasks belong to, and how it works. Every label points at a passage copied from a saved source, with the source's address.

Explore the catalog online: [agentarium.yasamanansari.com](https://agentarium.yasamanansari.com). The site in `site/` reads the tables in `data/core/` and `data/derived/` and is rebuilt with every release.

## What is in it

Seventeen tables in `data/core/`, described field by field in [docs/schema.md](docs/schema.md). The terms are defined, with their sources, in [docs/definitions.md](docs/definitions.md).

| Table | One row per |
|---|---|
| `agents.csv` | agent |
| `listings.csv` | place where an agent is published: a GitHub repository, an AWS Marketplace listing or a web page |
| `github_repos.csv`, `aws_listings.csv` | listing, with the facts its source reports: owner, license and topics, or seller, fulfillment and pricing model |
| `publishers.csv`, `publisher_ids.csv` | account or company behind a listing, and each identifier a source gives it |
| `publisher_metrics.csv` | number a source reports about a publisher in one month (empty so far) |
| `processes.csv` | category or process group of the APQC Process Classification Framework 8.0 |
| `agent_tasks.csv` | task statement: a passage of an agent's text that says what it does |
| `agent_processes.csv` | process label, primary or secondary, tied to a task statement |
| `agent_activities.csv` | O*NET Detailed Work Activity an agent's text says it performs |
| `agent_occupations.csv` | O*NET occupation whose task an agent's task statement matches, primary or secondary |
| `attributes.csv`, `agent_attributes.csv` | profile value (autonomy level, tool class, audience, stated industry), and each claim of one |
| `agent_metrics.csv` | number a source reports about an agent in one month: stars, forks, downloads, reviews |
| `agent_packages.csv` | registry package that names an agent's repository |
| `runs.csv` | run, with its model, prompt hashes and reference versions |

`data/derived/` holds seven tables computed from them:

- `agent_occupation_labels.csv` gives each agent's primary and secondary occupations, their Job Zones and the primary occupation's BLS wage.
- `agent_industries.csv` gives the NAICS sectors that employ people in each agent's primary occupation, with each sector's share of that employment.
- `occupation_coverage.csv` joins the activity links, through O*NET's own crosswalk, to the tasks of 798 occupations, with their Job Zone and BLS wages and employment.
- `process_coverage.csv` counts the agents under each PCF category and process group.
- `agent_process_labels.csv` gives each agent's labels in four columns.
- `activity_usage.csv` and `task_usage.csv` set the activities and tasks agents claim beside the Anthropic Economic Index's usage values for the same O*NET activities and tasks.

`data/derived/release.json` identifies the version. `data/reference/` holds the O*NET, BLS and Economic Index files the derived tables are computed from. `data/agent_declined.csv` counts, for each day, what the inclusion rules refused and why. `data/raw/` holds a manifest of the address, time and SHA-256 of every page the catalog was built from.

Outside data and its terms:

- This catalog includes information from the O*NET 29.2 Database by the U.S. Department of Labor, Employment and Training Administration (USDOL/ETA), used under the CC BY 4.0 license. O*NET® is a trademark of USDOL/ETA.
- `processes.csv` copies names and descriptions from the APQC Process Classification Framework®, ©2026 APQC, under the notice in `data/core/PCF_NOTICE.txt`.
- `agent_packages.csv` and the download counts are derived from ecosyste.ms data and shared under CC BY-SA 4.0.
- `activity_usage.csv` includes Anthropic Economic Index values, released under CC BY.

## What counts as an agent

A project or product is included when its text shows all three of:

1. **Autonomy:** a language model decides what to do next, with little human oversight.
2. **Environmental interaction:** it acts through tools, with write access or a choice of tools.
3. **Goal complexity:** it pursues a goal over several steps, by planning or by making three or more tool calls on its own.

These are the inclusion criteria of the 2025 AI Agent Index, without its requirement that a system be general-purpose. Frameworks for building agents, tools that agents use (such as MCP servers), chatbots with no tool calls, fixed workflows, tutorials, curated lists, benchmarks, models and professional services are not included. [docs/definitions.md](docs/definitions.md) gives the full rule and its sources.

## How rows are made

A maintenance run, kept in a separate repository with the model credentials and the files that are not published, works in ten stages:

| Stage | What it does | Decided by |
|---|---|---|
| 1. Discover | Runs the searches below and logs which search found which record | code |
| 2. Fetch | Saves each record whole, with its text, time and hash | code |
| 3. Resolve | Ties each record to a listing, a publisher and an agent | fixed rules |
| 4. Screen | Asks whether the text shows the three criteria, with a passage for each | model, checked by code |
| 5. Label | Extracts task statements, then labels them with PCF categories, process groups, O*NET activities and profile values | model, checked by code |
| 6. Merge | Writes the rows that pass the schema | code |
| 7. Measure | Copies stars, reviews and downloads from their sources | code |
| 8. Derive | Computes the tables in `data/derived/` | code |
| 9. Audit | Draws random samples for a person to judge | code, then a person |
| 10. Release | Publishes a dated version and builds the site | a person |

No person reviews a row before it is published. Code enforces these rules:

- Every passage must be found in the saved source text.
- A process or activity label must point at one of the agent's task statements, and an AWS Marketplace listing's own use cases are taken as task statements as given.
- Every process must be in PCF 8.0, every activity in O*NET 29.2, and every profile value in `attributes.csv`.
- A category is kept only when one of its process groups is confirmed, and an agent has exactly one primary category.
- Every listing address must open without signing in.
- Every row must pass the schema checks in `src/agentarium/schema.py`.

Every declined record is kept with its reason and the text that was read, so a rejection can be checked later. Those records stay with the maintainers because they quote pages that belong to their owners; `data/agent_declined.csv` publishes the counts.

## Limits

- **Claims, not performance.** A task statement records what a source *says* the agent does. It does not show that the agent does it well, or at all.
- **A label is a step, not the whole process.** A process label says the agent's stated tasks are steps of that process. It does not say the agent runs the process.
- **Automated judgment.** Beyond the rules above, the model's decisions are not checked. The share a person judges correct is measured on random samples and published in `data/audit.csv`; no sample has been reviewed yet.
- **Agents read before version 2.** An agent whose `run_id` is empty has not been read by the current pipeline. It has activity and profile rows from the earlier version and no task statements or process labels yet.
- **Refusals.** The model declines to read some offensive-security projects, such as penetration-testing agents. They are counted under `model_refused` and are not added.
- **Occupations.** A claimed O*NET task means the text of at least five agents says they perform the same one of the task's work activities, not that they do the task, or that anyone uses them to. 301 of O*NET's 18,796 tasks have no activity link and can never be claimed.
- **Coverage.** Agents are found through GitHub search (two general searches at 500 stars, and 30 searches for agents in fields such as finance, trading, legal, medical, sales, marketing, customer support, recruiting, insurance, real estate and education at 100 stars), curated awesome lists, the repositories that depend on agent frameworks (via ecosyste.ms), Show HN stories on Hacker News, the AWS Marketplace "AI Agents & Tools" category, and product websites linked from those. Agents that appear in none of them are missing. Because the field searches take a lower star bar, counts of agents in those fields are not comparable with counts of coding agents.
- **Identity.** A GitHub agent keeps its ID through renames and transfers. An agent known only from its website keeps its ID only while its address stays the same. A repository and a product page are joined into one agent only when the repository names the page as its homepage, so one product can still appear as two agents. A repository whose homepage points at another product is joined to that product's page by mistake.
- **Publishers.** A company that publishes from a personal GitHub account is counted as an individual.
- **Adoption.** Stars measure attention, and downloads count installs of packages that name the repository, including third-party copies. Neither counts users.
- **Prices.** The catalog gives an AWS Marketplace listing's pricing model and unit. Price amounts are not published yet.

## Collecting

Requires [uv](https://docs.astral.sh/uv/). Collection needs a GitHub token: copy `.env.example` to `.env` and fill it in.

```sh
uv sync
uv run --env-file .env agentarium collect github --query "topic:ai-agents" --min-stars 1000
uv run --env-file .env agentarium collect awesome-list --repo e2b-dev/awesome-ai-agents
uv run --env-file .env agentarium collect dependents --ecosystem pypi --package crewai --min-stars 1000
uv run --env-file .env agentarium collect hackernews --query agent --since 2026-10-01 --min-points 100
uv run --env-file .env agentarium collect web --url https://example.com
uv run --extra pulls --env-file .env agentarium collect aws-marketplace --category "AI Agents & Tools"
uv run python -m agentarium.aei       # newest Anthropic Economic Index release, if not on file
uv run python -m agentarium.derived
uv run pytest
node site/build.mjs
```

The AWS Marketplace source needs the optional `pulls` extra and AWS credentials for a user with the `AWSMarketplaceRead-only` policy (`AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY`). It uses the official Marketplace Discovery API, because the marketplace's search pages are closed to crawlers.

`collect` saves each fetched record under `data/raw/<source>/<date>/`, updates that folder's manifest and logs the search that found the record in `data/staging/discoveries.csv`; it never touches the catalog. Git tracks only the manifests, because the pages themselves belong to their owners.

`uv run pytest` also checks the real CSVs, so run it after editing one by hand.

Two reference files are rebuilt by their own commands when a new release of their source appears: `uv run --with openpyxl python -m agentarium.pcf <workbook>` writes `processes.csv` from APQC's workbook, and `uv run python -m agentarium.aei` downloads the newest Anthropic Economic Index release and keeps its activity-level lines.

## Versions

A published version is a commit tagged `v` and the date in `data/derived/release.json`, such as `v2026-12-07`. That file names the run, the PCF, O*NET and Economic Index versions, and the number of rows in each table, so a paper can cite exactly what it used. Git history records every change in between.
