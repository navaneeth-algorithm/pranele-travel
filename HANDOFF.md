# Pranele / Kamra Tourism: project handoff

Last updated: 18 Dec 2026. Written so another AI agent (or a new developer) can pick up the work with full context. Read this first, then the "Open work" section, then the repo you are about to touch.

No passwords, API keys or tokens are in this file. The "Secrets" section says where they live.

---

## 1. What this project is

Pranele is a tourism software platform for Karnataka (and later India). It has three parts, each able to run on its own:

| Part | What it does | Status |
|---|---|---|
| **Hotel PMS** (Pranele, a fork of Kamra PMS) | Hotels, homestays and lodges manage rooms, bookings, rates, check-in, billing | Live for the first lodges (Kumbashi went live around 9 Dec 2026) |
| **Travel CRM** (Pranele CRM = Frappe CRM fork + `pranele_travel` app) | Tour operators/agencies capture enquiries, build quotes with margin, day-by-day itineraries, supplier booking requests, trip updates | MVP built and tested; running on Frappe Cloud as a test/live site; UI polish in progress |
| **Marketplace** | Travellers book rooms, experiences, transport, packages | Future, not started |

The 10 Dec 2026 strategy meeting (`Pranel_Complete_Meeting_and_Action_Plan.pdf` in the project files) chose the CRM as the next priority. The CRM must **not** be coupled to the PMS: separate site, separate server if possible.

## 2. People and tools

- **Hello (GitHub `navaneeth-algorithm`)**: the developer who owns this project and the repos. Reviews and merges every PR. Prefers short, plain-English updates.
- **Sri (Sri Ranjan Kalchar; sometimes written "Sai")**: business/product lead. Writes user stories in Zoho Sprints, reviews the UI, sends cost questions (often with AI-generated "Grok" estimates to verify). Owns getting the Meta-approved WhatsApp number.
- **Ashwin**: took part in the 10 Dec strategy meeting.
- **Zoho Sprints**: project "Pranele", epic "Experience CRM" (travel CRM). Stories #26 to #40 are Sri's originals; I53 to I56 were added for merged work; #57 is testing, #58 is the load test and cost report. Each finished story gets a test comment (what was tested, date, PR link) and is moved to Done.
- **Zoho WorkDrive**: the CRM deliverables (tutorial video, test videos, test sheets, cost PDF) are in a CRM folder inside Sri's Development team folder, linked from Sprints #57 and #58. The WorkDrive tool can only upload text files, so videos/PDF/XLSX are uploaded by Hello by hand.
- **Claude project "Kamra Tourism"**: shared files live in `/mnt/project-files/` (see section 9).

## 3. The three repositories

