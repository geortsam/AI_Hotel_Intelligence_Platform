<div align="center">

# AI Hotel Intelligence Platform

**A full-stack hotel management platform with analytics, demand forecasting and an AI copilot
built on the same data — engineered with production practices and verified end to end in CI.**

FastAPI · PostgreSQL · React + TypeScript · scikit-learn · Docker Compose · a tool-calling
language-model copilot

**Latest release: [`v2.0.2`](https://github.com/geortsam/AI_Hotel_Intelligence_Platform/releases/tag/v2.0.2)**
· V1 is tagged [`v1.0.0`](https://github.com/geortsam/AI_Hotel_Intelligence_Platform/releases/tag/v1.0.0)

[![CI](https://github.com/geortsam/AI_Hotel_Intelligence_Platform/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/geortsam/AI_Hotel_Intelligence_Platform/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.14.10-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.165.1-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-18.7-4169E1?logo=postgresql&logoColor=white)
![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-5.9-3178C6?logo=typescript&logoColor=white)
![Docker](https://img.shields.io/badge/Docker%20Compose-runtime--verified-2496ED?logo=docker&logoColor=white)
![Tests](https://img.shields.io/badge/tests-run%20in%20CI-success)
![API](https://img.shields.io/badge/API-68%20paths%20%C2%B7%20104%20operations-informational)

</div>

![The dashboard: occupancy, ADR, RevPAR and room revenue for one property over a chosen period](docs/screenshots/dashboard.png)

<div align="center"><sub>The overview screen. Every figure is computed server-side and labelled
with the window it covers; a period holding entries in more than one currency gets a banner
listing them instead of a sum, because the platform never converts between them.</sub></div>

## Highlights

What this repository demonstrates, with the evidence one click away.

- **A complete product, not a notebook.** A property-management core — hotels, rooms, guests,
  bookings, payments, reviews and a financial ledger — and the analytics layer that reads it, in
  one codebase: 29 application tables, 68 API paths / 104 operations in a typed FastAPI service,
  and a React + TypeScript front end covering every area. See [Architecture](#architecture).
- **Business rules enforced by the database, not just the code.** A double booking cannot be
  stored: a PostgreSQL GiST exclusion constraint over half-open date ranges rejects any
  overlapping room allocation. Financial journals are append-only, and amounts in different
  currencies are never added together. See [the schema design](database/README.md#schema-design).
- **Security designed in from the start.** Argon2id password hashing; `HttpOnly` cookie sessions
  with refresh-token rotation and CSRF protection; a four-level role hierarchy scoped to each
  hotel, so every query is tenant-scoped; rate limits, request-size limits, `If-Match`
  optimistic concurrency and an append-only audit trail. See
  [docs/architecture.md](docs/architecture.md).
- **Machine learning with an honest boundary.** Demand models for the 7-, 14- and 28-day
  horizons are fitted offline with scikit-learn and served behind one authenticated,
  hotel-scoped endpoint. The Docker build regenerates the original model's artifact and refuses
  to build an image unless 22 approved values match. Every served prediction is stored and later
  measured against what actually happened, and the [model card](docs/ml-model-card.md) states
  plainly what is **not** established.
- **A grounded, bounded language-model copilot.** It answers questions about a single hotel using
  seven read-only tools, and cites the hotel's own documents found by PostgreSQL full-text search;
  every citation is checked against what that request actually retrieved. Providers sit behind
  one interface (a local Ollama model or the Anthropic API), the feature is off by default, and
  its retrieval is measured against a pinned baseline. See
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
> **What exists.** Eleven domains over a 29-table PostgreSQL 18.6 schema — hotels, room types,
> rooms, amenities, guests, bookings, payments, reviews, the financial ledger, analytics and
> intelligence, plus the stored demand predictions and the measurements taken over them, the
> copilot's accounting records, hotel knowledge documents and conversations, and the declared
> demand observation periods — reachable as **68 API paths / 104 operations**, of which
> **96 require authentication**. Authorization is a four-level hotel role hierarchy with a
> separate platform-administrator capability. There is a complete React front end of thirteen
> navigation areas, an append-only audit trail with verified archival, and a TLS-terminated
> Docker Compose deployment whose topology, backup/restore and image reproducibility are
> exercised on real containers by CI on every push.
>
> **The backend and frontend suites run in CI on every push.** Schema head is
> `0023_auth_sessions` across 23 linear migrations.
>
> **Two intelligence layers, deliberately kept apart.** The V1 layer is a transparent statistical
> baseline — seasonal-naive day-of-week median forecasting, MAD-based intervals and anomaly
> detection, and split-window trend detection, implemented in the Python standard library. Beside
> it, scikit-learn demand models fitted offline are packaged into the API image and **served**,
> one approved model for each of the 7-, 14- and 28-day horizons, with every served prediction
> persisted and readable over HTTP.
>
> **Implemented is not the same as scientifically validated, and this repository never conflates
> the two.** The served models are implemented and exercised by tests. Their production accuracy
> is **not** established, their reliability is **not** established, their generalisation is
> **not** established, and none is claimed to be better than the statistical baseline or to
> deliver business value. There is no drift detection, no threshold, no alerting and no
> retraining. A passing test proves software behaviour under a declared protocol, not predictive
> validity — [docs/ml-model-card.md](docs/ml-model-card.md) §15 carries those answers as data.
>
> **No language model is called by CI, and the shipped image calls none unless an operator
> switches the copilot on; there are no embeddings, no vector database and no agent framework in
> this repository.** Retrieval quality on real documents, the copilot's answer quality with a
> real model, and the offline models' production accuracy are **not** established, and no
> business value is claimed. The conditional Stage 7.15 (pgvector) has not been triggered.
> Nothing here is a placeholder pretending to be a feature —
> [docs/development-roadmap.md](docs/development-roadmap.md) separates what exists from what was
> left out, and [Known limitations](#known-limitations) is the honest list.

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

Captured at 1440px from the running application — the real React front end against the real
API against real PostgreSQL — after the UI redesign (UI-1 to UI-10) and the 2026-12-07
"Obsidian & bioluminescence" restyle (see [docs/ui-redesign.md](docs/ui-redesign.md) §7), signed
in as the seeded demo owner. The data is the
**synthetic** demo dataset from `scripts/seed_demo.py --reference-date today`: two properties,
2,483 bookings, 25 rooms, 2,181 guests, 669 reviews and a populated financial ledger. No
mock-ups, and nothing real: every name and address is generated (`@example.com`).

### Bookings

![The bookings list: reference, occupant, stay, room, status, contracted total and booking channel](docs/screenshots/bookings.png)

Arrivals, in-house stays and completed bookings, each with the channel it came from and its
current status. The page states plainly that its filters are client-side, because the API has no
server-side search to back them.

### Availability

![The availability search beside its answer: eight rooms free across three room types for a one-night stay](docs/screenshots/availability.png)

What the property could sell for a given stay. The answer comes from the database — a GiST
exclusion constraint over half-open date ranges is what makes an overlapping allocation
impossible — and the screen holds no state of its own.

### Financials

![The revenue journal: per-category, per-currency totals over the selected period](docs/screenshots/financials.png)

Revenue and expense journals, both append-only: a posted line is corrected by posting another,
never by editing or deleting one. Totals are grouped by category **and currency**, and no overall
figure is shown, because adding currencies together would not produce money.

### Forecasting and demand trend

![The forecasting screen: forecast horizon, training history and an occupancy forecast with its interval beside what is already on the books](docs/screenshots/forecasting.png)

The deterministic statistical layer: seasonal-naive day-of-week median forecasting with MAD-based
intervals, demand trend and anomaly detection. What is already booked is shown *beside* what the
method expects, never blended into it — and the screen says, in those words, that nothing on it is
generated text.

### Reviews

![The reviews screen: rating distribution in five normalized bands and a per-channel breakdown](docs/screenshots/reviews.png)

Guest reviews across every channel the property collects them from, normalized so a five-point and
a ten-point score fall in comparable bands. Ratings and review text are the guest's and are not
editable here.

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

Period reporting, and the only screen that asks the **trained** demand model anything. Occupancy,
ADR and RevPAR over a chosen window; revenue and expenses grouped by category and currency with no
total row, because adding currencies together would not produce money; and — fenced off in its own
panel, labelled *modelled estimate*, carrying the model's version and its own
`production_ready: false` — one forecast. No confidence band is drawn, because the served model is
a point forecaster and a band would be invented.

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
        D[("<b>PostgreSQL 18.6</b><br/>29 application tables<br/>constraints carry the rules")]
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
        REG["regenerate from the<br/>committed dataset<br/><b>22 approved values<br/>must match</b>"]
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

The backend imports the offline package's *reading* half — `ml.artifact` and `ml.inference`,
deferred to load time by `app.ml.artifact_store` — so the serving path can verify and score an
artifact. The pipelines that **fit** a model do not cross that line and are not copied into the
API image; two tests assert exactly which modules are.

Full detail, including the rules later stages must follow:
**[docs/architecture.md](docs/architecture.md)**.

## Technologies

| Area | Choice | Role |
|---|---|---|
| Backend | Python 3.14, FastAPI, Uvicorn | Async HTTP API, OpenAPI generated from types |
| Validation | Pydantic v2, pydantic-settings | Request/response schemas, environment config |
| ORM | SQLAlchemy 2.1 | Data mapping across 18 model modules |
| Database | PostgreSQL 18.7 (the Compose stack; the pytest suite runs 18.6) | System of record. No SQLite fallback — the schema needs exclusion constraints, deferred triggers and generated columns |
| Migrations | Alembic | 23 linear revisions, head `0023_auth_sessions` |
| Auth | argon2-cffi, PyJWT | Argon2id hashing, HS256 access tokens |
| Frontend | React 18, TypeScript 5.9, Vite 6 | Dashboard SPA, route-level code splitting |
| Intelligence (V1) | Python standard library | Deterministic statistical baseline — no NumPy or pandas on its path |
| Demand models (Stages 6.1–6.11, R2.4) | scikit-learn 1.9.1 | Offline-fitted artifacts for the 7-, 14- and 28-day horizons, packaged into the API image and served behind one hotel-scoped endpoint |
| Infrastructure | Docker, Docker Compose, nginx | Single-host stack; nginx terminates TLS and is the only published service |
| Quality | pytest, ruff, mypy, Vitest | Tests, linting, static types |

`pyproject.toml` declares `requires-python = ">=3.12"` as the supported floor, and ruff and mypy
target `py312` so the gates reject anything that would break it. What actually runs — in CI and
in the API image — is **3.14.10** (3.14.7 until 2026-12-06).

`ml/requirements-ml.txt` pins **scikit-learn** for the offline work in `ml/`, and since Stage
6.7 `backend/requirements.txt` pins the same version — `1.9.1` — so the model is served by the
library it was fitted with rather than a nearby one. The API image therefore carries scikit-learn,
thirteen `ml/` modules (the import closure of `ml.artifact` and `ml.inference`) and the regenerated
artifact; it carries **no dataset, no notebook, no manifest, no test directory and no pipeline that
fits a model**, and CI asserts each of those against the built image. No module under `backend/app`
imports scikit-learn directly: `app.ml.artifact_store` defers the `ml.artifact` import to load time
so that a runtime without it answers a served 503 rather than failing to start.

## Project structure

Five areas at the top level, with one-way dependencies between them.

| Area | What lives there | Reaches |
|---|---|---|
| **`backend/`** | The FastAPI application and its Dockerfile | `database/`, and `ml/`'s reading half |
| **`frontend/`** | React + TypeScript SPA and its nginx production image | the API over HTTP, nothing else |
| **`database/`** | Alembic migrations — 23 linear revisions, head `0023_auth_sessions` — and the init SQL | — |
| **`ml/`** | Offline dataset, backtest, acceptance, artifact. Records committed, payloads never | `app.ml.dataset` only — the Stage 6.1 contract |
| **`docs/`** | Architecture, roadmap, design records, model card, deployment runbooks. Start at [`docs/README.md`](docs/README.md) | — |

Each figure is the package's `.py` files, `__init__.py` included:

```
backend/app/
├── api/            38  HTTP layer: v1 routers, dependency wiring
├── services/       41  domain rules, transaction boundaries
├── schemas/        29  Pydantic request and response types
├── repositories/   26  query construction — no commits, ever
├── models/         20  SQLAlchemy ORM mapping
├── ml/             10  statistical layer, artifact store, serving,
│                       accuracy and distribution protocols
├── llm/            12  the provider boundary: providers, circuit breaker, registry
├── copilot/        16  the copilot's loop, tools, grounding and citations
├── knowledge/       2  document chunking for full-text search
├── jobs/            8  operator commands: retention, platform admin, scheduler
├── core/           10  config, errors, security, logging, rate limits, metrics
├── db/              3  engine and request-scoped session
├── middleware/      5  request id, security headers, body size cap, metrics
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
| R2.2, R2.2b | Frozen hold-out evaluation of the served model on the validation and test partitions it was never fitted on, and same-hotel controls for the cross-hotel experiment — both on the published hotel-booking dataset of the same two Portuguese hotels (2015–2017) it was trained on, not on the synthetic demo data; no generalisation to other hotels or production accuracy claimed — [docs/ml-frozen-holdout-evaluation.md](docs/ml-frozen-holdout-evaluation.md), [docs/ml-hotel-transfer-diagnostic.md](docs/ml-hotel-transfer-diagnostic.md) | **done** |
| R2.7–R2.10 | Copilot evaluation: a local Ollama provider, live-evaluation scoring, and the layered retrieval evaluation (Decision F, C.1–C.7) with its pinned baseline | **done** |
| R3.3, R4.2, R6.2 | `If-Match` on the global catalogues; an opt-in retention scheduler and audit archival; README counts computed by a test | **done** |
| UI-1–UI-10 | The UI redesign: design tokens, self-hosted Inter and Source Serif 4, shared form, data-table and status-rail styles, cards below 1024px, sticky side panels — [docs/ui-redesign.md](docs/ui-redesign.md) | **done** |
| UI-P | The UI polish pass (P1–P5): charts drawn at their measured width, the review table no longer clipped between 768 and 1279px, thousands grouped in breakdown amounts, the forecasting method stated with how it is computed; held by its own mutation stage | **done** |
| OB | The "Obsidian & bioluminescence" restyle, styling only: an obsidian canvas, smoked-glass panels with a solid fallback, recessed fields, a cyan primary that carries dark text (9.4:1) and figures in the system monospace face; every contrast pairing re-measured — [docs/ui-redesign.md](docs/ui-redesign.md) §7 | **done** |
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

Nothing remains open: every tracked item is either implemented or closed by an explicit, dated
owner decision with its reason, and a closed item is never counted as built. The count is in
[docs/project-completion-audit.md](docs/project-completion-audit.md) §5 and
[docs/project-closure-audit.md](docs/project-closure-audit.md) §17.

**What the language-model side is, exactly.** The copilot (Stages 7.5–7.13) answers questions
about one hotel through seven read-only tools — `get_hotel_kpis`, `get_daily_series`,
`get_revenue_breakdown`, `get_demand_forecast`, `get_forecast_accuracy`,
`search_hotel_knowledge` and `get_hotel_priorities` — and cites the hotel's own documents, found
by PostgreSQL full-text search. It is off by default (`503 LLM_DISABLED`) and calls a model only
through the provider the operator configures: a local Ollama model or the Anthropic API. It takes
no autonomous action and changes no booking, payment, membership or catalogue row; its one
declared write is that `get_demand_forecast` records the prediction it serves, idempotently, so
the accuracy protocol can score it later.

What is **not** implemented, and not claimed anywhere in this repository: vector search or
embeddings (Stage 7.15 is conditional and untriggered), an agent or any autonomous multi-step
action, a copilot tool that writes business data, review sentiment, room-image classification,
guest recommendations (Stage 7.12's attention list is manager-facing and deterministic), drift
*detection* (Stage 6.10 observes and decides nothing), retraining, serving more than one model
for a horizon,
and the operational items listed under [Known limitations](#known-limitations). See
[docs/development-roadmap.md](docs/development-roadmap.md) for the split.

Detail and exit criteria: **[docs/development-roadmap.md](docs/development-roadmap.md)**.

## How to run

### Backend (verified)

From the repository root:

```bash
python -m venv .venv
```

```bash
.venv/Scripts/python.exe -m pip install --require-hashes -r backend/requirements-dev-lock.txt
```

That is the hashed lock CI installs: every package, transitive ones included, at an exact
version and sha256, with platform markers so the same file serves Windows and Linux. The `==`
pins live in `backend/requirements.txt`, `backend/requirements-dev.txt` and
`ml/requirements-ml.txt`; after changing one, regenerate the locks as
[docs/deployment/reproducibility.md](docs/deployment/reproducibility.md) §4 describes.

On macOS or Linux use `.venv/bin/python` throughout.

Copying the environment template is optional in Stage 1 — every setting has a working default:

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
| http://localhost:8000/docs | Swagger UI — 68 paths, 104 operations. Disabled when `ENVIRONMENT=production` |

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

The stack starts in a fixed order, each step gated on the previous one succeeding:

```
db healthy  →  migrate exits 0  →  api healthy  →  frontend starts
```

`migrate` is a one-shot service running `alembic upgrade head`; the API does not start unless it
exits 0, so the schema can never be behind the code that serves it.

Browse the application at **https://localhost:8443** — nginx terminates TLS, serves the built SPA
and proxies `/api/` to the API on the same origin, so no second origin and no CORS are involved.
http://localhost:8080 exists only to redirect there. With a self-signed certificate the browser
will warn once; that is what self-signed means.

**Only nginx is published.** The API and the database have no host ports — reach them with
`docker compose exec` rather than over the network. See
[docs/deployment/tls.md](docs/deployment/tls.md) for certificates, renewal, the trusted-proxy
boundary and what this deliberately does not automate, and
[docs/deployment/robustness.md](docs/deployment/robustness.md) for which operations are safe
against a running stack — recreating the API, restarting it, running a second stack — and what
each healthcheck does and does not prove.

This flow is exercised on every push: see [Continuous integration](#continuous-integration).

## First run

A freshly migrated database is empty, and the two things a new installation needs come from
two different places.

**The first hotel needs no manual step.** Register, sign in, and create it through the API —
the creator receives the `owner` membership in the same transaction as the hotel row:

```bash
POST /api/v1/auth/register  →  POST /api/v1/auth/login  →  POST /api/v1/hotels
```

**The first platform administrator has no API, by design.** `platform_admins` governs the
catalogues every hotel shares, so the grant is a deliberate operator action rather than
something an endpoint hands out. It is made with an operator command (R1.3a), which records
the grant in the audit trail in the same transaction. It requires that the intended person
has already registered, and repeating it changes nothing:

```bash
docker compose run --rm api python -m app.jobs.platform_admin grant ops@example.com
```

`revoke` removes a grant the same way, and refuses to remove the last one unless told to.

An empty database is not authorization: nothing here creates an administrator because it
noticed no rows.

**Read [docs/deployment/first-run-bootstrap.md](docs/deployment/first-run-bootstrap.md) before
running the grant** — it covers the checks to make first, how to verify the result, secret
handling, what is and is not audited, and what to do if the wrong user was granted.

**Demo data, optionally.** `scripts/seed_demo.py` fills a *new, empty, migrated* database with
deterministic, synthetic data for two fictional hotels and a demo owner account. The data runs
from a year of history through the stays in house on the reference date, to four months of
future bookings. It refuses any database that already holds a row and never deletes anything.
The data is for looking at the screens, not evidence of anything:

```bash
.venv/Scripts/python.exe scripts/seed_demo.py --database-url <empty-migrated-db-url> --reference-date today
```

See [database/README.md](database/README.md#demo-data) for creating the database, the
`DEMO_OWNER_PASSWORD` variable, `--seed` and the other options, and how to refresh it safely.
The [demo walkthrough](docs/demo-walkthrough.md) puts these steps in order and continues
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

The integration suite is **destructive**: it runs `alembic downgrade base` and
`TRUNCATE ... RESTART IDENTITY CASCADE`. It runs only when `TEST_DATABASE_URL` is set, and
only against a database that has proved it is disposable. Without the variable those tests
skip as PENDING; the rest of the suite runs normally and needs no database.

**Never point `TEST_DATABASE_URL` at the demo database, or at any database you would miss.**
A `_test` suffix is not enough on its own — this project's CI container and its demo database
share the name `hotel_intelligence_test` — so the guard also reads the target and refuses one
that already holds application data.

Get a safe database with the helper, which creates it, marks it disposable, and will not drop
anything that has not cleared the guard:

```bash
.venv/Scripts/python.exe scripts/testdb.py create my_scratch_test
.venv/Scripts/python.exe scripts/testdb.py check  my_scratch_test
.venv/Scripts/python.exe scripts/testdb.py drop   my_scratch_test
```

Then, with `TEST_DATABASE_URL` set to that database:

```bash
.venv/Scripts/python.exe -m pytest tests/integration
```

If the target is not disposable the suite stops before any SQL runs and prints what it found,
what it refused to do, and how to proceed. See `tests/db_safety.py` and the database README's
[Testing](database/README.md#testing) section.

Tests live at the repository root and import `app` via `pythonpath = ["backend"]` in
`pyproject.toml`.

### Continuous integration

Every push to `main` and every pull request to `main` runs six jobs in parallel on
`ubuntu-latest` (`.github/workflows/ci.yml`). Six job definitions, that is: `quality-gates` is
split into three shards, so GitHub Actions shows eight job runs per workflow run.

The dependency vulnerability scan is a workflow of its own
(`.github/workflows/dependency-audit.yml`), and it runs on **every push to any branch** as well
as on pull requests to `main`. Until the A2 trigger correction it was a job inside `ci.yml`,
whose triggers are restricted to `main`, so a feature branch without a pull request was never
scanned.

| Job | What it runs |
|---|---|
| `quality-gates` | Ruff lint, Ruff format check, mypy, the Alembic chain against a disposable PostgreSQL 18.6, then the full pytest suite |
| `Frontend quality gates` | `npm ci`, the Vitest suite, both TypeScript projects, the production build |
| `Docker runtime verification` | builds both images, **runs the real Compose stack**, and **backs it up and restores it** |
| `Image reproducibility` | builds each image **twice with `--no-cache`** and requires every shipped file to be byte-identical; then catalogues both builds of each image with Syft 1.57.1 (checksum-verified) into a **CycloneDX 1.6 SBOM**, validates it against the schema, requires every locked backend package at its exact version and the pinned nginx, requires the two builds' SBOMs to list the same components, rejects any host path or credential in them, and keeps one SBOM per image as the `sbom-<run>-<attempt>` artifact ([`scripts/sbom_check.py`](scripts/sbom_check.py)) |
| `Mutation checks` | re-applies the 1131 deliberate breaks the V2 stage reports recorded, in a throwaway copy, and requires each to fail its named tests (`python -m tests.mutation`; see [tests/README.md](tests/README.md#mutation-checks)) |
| `Responsive audit` | builds and starts the Compose stack, seeds it with the synthetic demo data, and runs UI-10's **51 checks** (17 routes at 375, 768 and 1440px: no sideways scroll, no escaping element, exactly one `h1`) in the pinned Playwright image's Chromium; any failing check fails the run and is named. Five **table checks** fail it too: the Analytics breakdown tables at 375, 768, 1024, 1280 and 1440px must fit their cards from 768px, and on a phone may scroll only in a focusable region that the keyboard scrolls to the last column ([`frontend/e2e/`](frontend/e2e/)) |

| Workflow | Job | What it runs |
|---|---|---|
| `dependency-audit.yml` | `Dependency vulnerability scan` | `npm audit --omit=dev --audit-level=high` on the shipped frontend tree, and pip-audit 2.10.1 (hash-locked, its own venv) on every entry of both Python locks and the two tool locks. Any finding, or an advisory service still unreachable after 3 attempts, fails the run. Two known-vulnerable fixtures are audited first, so a scanner that reports nothing cannot pass ([`scripts/dependency_audit.py`](scripts/dependency_audit.py)) |

The third job is the one worth knowing about. It is not a lint of the YAML: it starts the
stack in a disposable, run-scoped Compose project and asserts, among other things, that
PostgreSQL reports 18.7, that `migrate` exits 0 and leaves the schema at `0015`, that the API
and frontend both become healthy, that nginx serves the SPA at `/`, `/bookings`, `/reviews`
and `/intelligence`, that `/api/v1/` is proxied through to FastAPI while an unknown `/api/`
path still returns a real 404 rather than the SPA, that `SECRET_KEY` and `POSTGRES_PASSWORD`
reach no frontend container or served asset, that a second `alembic upgrade head` is a no-op,
that the schema survives a stop/start, and that **a deliberately broken migration prevents the
API from starting at all**.

It then replaces the API container outright and requires the **same** nginx — same container,
same master pid, never restarted — to keep serving HTTPS and to reach the replacement, with TLS,
the forwarded-proto trust chain, every security header and the exposure boundary re-asserted
afterwards; see [docs/deployment/robustness.md](docs/deployment/robustness.md). Finally it seeds
data through the real API, takes a `pg_dump`, restores it into a **separate** PostgreSQL 18.7
instance, and requires the restored database to match the source byte for byte and to serve the
application — see [docs/deployment/backup-restore.md](docs/deployment/backup-restore.md).
Everything is torn down afterwards, volumes included.

That is why the deployment files in this repository are no longer described as unverified.

## Environment variables

Every variable is documented in [`.env.example`](.env.example). Configuration is read from the
environment only — never hard-coded — so one artifact runs in every environment.

| Variable | Default | Notes |
|---|---|---|
| `ENVIRONMENT` | `development` | `development`, `test`, `staging` or `production` |
| `DEBUG` | `false` | |
| `APP_NAME` | AI Hotel Intelligence Platform | Shown in the OpenAPI title |
| `API_V1_PREFIX` | `/api/v1` | Reserved for Stage 2 |
| `LOG_LEVEL` | `INFO` | |
| `CORS_ORIGINS` | localhost:5173, localhost:3000 | Comma-separated |
| `DATABASE_URL` | *(empty)* | Declared; unused until Stage 2 |
| `SECRET_KEY` | *(empty)* | Declared; unused until authentication exists |
| `LLM_ENABLED` | `false` | Switches the copilot on; reported to clients as `copilot_enabled` on `GET /api/v1/`. Off, no provider is ever called |
| `LLM_PROVIDER` | `ollama` | `ollama` (a local model on this machine) or `anthropic` (a paid API). Only the selected provider is called; there is no fallback between them |
| `LLM_MODEL` | *(provider default)* | Unset: `qwen3.5:4b` for `ollama`, `claude-sonnet-5` for `anthropic` |
| `LLM_THINKING` | `disabled` | `disabled` or `provider_default`; tool use with thinking on is not supported |
| `LLM_TIMEOUT_SECONDS` | `30` | Per-attempt deadline, at most 300; a cold local model may need more |
| `LLM_MAX_OUTPUT_TOKENS` | `1024` | Per-request output ceiling, 1 to 32000 |
| ***Anthropic only*** (`LLM_PROVIDER=anthropic`) | | |
| `LLM_API_KEY` | *(empty)* | Required when `LLM_ENABLED=true` with `anthropic`: the API refuses to start without it. Not used by `ollama`. With `LLM_ENABLED=true`, a non-blank key requires `LLM_PROVIDER` to be set explicitly, or the API refuses to start. Never logged or returned |
| `LLM_BASE_URL` | *(empty)* | Optional `https://` gateway; unset means `https://api.anthropic.com`. Refused beside an enabled `ollama` |
| ***Ollama only*** (`LLM_PROVIDER=ollama`) | | No API key is needed or sent |
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434` | Must be http(s) on `127.0.0.1`, `localhost` or `[::1]`, checked when the copilot is enabled on `ollama`. No proxy is used and no redirect followed |
| `OLLAMA_NUM_CTX` | `16384` | Context window sent with every request, 4096 to 262144 |
| `OLLAMA_TEMPERATURE` | `0.0` | Sampling temperature, 0.0 to 2.0 |
| `OLLAMA_SEED` | `7151` | Sampling seed, 0 or more |

**Upgrading from before R2.7O:** `LLM_ENABLED=true` with `LLM_API_KEY` used to mean the paid
provider; the default is now `ollama`, which ignores the key. So that the old configuration
cannot silently switch providers, the API refuses to start (R2.7V) when the copilot is enabled,
`LLM_API_KEY` is non-blank and `LLM_PROVIDER` is not set -- in the environment or `.env`. Set
`LLM_PROVIDER=anthropic` to keep the paid provider, or `LLM_PROVIDER=ollama` to use the local
model and leave the key unused. See [docs/v2-architecture.md](docs/v2-architecture.md) §5.2,
Amendment A14.

`.env` is git-ignored. `.env.example` contains no real secrets and never should.

In production, `/docs`, `/redoc` and `/openapi.json` are disabled automatically.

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

The measured limitation to know before reading any number: the model **cannot distinguish hotels at
or below roughly forty room nights a night** — each of them receives ≈165.83 — measured in Stage 6.6
and unchanged since.

See [docs/ml-training-data.md](docs/ml-training-data.md),
[docs/ml-model-evaluation.md](docs/ml-model-evaluation.md),
[docs/ml-model-validation.md](docs/ml-model-validation.md),
[docs/ml-model-card.md](docs/ml-model-card.md), [docs/ml-serving.md](docs/ml-serving.md),
[docs/ml-production-runtime.md](docs/ml-production-runtime.md),
[docs/ml-prediction-persistence-design.md](docs/ml-prediction-persistence-design.md),
[docs/ml-accuracy-measurement.md](docs/ml-accuracy-measurement.md),
[docs/ml-drift-observation.md](docs/ml-drift-observation.md),
[docs/ml-prediction-read-api.md](docs/ml-prediction-read-api.md) and
[docs/ml-forecast-performance-api.md](docs/ml-forecast-performance-api.md).

**No language model is called by CI or by the shipped image.** Stage 7.5 added the seam:
`app/llm/` holds a `ChatModel` protocol, one provider adapter (R2.7O added a second, for a local
Ollama model), versioned checksummed prompts,
the six declared failure modes and four test doubles. Stage 7.6 added five read-only copilot
tools over existing services, Stage 7.7 the single-turn `POST …/copilot/ask`, and Stage 7.8 an
evaluation harness that replays recorded exchanges. The provider SDK lives in
`backend/requirements-llm.txt`, which neither CI nor the Docker image installs; `llm_enabled` is
false by default, and the endpoint then answers `503 LLM_DISABLED`; a repository-wide test
asserts the SDK is imported in exactly one module.

**Hotel knowledge documents (Stage 7.9)** are uploaded, versioned, withdrawn and searched with
PostgreSQL full-text search — the tenant filter in the query itself, no embeddings, no vector
column, no new datastore. See [docs/knowledge-documents.md](docs/knowledge-documents.md).

**Grounded document answers (Stage 7.10).** A sixth copilot tool, `search_hotel_knowledge`,
searches the hotel's own active documents. The model sees excerpts under request-scoped source
labels (`[S1]`), never identifiers, inside a section marked as untrusted; the answer carries
`citations` with the real chunk and document ids, and any citation that request did not retrieve
-- or a search followed by an uncited answer -- is replaced by "Not found in this hotel's
documents." The copilot renders `copilot_answer@v2`. Measured on an author-written set, full-text
recall@5 is 0.6957 against a pgvector threshold of 0.90 declared beforehand: a signal that
paraphrased queries miss, not evidence about real documents. See
[docs/copilot-evaluation.md](docs/copilot-evaluation.md) §8.

**Layered retrieval evaluation (R2.10C).** The copilot evaluation's searches are answered by a
word-overlap stand-in, so its document results said nothing about production search. A decision
record declared three layers, their metrics and their thresholds before anything was measured,
and each is now built. **Real PostgreSQL (C.4):** `knowledge_retrieval_v2` -- 17 documents and
57 queries, 45 answerable and 12 with no answer, 11 of them queries a model actually sent,
reviewed and signed off before measurement -- runs through the real upload and search routes in
CI and is pinned byte for byte with a fingerprint of the database configuration, so any changed
result fails CI. Measured: Success@5 **23 of 45 (0.51; Wilson 95% 0.37 to 0.65)** against a
0.90 target that is reported, not gated; all 17 shared-word queries are found, **no paraphrase
or title-only query is** (0 of 10 and 0 of 5, each returning nothing), multi-idea queries 1 of
6; and 0 of 57 queries return another hotel's or an inactive document, which is a hard gate.
**A snapshot (C.5):** real search's results for every search the copilot evaluation makes,
pinned by checksum and held equal to live search in CI; the evaluation can run on it instead
of the stand-in. **Side by side (C.6):** an opt-in block judges a run's retrieval twice by the
same rule; on the six recorded model runs it fails 1 of 10 cases with the stand-in and 4 of 10
with real search. The corpus and most queries are invented, so this is regression evidence
about the search as configured, not about real hotels, and it neither triggers nor rules out
Stage 7.15. See [docs/retrieval-evaluation-decision.md](docs/retrieval-evaluation-decision.md)
§1.4.

**Conversations (Stage 7.11).** `…/copilot/conversations` holds multi-turn conversations: start,
list, read, continue, delete. Each belongs to one hotel and its creator -- anyone else gets 404 --
and expires, turns included, 30 days after it was last used: unreachable at once (enforced in
every query), then physically deleted by the next purge -- its hotel's next start or continuation,
or `python -m app.jobs.purge_conversations`, which the opt-in retention scheduler runs daily
(or an operator does). The model is shown at most 6 earlier turns / 12,000 characters as context; figures
and citations must still come from the current turn's own lookups. Question and answer text is
stored only there -- never in the audit trail or the accounting record. See
[docs/copilot-conversations.md](docs/copilot-conversations.md).

**Accounting retention (Issue 4).** Each copilot question's content-free accounting record
(`llm_invocations`) is kept 365 days (`LLM_INVOCATION_RETENTION_DAYS`) and then physically
deleted by `python -m app.jobs.purge_llm_invocations`, which the opt-in retention scheduler
runs daily (or an operator does). The database still refuses every UPDATE,
and every DELETE except of a record older than the period the purge declares. See
[docs/copilot-accounting-retention.md](docs/copilot-accounting-retention.md).

**Prediction retention (Issue H8).** A stored demand prediction is kept while its target date is
within 730 days (`DEMAND_PREDICTION_RETENTION_DAYS`) of its hotel's today, and is then physically
deleted by `python -m app.jobs.purge_demand_predictions`, which the opt-in retention scheduler
runs daily (or an operator does). A window older than that reads as empty in the prediction, accuracy, drift and
performance endpoints. Deleting a hotel removes its predictions in the same transaction; if
anything else still blocks the delete, nothing is removed. See
[docs/ml-prediction-retention.md](docs/ml-prediction-retention.md).

**Retention scheduler (R4.2), opt-in.** `python -m app.jobs.scheduler` runs the audit archival
(`python -m app.jobs.archive_audit_events`, which copies and verifies and never deletes) and the
three purges every 24 hours. Each failure is reported, and the next cycle tries again.
`docker compose -f docker-compose.yml -f docker-compose.scheduler.yml up -d` adds it as a
service. Without that file the stack is unchanged, and `--once` runs one cycle for cron. See
[docs/deployment/retention-scheduler.md](docs/deployment/retention-scheduler.md).

**The attention list (Stage 7.12).** `…/intelligence/priorities` ranks one hotel's upcoming days by
the seasonal forecast and lists the busiest three, the strongest anomalies the window saw and a
moving demand trend -- each item with its figures, their source, a comparison and a limitation,
in fixed templates that never advise. No language model is involved; the copilot reads the same
list through a seventh tool. How the day ranking compares with a last-week baseline is measured
offline and reported side by side, without a winner. See [docs/attention-list.md](docs/attention-list.md).

**The copilot screen (Stage 7.13).** `/copilot` in the front end asks one-off questions (nothing
stored, the default) or holds a conversation (stored under the retention rule). Every answer is
labelled generated and rendered as plain text; the data lookups a response reports are listed;
citations open the cited excerpt from the document version the server named. The browser decides
no authorization: the server offers the model only the tools the caller's role permits. See
[docs/copilot-frontend.md](docs/copilot-frontend.md).

**Offline multi-horizon models (Stage 7.14).** Three further model versions — `demand_h7_v1`,
`demand_h14_v1`, `demand_h28_v1` — each fitted on a dataset rebuilt at its own horizon and
measured under the frozen `multi_horizon_v1` protocol beside a same-weekday baseline. They are
**offline research candidates**, and since R2.4 two of them are served: `demand_h14_v1` and
`demand_h28_v1` answer 14- and 28-day requests, while `demand_baseline_v1` keeps the 7-day
horizon (`demand_h7_v1` is not served: it was measured on a different dataset and is not
comparable with it). Their forecasts are uncapped, with capacity reported beside them as for the
7-day model, and their on-the-books feature is held equal to the production query by a test.
No production accuracy, generalisation or business value is claimed. See
[docs/ml-multi-horizon.md](docs/ml-multi-horizon.md) and
[docs/ml-serving.md §11](docs/ml-serving.md#11-three-horizons--r24).

**Frozen hold-out evaluation of the served model (R2.2).** `demand_baseline_v1`, unrefitted and
identified by its canonical digest before and after, scored on the validation and test months it
was never fitted on, under a protocol committed before any score was computed; plus a separately
labelled two-way cross-hotel experiment. Same source, same two hotels: no generalisation or
production accuracy is claimed. See
[docs/ml-frozen-holdout-evaluation.md](docs/ml-frozen-holdout-evaluation.md).
R2.2b adds same-hotel controls for that cross-hotel experiment, with signed errors and
prediction ranges, under its own pre-registered protocol; the served model is not involved. See
[docs/ml-hotel-transfer-diagnostic.md](docs/ml-hotel-transfer-diagnostic.md).

### Further ML modules — NOT IMPLEMENTED

V2's copilot, knowledge search and attention list exist (above). These ML modules, also once
planned for V2, do not: none of them exists. Each would be built as its own stage, with its dependencies in
`ml/requirements-ml.txt`, its pipeline in `ml/pipelines/`, and its artifacts plus evaluation
record in `ml/models/<model_version>/` — which is where Stage 6.3 wrote the first `metrics.json`.

| Module | Input | Output |
|---|---|---|
| **Drift detection** | Stored predictions and features | A statistic, a threshold and an alert. Stage 6.10 observes distributions and deliberately decides nothing |
| **Retraining and model promotion** | A drift or accuracy signal | Retraining, and a decision to promote a new version to serving. Stage 7.14 created three more model versions offline; R2.4 serves two of them, each at its own horizon. None replaced `demand_baseline_v1`, and nothing selects between versions at a horizon |
| **Review sentiment** | Review text | Polarity plus an aspect breakdown (cleanliness, staff, location, value) and token-level explanations |
| **Room-image classification** | Room photographs | Room type and feature tags for automatic media organisation |
| **Guest recommendations** | User and hotel history | Ranked hotel suggestions for guests, evaluated against a popularity baseline. Not Stage 7.12, which built manager-facing findings over one hotel's data; this needs guest accounts and cross-hotel data the platform does not have |
| **Agents** | Hotel documents and tools | Multi-step autonomy. The copilot is read-only and cites the documents it searched (Stage 7.10); its conversations (Stage 7.11) are stored per caller under a retention rule, but there is no agent, no autonomous action and no writing tool |

Rules these must follow, fixed now so they are not negotiated later:

- Training is offline and never imports the web layer; serving loads an artifact from disk.
- Predictions are persisted with the model version that produced them.
- A metric may only be quoted from a real evaluation run recorded in `metrics.json`.
- A missing artifact returns an explicit unavailable-model error — never a fabricated number.

## Known limitations

**The deployment's authority is CI, not a developer's machine.** Every push builds both images,
runs the four-service stack, migrates a real database, serves a prediction from the packaged
model and backs the whole thing up and restores it — see
[Continuous integration](#continuous-integration). That is where the claims in this README about
the deployment come from.

*This paragraph used to say the development machine had no working Docker daemon and could
build nothing locally. That was true when written and is no longer: the stack has since been
built and run end to end on the development machine, reproducing the same `22 approved values
verified` the CI build reports, and with a payload digest that differed from the recorded one —
which is the environment-scoped behaviour [docs/ml-production-runtime.md](docs/ml-production-runtime.md)
predicts and the canonical digest exists to survive.*

### Security posture

Three things are worth knowing before this is exposed to anyone real. None is a defect in the
sense of not working as designed; each is a deliberate V1 boundary, recorded here rather than
left to be discovered.

- **The browser's session is in `HttpOnly` cookies (R1.1).** `POST /auth/session` sets the
  access and refresh tokens as `HttpOnly; Secure; SameSite=Strict` cookies that script cannot
  read, so a cross-site-scripting flaw can act in the page while it runs but can no longer carry
  the session away. Every request that changes something must echo the session's CSRF token in
  `X-CSRF-Token`; refresh tokens rotate, and a replayed one ends the session. Signing out, a
  password change, deactivation and twelve idle hours end it on the server. The bearer login
  (`POST /auth/login`) remains for API clients, which hold their own token. See
  [docs/architecture.md §7.1](docs/architecture.md#71-session-handling-and-its-limitation).
- **Registration is open, and creating a hotel makes you its owner.** `POST /auth/register` is
  unauthenticated by design, and any authenticated user may `POST /hotels` and becomes that
  hotel's `owner`. This is the documented first-run path — see [First run](#first-run) — and it
  is appropriate for a self-hosted deployment, not for a public multi-tenant service.
- **The two health probes are unauthenticated**, and `/health/db` opens a database connection.
  Neither returns business data; both are reachable only through nginx, since the API has no
  host port.
- **`GET /metrics` is unauthenticated and internal only (A5).** It serves request counts and
  latencies (`http_requests_total`, `http_request_duration_seconds`) labelled only by method,
  route template and status code, so no identifier or personal data can appear in it. nginx
  forwards only `/api/`, the API has no host port, and a request carrying a forwarding header
  gets the ordinary 404; CI proves all three on the real stack. It is not in the OpenAPI
  document. Nothing scrapes it and no alert is sent: the project owner decided on 2026-12-01 that
  this portfolio target has no alert destination
  ([docs/roadmap-v2.0-execution.md §3.12](docs/roadmap-v2.0-execution.md)).

### Operational

What remains genuinely missing is operational rather than functional:

- **Backup and restore are documented and runtime-verified, but not automated.**
  [docs/deployment/backup-restore.md](docs/deployment/backup-restore.md) is the procedure, and CI
  proves it on every push: it dumps a seeded database, restores into a *separate* PostgreSQL
  18.7 instance, requires the restored data to match the source byte for byte, and requires the
  real API to serve from the result. What is **not** automated is scheduling, off-host storage,
  encryption, retention and point-in-time recovery — taking a backup remains a deliberate
  operator action. `docker compose down -v` still destroys the volume permanently.
- **TLS terminates at nginx and is runtime-verified, but certificates are not automated.** There
  is no ACME client, no certbot and no renewal timer: replacing a certificate is a file swap and
  `nginx -s reload`. CI proves the configuration with a *self-signed* certificate, which is not
  the same as being ready for public internet exposure — that also needs a real certificate and
  a real hostname. See [docs/deployment/tls.md](docs/deployment/tls.md).
- **There is no zero-downtime deployment.** A recreated API container is now picked up by the
  *running* nginx without restarting it, and CI proves that on real containers — but there is a
  window of up to ten seconds, bounded by the DNS resolver's `valid=`, in which `/api` can
  answer 502. This is a single-nginx, single-API stack: it has no second instance to route to
  meanwhile. See [docs/deployment/robustness.md](docs/deployment/robustness.md).
- **A second stack on one host still needs its own address space.** Container names, the
  network and the volume are all scoped to the Compose project, so two copies coexist — but the
  subnet is *declared* rather than discovered, so that the trust boundary can be a constant, and
  two networks cannot claim one range. `COMPOSE_SUBNET`, `FRONTEND_IP` and `TRUSTED_PROXIES`
  move together.
- **The Python locks are regenerated by hand.** Since R0.4 every Python package the image and
  CI install — transitive ones included — is pinned with sha256 hashes in
  `backend/requirements-lock.txt` and `backend/requirements-dev-lock.txt`, generated by uv from
  the `==` pins and installed by pip with `--require-hashes`. CI fails if a direct pin and the
  locks disagree, but nothing regenerates them automatically, and the optional
  `backend/requirements-llm.txt` is not locked. Base images, the interpreter and the frontend
  tree are pinned too; see [docs/deployment/reproducibility.md](docs/deployment/reproducibility.md).
- **Dependabot proposes pin updates; nothing applies them.** `.github/dependabot.yml`
  (R0.4a) asks for weekly, grouped update pull requests for every manifest. GitHub reads it
  only from the default branch, so it became active when PR #1 was merged on 2026-11-28; its
  first run opened grouped pull requests #2 to #6. A pinned digest is a digest that goes
  stale, and sitting on a base image with a known CVE is the real cost of pinning; each
  proposal is reviewed and merged deliberately, and one that touches `pyproject.toml`, a lock
  file or `ci.yml` fails the retrieval-pin gate until it is re-measured and re-pinned (§12.6
  of [the retrieval decision record](docs/retrieval-evaluation-decision.md)).
- **No platform-administrator API.** Platform administration is granted and revoked by an
  audited operator command; see [First run](#first-run). The project owner decided on
  2026-12-01 to keep it that way (R1.3b): an API would let a compromised administrator create
  more.

### Known defects and gaps

The two items the R0.1 audit found here are both resolved.

- **The Analytics expenses-table clipping is fixed.** Until 2026-11-27, at a 1440px viewport
  the "Ledger expenses" table on the Analytics page was 525px wide inside a 482px container, so
  its last column was cut off. It is no longer an open defect. The tables now fit their cards
  from 768px up. On a phone they scroll inside a box that the keyboard can focus and scroll.
  Five table checks in CI's responsive audit fail the run if this regresses
  ([`frontend/e2e/`](frontend/e2e/)).
- **The scripted demo walkthrough is [docs/demo-walkthrough.md](docs/demo-walkthrough.md).**
  Added on 2026-11-27. It goes from a fresh clone to every screen, step by step, on the synthetic
  demo data, then into the API documentation, the schema, the tests and the evaluation records.
  Its local route was run end to end when it was written. Its Docker route uses the commands
  CI's responsive audit runs. It shows only what exists, and it states the limitations above.

The V1 intelligence layer remains a transparent statistical baseline. The trained demand model
sits beside it — served, but **not scientifically validated**, and shown on the Analytics page
with its limitations — as described under
[What the intelligence layer is, and is not](#what-the-intelligence-layer-is-and-is-not).

## Author and licence

Designed and built by [geortsam](https://github.com/geortsam) as an academic and professional
portfolio project.

Copyright © 2026 geortsam. All rights reserved. The source is published so that it can be read
and evaluated; no licence is granted to copy, modify or redistribute it.
