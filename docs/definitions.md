# Definitions

Every term the catalog depends on, with the source it is taken from. Where Agentarium departs from a source, the difference is stated. [schema.md](schema.md) describes the tables that hold these things.

## Agent

There is no agreed definition of an AI agent. Agentarium uses inclusion criteria instead, taken from the 2025 AI Agent Index [1], which builds them on Chan et al. [2], Kasirzadeh and Gabriel [3] and Feng et al. [4]. A system is an agent when its own text shows all three:

| Criterion | Rule | Source wording |
|---|---|---|
| Autonomy | A language model decides what to do next, with little human oversight. The system works at autonomy level 2 or higher on the scale below. | "operate with minimal human oversight and make consequential decisions without continuous user input"; at least level 2, "user and agent collaboratively plan, delegate, and execute" [1, section 3.1] |
| Environmental interaction | It acts through tools, with write access or a choice of tools. | "directly interact with the world through tools and APIs, creating substantial changes in their environment, rather than merely conversing with users" [1, section 3.1] |
| Goal complexity | It pursues a goal over several steps, by planning or by making three or more tool calls on its own. | "at least three autonomous tool calls and high-level task specification without step-by-step instructions" [1, section 3.1] |

Two departures from the Index:

- The Index has a fourth criterion, generality, and admits only general-purpose systems. Agentarium drops it, so that an agent built for one field, such as claims handling, is included.
- The Index requires write access and a choice of tools. Agentarium requires one of the two.

The Index also requires impact (search volume, stars or valuation). Agentarium has no such bar in the definition; each discovery channel has its own, described in the README.

### How the criteria are applied

- The model reads the saved text of one listing and answers each criterion with a passage copied from that text.
- Code checks that each passage is in the saved text. A criterion without such a passage is not met.
- A record is an agent only when all three criteria are met. Otherwise it is declined, and the decision is kept with its reason.

### What is not an agent

These are declined even when they use the word:

| Case | Why |
|---|---|
| Framework, SDK or platform for building agents | It builds agents and is not one |
| Tool that agents use: MCP server, plugin, skill, connector | It extends agents |
| Chatbot that answers from a prompt or from retrieved documents, with no tool calls | No environmental interaction |
| Fixed workflow where every step is predefined | The model never chooses what happens next |
| Tutorial, course, template, sample, demo, curated list, benchmark, dataset, model | Something to learn from or build on, not a released system |
| Monitoring agent, CI agent, user-agent string | A different meaning of the word, with no language model |
| Agent with no language model: a rule-based bot, a scripted RPA robot, a planner or a reinforcement learning agent | The autonomy criterion needs a language model to decide what happens next. There is no date cutoff: an older system that now runs on a language model, as its own text says, is judged like any other |
| Professional service: consulting, training, or an engagement to build, install or run an agent | A service by people, not a released system. An AWS Marketplace listing sold only as professional services is declined by this rule, without a model reading it |

A chat assistant is therefore not an agent by itself. A product in which the same model plans, calls tools and changes files or pages is one; the Index lists Manus AI and ChatGPT Agent as examples [1].

### Autonomy level

The user's role while the agent works, in the five levels of Feng, McDonald and Zhang [4]:

| Level | User's role | Catalog value |
|---|---|---|
| 1 | Operator: the user directs the work step by step | `operator` |
| 2 | Collaborator: user and agent plan and act together | `collaborator` |
| 3 | Consultant: the agent leads and asks the user for input | `consultant` |
| 4 | Approver: the agent acts and asks approval for risky actions | `approver` |
| 5 | Observer: the agent acts alone; the user can watch or stop it | `observer` |

A system whose text places it at level 1 does not meet the autonomy criterion, so no agent in the catalog is an operator.

The level is read from the agent's own text by the language model, in the same call as the other profile values. It is recorded only when the text states it, with the passage that states it, and code checks that the passage is in the saved text. An agent whose text does not say how much the user stays in control has no level. No second model reviews the level; a random sample of the levels is drawn with every release for a person to judge.

## Listing