| Repo | What it is | Upstream | Main line (PRs target this) |
|---|---|---|---|
| [`navaneeth-algorithm/kamra-pms`](https://github.com/navaneeth-algorithm/kamra-pms) | Hotel PMS. Fork of open-source Kamra PMS (Frappe v16 app `kamra` + React/Vite/Tailwind frontend in `frontend/`, built into `kamra/public/frontend`). Rebranded to Pranele, app path changed from `/kamra` to `/pranele`. | `Kamra-PMS/kamra-pms` (Apache-2.0) | **`inbenne/redesign`** |
| [`navaneeth-algorithm/pranele-crm`](https://github.com/navaneeth-algorithm/pranele-crm) | Fork of Frappe CRM (Python `crm/` + Vue 3/frappe-ui `frontend/`). Small Pranele changes: Agency sidebar group, branding, labels, display fixes, colours. | `frappe/crm` (AGPL: licence question open with counsel) | **`pranele`** (default branch is upstream's `develop`; do not target it) |
| [`navaneeth-algorithm/pranele_travel`](https://github.com/navaneeth-algorithm/pranele_travel) | Frappe v16 app that adds the travel features on top of Frappe CRM without changing CRM code: trips, suppliers, rate contracts, packages, quotes, itineraries, booking requests, drivers/guides, traveller concerns, agency sign-up, dashboard, client web pages, Pranele branding. People see one app, "Pranele CRM". | none | **`main`** |

Useful docs inside the repos:
- `pranele_travel/README.md`: local setup; `docs/setup-crm-local.sh`, `docs/TESTING.md`, `docs/test-cases.xlsx`, `docs/load/`.
- `pranele-crm/AGENTS.md` and `crm/api/CONVENTIONS.md`: rules for whitelisted methods (pre-commit enforces them; never add lines to `crm/api/agent_api_baseline.txt`).
- `kamra-pms/AGENTS.md`, `docs/self-hosting.md`, `deploy/`, `RELEASING.md`.

## 4. Git workflow (standing rules)

1. **`inbenne/redesign` is the hotel PMS main line. Never commit directly to it. Never force-push it.** The same spirit applies to `pranele` (CRM) and `main` (travel).
2. **Every piece of work gets its own GitHub issue and a short-lived branch** cut from the main line (e.g. `feat/checkin-remove-guest`, `fix/connection-banner-overlay`). Open a PR that links the issue (`Closes #N`). **Hello reviews and merges.** Only merge yourself when Hello explicitly says "merge" for that PR.
3. **Upstream syncs** (Kamra PMS) go through their own branch `sync/upstream-YYYY-MM-DD`, are rebuilt and checked, then merged into `inbenne/redesign` by PR. Prefer syncing at **upstream release tags**, not raw `develop`, except urgent security fixes. Track upstream changes in `/mnt/project-files/upstream-sync-tracker.md`.
4. Conventional Commit titles (`feat:`, `fix:`, `chore:` …). One concern per PR, small diffs, before/after screenshots for UI changes.
5. When CRM and travel changes depend on each other (e.g. colours), open a PR in each repo and say "merge together" in both.
6. After merging, the live site needs a **Frappe Cloud deploy + migrate** (section 5).
7. Things to never commit: `RUNNING_LOCALLY.md`, `docker-compose.override.yaml`, `frappe_docker/` (Kamra local), `.env`, Redis dumps (`dump.rdb`, now in `.gitignore`).
8. Kamra frontend changes: run `npm run build` so `kamra/public/frontend` is refreshed, plus the check scripts (`dates:check`, `i18n:check`, `i18n:coverage`, `languages:check`, `money:check`, `bill:check`, `addup:check`, `offline:check`, `phone:check`, `csv:check`). `money:check` fails on Node 22.14 (rupiah decimals); a newer Node 22.x fixes it, and it is not an app bug.
9. `pranele_travel` desk CSS is a bundle (`public/css/pranele_desk.bundle.css`), so run `bench build --app pranele_travel` whenever it changes.

## 5. Deployments and environments

| Environment | What runs there | Notes |
|---|---|---|
| `pranele-crm.frappe.cloud` | Travel CRM (crm fork on `pranele` branch + `pranele_travel` on `main`), Frappe 16 | Frappe Cloud bench group. Deploy: dashboard → bench group → **Deploy / Update available** (include both apps) → then update the site (runs migrate). The AI agent cannot sign in to Frappe Cloud; Hello deploys. `pranele_travel/pyproject.toml` declares the Frappe 16 dependency Frappe Cloud needs. |
| `payana.frappe.cloud` (app at `/pranele`) | Hotel PMS (kamra-pms fork) | Strict lodge data isolation is a site config key `kamra_strict_property_scope = 1` (Frappe Cloud → Site → Site Config). |
| `app.pranele.com` | Hotel PMS for lodge owners | The "new Kamra version" banner is limited to system admins (PR 21). |
| `pranele-uat` | Hotel PMS UAT | Showed WebSocket drops / "unknown sid" polling errors; likely a reverse-proxy (socket.io pass-through) setup issue, not verified. |
| Local travel CRM | `~/projects/frappe-crm-local/frappe-bench` on Hello's Linux desktop, site `crm-test.localhost` (port 8000 or 8001) | Built by `pranele_travel/docs/setup-crm-local.sh`: MariaDB 11.8 (Docker, port 3307), Redis 7 (6380), Python 3.14 via uv, Node 24. After pulling: `bench build`, `bench --site crm-test.localhost migrate`, `clear-cache`. Login details are in the README. |
| Local hotel PMS | Docker `frappe_docker` dev containers (`kamra-dev`), backend `kamra.localhost:8000`, Vite frontend `localhost:5173` | See `RUNNING_LOCALLY.md` in the project files (not committed). Hello's machine is often low on disk; heavy builds may need Remote Control on that machine. |

Approved folders on Hello's computer: `/home/navaneethb/projects` and `/home/navaneethb/projects/kamra-tourism`. Load-test and WorkDrive copies are in `~/projects/pranele-travel-testing/for-workdrive/`.

## 6. Secrets: where they live (never copy them into files, PRs or chat)

- **AI keys** (Anthropic for Claude Sonnet, Sarvam): entered in the Flow AI settings on the CRM site. Each agency or the platform needs its own key; Frappe Cloud AI credits can't pay for Sarvam.
- **Frappe Cloud**: Hello's account; site config keys are in each site's Site Config tab.
- **WhatsApp**: direct Meta Cloud API (no Gupshup/Interakt/Twilio). Each hotel connects its own number. The Meta-approved CRM number is still pending from Sri.
- **Email**: outgoing email account configured per site in Frappe (Email Account).
- **Local dev logins**: in `pranele_travel/README.md` and the project's `RUNNING_LOCALLY.md`.
- In Nov 2026 a `.env` with a live Claude key was uploaded to the project; Hello was told to rotate it. Treat any uploaded `.env` as compromised and never re-use or quote it.

## 7. Decisions made (do not re-open without Hello)

**Hotel PMS redesign**
- Keep every existing screen; only regroup layouts and menus (nothing dropped). No timings/dates in plans.
- Stage 1 theme = **restrained Pranele Blue** (`#2563eb`, Tailwind blue scale). Blue only for main buttons, links and selected items; grey for everything else; green/amber/red only for status; module icons stay grey. Dark mode: links use light blue (`brand-700 = #60a5fa`, `brand-800 = #93c5fd`), buttons stay `#2563eb` with `dark:hover:bg-blue-700`. Stage 1 and Stage 2 (left navigation) are merged. Guest-facing pages also use Pranele Blue (PR 25).
- Roadmap stages: 1 theme → 2 app shell/left menu → 3 pages one at a time → 4 long pages split into tabs. The Future-plans doc holds rebrand, AI side panel, multi-property switcher.

**Travel CRM**
- One app for users: "Pranele CRM". Travel screens live inside the CRM sidebar, with an Agency group (Agencies, Agency applications, Travel settings).
- **Colour: Pranele Blue (`#2563eb`)**, the same blue as the hotel PMS, kept calm. This replaced an earlier Saffron choice on 18 Dec. Blue fills only the one main button (Create, Save, Send) and marks the open page and focused field.
- **Outline white text fields**: inputs, pickers and secondary buttons are white with a thin border, no grey fill; read-only fields stay light grey.
- Labels in **Title Case** (small words lower case). Fewer buttons: group Trip page actions under Itinerary ▾, Suppliers ▾, Send ▾ (Send is the main action, WhatsApp first).
- WhatsApp-first sources; Source sits under Email in Create Enquiry.
- Install the CRM on its **own server/site**, separate from the PMS; start with one friendly agency for a week.

**Hosting and cost**
- **Travel CRM: measured** (Dec 18, `crm-ai-cost/` PDF and artifact). One 4 vCPU / 16 GB bench held 100 agency sites; 200 busy users with 0 errors and p95 under 0.15 s; CPU (each site's background jobs) is the limit, not memory (6 to 8 GB used). Worker-pool cuts idle background CPU from about 1.1–1.6 vCPU to about 0.3. Hosting + Sarvam AI ≈ ₹110 to ₹298 per agency per month incl. GST. **E2E Networks is cheapest** (₹50–76/agency hosting, needs 4–8 h/month ops); a Frappe Cloud VM is ₹104; **Frappe Cloud Hosting Pro is easiest** (₹238/agency, fully managed). AI: Sarvam 105B ≈ ₹0.07/action, Claude Sonnet 5.5 ≈ ₹0.64/action (+≈₹520/agency/month). Sarvam needs guardrails (approval mode "Ask" for record-creating tools, duplicate-quote check) before production; Claude stays as fallback/premium. Sri's Grok estimate: right on 4 vCPU, ≈19% low on cost, wrong that memory is the limit.
- **Hotel PMS: estimated, not measured** (11 Dec, artifact "Compare hosting for Pranele hotels"). At 100 hotels, one shared site ≈ ₹264/hotel/month and one site per hotel ≈ ₹384, before GST, assuming 60 bookings and 90 AI chats per hotel. WhatsApp ≈ ₹1.21 per booking via Meta direct; AI ≈ ₹0.25/chat on Haiku, ₹0.18 Sarvam.

## 8. Open work (state on 18 Dec 2026)

Verified with `gh`/`git` on 18 Dec unless noted.

1. **CRM UI polish (in progress, thread "Polish Pranele CRM UI and remake video").** Plan: `/mnt/project-files/crm-ui-cleanup/plan.md`. Done: Pranele Blue + white outline fields (PRs below). Remaining, in order: Title Case menu names + group icons (Follow-Ups folded in) → outline fields in the side panel → breadcrumbs with the parent record and drop the "Open Trip Request" buttons → fewer buttons on Trip, Quote, Booking Request, Trip Request pages → check every page, update PRs with screenshots → **record a new tutorial video** (old one: `crm-demo/Pranele-Travel-CRM-tutorial.mp4`) → refresh the user guide screenshots.
2. **Colour PRs waiting for Hello to merge (merge together):** [pranele-crm #12](https://github.com/navaneeth-algorithm/pranele-crm/pull/12) (branch `claude/project-thread-3m40g1` → `pranele`) and [pranele_travel #113](https://github.com/navaneeth-algorithm/pranele_travel/pull/113) (→ `main`, closes issue #112). Both open. Then redeploy on Frappe Cloud.
3. **Kamra 2.8.7 upstream sync (blocked on review).** Branch `sync/upstream-2026-12-06` is **not merged** into `inbenne/redesign` (fork PR #20). Builds and 24 frontend checks pass; Python tests not run (no Frappe server where it was made). Advice was to merge after the Kumbashi launch, after a test booking on staging + `bench migrate`. Side effect: a 3-room online booking sends 3 confirmation emails. Upstream has newer develop-only changes; see the tracker. Note: on 18 Dec the GitHub API returned 403 for `kamra-pms` from the agent's environment (git still worked), so PR states there were checked through branches only; check whether the repo was renamed.
4. **CRM display glitches (needs Hello).** PRs CRM #11 and Travel #111 are merged (names instead of IDs, Users table, ₹0 won average). **Waiting on a Frappe Cloud redeploy + migrate**, which also puts the Pranele logo on the sign-in page (from travel #108). Then check the sign-in page, dashboard average, agency Users field, "Started from package".
5. **Travel CRM MVP (blocked on WhatsApp).** All non-WhatsApp MVP pieces are merged; 148 bench tests pass. Open: issue **#22** send documents by WhatsApp with delivery status, **#15** create leads from WhatsApp messages. Both need the Meta-approved number from Sri. Also open: issue #68 (Pranele app phase 1: sales and pricing in the CRM), issue #58 + draft PR #59 (older UI trial with Saffron; superseded by the current plan, close or rework). Before real launch: domain + SSL, outgoing email, AI key, daily off-server backups, scheduler on, first real agency.
6. **Possible hotel PMS 100-site load test.** The hotel cost figures are estimates. If Hello wants measured numbers like the CRM, repeat the CRM method (seed a multi-site bench, Locust at 100/200/300 users, vmstat/memory) with the kamra app. Scripts to adapt: `crm-ai-cost/scripts/`, `crm-load-test/`. Not started; ask first.
7. **Two test agencies still on the live CRM site.** Seeded for the AI cost tests (all named "AITEST": 2 agencies, 6 logins, suppliers, rates, packages, trip requests). Remove them when Hello says so; it is a delete on the live site, so ask first.
8. **Other loose ends:** Sarvam guardrails (approval mode + duplicate quote check) before making it the default model; AGPL licence check for hosting Frappe CRM for paying agencies; upstream bug: banquet quotation letterheads vanish in print/PDF in Kamra 2.8.7.

## 9. Project files map (`/mnt/project-files/`)

| Path | What |
|---|---|
| `Kamra UX Analysis.pdf`, `WhatsApp Image …jpeg`, `index.html` | Original UX review and wireframes for the PMS redesign |
| `plans/`, `stage1-fixes/`, `stage1-part2/`, `ux-fixes/`, `guest-blue/`, `list-actions/`, `connection-banner/` | PMS redesign work and screenshots |
| `upstream-sync-tracker.md` | Kamra upstream changes not yet in `inbenne/redesign` |
| `client-intake/` | Client data intake sheet and import order checklist for onboarding hotels |
| `worklog/Pranele-work-log.xlsx` | Work log built from shared sheets |
| `Pranel_Complete_Meeting_and_Action_Plan.pdf` | 10 Dec strategy meeting summary |
| `crm-review/` | Questions for Sri on the CRM stories; core-vs-travel split |
| `Pranele-Travel-CRM-user-guide.pdf`, `Pranele-Travel-CRM-test-cases.xlsx` | CRM user guide and test plan |
| `crm-e2e-test/` | E2E test run videos, results sheets, screenshots (before and after fixes) |
| `crm-demo/` | Tutorial video (to be remade after the UI polish) |
| `crm-load-test/`, `README.md`, `locustfile.py`, `k6-script.js` | CRM load test scripts and results (refuse hosts with "pranele.com"/"kamra"; quotes titled LOADTEST, delete after) |
| `crm-ai-cost/` | AI and server cost report PDF, AI test sheet, raw bench results and scripts |
| `crm-ui-cleanup/plan.md`, `crm-ui-colours/`, `crm-display-fixes/`, `pranele-one-app/` | CRM UI plan and screenshots |
| `handoff/HANDOFF.md` | This file |

Claude artifacts (private to Hello's account): CRM cost report `https://claude.ai/artifact/GZuQQsFJ1rD1zda9VrgPQN`, hotel hosting comparison `https://claude.ai/artifact/C1YnmQwVAMzo67jtKR8KC3`, CRM palette canvas `https://claude.ai/artifact/V6xH5HkJZ1krc7sgKYNMUw`, Frappe Cloud deploy guide `https://claude.ai/artifact/NMDtmaxd8WVdzq86SPi87e`.

## 10. How to carry on (checklist for the next agent)

1. Read this file, then `git fetch` all three repos and list open PRs/issues to see what changed since 18 Dec.
2. Ask Hello which open item to continue; default is item 1 (CRM UI polish), after PRs CRM #12 / Travel #113 are merged.
3. For each change: issue → branch from the main line → code → tests (`bench --site crm-test.localhost run-tests --app pranele_travel`, CRM `cd frontend && yarn test:run`, Kamra `npm run build` + checks) → screenshots before/after → PR linking the issue → wait for Hello to merge → remind about Frappe Cloud deploy + migrate.
4. Update Zoho Sprints: story per merged piece, test comment, move to Done. Put binary deliverables in the CRM WorkDrive folder (Hello uploads them).
5. Ask before anything you can't undo: live-site deletes, deploys, messages to Sri or anyone outside, merges.
6. Write plain-English updates for Hello and Sri: what changed for the user, how it was tested, what they need to do.
