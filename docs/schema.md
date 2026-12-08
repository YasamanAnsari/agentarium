# Catalog schema

The catalog is 18 CSV files in `data/core/`. `src/agentarium/schema.py` defines them and is the only code that writes them. `data/derived/` holds tables computed from them, and `data/reference/` holds outside reference files, copied as published. [definitions.md](definitions.md) defines the terms used here and cites their sources.

| Group | Tables |
|---|---|
| Agents and where they are published | `agents`, `listings`, `github_repos`, `aws_listings` |
| Publishers | `publishers`, `publisher_ids`, `publisher_metrics` |
| What the text says an agent does | `agent_tasks`, `agent_processes`, `agent_activities`, `agent_occupations`, `agent_attributes` |
| Vocabularies | `processes`, `attributes` |
| Numbers reported by sources | `agent_metrics`, `agent_packages`, `agent_results` |
| Provenance | `runs` |

## File conventions

- UTF-8 without a byte-order mark, LF line endings.
- A header row with exactly the columns below, in that order.
- Fields are quoted only when needed (a comma, quote or line break), and quotes inside a field are doubled.
- Rows are sorted by primary key. Numbers in a key sort by size, so task 2 comes before task 10.
- Several values in one cell are joined by `;`.
- Every write is validated first and replaces the files through temporary files, so a failed write leaves the previous files intact.

## Join keys

| Key | Format | Stays the same when |
|---|---|---|
| `agent_id` | `ag_` and 10 lowercase hex characters | the agent is renamed, moved or gains a listing |
| `listing_key` | `github:<repository id>`, `aws:<listing id>` or `web:<host><path>` | a repository is renamed or transferred; a web key changes with the address |
| `publisher_id` | `pb_` and 10 lowercase hex characters | the account or seller is renamed |
| `pcf_id` | APQC's five-digit PCF ID | a PCF release moves the element, while its meaning holds |
| `dwa_id` | O*NET's Detailed Work Activity ID | within O*NET 29.2 |
| `onet_soc_code` | O*NET-SOC code, such as `15-1252.00` | within O*NET 29.2 |
| `soc_code` | 6-digit SOC 2018 code | within SOC 2018 |
| `run_id` | `r` and the run's UTC start time, `rYYYYMMDDTHHMMSSZ` | always |

An `agent_id` is a hash of the key of the first listing the agent was found under, and a `publisher_id` is a hash of the first identifier the publisher was found under. Neither is assigned again or reused. Outside data about companies joins through `publisher_ids.csv`, and outside data about occupations joins through `dwa_id`, `onet_soc_code` and `soc_code`.

## agents.csv

Primary key: `agent_id`. One row per agent.

| Column | Required | Content |
|---|---|---|
| `agent_id` | yes | See join keys. |
| `name` | yes | Display name, copied from the agent's identity listing: the repository name, the listing name, or the site name or page title. |
| `url` | yes | The product's own address: the homepage a repository declares, or the listing's page when it declares none. |
| `description` | yes | Short description, copied from the identity listing. |
| `publisher_id` | yes | Must exist in `publishers.csv`. |
| `first_seen` | yes | Date the agent was first fetched, `YYYY-MM-DD`. |
| `run_id` | no | The run that last read the agent. Must exist in `runs.csv`. Empty for an agent no recorded run has read yet; its labels then date from before task statements were extracted. |

Facts that belong to one place of publication, such as stars, the license or the pricing model, are in the listing tables and in `agent_metrics.csv`.

## listings.csv

Primary key: `listing_key`. One row per place where an agent is published.

| Column | Required | Content |
|---|---|---|
| `listing_key` | yes | See join keys. |
| `agent_id` | yes | Must exist in `agents.csv`. |
| `channel` | yes | `github`, `aws` or `web`. Matches the key's prefix. |
| `url` | yes | The listing's public page. |
| `first_seen`, `last_seen` | yes | Dates of the first and the latest fetch, `YYYY-MM-DD`. |
| `match_rule` | yes | How the listing was tied to the agent: `identity`, `link` or `review`. |

- `identity`: the listing the agent's ID was made from. Each agent has exactly one, and the agent's labels come from its text.
- `link`: a fixed rule attached it. Either the listing points at an address the agent is listed under, or the agent's repository names the listing as its homepage, and exactly one agent matches.
- `review`: a person confirmed the match.

Every listing address opens without signing in. A `url` on an AWS console or sign-in host is refused, and an AWS listing's `url` is always `https://aws.amazon.com/marketplace/pp/<listing id>`. That page is requested once before an AWS listing first enters the catalog, and the listing is declined when the page does not show it.