One place where an agent is published: a GitHub repository, an AWS Marketplace listing or a web page. A listing has a key that does not change:

| Channel | Key |
|---|---|
| GitHub | `github:<numeric repository id>`, which GitHub keeps through renames and transfers |
| AWS Marketplace | `aws:<listing id>` |
| Web page | `web:<host><path>`, lowercased, without `www.`, query, fragment or trailing slash |

An agent has one or more listings. Its `agent_id` is a hash of the key of the first listing it was found under. The 2025 AI Agent Index counts products, not pages [1]; separating the agent from its listings is what lets Agentarium do the same.

A **snapshot** is the saved copy of a listing at one fetch: the source's full record, the text that was read, the time and a SHA-256 hash.

## Publisher

The account or company that publishes a listing. Its type is `organization`, `individual` or `unknown`, and `type_basis` records what set it:

| Basis | Type | How |
|---|---|---|
| `github_organization_account` | `organization` | The GitHub owner is an organization account [5]. A fixed rule |
| `github_user_account` | `individual` | The GitHub owner is a user account, and neither its profile nor the repository's LICENSE names a company. A fixed rule |
| `github_profile_text` | `organization` or `individual` | The GitHub user's profile (name, company, bio, blog) |
| `license_copyright` | `organization` or `individual` | The copyright line of the repository's LICENSE file |
| `seller_profile_text` | `organization` or `individual` | The AWS Marketplace seller's public profile page |
| `no_evidence` | `unknown` | An AWS seller whose profile page does not say which it is |
| `web_page_only` | `unknown` | The agent is known only from a web page |

For the three text bases, the judge model reads the saved page and answers with a passage copied from it; code checks the passage as for any other evidence, and the passage and its address are published with the type. Without such a passage, an AWS seller stays `unknown` and a GitHub user stays `individual`. Being a marketplace seller is not taken to mean an organization, since a person can sell on AWS Marketplace too.

A company that publishes from a personal GitHub account and says so nowhere in its profile or LICENSE is still counted as an individual, a smaller undercount of organizations than the account type alone gives.

A publisher is identified by the IDs its sources give it, such as the GitHub owner's numeric ID or the AWS seller ID, which stay the same when a name changes.

## Task statement

A passage in an agent's text that says what the agent does for its user, copied word for word. Task statements are the evidence for process and activity labels: a label is published only when it points at a task statement.

A task statement is a claim by the source. It does not show that the agent performs the task well, or at all.

## Process

A business process in the APQC Process Classification Framework (PCF), cross-industry version 8.0 [6]. APQC defines a process as "a series of interrelated activities that converts inputs into outputs" [7]. The PCF has five levels; Agentarium uses the first two:

| Level | APQC's name | Count in PCF 8.0 | Example |
|---|---|---|---|
| 1 | Category | 13 | 6.0 Manage Customer Service |
| 2 | Process group | 74 | 6.2 Plan and manage customer service contacts |

For each process group the catalog also keeps the names of its level 3 processes, which say what the group covers; no label is made at level 3.

Each element has a **PCF ID**, a five-digit number that stays the same across releases while the element's meaning does, and a **hierarchy ID** such as `6.2`, which can change between releases [6]. The catalog keys on the PCF ID.

An agent is labeled with every category its task statements support, and under each category with the process groups they support. A category is kept only when at least one of its process groups is confirmed.

- The **primary** category is the kept category with the highest confidence. Its process groups are the primary process groups.
- Every other kept category and its process groups are **secondary**.

A label says which processes the agent's stated tasks are steps of. It does not say the agent runs the whole process.

## Activity

A Detailed Work Activity (DWA) in O\*NET 29.2 [8]. O\*NET has 2,087 of them. Each belongs to one Intermediate Work Activity, which belongs to one Work Activity of the O\*NET Content Model, and each is linked to the task statements of occupations in O\*NET's `Tasks to DWAs` file [8].

An agent is linked to an activity when one of its task statements says the agent itself performs it. The model first picks the Intermediate Work Activities (332 in O\*NET 29.2) the tasks fall under and then confirms Detailed Work Activities inside them, so that no prompt lists more than a few dozen candidates. The step from an activity to occupational tasks is O\*NET's file, not a judgment.

