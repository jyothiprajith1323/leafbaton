# Where to list and announce Leafbaton

Verified 2026-12-20 unless marked **UNVERIFIED**. Research only: nothing has been submitted, posted or signed up for. Re-check each page before acting.

**Current state that decides eligibility:** early alpha (pre-release v0.1.0a1), installs from GitHub only, not on PyPI (pypi.org returns 404 for `leafbaton`), not in the official MCP Registry (search returns 0), first commit 2026-12-20.

Note: `launch-plan.md` puts all directory submissions after PyPI. Sections A and C below do not technically require PyPI, so following them now would be a change to that plan. Do its steps 1 and 2 (clean-machine install check, two or three testers) first either way.

## Order of work

| # | When | Action |
| --- | --- | --- |
| 1 | Now | Clean-machine install check, a few testers |
| 2 | Now | Claim the existing Glama listing and add its badge (unlocks punkpeye) |
| 3 | After testers | Show HN |
| 4 | After testers | mcpservers.org, punkpeye, TensorBlock |
| 5 | A few days apart | Obsidian forum, one subreddit, LinkedIn, PyCoder's |
| 6 | On or after 2027-01-03 | awesome-claude-code |
| 7 | After PyPI | Official MCP Registry, then Product Hunt and DEV |

## Shared text

Use only claims that match the README status table.

- **One line:** Shared, local-first project memory for AI coding agents, stored as Markdown.
- **Short:** Local-first MCP server (stdio, Python, no dependencies, MIT) that keeps each project's state and next step in Markdown so one coding agent can hand off to another. Early alpha; installs from GitHub.
- **Status sentence (append wherever there is room):** Early alpha. Claude Code and Codex CLI (MCP and hooks) are checked with the real programs against a scripted model; other integrations are partly or not yet verified. Basic Memory is a more mature alternative.
- **Install:** `uv tool install git+https://github.com/jyothiprajith1323/leafbaton`

## A. Directories and lists that accept a GitHub-only alpha

### A1. Glama: already listed, claim it (high priority)
- **Listing:** https://glama.ai/mcp/servers/jyothiprajith1323/leafbaton (no submission needed). Claim with the button on that page; FAQ: https://glama.ai/mcp/faq
- **Eligibility:** public GitHub repository. Alpha and non-PyPI did not prevent listing.
- **Account:** GitHub sign-in; claiming is free. A personal repo needs no `glama.json`.
- **Current state:** appears unclaimed, no quality grade, and "does not currently have a deployable release on Glama". A Docker build and release can be configured in Glama's admin pages after claiming.
- **Review:** automated license, security and health checks; time UNVERIFIED.
- **Cost:** free. Optional paid boost ($49/month); not needed.
- **Evidence:** listing page returned 200 (a non-existent name returns 404).
- **Text** (if the description is editable after claiming): the "Short" text plus the status sentence.

### A2. punkpeye/awesome-mcp-servers (high, after A1)
- **Submit:** pull request, https://github.com/punkpeye/awesome-mcp-servers/blob/main/CONTRIBUTING.md
- **Eligibility:** public GitHub repo. **Requires a Glama listing**: CONTRIBUTING asks for a backlink (README badge or website), and the PR check looks for the score badge in the new line.
- **Account:** GitHub.
- **Review:** very uneven. 8,090 open PRs against 101 merged in the last 30 days; the 10 most recent merges mostly closed within hours. No promised time.
- **Cost:** free.
- **Evidence:** last push 2026-12-16; `check-glama.yml` workflow.
- **Text** (section "Knowledge & Memory", alphabetical):
  ```
  - [jyothiprajith1323/leafbaton](https://github.com/jyothiprajith1323/leafbaton) [![jyothiprajith1323/leafbaton MCP server](https://glama.ai/mcp/servers/jyothiprajith1323/leafbaton/badges/score.svg)](https://glama.ai/mcp/servers/jyothiprajith1323/leafbaton) 🐍 🏠 🍎 🪟 🐧 - Local-first shared project memory in Markdown so coding agents can hand off work, with locks and revision checks. No dependencies. Early alpha; install from GitHub.
  ```
  The OS marks reflect CI tests; real agents have only been run on Linux. Drop 🍎 🪟 if the list means "used with real clients".