## github_repos.csv

Primary key: `listing_key`. One row per GitHub listing, copied from GitHub's repository record.

| Column | Required | Content |
|---|---|---|
| `listing_key` | yes | Must be a `github` listing. |
| `owner_login` | yes | The owning account's name. |
| `owner_id` | yes | GitHub's numeric ID of the owner, which a rename does not change. |
| `owner_type` | yes | `Organization` or `User`, as GitHub reports it. |
| `created_on`, `pushed_on` | yes | Dates the repository was created and last pushed to. |
| `archived`, `fork` | yes | `true` or `false`. |
| `language` | no | GitHub's main language for the repository. |
| `license` | no | GitHub's SPDX identifier, such as `MIT`. `NOASSERTION` is GitHub's value for a license file it cannot identify. |
| `topics` | no | The repository's topics. |
| `homepage` | no | The homepage field, as the owner typed it. |

## aws_listings.csv

Primary key: `listing_key`. One row per AWS Marketplace listing, copied from the Marketplace Discovery API.

| Column | Required | Content |
|---|---|---|
| `listing_key` | yes | Must be an `aws` listing. |
| `product_id` | yes | The product IDs the listing sells. |
| `seller_id`, `seller_name` | yes | The seller's profile ID and display name. |
| `fulfillment_types` | yes | AWS's fulfillment option types, such as `SAAS`, `API` or `CONTAINER`. |
| `pricing_models` | no | AWS's pricing model types, such as `FREE`, `USAGE`, `CONTRACT` or `BYOL`. |
| `pricing_units` | no | AWS's pricing unit types, such as `USERS` or `REQUESTS`. |
| `categories` | yes | The display names of the listing's categories. |
| `badges` | no | AWS's badge types. |

Price amounts are not published. AWS gives them in the terms of each public offer, which the collection saves with the raw record. They have no table yet because one listing can carry several offers, each with its own dimensions and rates.

## What happens to every source field

`FIELDS` in `src/agentarium/resolve.py` lists every field GitHub, AWS Marketplace and a fetched web page return, with the column that publishes it or the reason it is left out. `tests/source_fields.json` holds the field paths seen in the saved records, and a test fails when one of them is not in `FIELDS`. A run also counts any field of a new record that is not listed, so a field a source adds later is noticed. Fields that are left out stay in the raw snapshot.

## publishers.csv

Primary key: `publisher_id`. One row per account or company that publishes a listing.

| Column | Required | Content |
|---|---|---|
| `publisher_id` | yes | See join keys. |
| `name` | yes | The GitHub account name, the marketplace seller's display name, or the web page's host. |
| `type` | yes | `organization`, `individual` or `unknown`. |
| `type_basis` | yes | What set the type. By a fixed rule: `github_organization_account`, `github_user_account`, `web_page_only` or `no_evidence`. By a passage: `seller_profile_text`, `github_profile_text` or `license_copyright`. |
| `evidence_quote` | for a passage basis | The passage of the publisher's own page that shows its type. Empty for a fixed rule. |
| `source_url` | for a passage basis | The page the passage was copied from. Empty for a fixed rule. |