## Occupation

An occupation in O\*NET 29.2, such as `15-1252.00` Software Developers, whose own task statements the agent's task statements match [8]. Activities alone cannot rank an agent's occupations, because one activity is shared by many occupations; so occupations are labeled directly, in the same two steps as processes:

1. The model picks the major groups of the 2018 Standard Occupational Classification (22, such as 43 Office and Administrative Support) that the agent's tasks fall under [9].
2. For each occupation inside those groups that it shortlists, the model pairs each agent task it covers with one O\*NET task statement of that occupation. An occupation is kept when at least one pair is confirmed.

- The **primary** occupation is the kept occupation with the most agent tasks paired. A tie goes to the one with more distinct O\*NET tasks matched, then to the one shortlisted first.
- Every other kept occupation is **secondary**.

The pairs are published, so every occupation label shows which agent task matched which O\*NET task.

For coverage and wages, O\*NET occupations under one 6-digit SOC code, such as `15-1252.00` and `15-1252.01`, are pooled so they join to BLS wages [10].

### Job Zone

O\*NET's grouping of occupations "that need the same level of experience, education, and training", from 1 (little or no preparation) to 5 (extensive preparation) [11]. Each agent gets the Job Zone of its primary occupation and the lowest and highest Job Zone of all its occupations. This is the preparation level of the work the agent claims to do, not a seniority level of the agent and not a measure of how well it does that work.

## Industry

A sector of the North American Industry Classification System 2022 (20 sectors, such as 52 Finance and Insurance) [12]. The catalog gives an agent industries in two ways and keeps them apart.

**Industries of the agent's occupation.** The sectors that employ people in the agent's primary occupation, each with its share of that occupation's US employment in the BLS Occupational Employment and Wage Statistics for May 2025 [10]. An agent that does the work of Software Developers gets 41 percent Professional, Scientific, and Technical Services, 21 percent Information, and so on. This is computed, with no model reading: the occupation is the link, because the APQC framework is cross-industry and has no industry codes. It says where the kind of work the agent describes is done. It does not say who buys the agent. BLS reports government as one sector of its own (code 99 in its files), without state and local schools and hospitals and without the Postal Service, which it counts under education, health care and transportation. A cell BLS does not publish is left out and is not estimated.

**Stated industry.** A sector that the agent's text says it is built for: "for hospitals" is 62 Health Care and Social Assistance, "for law firms" is 54 Professional, Scientific, and Technical Services. An agent may state several sectors and none is primary. A function that every industry has, such as sales, hiring or coding, is not an industry, so an agent described only by its function states none, and most agents state none. NAICS classifies establishments by what they produce; Agentarium uses the sectors for the customers an agent names, not for its publisher.

The 36 AWS Marketplace listings that their sellers tagged with an industry are a check on the stated industries, not a source of them.

## Evidence

A passage copied from a snapshot, with the address it came from. Code looks the passage up in the saved text and publishes it in the text's own characters, on one line and without Markdown emphasis marks. The model's copy may differ from the text only in letter case, spacing, emphasis marks, the `>` that starts a quoted line and the style of quote marks, and it cannot cross a blank line. A passage that is not found this way is refused, and its claim is not published.

Evidence shows what a source says. Whether a passage really supports the claim is the model's judgment, and the share judged correct by a person is published with each release.

## Confidence

The model's score from 0 to 1 that an agent's tasks involve a category, on this scale:

| Range | Meaning |
|---|---|
| 0.8 to 1.0 | Specific tasks clearly belong to the category |
| 0.5 to 0.8 | One or more tasks clearly involve it, with little ambiguity |
| 0.2 to 0.5 | Some task evidence, but thin, or the mapping is unclear |
| Below 0.2 | The tasks might involve it; evidence is minimal |

Confidence ranks an agent's categories and decides which is primary. It is not a probability: nothing shows that categories scored 0.8 are right 80 percent of the time until the reviewed sample is compared with it.

## Assessment