### A3. mcpservers.org (also the only route into wong2/awesome-mcp-servers)
- **Submit:** https://mcpservers.org/submit
- **Eligibility:** repository, website or docs link. Registry name optional. No PyPI or maturity rule stated.
- **Account:** none stated (UNVERIFIED); contact email required.
- **Review:** free tier within 2 weeks; $39 premium within 24 hours.
- **Cost:** free is enough.
- **Evidence:** form live; wong2 README says it takes no PRs and points here (repo last push 2026-07-13).
- **Text:** Name `Leafbaton`; category `Memory`; description = "Short" text; leave "remote connections" unchecked.

### A4. TensorBlock/awesome-mcp-servers (medium-low)
- **Submit:** https://github.com/TensorBlock/awesome-mcp-servers/issues/new?template=add-mcp-server.yml (or a PR)
- **Eligibility:** project URL, category, description, install steps. No PyPI rule seen in the form.
- **Account:** GitHub. **Review:** automated triage, then maintainer; time UNVERIFIED. **Cost:** free.
- **Evidence:** last push 2026-12-20.
- **Text:** category `Knowledge Management & Memory`; "What can an agent do": "Read the current state of a project (objective, decisions, verification, blockers, next action), record progress, and hand off to another agent. Stored as local Markdown." Add the install command and status sentence.

### A5. LobeHub MCP Marketplace (low, UNVERIFIED)
- **Submit:** "Publish" on https://lobehub.com/mcp
- **Eligibility, review, cost:** UNVERIFIED. The publish instructions redirected to a sign-in page.
- **Account:** LobeHub account apparently required (email, Google, GitHub or Apple).
- **Evidence:** marketplace showed entries dated 2026-12-20.
- **Text:** "Short" text plus status sentence.

### A6. mcp.so (low: paid)
- **Submit:** https://mcp.so/submit
- **Eligibility:** public GitHub URL; description and install config are read from the README.
- **Account:** UNVERIFIED (page has a sign-in link).
- **Cost:** **$69** standard or **$99** boost, one-time. The page showed no free option.
- **Review:** paid listings publish immediately without review.
- **Evidence:** submit page live.
- **Text:** name `Leafbaton`, type "MCP server". Recommendation: skip for an alpha.

## B. Blocked for now

### B1. Official MCP Registry (highest value; blocked until PyPI or an MCPB release file)
- **Submit:** `mcp-publisher publish`; guide: https://github.com/modelcontextprotocol/registry/blob/main/docs/modelcontextprotocol-io/quickstart.mdx
- **Eligibility:** **a GitHub source install is not eligible.** The package must be on a supported registry (PyPI for us, with the `mcp-name` line, already in the README) or be an MCPB file attached to a GitHub release (URL containing "mcp", plus SHA-256). Alpha is fine: prerelease versions are supported.
- **Account:** GitHub login for the `io.github.jyothiprajith1323/` namespace; terms require age 18+.
- **Review:** no human pre-review described; moderation is after publication. **Cost:** free.
- **Status:** still labelled preview (data may be reset).
- **Evidence:** package-types and terms docs; last push 2026-12-19.
- **Text:** the existing `server.json` (description = "One line"). Steps are in `registry-submission.md`.
- **Downstream:** built for aggregators to ingest. PulseMCP says it will pick servers up from it when it resumes. That it also feeds https://github.com/mcp automatically rests on secondary sources: UNVERIFIED.

### B2. PulseMCP
- https://www.pulsemcp.com/submit says new submissions are **paused**, no reopening date. Publish to B1 and wait. No text needed.

