<div align="center">

# AI Hotel Intelligence Platform

**A full-stack hotel management platform with analytics, demand forecasting and an AI copilot
built on the same data — engineered with production practices and verified end to end in CI.**

FastAPI · PostgreSQL · React + TypeScript · scikit-learn · Docker Compose · a tool-calling
language-model copilot

**Latest release: [`v2.1.0`](https://github.com/geortsam/AI_Hotel_Intelligence_Platform/releases/tag/v2.1.0)**
· V1 is tagged [`v1.0.0`](https://github.com/geortsam/AI_Hotel_Intelligence_Platform/releases/tag/v1.0.0)

[![CI](https://github.com/geortsam/AI_Hotel_Intelligence_Platform/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/geortsam/AI_Hotel_Intelligence_Platform/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.14.10-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.165.1-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-18.7-4169E1?logo=postgresql&logoColor=white)
![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-5.9-3178C6?logo=typescript&logoColor=white)
![Docker](https://img.shields.io/badge/Docker%20Compose-runtime--verified-2496ED?logo=docker&logoColor=white)
![Tests](https://img.shields.io/badge/tests-run%20in%20CI-success)
![API](https://img.shields.io/badge/API-73%20paths%20%C2%B7%20109%20operations-informational)

</div>

![The dashboard: occupancy, ADR, RevPAR and room revenue for one property over a chosen period](docs/screenshots/dashboard.png)

<div align="center"><sub>The overview screen. Every figure is computed server-side and labelled
with the window it covers; a period holding entries in more than one currency gets a banner
listing them instead of a sum, because the platform never converts between them.</sub></div>

## Highlights

What this repository demonstrates, with the evidence one click away.

- **A complete product, not a notebook.** A property-management core — hotels, rooms, guests,
  bookings, payments, reviews and a financial ledger — and the analytics layer that reads it, in
  one codebase: 31 application tables, 73 API paths / 109 operations in a typed FastAPI service,
  and a React + TypeScript front end covering every area. A front desk runs the day (arrivals,
  departures, in house), New booking takes a reservation from a priced choice of free rooms, and
  a rate calendar with occupancy-based suggestions sets what each night costs. See
  [Architecture](#architecture) and [docs/market-readiness.md](docs/market-readiness.md).
- **Business rules enforced by the database, not just the code.** A double booking cannot be
  stored: a PostgreSQL GiST exclusion constraint over half-open date ranges rejects any
  overlapping room allocation. Financial journals are append-only, and amounts in different
  currencies are never added together. See [the schema design](database/README.md#schema-design).
- **Security designed in from the start.** Argon2id password hashing; `HttpOnly` cookie sessions
  with refresh-token rotation and CSRF protection; self-service password reset by a single-use,
  short-lived emailed link whose request never reveals whether an account exists; a four-level
  role hierarchy scoped to each hotel, so every query is tenant-scoped; rate limits, request-size
  limits, `If-Match` optimistic concurrency and an append-only audit trail. See
  [docs/architecture.md](docs/architecture.md).
- **Machine learning with an honest boundary.** Demand models for the 7-, 14- and 28-day
  horizons are fitted offline with scikit-learn and served behind one authenticated,
  hotel-scoped endpoint. Each forecasts on the hotel's own scale: a hotel selling ten room nights
  a night is forecast about ten, where the original model said 166. The Docker build regenerates
  all three from the committed data and refuses to build an image unless 20 approved values
  match for each. Every served prediction is stored and later measured against what actually
  happened, and the [model report](docs/ml-scale-free-models.md) states plainly what the fix
  cost and what is **not** established.
- **A grounded, bounded language-model copilot.** It answers questions about a single hotel using
  seven read-only tools, and cites the hotel's own documents found by PostgreSQL full-text search;
  every citation is checked against what that request actually retrieved. Providers sit behind
  one interface (a local Ollama model, OpenRouter — a model offered at no cost by default — or
  the Anthropic API), the feature is off by default, and its retrieval is measured against a
  pinned baseline. See
  [docs/copilot-evaluation.md](docs/copilot-evaluation.md).
- **Verified, not only tested.** Every push runs linting, formatting and type checks; the backend
  suite in three shards against real PostgreSQL; the frontend suite with automated accessibility
  checks; the real Docker Compose stack, including a backup and a restore; a byte-for-byte image
  reproducibility check; CycloneDX SBOMs; a dependency vulnerability scan; a responsive-layout
  audit in a real browser; and a mutation gate that re-introduces more than a thousand deliberate
  bugs and requires a named test to catch every one. See
  [Continuous integration](#continuous-integration).
- **Documented like a team project.** Architecture and design records, a model card, dated
  decision records, deployment runbooks and a scripted walkthrough of every screen, all indexed
  in [docs/README.md](docs/README.md) and kept connected by an offline link checker.

## Project status

> **Current state: V1 complete and verified; V2 complete through Stage 7.14 and R2.4; every roadmap decision taken (implemented 59 / 71, resolved 71 / 71)**
>
> Every tracked item is either implemented or closed by a dated owner decision with its reason,
> and a closed item is never counted as built. This is an academic and professional portfolio
> project; it is **not** claimed to be production ready, and all demo data is synthetic.
>
> **What exists.** Eleven domains over a 31-table PostgreSQL 18.6 schema, reachable as
> **73 API paths / 109 operations**, of which **99 require authentication**; a four-level hotel
> role hierarchy beside a separate platform-administrator capability; a React front end of
> fifteen navigation areas; an append-only audit trail with verified archival; and a
> TLS-terminated Docker Compose deployment whose topology, backup/restore and image
> reproducibility are exercised on real containers by CI on every push.
>
> **The backend and frontend suites run in CI on every push.** Schema head is
> `0024_market_readiness` across 24 linear migrations.
>
> **Stage MR (2026-12-16)** reopened three closed decisions — R1.2 (password reset and email),
> R2.3 (the copilot's provider) and R5 (product reach) — and built what a hotel would look for
> first: a front desk, New booking, a rate calendar with suggestions, search, password reset and
> OpenRouter as a copilot provider. Check-in and no-show now wait for the arrival day, as
> check-out already waited for the departure day. The roadmap counts above are the 71 tracked items as closed;
> [docs/market-readiness.md](docs/market-readiness.md) records what changed and what is still out
> of scope.
>
> **Stage SF (2026-12-18)** fixed the demand models' failure on small hotels: until then, any
> hotel selling up to about forty room nights a night was forecast about 166 a week ahead. The
> three served models now forecast on each hotel's own scale. The fix cost accuracy on the two
> large hotels they were fitted on, and whether they are accurate for a real small hotel is not
> established; [docs/ml-scale-free-models.md](docs/ml-scale-free-models.md) records both.
>
> **Implemented is not the same as validated.** A transparent statistical baseline and three
> served scikit-learn demand models (7, 14 and 28 days) are implemented and tested. Their
> production accuracy, reliability and generalisation are **not** established, none is claimed
> to beat the baseline or to deliver business value, and there is no drift detection, alerting
> or retraining — [docs/ml-model-card.md](docs/ml-model-card.md) §15 carries those answers as
> data. No language model is called by CI, the shipped image calls none unless an operator
> switches the copilot on, and there are no embeddings, no vector database and no agent
> framework. [Known limitations](#known-limitations) is the honest list.

---

## Table of contents

1. [Highlights](#highlights)
2. [Project status](#project-status)
3. [Screenshots](#screenshots)
4. [Project description](#project-description)
5. [Objectives](#objectives)
6. [Architecture](#architecture)
7. [Technologies](#technologies)
8. [Project structure](#project-structure)
9. [Development stages](#development-stages)
10. [How to run](#how-to-run)
11. [First run](#first-run)
12. [Testing and quality checks](#testing-and-quality-checks)
13. [Environment variables](#environment-variables)
14. [What the intelligence layer is, and is not](#what-the-intelligence-layer-is-and-is-not)
15. [Known limitations](#known-limitations)
16. [Author and licence](#author-and-licence)

The rest of the documentation, with the status of each document, is indexed in
[docs/README.md](docs/README.md). To demonstrate the platform end to end, from a fresh clone to
every screen and the evidence behind it, follow the scripted
[demo walkthrough](docs/demo-walkthrough.md).

---

## Screenshots

Captured at 1440px in the light theme from the running application — the real front end, API and
PostgreSQL, no mock-ups — signed in as the seeded demo owner. The data is the **synthetic** demo
dataset from `scripts/seed_demo.py --reference-date today` (two properties, 2,483 bookings, 669
reviews and a populated ledger); every name and address is generated (`@example.com`).

### Bookings

![The bookings list: reference and channel, guest, stay, room, status, contracted total and when it was booked](docs/screenshots/bookings.png)

Every reservation at the property, latest arrival first, each with its channel and status. The
search and the status and date filters run on the server, so the total counts every match, not
only the page on screen.

### Availability

![The availability search beside its answer: eight rooms free across three room types for a one-night stay](docs/screenshots/availability.png)

What the property could sell for a given stay. The answer comes from the database, where a GiST
exclusion constraint makes an overlapping allocation impossible.

### Financials

![The revenue journal: per-category, per-currency totals over the selected period](docs/screenshots/financials.png)

Append-only revenue and expense journals: a posted line is corrected by posting another. Totals
are grouped by category **and currency**, with no overall figure, because currencies are never
added together.

### Forecasting and demand trend

![The forecasting screen: forecast horizon, training history and an occupancy forecast with its interval beside what is already on the books](docs/screenshots/forecasting.png)

The deterministic statistical layer: seasonal-naive forecasting with MAD-based intervals, demand
trend and anomaly detection. What is already booked is shown *beside* the forecast, never blended
into it.

### Reviews

![The reviews screen: rating distribution in five normalized bands and a per-channel breakdown](docs/screenshots/reviews.png)

Guest reviews from every channel, normalized so five-point and ten-point scores fall in comparable
bands. Ratings and review text are the guest's and are not editable here.

<details>
<summary><b>More screens</b> — guests, rooms, property, membership administration, platform catalogues</summary>

**Guests** — the people on file at a property, with their preferences and marketing consent.
A guest record belongs to one property; the same person at another property is a separate record.

![Guests](docs/screenshots/guests.png)

**Rooms** — physical rooms per type, with operational status kept distinct from availability.

![Rooms](docs/screenshots/rooms.png)

**Property** — the property record, its room types and their rates and amenities.

![Property](docs/screenshots/property.png)

**Administration** — your own account, and who may reach the selected property. Seeing the
member list needs the manager role; changing it needs owner.

![Administration](docs/screenshots/administration.png)

**Platform** — the catalogues every property shares, governed by a separate platform-admin
capability rather than by a hotel role.

![Platform](docs/screenshots/platform.png)

</details>

### Analytics

![Period reporting: occupancy, ADR and RevPAR over a chosen window, revenue and expense breakdowns, and the model's demand estimate](docs/screenshots/analytics.png)

Period reporting, and the only screen that asks the **trained** demand model anything: occupancy,
ADR and RevPAR over a chosen window, per-currency breakdowns, and one forecast fenced off in its
own panel, labelled *modelled estimate* and carrying `production_ready: false`. No confidence band
is drawn, because the served model is a point forecaster and a band would be invented.

---

## Project description

Hotels sit on data they rarely use: booking history nobody projects forward, reviews nobody reads
in aggregate, and ledgers looked at only at month end. This platform is the operational system
*and* the analytics layer on top of it — a property-management core (hotels, rooms, guests,
bookings, payments, reviews and a financial ledger) whose own tables feed KPIs, period reporting,
statistical forecasting, served demand models and a copilot that answers questions about them.

The engineering emphasis is on the parts usually skipped in ML portfolio projects: layer
separation, a real relational schema with constraints, object-scoped authorization,
migrations, a uniform error contract, a strict boundary between offline training and
online inference, and evidence behind every claim.

## Objectives

1. **Operational core** — manage hotels, rooms, bookings and reviews through a typed, versioned
   REST API backed by a properly constrained relational schema.
2. **Analytics on the same data** — KPIs, period reporting, forecasting, anomaly and trend
   detection, served demand models and a copilot, all reading the operational tables rather than
   a parallel dataset. Review sentiment, room-image classification and recommendations were
   planned at the start and deliberately not built; see
   [Further ML modules](#further-ml-modules--not-implemented).
3. **Honest ML** — every reported metric traceable to a real evaluation run; a missing model
   fails loudly instead of inventing a prediction.
4. **Production engineering practices** — environment-driven configuration, containerised
   deployment, migrations, tests and type checking from the first stage rather than retrofitted.
   The practices are production-grade; the deployment is not claimed to be production ready.
5. **Incremental delivery** — V1 in seven stages, then V2 as numbered stages and roadmap items,
   each verified before the next began.

## Architecture

### The deployed system

One host, four services, and exactly one of them published. Every arrow below is exercised on
real containers by CI on every push.

```mermaid
flowchart LR
    B("Browser")

    subgraph host["Docker Compose · single host"]
        direction LR
        N["<b>nginx</b><br/>terminates TLS<br/><i>the only published service</i>"]
        S["<b>React SPA</b><br/>static bundle<br/>route-level code splitting"]
        A["<b>FastAPI</b><br/>api → services → repositories"]
        M["<b>demand models</b><br/>7, 14 and 28 days, one each<br/>verified before load, loaded once"]
        D[("<b>PostgreSQL 18.6</b><br/>31 application tables<br/>constraints carry the rules")]
    end

    B -- "HTTPS" --> N
    N -- "serves /" --> S
    N -- "proxies /api" --> A
    A -- "SQL, always hotel-scoped" --> D
    A -- "loads + scores" --> M

    classDef edge fill:#0f766e,stroke:#0f766e,color:#ffffff
    classDef app fill:#1d4ed8,stroke:#1d4ed8,color:#ffffff
    classDef data fill:#4338ca,stroke:#4338ca,color:#ffffff
    classDef model fill:#b45309,stroke:#b45309,color:#ffffff
    classDef ext fill:#475569,stroke:#475569,color:#ffffff
    class N,S edge
    class A app
    class D data
    class M model
    class B ext
```

### Inside the backend

Calls travel one way. An endpoint knows HTTP but no business rules; a service knows the domain
but no SQL; a repository knows SQL but decides nothing. Each rule is asserted by the architecture
suite, not merely intended.

```mermaid
flowchart LR
    R["<b>api/</b><br/>HTTP, status codes<br/><i>issues no query</i>"]
    V["<b>services/</b><br/>domain rules<br/><i>owns the transaction</i>"]
    Q["<b>repositories/</b><br/>query construction<br/><i>never commits</i>"]
    O["<b>models/ + db/</b><br/>SQLAlchemy mapping<br/>request-scoped session"]

    R --> V --> Q --> O

    classDef l1 fill:#1d4ed8,stroke:#1d4ed8,color:#ffffff
    classDef l2 fill:#2563eb,stroke:#2563eb,color:#ffffff
    classDef l3 fill:#3b82f6,stroke:#3b82f6,color:#ffffff
    classDef l4 fill:#4338ca,stroke:#4338ca,color:#ffffff
    class R l1
    class V l2
    class Q l3
    class O l4
```

### The offline / online boundary

Training is offline and stays offline. What crosses into the running system is a **verified
artifact and the code that reads it** — never a pipeline that fits one.

```mermaid
flowchart LR
    subgraph off["ml/ · offline, never reached by a request"]
        DS["dataset<br/>6.1 · 6.2"] --> BT["backtest<br/>6.3"] --> AC["acceptance<br/>6.4<br/><i>metric-blind</i>"] --> FIT["fit once<br/>6.5"]
    end

    subgraph build["docker build · disposable stage"]
        REG["regenerate from the<br/>committed data<br/><b>20 approved values<br/>must match, per model</b>"]
    end

    subgraph on["API image · online"]
        ART["artifact.json<br/>+ model.pkl"] --> SRV["serving route<br/>6.6 · 6.7"] --> ROW[("demand_predictions<br/>6.8")]
        ROW --> RD["accuracy 6.9<br/>distribution 6.10<br/>read API 6.11"]
    end

    FIT --> REG --> ART

    classDef offline fill:#b45309,stroke:#b45309,color:#ffffff
    classDef gate fill:#be123c,stroke:#be123c,color:#ffffff
    classDef online fill:#1d4ed8,stroke:#1d4ed8,color:#ffffff
    classDef store fill:#4338ca,stroke:#4338ca,color:#ffffff
    class DS,BT,AC,FIT offline
    class REG gate
    class ART,SRV,RD online
    class ROW store
```

The backend imports only the offline package's *reading* half (`ml.artifact`, `ml.inference`,
deferred to load time so a runtime without it answers 503 instead of failing to start). The
pipelines that **fit** a model never cross that line; two tests assert exactly which modules do.
Full detail: **[docs/architecture.md](docs/architecture.md)**.

## Technologies

| Area | Choice | Role |
|---|---|---|
| Backend | Python 3.14, FastAPI, Uvicorn | Async HTTP API, OpenAPI generated from types |
| Validation | Pydantic v2, pydantic-settings | Request/response schemas, environment config |
| ORM | SQLAlchemy 2.1 | Data mapping across 20 model modules |
| Database | PostgreSQL 18.7 (the Compose stack; the pytest suite runs 18.6) | System of record. No SQLite fallback — the schema needs exclusion constraints, deferred triggers and generated columns |
| Migrations | Alembic | 24 linear revisions, head `0024_market_readiness` |
| Auth | argon2-cffi, PyJWT | Argon2id hashing, HS256 access tokens |
| Frontend | React 18, TypeScript 5.9, Vite 6 | Dashboard SPA, route-level code splitting |
| Intelligence (V1) | Python standard library | Deterministic statistical baseline — no NumPy or pandas on its path |
| Demand models (Stages 6.1–6.11, R2.4) | scikit-learn 1.9.1 | Offline-fitted artifacts for the 7-, 14- and 28-day horizons, packaged into the API image and served behind one hotel-scoped endpoint |
| Infrastructure | Docker, Docker Compose, nginx | Single-host stack; nginx terminates TLS and is the only published service |
| Quality | pytest, ruff, mypy, Vitest | Tests, linting, static types |

`requires-python = ">=3.12"` is the supported floor (ruff and mypy target `py312`); CI and the
API image run **3.14.10**. The offline `ml/` work and the API pin the same scikit-learn, `1.9.1`,
so the model is served by the library it was fitted with. The API image carries the regenerated
artifact and the thirteen `ml/` modules that read it, and **no dataset, notebook, test directory
or pipeline that fits a model** — CI asserts each against the built image.

## Project structure

Five areas at the top level, with one-way dependencies between them.

| Area | What lives there | Reaches |
|---|---|---|
| **`backend/`** | The FastAPI application and its Dockerfile | `database/`, and `ml/`'s reading half |
| **`frontend/`** | React + TypeScript SPA and its nginx production image | the API over HTTP, nothing else |
| **`database/`** | Alembic migrations — 24 linear revisions, head `0024_market_readiness` — and the init SQL | — |
| **`ml/`** | Offline dataset, backtest, acceptance, artifact. Records committed, payloads never | `app.ml.dataset` only — the Stage 6.1 contract |
| **`docs/`** | Architecture, roadmap, design records, model card, deployment runbooks. Start at [`docs/README.md`](docs/README.md) | — |

Each figure is the package's `.py` files, `__init__.py` included:

```
backend/app/
├── api/            39  HTTP layer: v1 routers, dependency wiring
├── services/       43  domain rules, transaction boundaries
├── schemas/        30  Pydantic request and response types
├── repositories/   28  query construction — no commits, ever
├── models/         22  SQLAlchemy ORM mapping
├── ml/             10  statistical layer, artifact store, serving,
│                       accuracy and distribution protocols
├── llm/            13  the provider boundary: providers, circuit breaker, registry
├── copilot/        16  the copilot's loop, tools, grounding and citations
├── knowledge/       2  document chunking for full-text search
├── jobs/            8  operator commands: retention, platform admin, scheduler
├── core/           10  config, errors, security, logging, rate limits, metrics
├── db/              3  engine and request-scoped session
├── middleware/      5  request id, security headers, body size cap, metrics
├── notifications/   2  outgoing email: console or SMTP, never raises into a request
└── main.py             app factory

tests/              backend/, integration/, evaluation/, ml/ and mutation/ (tests/README.md)
pyproject.toml      ruff · mypy · pytest · coverage
docker-compose.yml  db → migrate → api → frontend, each gated on the last
```

**Where to look first**, depending on what you came for:

| If you want to see… | Read |
|---|---|
| How a request becomes a row | [`docs/architecture.md`](docs/architecture.md) §2 and §4 |
| Why the schema is shaped this way | [`database/README.md`](database/README.md#schema-design), the schema's design and how it was built |
| What the model is, and is not | [`docs/ml-model-card.md`](docs/ml-model-card.md) |
| How the model reaches production | [`docs/ml-production-runtime.md`](docs/ml-production-runtime.md) |
| What was built, stage by stage | [`docs/development-roadmap.md`](docs/development-roadmap.md) |
| Every other document, and which are current | [`docs/README.md`](docs/README.md), the documentation index |

## Development stages

**V1 is complete**, and Stage 6 is V2 work delivered on top of it as stages rather than left in
the backlog. Every stage below was implemented, tested, verified and documented before the next
one began.

| Stage | Scope | Status |
|---|---|---|
| 1 | Foundation: structure, config, tooling, docs, `/health` | **done** |
| 2 | Database schema, models, migrations (2A–2C) | **done** |
| 3B.1–3B.9 | Domain API: hotels → ledger, over a frozen schema | **done** |
| 3B.10 | Analytics: KPIs, daily series, per-currency money | **done** |
| 3B.11 | Intelligence: forecasting, trend, anomalies, insights | **done** |
| 3B.12 | Cross-domain integration and backend hardening | **done** |
| 4.x | Authentication, membership authorization, platform administration, audit trail and retention, server-side pricing, availability | **done** |
| 5.1–5.16 | React front end: authentication, domain views, intelligence | **done** |
| 5.17–5.25 | Test-database safety, quality gates, CI pipeline, frontend performance | **done** |
| 5.26–5.38 | Production serving, Docker runtime, bootstrap, backup/restore, TLS, deployment robustness, image reproducibility | **done** |
| 6.1–6.11 | Demand model lifecycle: leakage-safe dataset, versioned training data, offline backtest, metric-blind acceptance, artifact, serving, packaging, prediction persistence, accuracy measurement, distribution observation, stored-prediction read API | **done** |
| 7.1–7.2 | V2 definition and the analytics reporting view: period KPIs, category breakdowns, activity charts, and the first interface to the served demand model | **done** |
| 7.3–7.4 | The frozen accuracy and distribution protocols exposed over HTTP, and made legible: forecast against actual, measured error per calibration segment, and the claim boundary on screen | **done** |
| 7.5–7.8 | The language-model boundary and a read-only copilot: a `ChatModel` protocol with provider adapters, a declared tool boundary, single-turn questions, and an evaluation harness over recorded exchanges | **done** |
| 7.9–7.10 | Hotel knowledge documents searched with PostgreSQL full-text search, and grounded answers whose every citation is checked against what that request retrieved | **done** |
| 7.11–7.13 | Copilot conversations (each caller's own, retention-bound), the deterministic attention list, and the copilot screen | **done** |
| 7.14 | Three **offline** demand models at 7, 14 and 28 days, each measured beside its own baseline; none is served | **done** |
| 7.15 | Vector retrieval (pgvector) — conditional, not triggered: it cannot be assessed without real hotel documents | not started — closed by the R2.3 decision (local Ollama only, no real documents) |
| R0, R1 | Sharded CI, hashed Python locks, a Docker Hub mirror for the Docker jobs, Dependabot configuration (active on `main` since the merge of 2026-11-28); `HttpOnly` cookie sessions with refresh rotation and CSRF, an audited platform-administrator command, request-size limits, 429 declared on every limited route, IANA time zones | **done** (the rest waits on decisions) |
| R2.4 | The 14- and 28-day models of Stage 7.14 served beside the 7-day model, one approved model per horizon, chosen on the Analytics screen; on-the-books held equal to the offline rule; accuracy per horizon ([docs/ml-serving.md §11](docs/ml-serving.md#11-three-horizons--r24)) | **done** |
| R2.2, R2.2b | Frozen hold-out evaluation of the 7-day model then served on the validation and test partitions it was never fitted on, and same-hotel controls for the cross-hotel experiment — both on the published hotel-booking dataset of the same two Portuguese hotels (2015–2017) it was trained on, not on the synthetic demo data; no generalisation to other hotels or production accuracy claimed — [docs/ml-frozen-holdout-evaluation.md](docs/ml-frozen-holdout-evaluation.md), [docs/ml-hotel-transfer-diagnostic.md](docs/ml-hotel-transfer-diagnostic.md) | **done** |
| R2.7–R2.10 | Copilot evaluation: a local Ollama provider, live-evaluation scoring, and the layered retrieval evaluation (Decision F, C.1–C.7) with its pinned baseline | **done** |
| R3.3, R4.2, R6.2 | `If-Match` on the global catalogues; an opt-in retention scheduler and audit archival; README counts computed by a test | **done** |
| UI-1–UI-10 | The UI redesign: design tokens, self-hosted Inter and Source Serif 4, shared form, data-table and status-rail styles, cards below 1024px, sticky side panels — [docs/ui-redesign.md](docs/ui-redesign.md) | **done** |
| UI-P | The UI polish pass (P1–P5): charts drawn at their measured width, the review table no longer clipped between 768 and 1279px, thousands grouped in breakdown amounts, the forecasting method stated with how it is computed; held by its own mutation stage | **done** |
| OB | The "Obsidian & bioluminescence" restyle, styling only: an obsidian canvas, smoked-glass panels with a solid fallback, recessed fields, a cyan primary that carries dark text (9.4:1) and figures in the system monospace face; every contrast pairing re-measured — [docs/ui-redesign.md](docs/ui-redesign.md) §7; its look replaced by TH's | **done** |
| TH | Light and dark themes: the system's preference until the user chooses with the switch in the header, a choice remembered while it differs, the theme applied before the first paint; solid panels, two-layer shadows and hovers that change colour, edge and shadow but never position; every text, boundary and chart contrast measured in both themes — [docs/ui-redesign.md](docs/ui-redesign.md) §8 | **done** |
| A1 | Frontend dev-toolchain advisories fixed, 6 → 0 | **done** |
| A2 | Dependency vulnerability scan: `npm audit` and pip-audit on every lock entry, its own workflow on every push since `7858c27`; PyJWT and certifi upgraded first | **done** |
| A3 | CycloneDX 1.6 SBOMs (Syft) of both builds of both images, schema-validated and checked against the locks, kept as CI artifacts | **done** |
| A4 | Automated accessibility checks (axe-core) on every route and state; the violations found were fixed | **done** |
| A5 | An internal `GET /metrics` (request counts and latencies), unreachable through nginx; nothing scrapes it and no alert is sent | **done** |
| A6 | Stale and contradictory documentation corrected, with regression tests | **done** |
| A7 | The dead placeholder-route scaffolding removed; the navigation-to-route guarantee is a test | **done** |
| A8 | The documentation index ([docs/README.md](docs/README.md)) and an offline link, anchor and reachability checker in CI | **done** |
| A9 | The CI responsive audit: UI-10's 51 checks in a pinned Playwright Chromium against the seeded stack, and, since the expenses-table clipping it reported was fixed on 2026-11-27, five table checks of the Analytics breakdown tables ([Known limitations](#known-defects-and-gaps)) | **done** |
| R6.1 | The six stage-snapshot documents consolidated into maintained documents ([docs/architecture.md](docs/architecture.md), [database/README.md](database/README.md), [docs/roadmap-v2.0-execution.md](docs/roadmap-v2.0-execution.md) §5); their old paths are redirects | **done** |
| R5 | Product reach: **decided** by the project owner, 2026-11-25 — Academic / Professional Portfolio. A scope decision, not a build: none of R5's features is built, and the pilot- and production-only items are deferred ([decision record](docs/roadmap-v2.0-execution.md#313-product-reach-r5)) | decided |
| MR | Market readiness: the front desk, New booking (a priced choice of free rooms, guest search or creation), **Book** from an availability answer, the rate calendar (`0024_market_readiness`) with occupancy-based suggestions and a Rates screen, guest and booking search, check-in and no-show held to the arrival day, password reset by emailed link (console or SMTP), OpenRouter as a third copilot provider, and screen text written for hotel staff rather than about the server; R1.2, R2.3 and R5 reopened — [docs/market-readiness.md](docs/market-readiness.md) | **done** |
| SF | Scale-free demand models: the three served models replaced by `_v2` successors that read each hotel's history relative to its own level, so a small hotel is forecast on its own scale (a flat history of five room nights a night: 5.04, where v1 said 165.83); less accurate than v1 on the two large hotels, level with repeating last week at 7 days, small-hotel accuracy not established; a thinning diagnostic as synthetic evidence — [docs/ml-scale-free-models.md](docs/ml-scale-free-models.md) | **done** |

Nothing remains open; the count is in
[docs/project-completion-audit.md](docs/project-completion-audit.md) §5 and
[docs/project-closure-audit.md](docs/project-closure-audit.md) §17.

**What the language-model side is, exactly.** The copilot (Stages 7.5–7.13) answers questions
about one hotel through seven read-only tools — `get_hotel_kpis`, `get_daily_series`,
`get_revenue_breakdown`, `get_demand_forecast`, `get_forecast_accuracy`,
`search_hotel_knowledge` and `get_hotel_priorities` — and cites the hotel's own documents, found
by PostgreSQL full-text search. It is off by default (`503 LLM_DISABLED`) and calls a model only
through the provider the operator configures: a local Ollama model, OpenRouter or the Anthropic
API. It takes
no autonomous action and changes no booking, payment, membership or catalogue row; its one
declared write is that `get_demand_forecast` records the prediction it serves, idempotently, so
the accuracy protocol can score it later.

What is **not** implemented, and not claimed anywhere in this repository: vector search or
embeddings (Stage 7.15 is conditional and untriggered), an agent or any autonomous multi-step
action, a copilot tool that writes business data, review sentiment, room-image classification,
guest recommendations, drift *detection*, retraining, serving more than one model for a horizon,
and the operational items under [Known limitations](#known-limitations). Detail and exit
criteria: **[docs/development-roadmap.md](docs/development-roadmap.md)**.

## How to run

### Backend (verified)

From the repository root:

```bash
python -m venv .venv
```

```bash
.venv/Scripts/python.exe -m pip install --require-hashes -r backend/requirements-dev-lock.txt
```

That is the hashed lock CI installs: every package, transitive ones included, at an exact version
and sha256, for Windows and Linux alike. After changing an `==` pin, regenerate the locks as
[docs/deployment/reproducibility.md](docs/deployment/reproducibility.md) §4 describes. On macOS
or Linux use `.venv/bin/python` throughout.

Copying the environment template is optional — every setting has a working default:

```bash
cp .env.example .env
```

Start the API:

```bash
.venv/Scripts/python.exe -m uvicorn app.main:app --app-dir backend --reload
```

| URL | What you get |
|---|---|
| http://localhost:8000/health | `{"status":"ok", ...}` |
| http://localhost:8000/health/db | `{"status":"ok","database":"reachable", ...}`, or 503 when it is not |
| http://localhost:8000/metrics | request counts and latencies in the Prometheus text format (A5); internal only, see [Security posture](#security-posture) |
| http://localhost:8000/docs | Swagger UI — 73 paths, 109 operations. Disabled when `ENVIRONMENT=production` |

### Frontend

```bash
cd frontend && npm ci && npm run dev
```

`npm ci` rather than `npm install`: `package-lock.json` is committed, and CI installs from it.

### Docker

`POSTGRES_PASSWORD` must be set in `.env`; Compose refuses to start without it. Set `SECRET_KEY`
too if you intend `ENVIRONMENT=production` — the API refuses to start in production without one.

**The stack terminates TLS, so it needs a certificate before it will start.** For local use,
one command:

```bash
mkdir -p certs && chmod 700 certs && openssl req -x509 -newkey rsa:2048 -nodes -keyout certs/privkey.pem -out certs/fullchain.pem -days 365 -subj "/CN=localhost" -addext "subjectAltName=DNS:localhost,IP:127.0.0.1" && chmod 600 certs/privkey.pem
```

```bash
docker compose up --build
```

The stack starts in a fixed order, each step gated on the previous one succeeding, so the schema
can never be behind the code that serves it:

```
db healthy  →  migrate exits 0  →  api healthy  →  frontend starts
```

Browse the application at **https://localhost:8443** — nginx terminates TLS, serves the SPA and
proxies `/api/` on the same origin, so no CORS is involved (http://localhost:8080 only redirects
there). **Only nginx is published**; the API and the database have no host ports. See
[docs/deployment/tls.md](docs/deployment/tls.md) for certificates and the trusted-proxy boundary,
and [docs/deployment/robustness.md](docs/deployment/robustness.md) for which operations are safe
against a running stack. This flow is exercised on every push: see
[Continuous integration](#continuous-integration).

## First run

A freshly migrated database is empty.

**The first hotel needs no manual step.** Register, sign in and create it through the API; the
creator becomes its `owner` in the same transaction:

```bash
POST /api/v1/auth/register  →  POST /api/v1/auth/login  →  POST /api/v1/hotels
```

**The first platform administrator has no API, by design.** The grant is a deliberate, audited
operator command (R1.3a) for a user who has already registered; `revoke` refuses to remove the
last one unless told to. Nothing creates an administrator because it noticed no rows. Read
[docs/deployment/first-run-bootstrap.md](docs/deployment/first-run-bootstrap.md) first:

```bash
docker compose run --rm api python -m app.jobs.platform_admin grant ops@example.com
```

**Demo data, optionally.** `scripts/seed_demo.py` fills a *new, empty, migrated* database with
deterministic, synthetic data for two fictional hotels and a demo owner account — a year of
history to four months of future bookings. It refuses any database that already holds a row:

```bash
.venv/Scripts/python.exe scripts/seed_demo.py --database-url <empty-migrated-db-url> --reference-date today
```

See [database/README.md](database/README.md#demo-data) for the options and how to refresh it
safely. The [demo walkthrough](docs/demo-walkthrough.md) puts these steps in order and continues
through every screen.

## Testing and quality checks

All run from the repository root:

```bash
.venv/Scripts/python.exe -m pytest -q
```

```bash
.venv/Scripts/python.exe -m ruff check .
```

```bash
.venv/Scripts/python.exe -m mypy backend/app
```

Coverage:

```bash
.venv/Scripts/python.exe -m pytest --cov --cov-report=term-missing
```

### PostgreSQL integration tests

The integration suite is **destructive** (`alembic downgrade base`, `TRUNCATE ... CASCADE`). It
runs only when `TEST_DATABASE_URL` is set, and only against a database that has proved it is
disposable; otherwise those tests skip and the rest of the suite needs no database. **Never point
it at the demo database, or at any database you would miss** — the guard refuses a target that
already holds application data. Get a safe one with the helper:

```bash
.venv/Scripts/python.exe scripts/testdb.py create my_scratch_test
.venv/Scripts/python.exe scripts/testdb.py check  my_scratch_test
.venv/Scripts/python.exe scripts/testdb.py drop   my_scratch_test
```

Then, with `TEST_DATABASE_URL` set to that database:

```bash
.venv/Scripts/python.exe -m pytest tests/integration
```

A target that is not disposable stops the suite before any SQL runs; see `tests/db_safety.py`
and the database README's [Testing](database/README.md#testing) section.

### Continuous integration

Every push and pull request to `main` runs six jobs in parallel on `ubuntu-latest`
(`.github/workflows/ci.yml`); `quality-gates` is split into three shards, so GitHub shows eight
job runs. The dependency vulnerability scan is its own workflow and runs on **every push to any
branch**.

| Job | What it runs |
|---|---|
| `quality-gates` | Ruff lint, Ruff format check, mypy, the Alembic chain against a disposable PostgreSQL 18.6, then the full pytest suite |
| `Frontend quality gates` | `npm ci`, the Vitest suite, both TypeScript projects, the production build |
| `Docker runtime verification` | builds both images, **runs the real Compose stack**, and **backs it up and restores it** |
| `Image reproducibility` | builds each image **twice with `--no-cache`** and requires every shipped file to be byte-identical; then catalogues both builds of each image with Syft 1.57.1 (checksum-verified) into a **CycloneDX 1.6 SBOM**, validates it against the schema, requires every locked backend package at its exact version and the pinned nginx, requires the two builds' SBOMs to list the same components, rejects any host path or credential in them, and keeps one SBOM per image as the `sbom-<run>-<attempt>` artifact ([`scripts/sbom_check.py`](scripts/sbom_check.py)) |
| `Mutation checks` | re-applies the 1255 deliberate breaks the V2 stage reports recorded, in a throwaway copy, and requires each to fail its named tests (`python -m tests.mutation`; see [tests/README.md](tests/README.md#mutation-checks)) |
| `Responsive audit` | builds and starts the Compose stack, seeds it with the synthetic demo data, and runs UI-10's **51 checks** (17 routes at 375, 768 and 1440px: no sideways scroll, no escaping element, exactly one `h1`) in the pinned Playwright image's Chromium; any failing check fails the run and is named. Five **table checks** fail it too: the Analytics breakdown tables at 375, 768, 1024, 1280 and 1440px must fit their cards from 768px, and on a phone may scroll only in a focusable region that the keyboard scrolls to the last column ([`frontend/e2e/`](frontend/e2e/)) |

| Workflow | Job | What it runs |
|---|---|---|
| `dependency-audit.yml` | `Dependency vulnerability scan` | `npm audit --omit=dev --audit-level=high` on the shipped frontend tree, and pip-audit 2.10.1 (hash-locked, its own venv) on every entry of both Python locks and the two tool locks. Any finding, or an advisory service still unreachable after 3 attempts, fails the run. Two known-vulnerable fixtures are audited first, so a scanner that reports nothing cannot pass ([`scripts/dependency_audit.py`](scripts/dependency_audit.py)) |

`Docker runtime verification` is the one worth knowing about. It starts the real stack in a
disposable Compose project and asserts, among other things:

- `migrate` exits 0 and leaves the schema at `0024_market_readiness`, a second upgrade is a no-op,
  and **a deliberately broken migration prevents the API from starting at all**;
- nginx serves the SPA, proxies `/api/v1/` to FastAPI, and still returns a real 404 for an
  unknown `/api/` path; no secret reaches a frontend container or served asset;
- the API container can be replaced while the **same** nginx keeps serving HTTPS
  ([robustness](docs/deployment/robustness.md));
- a `pg_dump` restored into a **separate** PostgreSQL instance matches the source byte for byte
  and serves the application ([backup and restore](docs/deployment/backup-restore.md)).

## Environment variables

Every variable is documented in [`.env.example`](.env.example). Configuration is read from the
environment only — never hard-coded — so one artifact runs in every environment.

| Variable | Default | Notes |
|---|---|---|
| `ENVIRONMENT` | `development` | `development`, `test`, `staging` or `production` |
| `DEBUG` | `false` | |
| `APP_NAME` | AI Hotel Intelligence Platform | Shown in the OpenAPI title |
| `API_V1_PREFIX` | `/api/v1` | Prefix of every versioned route |
| `LOG_LEVEL` | `INFO` | |
| `CORS_ORIGINS` | localhost:5173, localhost:3000 | Comma-separated |
| `DATABASE_URL` | *(empty)* | Empty: built from the `POSTGRES_*` settings for a direct local run |
| `SECRET_KEY` | *(empty)* | Signs authentication tokens; the API refuses to start in production without it |
| `LLM_ENABLED` | `false` | Switches the copilot on; reported to clients as `copilot_enabled` on `GET /api/v1/`. Off, no provider is ever called |
| `LLM_PROVIDER` | `ollama` | `ollama` (a local model on this machine), `openrouter` (OpenRouter's API; free models available) or `anthropic` (a paid API). Only the selected provider is called; there is no fallback between them |
| `LLM_MODEL` | *(provider default)* | Unset: `qwen3.5:4b` for `ollama`, `nvidia/nemotron-3.5-super-vl:free` for `openrouter`, `claude-sonnet-5` for `anthropic` |
| `LLM_THINKING` | `disabled` | `disabled` or `provider_default`; tool use with thinking on is not supported |
| `LLM_TIMEOUT_SECONDS` | `30` | Per-attempt deadline, at most 300; a cold local model may need more |
| `LLM_MAX_OUTPUT_TOKENS` | `1024` | Per-request output ceiling, 1 to 32000 |
| ***Anthropic or OpenRouter*** (`LLM_PROVIDER=anthropic` or `openrouter`) | | |
| `LLM_API_KEY` | *(empty)* | Required when `LLM_ENABLED=true` with `anthropic` or `openrouter` (the provider's own key): the API refuses to start without it. Not used by `ollama`. With `LLM_ENABLED=true`, a non-blank key requires `LLM_PROVIDER` to be set explicitly, or the API refuses to start. Never logged or returned |
| `LLM_BASE_URL` | *(empty)* | Anthropic only: an optional `https://` gateway; unset means `https://api.anthropic.com`. Refused beside an enabled `ollama` or `openrouter` |
| ***Ollama only*** (`LLM_PROVIDER=ollama`) | | No API key is needed or sent |
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434` | Must be http(s) on `127.0.0.1`, `localhost` or `[::1]`, checked when the copilot is enabled on `ollama`. No proxy is used and no redirect followed |
| `OLLAMA_NUM_CTX` | `16384` | Context window sent with every request, 4096 to 262144 |
| `OLLAMA_TEMPERATURE` | `0.0` | Sampling temperature, 0.0 to 2.0 |
| `OLLAMA_SEED` | `7151` | Sampling seed, 0 or more |
| ***Email*** (password-reset links) | | |
| `EMAIL_BACKEND` | `console` | `console` writes each message to the API's log (the link only outside production) instead of sending it; `smtp` sends through any SMTP server |
| `EMAIL_FROM` | AI Hotel Intelligence &lt;no-reply@localhost&gt; | The sender of every message |
| `SMTP_HOST` / `SMTP_PORT` | *(empty)* / `587` | Required with `smtp`: the API refuses to start without a host |
| `SMTP_USERNAME` / `SMTP_PASSWORD` | *(empty)* | Sent only when a username is set, and only after STARTTLS; never logged |
| `SMTP_STARTTLS` | `true` | Upgrade the connection before signing in, checking the server's certificate and host name. `false` is for a local relay: a username beside it is refused at start-up |
| `PUBLIC_APP_URL` | `http://localhost:5173` | Where a reset link points: the address people open the application at |
| `PASSWORD_RESET_TTL_MINUTES` | `30` | How long a reset link works, 5 to 1440 |
| `PASSWORD_RESET_COOLDOWN_SECONDS` | `180` | While an account's newest link still works and is younger than this, asking again sends nothing. 0 to 3600; 0 turns it off |

**Upgrading from before R2.7O:** the default provider is now `ollama`, so a configuration that
enables the copilot and sets `LLM_API_KEY` without `LLM_PROVIDER` is refused at start-up rather than silently switching
providers; set `LLM_PROVIDER` explicitly ([docs/v2-architecture.md](docs/v2-architecture.md)
§5.2, Amendment A14).

`.env` is git-ignored and `.env.example` holds no real secrets. In production, `/docs`, `/redoc`
and `/openapi.json` are disabled automatically.

## What the intelligence layer is, and is not

**V1 — what exists.** A deterministic statistical baseline, computed on request from the
operational tables, implemented in the Python standard library and carrying
`MODEL_VERSION = "1.0.0"`:

| Capability | Method |
|---|---|
| Occupancy and revenue forecasting | seasonal-naive day-of-week median, falling back to the window median where a weekday bucket is too thin |
| Prediction intervals | median absolute deviation, scaled by 1.4826 |
| Anomaly detection | modified z-score on the MAD (Iglewicz & Hoaglin, threshold 3.5) |
| Demand trend | split-window median comparison against an explicit relative threshold |
| Insights | deterministic templates over the figures above |

The same question always returns the same answer. The forecast method is reported per point
rather than hidden, and the trend response returns both window medians and the threshold, so its
classification can be recomputed by hand.

### The trained demand model — what Stages 6.1–6.11 built

A **second** layer, beside the one above rather than replacing it. It does not feed the V1
forecasting, trend or anomaly responses, and those are unchanged by its existence. Each stage
draws its own boundary:

| Stage | What exists |
|---|---|
| 6.1 | A leakage-safe demand dataset built from the operational tables: one row per hotel per date, every feature tied to an explicit prediction cutoff, chronological splits with no shuffle parameter |
| 6.2 | A versioned training dataset from a published CC BY 4.0 hotel-booking dataset, pinned to a commit and checksum-enforced on every run |
| 6.3 | A deterministic rolling-origin backtest of a seasonal-naive baseline and one `HistGradientBoostingRegressor` over 54 chronological origins, recorded in `metrics.json`. **No winner is declared** — the per-fold spread dwarfs the difference between the two |
| 6.4 | An acceptance protocol declared in code *before* the result and structurally unable to read any metric value: PASS on 13 of 13 criteria, every one about reproducibility and identity rather than accuracy |
| 6.5 | One fitted artifact — **generated, never committed**, and loaded only after its metadata and digest have been checked, because a pickle is arbitrary code on load |
| 6.6 | One authenticated, hotel-scoped, read-only serving route. Authorization resolves the hotel first; a missing or unverifiable artifact is an explicit `503`, never a fabricated number |
| 6.7 | The artifact regenerated inside a disposable Docker build stage and verified against 22 approved values before any image may be built from it, so the image carries the model and nothing that could fit one |
| 6.8 | Every served prediction persisted as a durable, attributable row — model identity, the nine inputs, a feature digest — inside the same transaction as the response it describes |
| 6.9 | A frozen, content-checksummed protocol measuring stored predictions against realised demand after a 28-day settlement lag. Computed and returned, never persisted |
| 6.10 | A frozen protocol summarising a hotel's stored model inputs and outputs over one window and comparing them against a baseline window. Summaries and differences only |
| 6.11 | One paginated, tenant-scoped `GET` letting a hotel's own members read that hotel's stored predictions, addressed by a public UUID and exposing no internal identifier |
| 7.3 | Two tenant-scoped `GET`s exposing the 6.9 and 6.10 protocols over HTTP, unchanged. Manager role for accuracy, membership for distribution; both drop the model digest and the per-prediction digests, and both carry the "no production accuracy established" statement in the payload |
| 7.4 | The first screen for any of it: actual occupancy beside the stored predictions as two never-blended series, measured error per calibration segment with no combined figure, the settlement lag and the "not established" caveat in the panel body. Nothing on it is computed in the browser |

**What none of that establishes.** Not production accuracy, not reliability, not generalisation
beyond the two hotels the numbers came from, not superiority over the statistical baseline, and not
business value. Stage 6.9 evaluates no threshold and ranks nothing; Stage 6.10 **detects nothing** —
no threshold, no verdict, no alert, no PSI, no KS, no Jensen-Shannon; nothing retrains anything; and
returning a number endorses none of it. The model card carries those answers as data rather than as
prose: [docs/ml-model-card.md](docs/ml-model-card.md) §15.

Until Stage SF the served model **could not distinguish hotels at or below roughly forty room
nights a night**: each of them received ≈165.83, as Stage 6.6 measured. Since Stage SF the served
models forecast on each hotel's own scale, and the limitations to know before reading a number are
different. On the two large hotels they were fitted on they are less accurate than the models they
replaced; at 7 days they are no better than repeating last week; they forecast somewhat high; and
their accuracy for a real small hotel is not established
([scale-free models](docs/ml-scale-free-models.md) §8).

Every ML document — training data, evaluation, validation, serving, runtime, persistence, accuracy,
drift observation and the read APIs — is listed in the [documentation index](docs/README.md);
start with the [model card](docs/ml-model-card.md).

### The copilot and the other V2 additions

**No language model is called by CI or by the shipped image.** The provider SDK lives in
`backend/requirements-llm.txt`, which neither CI nor the Docker image installs; the copilot is off
by default (`503 LLM_DISABLED`), and a repository-wide test asserts the SDK is imported in exactly
one module.

- **Provider boundary (Stages 7.5–7.8).** A `ChatModel` protocol with three adapters (the
  Anthropic API, a local Ollama model since R2.7O, and OpenRouter since Stage MR, over plain
  `urllib` with no proxy and no redirect followed), versioned checksummed prompts, six declared failure
  modes, the read-only tools, the single-turn `POST …/copilot/ask`, and an evaluation harness that
  replays recorded exchanges.
- **Knowledge documents and grounded answers (7.9–7.10).** Hotel documents are uploaded,
  versioned, withdrawn and searched with PostgreSQL full-text search, tenant-filtered in the query
  itself, with no embeddings. The model sees excerpts under request-scoped labels in a section
  marked untrusted, and any citation the request did not retrieve is replaced by "Not found in
  this hotel's documents." On an author-written set, full-text recall@5 is 0.6957 against a
  pgvector threshold of 0.90 declared beforehand
  ([knowledge documents](docs/knowledge-documents.md),
  [copilot evaluation](docs/copilot-evaluation.md) §8).
- **Layered retrieval evaluation (R2.10C).** Three layers, with their metrics and thresholds
  declared before anything was measured. On real PostgreSQL, `knowledge_retrieval_v2` (17
  documents, 57 signed-off queries) is pinned byte for byte in CI: Success@5 **23 of 45 (0.51;
  Wilson 95% 0.37 to 0.65)** against a 0.90 target that is reported, not gated; every
  shared-word query is found and no paraphrase or title-only query is; and **0 of 57** queries
  return another hotel's or an inactive document, which is a hard gate. A pinned snapshot lets
  the copilot evaluation run on real search. The corpus is invented, so this is regression
  evidence about the search as configured, not about real hotels
  ([decision record](docs/retrieval-evaluation-decision.md) §1.4).
- **Conversations and the copilot screen (7.11, 7.13).** A conversation belongs to one hotel and
  its creator (anyone else gets 404) and expires 30 days after it was last used. `/copilot` asks
  one-off questions (nothing stored) or holds a conversation; every answer is labelled generated
  and rendered as plain text, and its citations open the cited excerpt. The server offers the
  model only the tools the caller's role permits
  ([conversations](docs/copilot-conversations.md), [screen](docs/copilot-frontend.md)).
- **The attention list (7.12).** Ranks one hotel's upcoming days by the seasonal forecast, with
  the strongest anomalies and a moving trend, in fixed templates that never advise; no language
  model is involved ([attention list](docs/attention-list.md)).
- **Multi-horizon models (7.14, R2.4).** `demand_h7_v1`, `demand_h14_v1` and `demand_h28_v1`,
  each measured beside a same-weekday baseline under a frozen protocol. From R2.4 until Stage
  SF, `demand_h14_v1` and `demand_h28_v1` answered 14- and 28-day requests while
  `demand_baseline_v1` kept the 7-day horizon ([multi-horizon](docs/ml-multi-horizon.md),
  [serving §11](docs/ml-serving.md#11-three-horizons--r24)).
- **Scale-free models (SF).** `demand_baseline_v2`, `demand_h14_v2` and `demand_h28_v2` replaced
  the three served models. They read the same inputs, each divided by the row's own level, and
  forecast relative to one of them, so a forecast scales with the hotel. They were chosen after
  measuring, not pre-registered; they are less accurate than v1 on the two large hotels; and their
  only small-hotel evidence comes from thinned copies of the same two hotels
  ([scale-free models](docs/ml-scale-free-models.md),
  [serving §12](docs/ml-serving.md#12-scale-free-models--stage-sf)).
- **Frozen hold-out evaluation (R2.2, R2.2b).** The 7-day model then served, unrefitted, scored on the
  validation and test months it was never fitted on under a protocol committed first, plus a
  cross-hotel experiment with same-hotel controls. Same source, same two hotels: no
  generalisation is claimed ([hold-out](docs/ml-frozen-holdout-evaluation.md),
  [transfer diagnostic](docs/ml-hotel-transfer-diagnostic.md)).
- **Retention (Issue 4, H8, R4.2).** Copilot accounting records are kept 365 days and stored
  predictions 730 days, each then deleted by its own purge job; an opt-in scheduler
  (`docker-compose.scheduler.yml`) runs the purges and the verified audit archival daily
  ([retention scheduler](docs/deployment/retention-scheduler.md)).

### Further ML modules — NOT IMPLEMENTED

These modules were once planned for V2, and none of them exists. Each would be its own stage, with
its pipeline in `ml/pipelines/` and its artifacts and evaluation record in
`ml/models/<model_version>/`.

| Module | Input | Output |
|---|---|---|
| **Drift detection** | Stored predictions and features | A statistic, a threshold and an alert. Stage 6.10 observes distributions and deliberately decides nothing |
| **Retraining and model promotion** | A drift or accuracy signal | Retraining, and a decision to promote a new version to serving. Nothing selects between versions at a horizon |
| **Review sentiment** | Review text | Polarity plus an aspect breakdown (cleanliness, staff, location, value) |
| **Room-image classification** | Room photographs | Room type and feature tags |
| **Guest recommendations** | User and hotel history | Ranked suggestions for guests; needs guest accounts and cross-hotel data the platform does not have |
| **Agents** | Hotel documents and tools | Multi-step autonomy. The copilot is read-only: no autonomous action and no writing tool |

Rules these must follow, fixed now so they are not negotiated later:

- Training is offline and never imports the web layer; serving loads an artifact from disk.
- Predictions are persisted with the model version that produced them.
- A metric may only be quoted from a real evaluation run recorded in `metrics.json`.
- A missing artifact returns an explicit unavailable-model error — never a fabricated number.

## Known limitations

**The deployment's authority is CI, not a developer's machine.** Every push builds both images,
runs the four-service stack, migrates a real database, serves a prediction from the packaged
model, and backs the whole thing up and restores it — see
[Continuous integration](#continuous-integration).

### Security posture

Deliberate boundaries, recorded here rather than left to be discovered:

- **The browser's session is in `HttpOnly` cookies (R1.1)** set `Secure; SameSite=Strict`, so a
  cross-site-scripting flaw cannot carry the session away. Every state-changing request must echo
  the CSRF token; refresh tokens rotate, and a replayed one ends the session. The bearer login
  (`POST /auth/login`) remains for API clients. See
  [docs/architecture.md §7.1](docs/architecture.md#71-session-handling-and-its-limitation).
- **Registration is open, and creating a hotel makes you its owner** — the documented
  [first-run](#first-run) path, appropriate for a self-hosted deployment, not for a public
  multi-tenant service.
- **The two health probes and `GET /metrics` (A5) are unauthenticated** and return no business
  or personal data. nginx forwards only `/api/` and the API has no host port, which CI proves on
  the real stack. Nothing scrapes the metrics and no alert is sent, by an owner decision of
  2026-12-01 ([docs/roadmap-v2.0-execution.md §3.12](docs/roadmap-v2.0-execution.md)).

### Operational

What remains missing is operational rather than functional:

- **Backup and restore are runtime-verified, but not automated.** CI proves the
  [procedure](docs/deployment/backup-restore.md) on every push; scheduling, off-host storage,
  encryption and point-in-time recovery are not automated, and `docker compose down -v` still
  destroys the volume permanently.
- **TLS is runtime-verified, but certificates are not automated.** There is no ACME client; CI
  uses a *self-signed* certificate, and public exposure would also need a real certificate and
  hostname ([docs/deployment/tls.md](docs/deployment/tls.md)).
- **There is no zero-downtime deployment.** A recreated API container is picked up by the running
  nginx, but `/api` can answer 502 for up to ten seconds; there is no second instance
  ([docs/deployment/robustness.md](docs/deployment/robustness.md)).
- **The Python locks are regenerated by hand.** Every Python package the image and CI install is
  hash-pinned (R0.4) and CI fails if a pin and the locks disagree, but nothing regenerates them
  automatically ([docs/deployment/reproducibility.md](docs/deployment/reproducibility.md)).
- **Dependabot proposes pin updates; nothing applies them.** Configured in R0.4a, it became
  active when PR #1 was merged on 2026-11-28. Each proposal is reviewed and merged deliberately,
  and one that touches `pyproject.toml`, a lock file or `ci.yml` fails the retrieval-pin gate
  until it is re-measured and re-pinned (§12.6 of
  [the retrieval decision record](docs/retrieval-evaluation-decision.md)).
- **A second stack on one host needs its own subnet:** `COMPOSE_SUBNET`, `FRONTEND_IP` and
  `TRUSTED_PROXIES` move together.
- **No platform-administrator API**, by an owner decision of 2026-12-01 (R1.3b): an API would let
  a compromised administrator create more.

### Product scope

What a hotel system on the market usually has and this one does not (Stage MR,
[docs/market-readiness.md](docs/market-readiness.md#what-this-does-not-do)):

- no booking engine for guests, and no channel manager — OTA bookings are recorded with their
  source and channel reference, not exchanged with the channel;
- no payment processing — payments are recorded, not taken;
- no housekeeping board, folio or night audit, and no rate plans or restrictions (minimum stay,
  closed to arrival);
- email is sent once, with no queue, retry or bounce handling, and the console backend only
  writes it to the log;
- free models on OpenRouter can change or be withdrawn, and their providers may keep what is
  sent; no hosted model's answer quality has been measured.

### Known defects and gaps

The two items the R0.1 audit found here are both resolved.

- **The Analytics expenses-table clipping is fixed.** Until 2026-11-27 the "Ledger expenses"
  table was 525px wide inside a 482px container at 1440px. The tables now fit their cards from
  768px up, and five table checks in CI's responsive audit fail the run if this regresses
  ([`frontend/e2e/`](frontend/e2e/)).
- **The scripted demo walkthrough is [docs/demo-walkthrough.md](docs/demo-walkthrough.md).**
  It goes from a fresh clone to every screen on the synthetic demo data, then into the API
  documentation, the schema, the tests and the evaluation records.

The V1 intelligence layer remains a transparent statistical baseline. The trained demand model
sits beside it — served, but **not scientifically validated**, and shown on the Analytics page
with its limitations — as described under
[What the intelligence layer is, and is not](#what-the-intelligence-layer-is-and-is-not). Since
Stage SF it forecasts on each hotel's own scale. That cost accuracy on the two large hotels it was
fitted on, and its accuracy for a real small hotel is not established
([docs/ml-scale-free-models.md](docs/ml-scale-free-models.md) §8).

## Author and licence

Designed and built by [geortsam](https://github.com/geortsam) as an academic and professional
portfolio project.

Copyright © 2026 geortsam. All rights reserved. The source is published so that it can be read
and evaluated; no licence is granted to copy, modify or redistribute it.