One reading of one snapshot by one run: the decision, the reason when the record is declined, the model's one-sentence explanation, the passage for each criterion and the snapshot's hash. Assessments are kept for accepted and declined records alike and are never replaced, so a rejection can be checked later against the exact text that was read. They are not published, because they quote pages that belong to their owners.

A **judgement** is a review by a stronger model of one stage's result for one agent: the screen decision, the process labels, the activity links and the occupation labels. The judge sees the labels that were kept and the candidates that were turned down, writes its reasoning first, and then keeps or drops each label with a reason; a candidate it readmits goes through the confirm step again, so every published label still rests on a checked passage. When a judge's reply cannot be read, the result stands as it was. The screen judge also reads borderline declines (framework, chatbot, fixed workflow, or a criterion without a passage).

A **run** is one pass of the pipeline, identified by its date, the reading model, the judge model and a hash of each prompt.

## Metric

A number a source reports about an agent or a publisher for one month, such as stars, downloads or a review count. Stars measure attention, and downloads count installs of packages that name the repository. Neither counts users.

## Deployment record

Evidence that a named organization bought or uses an agent: a tender award, a customer case, a regulatory filing or a job posting. The term is defined here so that later work can use it. Agentarium collects none yet.

## References

1. Staufer, L., Feng, K., Wei, K., Bailey, L., Duan, Y., Yang, M., Ozisik, A. P., Casper, S., and Kolt, N. (2026). *The 2025 AI Agent Index: Documenting Technical and Safety Features of Deployed Agentic AI Systems.* ACM Conference on Fairness, Accountability, and Transparency. [arXiv:2602.17753](https://arxiv.org/abs/2602.17753). Criteria in section 3.1; also at [aiagentindex.mit.edu](https://aiagentindex.mit.edu/2025/further-details).
2. Chan, A., Salganik, R., Markelius, A., et al. (2023). *Harms from Increasingly Agentic Algorithmic Systems.* ACM Conference on Fairness, Accountability, and Transparency, 651–666. [doi:10.1145/3593013.3594033](https://doi.org/10.1145/3593013.3594033).
3. Kasirzadeh, A., and Gabriel, I. (2025). *Characterizing AI Agents for Alignment and Governance.* [arXiv:2504.21848](https://arxiv.org/abs/2504.21848).
4. Feng, K. J. K., McDonald, D. W., and Zhang, A. X. (2025). *Levels of Autonomy for AI Agents.* [arXiv:2506.12469](https://arxiv.org/abs/2506.12469).
5. GitHub. *Types of GitHub accounts.* [docs.github.com](https://docs.github.com/en/get-started/learning-about-github/types-of-github-accounts).
6. APQC (2026). *Process Classification Framework, Cross-Industry, version 8.0.* [apqc.org/pcf](https://www.apqc.org/pcf). Used under the notice in [schema.md](schema.md#processescsv).
7. APQC. *How Can Organizations Classify and Organize Their Processes Using a Common Framework?* [apqc.org](https://www.apqc.org/How-Can-Organizations-Classify-and-Organize-Their-Processes-Using-a-Common-Framework).
8. National Center for O\*NET Development. *O\*NET 29.2 Data Dictionary: DWA Reference.* [onetcenter.org](https://www.onetcenter.org/dictionary/29.2/excel/dwa_reference.html). O\*NET 29.2 Database, USDOL/ETA, CC BY 4.0.
9. U.S. Bureau of Labor Statistics. *2018 Standard Occupational Classification System.* [bls.gov/soc](https://www.bls.gov/soc/2018/home.htm).
10. U.S. Bureau of Labor Statistics. *Occupational Employment and Wage Statistics, May 2025.* [bls.gov/oes](https://www.bls.gov/oes/).
11. National Center for O\*NET Development. *O\*NET 29.2 Data Dictionary: Job Zone Reference.* [onetcenter.org](https://www.onetcenter.org/dictionary/29.2/excel/job_zone_reference.html).
12. U.S. Census Bureau. *North American Industry Classification System, 2022.* [census.gov/naics](https://www.census.gov/naics/).