### B3. awesome-claude-code (from 2027-01-03)
- **Submit:** https://github.com/hesreallyhim/awesome-claude-code/issues/new?template=recommend-resource.yml
- **Eligibility:** 14 days of active development since the first commit, or 100 stars. CONTRIBUTING calls Claude Code focus a guideline, but the issue form has a required box, "This resource is specific to Claude Code". Leafbaton is cross-agent: **skip unless you can honestly tick it** for the hooks integration.
- **Rules:** a **human** must submit through the web form (no `gh`, no PR, no agent); one resource at a time; no sales language, no emojis.
- **Account:** GitHub. **Cost:** free. **Review:** discretionary, no promise; 1,527 open submissions.
- **Evidence:** CONTRIBUTING and issue form; last push 2026-12-20.
- **Text:** category `Memory & Context Persistence`. "Local MCP server and Claude Code hooks that keep a project's state, decisions and next step in Markdown and supply it at session start. No dependencies or telemetry. Early alpha."

### B4. Anthropic plugin directory (Claude)
- **Submit:** https://claude.ai/directory/manage ; docs: https://claude.com/docs/plugins/submit
- **Eligibility:** needs a plugin bundle (`.claude-plugin/plugin.json`); none found in the repo. Local MCPB desktop extensions are no longer accepted, but a plugin bundle can include a local server. Check how that bundle would install Leafbaton without PyPI (UNVERIFIED).
- **Account:** paid Claude plan and GitHub push access. **Cost:** no listing fee stated.
- **Review:** automated validation and security scan, sometimes a reviewer; time not fixed.
- **Text:** "Short" text plus status sentence.

### B5. Product Hunt (after PyPI, per launch plan)
- **Submit:** https://www.producthunt.com ("Submit"); help: https://help.producthunt.com/posting/how-to-post-a-product
- **Eligibility:** live, usable product; no alpha or PyPI rule found. Waiting is our choice.
- **Account:** personal account; new accounts need posting access first.
- **Rules:** do not ask for upvotes (launch guide, seen via search only).
- **Review:** featuring is editorial. **Cost:** free (UNVERIFIED).
- **Text:** use `product-hunt.md`. Tagline: "Shared project memory for AI coding agents". Add the status sentence to the first comment.

## C. Communities

Post on different days and stay to answer. Write posts yourself; never ask for votes or stars.

### C1. Hacker News, Show HN
- **Submit:** https://news.ycombinator.com/submit ; rules: https://news.ycombinator.com/showhn.html and https://news.ycombinator.com/newsguidelines.html
- **Eligibility:** something people can try, that you built and can discuss. GitHub install qualifies. "If your work isn't ready for users to try out, please don't do a Show HN."
- **Rules:** no asking friends to upvote or comment; do not use HN primarily for promotion; **no generated text in posts**, so do not paste `show-hn.md` or this file as written.
- **Account:** HN. **Cost:** free. **Review:** none before posting; moderation after.
- **Title:** `Show HN: Leafbaton – Markdown project memory that coding agents hand off`
- **Points to put in your own words:** why you built it; one state per project; local, no dependencies, no telemetry; what is and is not verified; Basic Memory does more; ask where the handoff model breaks.

### C2. Obsidian Forum, Share & showcase
- **Submit:** https://forum.obsidian.md/c/share-showcase/9
- **Eligibility:** category covers "plugins, themes, CSS snippets, workflows, templates, and nifty hacks". Present it as a workflow, and say it is not an Obsidian plugin.
- **Account:** forum account. **Cost:** free. **Review:** none stated.
- **Rules:** FAQ bans spam; no specific self-promotion or AI rule found there (UNVERIFIED).
- **Evidence:** topics dated 2026-12-20.
- **Text:** Title "Workflow: handing a project between AI coding agents through Markdown in your vault". Body: the problem, the "Short" text, a note screenshot, "Not affiliated with Obsidian", status sentence.