The bases are defined in [definitions.md](definitions.md#publisher). Code checks on every write that the type is one its basis allows (`github_organization_account` gives only `organization`, `no_evidence` only `unknown`) and that a passage basis, and only a passage basis, has a passage and its address. A type set from a passage is kept when the publisher is resolved again, unless its GitHub account has become an organization.

## publisher_ids.csv

Primary key: `scheme` and `value` together. One row per identifier a source gives a publisher. Every publisher has at least one.

| Column | Required | Content |
|---|---|---|
| `publisher_id` | yes | Must exist in `publishers.csv`. |
| `scheme` | yes | `github_owner` (GitHub's numeric owner ID), `aws_seller` (the seller profile ID) or `domain` (the host of a web page). |
| `value` | yes | The identifier in that scheme. |

This is the table to extend when company data arrives with its own identifiers. A new scheme is one more allowed value, and existing rows do not change.

## publisher_metrics.csv

Primary key: `publisher_id`, `metric` and `month` together. Columns: `publisher_id`, `metric`, `month`, `value`, `source_url`, with the meanings of `agent_metrics.csv`. The table is empty: no source in the collection reports a number about a publisher yet. It exists so that such numbers have a place that does not change the other tables.

## processes.csv

Primary key: `pcf_id`. The 13 categories and 74 process groups of the APQC Process Classification Framework, cross-industry version 8.0, built from APQC's workbook by `src/agentarium/pcf.py`.

| Column | Required | Content |
|---|---|---|
| `pcf_id` | yes | APQC's PCF ID. |
| `hierarchy_id` | yes | APQC's hierarchy ID, such as `6.0` or `6.2`. It can change between PCF releases. |
| `level` | yes | `1` for a category, `2` for a process group. |
| `name` | yes | APQC's name for the element. |
| `parent_pcf_id` | no | The category a process group belongs to. Empty for a category. |
| `definition` | yes | APQC's element description. |
| `includes` | no | For a process group, the names of its level 3 processes. Empty for a category. |

`data/core/PCF_NOTICE.txt` carries APQC's notice, which its license requires on every copy:

> ©2026 APQC. ALL RIGHTS RESERVED. This Process Classification Framework® (“PCF”) is the copyrighted intellectual property of APQC. APQC encourages the wide distribution, discussion, and use of the PCF for classifying and defining organizational processes. Accordingly, APQC hereby grants you a perpetual, worldwide, royalty-free license to use, copy, publish, modify, and create derivative works of the PCF, provided that all copies of the PCF and any derivative works contain a copy of this notice.

## agent_tasks.csv

Primary key: `agent_id` and `task_no` together. One row per task statement.

| Column | Required | Content |
|---|---|---|
| `agent_id` | yes | Must exist in `agents.csv`. |
| `task_no` | yes | The statement's number within the agent, from 1. |
| `statement` | yes | A passage copied from the saved text that says what the agent does for its user. |
| `origin` | yes | `source_list` when the source lists the task itself (an AWS Marketplace use case), `extracted` when the model found the passage in the text. |
| `source_url` | yes | The listing the text was saved from. |

A statement is a claim made by the source. It does not show that the agent performs the task well, or at all. Task numbers are assigned again each time an agent is read.

## agent_processes.csv

Primary key: `agent_id` and `pcf_id` together. One row per process label.

| Column | Required | Content |
|---|---|---|
| `agent_id` | yes | Must exist in `agents.csv`. |
| `pcf_id` | yes | Must exist in `processes.csv`. |
| `level` | yes | `1` or `2`, the level of that element. |
| `role` | yes | `primary` or `secondary`. |
| `confidence` | level 1 only | The model's score for the category, `0.00` to `1.00`, on the scale in [definitions.md](definitions.md#confidence). Empty on level 2 rows. |
| `task_no` | yes | The task statement that supports the label. Must exist in `agent_tasks.csv` for that agent. |
| `source_url` | yes | The listing the text was saved from. |

Code checks these rules on every write:

- An agent with labels has exactly one primary category, and no other category of that agent has a higher confidence.
- Every category has at least one process group under it, and every process group has its category.
- A process group has the role of its category.

An agent whose text supports no process has no rows here.

## agent_activities.csv

Primary key: `agent_id` and `dwa_id` together. One row per claim that an agent performs an O*NET Detailed Work Activity.

| Column | Required | Content |
|---|---|---|
| `agent_id` | yes | Must exist in `agents.csv`. |
| `dwa_id` | yes | A DWA ID from O*NET 29.2, such as `4.A.3.b.1.I01.D03` (Write computer programming code). |
| `task_no` | no | The task statement that supports the link. Empty on links made before task statements were extracted. |
| `source_url` | yes | The source the quote comes from. |
| `evidence_quote` | yes | The supporting passage. When `task_no` is filled it is that task's statement, character for character. |

The model names activities by their O*NET titles, and code turns an exact title into its ID. A title that is not in the O*NET list is refused. The step from an activity to the tasks and occupations it belongs to is O*NET's own `Tasks to DWAs` file.

## agent_occupations.csv

Primary key: `agent_id`, `onet_soc_code` and `task_no` together. One row per agent task paired with a task statement of an O*NET occupation.

| Column | Required | Content |
|---|---|---|
| `agent_id` | yes | Must exist in `agents.csv`. |
| `onet_soc_code` | yes | An O*NET 29.2 occupation, such as `43-4051.00` (Customer Service Representatives). |
| `onet_task_id` | yes | The O*NET task statement the agent task matches. It must be a task of that occupation in O*NET's `Task Statements` file. |
| `task_no` | yes | The agent's task statement. Must exist in `agent_tasks.csv` for that agent. |
| `role` | yes | `primary` or `secondary`, the role of the occupation, the same on all its rows. |
| `source_url` | yes | The listing the text was saved from. |

Code checks these rules on every write:

- An agent with occupations has exactly one primary occupation.
- No other occupation of that agent pairs more of its tasks than the primary one. Ties are broken before writing, as [definitions.md](definitions.md#occupation) describes.

An agent whose text supports no occupation has no rows here.

## attributes.csv

Primary key: `attribute` and `value` together. Maintained by hand; a profile claim can only use values listed here.

| Column | Required | Content |
|---|---|---|
| `attribute` | yes | `autonomy`, `tool_class`, `audience` or `industry`. |
| `value` | yes | Lowercase snake case, e.g. `code_execution`. |
| `definition` | yes | What the value means. |

- `autonomy` is the user's role while the agent works, in the five levels of Feng, McDonald and Zhang, *Levels of Autonomy for AI Agents* (2025): `operator`, `collaborator`, `consultant`, `approver`, `observer`. A system at the `operator` level does not meet the agent criteria, so new readings never assign it. Rows from before that rule keep it until the agent is read again.
- `tool_class` is what the agent acts through, in nine classes: `browser`, `code_execution`, `file_system`, `email_calendar`, `business_systems`, `payments`, `voice`, `search_retrieval`, `custom_apis`.
- `audience` is who the agent is for: `practitioner`, `non_expert` or `organization`.
- `industry` is a NAICS 2022 sector the agent is built for, one value per sector (20), such as `health_care` for sector 62. Each definition names the sector's code and title. See [definitions.md](definitions.md#industry).

## agent_attributes.csv

Primary key: `agent_id`, `attribute` and `value` together. One row per claim about how an agent works.

| Column | Required | Content |
|---|---|---|
| `agent_id` | yes | Must exist in `agents.csv`. |
| `attribute`, `value` | yes | Must exist together in `attributes.csv`. An agent has at most one `autonomy` and at most one `audience`, and any number of `tool_class` and `industry` values. |
| `source_url` | yes | The source the quote comes from. |
| `evidence_quote` | yes | A passage copied from the saved source text. |

Nothing is filled in by default: an agent whose text does not state its autonomy level has no `autonomy` row.

## agent_metrics.csv

Primary key: `agent_id`, `metric` and `month` together. One row per number a source reports about an agent in one month, so the table keeps history.

| Column | Required | Content |
|---|---|---|
| `agent_id` | yes | Must exist in `agents.csv`. |
| `metric` | yes | See below. |
| `month` | yes | `YYYY-MM`, the month the number was read. |
| `value` | yes | The number as the source reports it. A later reading in the same month replaces the earlier one. |
| `source_url` | yes | The page or request that reports it. |

| Metric | Source |
|---|---|
| `stars`, `forks`, `open_issues` | GitHub's repository record |
| `downloads_last_month` | The sum of last-month downloads over the agent's rows in `agent_packages.csv` |
| `reviews.<source>`, `rating.<source>` | An AWS Marketplace listing's review summary, for each review source it names, such as `aws_marketplace`, `g2` or `peerspot` |

Stars measure attention, and downloads count installs of packages that name the repository, including third-party copies. Neither counts users. Months before the first v2 run have no rows, because earlier versions kept only the latest value.

## agent_packages.csv

Primary key: `agent_id`, `ecosystem` and `package` together. One row per registry package whose metadata names the agent's GitHub repository, from the [ecosyste.ms](https://packages.ecosyste.ms) lookup by repository address.

| Column | Required | Content |
|---|---|---|
| `agent_id` | yes | Must exist in `agents.csv`. |
| `ecosystem` | yes | The registry, as ecosyste.ms names it: `pypi`, `npm`, `go`, `maven` and so on. |
| `package` | yes | The package name in that registry. |
| `source_url` | yes | The lookup request the row comes from. |

Every package that names the repository is kept, because the lookup cannot tell the project's own package from third-party copies that republish it. A run refreshes the 200 agents checked longest ago.

## agent_results.csv

Primary key: `agent_id`, `benchmark`, `submission`, `date` and `metric` together. One row per number a public benchmark reports for a submission matched to an agent.

| Column | Required | Content |
|---|---|---|
| `agent_id` | yes | Must exist in `agents.csv`. |
| `benchmark` | yes | `swe-bench-` and the split folder (`lite`, `verified`, `test`, `multimodal`, `multilingual`), or `gaia-test` or `gaia-validation`. |
| `submission` | yes | The benchmark's own name for the submission: the SWE-bench folder name, or the GAIA leaderboard's model name. |
| `metric` | yes | See below. |
| `value` | yes | The number as published. |
| `date` | yes | The submission date. |
| `source_url` | yes | The submission's folder, or the leaderboard dataset. |

| Benchmark | Metrics | Matched by |
|---|---|---|
| SWE-bench, from [SWE-bench/experiments](https://github.com/SWE-bench/experiments) | `resolved_instances`: the length of the `resolved` list in the submission's `results/results.json`. The split's size is not stored. | The submission's listed site equals the address of the agent or of one of its listings. |
| GAIA, from [gaia-benchmark/results_public](https://huggingface.co/datasets/gaia-benchmark/results_public) | `score`, `score_level1`, `score_level2`, `score_level3`, as the leaderboard publishes them. | The row's address equals the address of the agent or of one of its listings. |

Addresses are compared lowercased, with `http` as `https` and without `www.`, a trailing slash or `.git`. A GAIA row that shares only its name with an agent is never published as a result. It goes to the private merge review list for a person to judge. SWE-bench submissions with `mini-swe-agent_version` in their metadata are skipped: those are the SWE-bench team's runs of a model inside their own minimal harness. Unmatched submissions are counted in the run log.

## runs.csv

Primary key: `run_id`. One row per run that merged an agent.

| Column | Required | Content |
|---|---|---|
| `run_id` | yes | See join keys. |
| `date` | yes | The run's date (UTC). |
| `model` | yes | The reading model's name, as passed to its API. |
| `reasoning_effort` | no | The reasoning effort the model was asked for. Empty when it ran at its default. |
| `judge_model` | no | The model that reviewed the readings and read publisher pages. Empty for runs before judges. |
| `activity_mode` | no | `two_step` when activities were picked by Intermediate Work Activity first, `one_call` when from the full list in one call. Empty for runs before the choice existed. |
| `pcf_version`, `onet_version` | yes | `8.0` and `29.2`. |
| `screen_prompt`, `tasks_prompt`, `level1_prompt`, `level2_prompt`, `activities_prompt`, `profile_prompt` | yes | The SHA-256 of each prompt as sent, with its vocabulary filled in. |
| `groups_prompt`, `occupations_prompt`, `occupation_prompt`, `iwas_prompt`, `dwas_prompt`, `screen_judge_prompt`, `process_judge_prompt`, `activity_judge_prompt`, `occupation_judge_prompt`, `publisher_prompt` | no | The same, for the prompts added with occupations and judges. Empty for earlier runs and for a prompt a run did not send. |

An agent's `run_id` therefore says which models, prompts and reference versions produced its labels.

## How rows change

- A task statement, label or profile claim is written only when its passage is found in the saved text and its ID or title is in the vocabulary.
- A saved record is read once. It is read again when its text, a model, the reasoning effort or a prompt changes. A declined record is read again only when its text, the model or the screen prompt changes.
- When an agent is read again, its task statements, process labels, activities, occupations and profile rows become exactly those the new reading found, after the judges' review.
- An agent that a later reading declines is removed with its listings and every row that names either. A publisher left with no agent is removed too.
- Only an agent's identity listing is read for labels. Its other listings refresh `listings`, their detail table and `agent_metrics`.
- Each benchmark's rows in `agent_results.csv` are rebuilt from the benchmark's source. A benchmark whose pull fails keeps the rows it had. A package lookup replaces that agent's packages only when it succeeds.

## agent_declined.csv

`data/agent_declined.csv`. Primary key: `date` and `reason` together. One row per day and reason, counting what that day's runs saw and did not publish. A record that was decided is read once, so it is counted once. One that could not be read is counted each time it is tried.

| Column | Content |
|---|---|
| `date` | Run date, `YYYY-MM-DD` (UTC). |
| `reason` | One of the codes below. |
| `count` | How many items were declined for that reason that day. |

A whole record is declined for one of these:

| Reason | Meaning |
|---|---|
| `no_description` | The record has no description or no text. |
| `professional_service` | The AWS listing is sold only as professional services. A fixed rule declines it without a model reading it. |
| `unreadable_record` | The saved record lacks a field the pipeline reads. |
| `model_refused` | The model declined to answer about the record. It is asked again only when the text changes. |
| `other_kind` | The model judged the listing to be something other than an agent, such as a framework or a tool. |
| `non_llm_agent` | The text describes an agent that runs without a language model, such as a rule-based bot or a scripted RPA robot. There is no date cutoff. |
| `criterion_not_met` | The text has no passage for one of the three criteria, or places the system at autonomy level 1. |
| `link_not_public` | The AWS listing's public page does not open without signing in. |
| `validation_failed` | The agent's rows break a schema rule. |
| `classification_failed` | A model call or the public page check failed, or the answer was malformed. The record is tried again on the next run. |

One claim about an accepted agent is refused for one of these, and the agent is kept without it:

| Reason | Meaning |
|---|---|
| `quote_not_in_text` | A task statement's, a profile claim's or a publisher type's passage is not in the saved text. |
| `unknown_task` | A label points at a task number the agent does not have. |
| `unknown_process` | A label names something that is not a PCF 8.0 category, or not a process group of the category asked about. |
| `invalid_confidence` | A category's confidence is not between 0 and 1. |
| `unconfirmed_category` | A shortlisted category none of whose process groups was confirmed. |
| `unknown_activity` | An activity claim names a title that is not in the O*NET 29.2 list, or not under an Intermediate Work Activity asked about. |
| `unknown_occupation` | An occupation claim names something that is not an O*NET 29.2 occupation in a major group asked about, or an O*NET task that is not a task of that occupation. |
| `unconfirmed_occupation` | A shortlisted occupation none of whose tasks was paired with an agent task. |
| `dropped_by_judge` | The judge dropped a label, with its reason, in the private judgement log. |
| `unknown_attribute` | A profile claim names an attribute value that is not offered. |
| `duplicate_attribute` | A repeated profile claim, or a second `autonomy` or `audience` value. |

Rows dated before the first v2 run use the earlier codes `not_an_agent`, `recheck_not_an_agent`, `duplicate_task` and `duplicate_activity`.

The file holds counts only. Each declined record is also kept, with the model's explanation, the passages it gave and the hash of the text it read, in the maintainers' private assessment log, so a rejection can be checked later. That log is not published because it quotes pages that belong to their owners.

## audit.csv

`data/audit.csv`, written when a reviewed audit sample is scored. Primary key: `date` and `sample` together. The file does not exist until the first sample has been reviewed.

| Column | Content |
|---|---|
| `date` | The day the sample was drawn. |
| `sample` | `agents`, `declined_by_model`, `declined_by_rule`, `process_links`, `activity_links`, `occupation_links`, `industry_claims`, `publisher_types` or `merges`. |
| `reviewed` | How many sampled rows a person answered. |
| `correct` | How many of those the person judged correct. |
| `share_correct` | `correct` divided by `reviewed`, to two decimals. |

The samples cover agents a recorded run has read. Each is drawn at random with a seed made of the date and the sample's name, so a draw can be repeated. `declined_by_model` holds records the model declined and `declined_by_rule` records a fixed rule declined, so that the large number of professional-service listings does not crowd out the model's decisions.

## Raw evidence

`data/raw/<source>/<date>/<record id>-<timestamp>.json` holds each fetched record exactly as received, with its `source_url`, its `retrieved_at` time and the text that was read. Files are created once and never overwritten.

Git tracks only `data/raw/<source>/<date>/manifest.json`, which lists every raw file in that folder with its `url`, `fetched_at` time, size in `bytes` and `sha256`. The hash identifies exactly which version of a page a row was built from. The sources are `github`, `aws`, `web`, `packages`, `swe-bench`, `gaia` and `publishers`. A `publishers` file holds one publisher's own pages, each as a section with its address, its text and the type basis a passage of it gives: an AWS seller's profile description (`seller_profile_text`), a GitHub user's name, company, bio and website (`github_profile_text`), and the copyright lines of the LICENSE files of that user's repositories in the catalog (`license_copyright`). `agentarium collect publishers` saves them for every AWS seller and GitHub user account in the catalog.

Each collection command also appends one row per saved record to `data/staging/discoveries.csv` (`date`, `channel`, `query`, `listing_key`). The file is not tracked. A run moves its rows into the maintainers' private log, from which the number of agents each search has found is counted.

## Derived tables

`src/agentarium/derived.py` computes these after every run. They are never edited by hand.

### occupation_coverage.csv

One row per 6-digit SOC occupation that has O*NET task statements (798 occupations).

| Column | Content |
|---|---|
| `soc_code` | The SOC code, e.g. `15-1252`. O*NET occupations under one SOC code, such as `15-1252.00` and `15-1252.01`, are pooled so they join to BLS wages. |
| `title` | O*NET's title for `<soc_code>.00`, or the BLS title when O*NET has no `.00` occupation. |
| `job_zone` | O*NET's Job Zone, 1 to 5, of every pooled occupation. A code whose occupations differ lists each zone, such as `3;4`. |
| `tasks` | The occupation's task statements in O*NET 29.2, of every task type. |
| `tasks_claimed` | Those tasks linked, through O*NET's `Tasks to DWAs` file, to at least one activity that five or more agents have in `agent_activities.csv`. |
| `tasks_matched` | Those tasks that an agent task is paired with in `agent_occupations.csv`. |
| `agents` | Agents with at least one of those activities. |
| `annual_mean_wage` | BLS mean annual wage, May 2025. Empty where BLS publishes none (`*`) or has no row for the code. |
| `employment` | BLS employment, May 2025. Empty where BLS has no row for the code. |

A claimed task means the text of at least five agents says they perform the same one of the task's work activities. The bar of five keeps a single mistaken link from claiming a task; it is a fixed choice, with no measured error rate behind it. A claimed task does not show that those agents do the task well, that anyone uses them for that task, or how much of the task they cover. 301 of O*NET's 18,796 task statements have no activity link and can never be claimed. The Job Zone describes the occupation whose tasks agents claim. It says nothing about the agent.

The two counts are kept side by side until the reviewed samples show which one is closer to what agents' texts say. A matched task is a direct pairing, so it needs no bar of five agents.

### agent_occupation_labels.csv

One row per agent a recorded run has read.

| Column | Content |
|---|---|
| `agent_id` | The agent. |
| `occupation_primary` | The O*NET-SOC code of the primary occupation. |
| `occupations_secondary` | The codes of every other occupation, joined by `;`. |
| `job_zone_primary` | O*NET's Job Zone of the primary occupation, 1 to 5. |
| `job_zone_min`, `job_zone_max` | The lowest and highest Job Zone of all the agent's occupations. |
| `annual_mean_wage_primary` | The BLS mean annual wage, May 2025, of the primary occupation's 6-digit SOC code. Empty where BLS publishes none. |

The Job Zone is the preparation level of the work the agent claims to do, as [definitions.md](definitions.md#job-zone) explains, not a seniority level of the agent. An agent whose text supports no occupation has empty cells.

### agent_process_labels.csv

One row per agent a recorded run has read, in four label columns.

| Column | Content |
|---|---|
| `agent_id` | The agent. |
| `l1_primary` | The number of the primary category, `6` for `6.0`. |
| `l2_primary` | The hierarchy IDs of the process groups under the primary category. |
| `l1_secondary` | The numbers of every other category. |
| `l2_secondary` | The hierarchy IDs of their process groups. |

An agent whose text supports no process has four empty cells.

### process_coverage.csv

One row per PCF category and process group, in PCF order.

| Column | Content |
|---|---|
| `pcf_id`, `hierarchy_id`, `level`, `name` | As in `processes.csv`. |
| `agents_primary` | Agents with the element as a primary label. |
| `agents_secondary` | Agents with it as a secondary label. |

### activity_usage.csv

One row per Detailed Work Activity that an agent claims or the Anthropic Economic Index publishes a value for. It sets what agents say they do beside what the Index reports people use Claude for.

| Column | Content |
|---|---|
| `dwa_id`, `title` | The activity, from O*NET 29.2. |
| `agents` | Agents with the activity in `agent_activities.csv`. |
| `agent_share` | The activity's percentage of all rows in `agent_activities.csv`. |
| `claude_month`, `api_month` | The latest month in the Index release on file, for Claude.ai and for the first-party API. |
| `claude_share`, `api_share` | The Index's `pct`: the activity's share of that source's usage. |
| `claude_automation`, `api_automation` | The Index's `collaboration_bucket_automation_pct`. |
| `claude_augmentation`, `api_augmentation` | The Index's `collaboration_bucket_augmentation_pct`. |
| `claude_autonomy`, `api_autonomy` | The Index's `ai_autonomy_mean`. |

The Index columns are copied as published. An empty cell means the Index publishes no value for the activity, which does not mean zero. The two shares count different things: a share of agents' claims on one side, a share of conversations on the other.

### task_usage.csv

One row per O*NET task that an agent task is matched to in `agent_occupations.csv` or the Economic Index publishes a value for, in task ID order. It is the same comparison as `activity_usage.csv`, one level down: the Index classifies each conversation to an O*NET task, and the occupation step pairs each agent task with one.

| Column | Content |
|---|---|
| `onet_task_id`, `statement`, `onet_soc_code` | The task and its occupation, from O*NET 29.2. |
| `agents` | Agents with an agent task matched to it in `agent_occupations.csv`. |
| `agent_share` | The task's percentage of all distinct agent and task pairs in `agent_occupations.csv`. |
| `claude_*`, `api_*` | As in `activity_usage.csv`, for the task. |

The 2026-06-26 release names three task IDs that O*NET 29.2 does not have (1101, 24002 and 24009). Their rows keep the published values, with `statement` and `onet_soc_code` empty.

### release.json

What identifies a version of the dataset: `date` and `run_id` of its newest run, `pcf_version`, `onet_version`, `economic_index_release`, and `rows`, the number of rows in each core table. A published version is tagged with that date.

## data/derived/activity_usage.csv

Computed by `src/agentarium/derived.py` with `occupation_coverage.csv`; never edited by hand. One row per O*NET Detailed Work Activity that at least one agent claims or that the Anthropic Economic Index publishes for Claude.ai in the latest month of its newest release on file.

| Column | Content |
|---|---|
| `dwa_id` | The DWA ID from O*NET 29.2. |
| `title` | O*NET's title for the activity. |
| `agents` | Agents with a row for this activity in `agent_activities.csv`. `0` when only the Index has the activity. |
| `agent_share` | This activity's percentage of all rows in `agent_activities.csv`, to two decimals. The column sums to 100. |
| `claude_share` | The Index's global `pct` for the activity ("percentage of the geography's total in this category node"), copied as published. Empty when the Index publishes no row, which does not mean zero. |
| `claude_month` | The month `claude_share` covers, e.g. `2026-05`. |

The two shares count different things. `agent_share` counts what agents' documentation says they can do, one row per agent and activity, as a language model read it. `claude_share` counts what people asked one assistant to do, in Claude chat and Cowork on Free, Pro and Max plans, without API use. The table shows where the two distributions differ; it does not show how much any agent is used.

## Reference files

`data/reference/` holds outside files the catalog and the derived tables are checked or computed against.

- `onet/29.2/`: `DWA Reference.txt`, `IWA Reference.txt`, `Tasks to DWAs.txt`, `Task Statements.txt`, `Occupation Data.txt` and `Job Zones.txt`, unmodified from the tab-separated O*NET 29.2 database (`db_29_2_text.zip`, SHA-256 `67c137c93d6663afcfbd97cc86ab1ff57b21bd6d7c65392462189df5b427823f`). This catalog includes information from the O*NET 29.2 Database by the U.S. Department of Labor, Employment and Training Administration (USDOL/ETA), used under the CC BY 4.0 license. O*NET® is a trademark of USDOL/ETA.
- `bls/oews_national_m2025.csv`: the `detailed` occupation rows of the BLS Occupational Employment and Wage Statistics national file for May 2025 (`oesm25nat.zip`, SHA-256 `b5855a37f3e03e779f6fbf173d3bbc94aeeff33426aef32fa95ce6d025bab1af`), with the columns `OCC_CODE`, `OCC_TITLE`, `TOT_EMP` and `A_MEAN` copied as published, including BLS's `*` for a wage it does not publish. BLS data is in the public domain.
- `bls/soc_2018_major_groups.csv`: the 23 major group codes and titles of the 2018 Standard Occupational Classification, copied from the BLS structure file (`soc_structure_2018.xlsx`, SHA-256 `ade08af40923266f3a854842e888ca3e93c15b26a147c20a2b12a61f4c4f4077`). The 22 groups that have O*NET task statements are offered to the model; 55 Military Specific Occupations has none.
- `anthropic_economic_index/release_2026_06_26/`: `aei_claude_ai_global_dwa.csv` and `aei_1p_api_global_dwa.csv`, the lines of the release's two data files that are global, at the Detailed Work Activity level, and one of the four metrics in `activity_usage.csv`; and `aei_claude_ai_global_task.csv` and `aei_1p_api_global_task.csv`, the same at the O*NET task level, for `task_usage.csv`. The lines are copied byte for byte by `src/agentarium/aei.py`. `manifest.json` gives the address, size and SHA-256 of each full file they were cut from. Anthropic releases the Economic Index data under CC BY.

## Licenses of outside data

- `processes.csv` and the tables that refer to it use the APQC PCF under the notice above.
- `agent_packages.csv` and the `downloads_last_month` rows of `agent_metrics.csv` are derived from ecosyste.ms data, which is licensed CC BY-SA 4.0; they are shared under the same license.
- `agent_results.csv` copies numbers from SWE-bench/experiments and from the GAIA leaderboard dataset, neither of which states a license, and links to each source.
- `activity_usage.csv` and `task_usage.csv` include Anthropic Economic Index values, released under CC BY.

## Accuracy

Every passage is checked against the saved text by code. Whether a passage really supports its label is the model's judgment. The share a person judges correct is measured on the random samples described under `audit.csv` and published there with each release. No sample has been reviewed yet.