### C3. Reddit (all rules UNVERIFIED)
Reddit's rules pages could not be read (bot page), and search found nothing subreddit-specific. **Read each sidebar and pinned post in a browser first; activity is also unverified.** Submit at `https://www.reddit.com/r/<name>/submit`. Account needed; free; moderator or AutoMod filtering possible. Disclose that you are the author.

Pick one first, in this order:

| Subreddit | Angle and text |
| --- | --- |
| r/mcp | "I built a local stdio MCP server for handing projects between coding agents." + "Short" + status sentence |
| r/ClaudeAI or r/ClaudeCode (existence UNVERIFIED) | "Carrying project state from one Claude Code session or agent to the next (open source, early alpha)." + hooks, what was tested |
| r/ObsidianMD | Same as C2; check whether AI or self-promo posts are restricted |
| r/Python | Stdlib-only design and concurrency handling; check the showcase format. Likely expects more than a link |
| r/SideProject, r/opensource | "Short" + status sentence |
| r/LocalLLaMA | Skip unless tested with a local model |

`reddit.md` is a usable base.

### C4. LinkedIn
- **Submit:** https://www.linkedin.com (own feed). Groups have their own rules and may treat software posts as self-promotion (LinkedIn help, seen via search).
- **Account:** personal. **Cost:** free. **Review:** none before posting. Feed policy details: UNVERIFIED.
- **Text:** `linkedin.md`, adding "Installs from GitHub."

### C5. PyCoder's Weekly
- **Submit:** https://pycoders.com/submissions ("Submit Your Link")
- **Eligibility:** Python projects and articles; inclusion not guaranteed. **Account:** UNVERIFIED. **Cost:** free (UNVERIFIED). **Review:** editorial, time UNVERIFIED.
- **Text:** "Leafbaton: standard-library-only MCP server giving coding agents shared project memory as Markdown (early alpha, MIT)."

### C6. DEV Community (after feedback)
- **Submit:** https://dev.to/new
- **Eligibility:** an article, not a listing. Account required; free; no pre-review stated.
- **Rules:** AI-assisted articles must be disclosed **and must not promote any business, program or course, including your own**. A write-up about Leafbaton should therefore be written by you, as a technical lesson. Guide: https://dev.to/guidelines-for-ai-assisted-articles-on-dev
- **Text:** title "What it takes for two coding agents to share memory safely"; outline in `devto.md`; tags `ai, mcp, opensource, python`.

### C7. Console.dev (optional)
- **Info:** https://console.dev/selection-criteria (features developer tools and betas; values self-service trial).
- **Submission route, account, cost, time: UNVERIFIED.** Find the contact on the site first.
- **Text:** "Short" + status sentence.

## Not recommended or closed

| Venue | Reason |
| --- | --- |
| Smithery | Proxy and managed identity shut down 31 October 2026; now part of Arcade. Publishing docs returned 404, so whether listings are accepted is UNVERIFIED |
| Docker MCP Registry (docker/mcp-registry) | Repository is archived |
| appcypher/awesome-mcp-servers | Archived (last push 2026-05-06) |
| wong2/awesome-mcp-servers (PR) | No PRs; use A3 |
| modelcontextprotocol/servers README | Now only reference servers; points to the Registry |
| Cline MCP Marketplace (https://github.com/cline/mcp-marketplace) | Requires a logo and a tested Cline install (Leafbaton has not been run with Cline) and weighs adoption; 4,616 open issues. Revisit later |
| Cursor Directory (https://cursor.directory/plugins/new) | UNVERIFIED: site blocked automated access. Leafbaton's Cursor setup has never been run; test first |
| mcpmarket.com | UNVERIFIED: submit page blocked automated access |
| Lobsters | Invitation only; users in their first 70 days may not submit self-promotion |
| Obsidian community plugins | Leafbaton is not a plugin |

## Do not say

"Works with Cursor, VS Code, Gemini CLI, OpenCode, Claude Desktop or Antigravity" (config only or unverified), "production ready", "`pip install leafbaton`", or anything that ranks it above Basic Memory.
