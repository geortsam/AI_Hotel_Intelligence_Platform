# UI redesign — "Midnight concierge"

> **Status: done (2026-11-20 to 2026-11-22).** UI-0 to UI-10, plus your two decisions (fonts, the
> Forecasting title) and a reproducibility fix. Frontend only: no API, schema, authentication or
> backend behaviour changed, and no fingerprinted file was touched, so no retrieval re-pin was
> needed. Each stage below links its commits; the CI runs are in
> [roadmap-v2.0-execution.md](roadmap-v2.0-execution.md) §4. Current screenshots are in
> [`screenshots/`](screenshots/), embedded in the [README](../README.md#screenshots). Restyled as
> "Obsidian & bioluminescence" on 2026-12-07 (§7), then given a light and a dark theme on
> 2026-12-18 (§8), which replaced §7's look. §1 and §6 describe the redesign as it was built; §2
> gives the tokens as they are now.

## 1. Direction

A dark-first operations console: a deep navy ground, raised surfaces a step lighter, one blue for
action, and brass used sparingly as the brand accent (the mark and the active navigation rail).
Dense tables and figures stay at 13–14px; the serif display face is reserved for page titles and
headline figures. Motion is short and quiet, and stops entirely under reduced motion.

## 2. Tokens — `frontend/src/styles/tokens.css`

Every colour, size and duration is a custom property. That file is the only place a raw colour or
length may appear. It holds two themes: the light one in `:root`, and the dark one in
`:root[data-theme='dark']`, which sets every colour, chart colour and shadow again and nothing else
(§8). Beside each text colour is its contrast on the page, the panel, the raised panel and the
hovered panel; `styles/themes.node.test.ts` recomputes every pairing from the file, in both themes.

| Group | Values |
|---|---|
| Surfaces | Light: `--color-bg` `#f5f6f8`, `--color-surface` `#ffffff`, `--color-surface-raised` `#f6f7f9`, `--color-surface-hover` `#eef0f3`. Dark: `#111418`, `#181c22`, `#1f242b`, `#262c34`. Fields `--color-field` and segmented controls `--color-control` have their own fills. The hairline `--color-border` (`#e3e6ea` / `#2a3038`), the hovered edge `--color-border-hover`, and the strong border `--color-border-strong` (`#7c8592` / `#727b89`), at 3:1 or more on every ground (§8). Earlier grounds: UI-1's navy `#0b0f17` / `#111723` / `#172031`; §7's obsidian `#07080b` / `#0e1118` / `#151a24` |
| Shadows | `--shadow-xs`, `--shadow-sm`, `--shadow-md`, `--shadow-lg`: each a tight contact shadow under a soft ambient one, deeper in the dark theme (§8). §7's glass, glow, bevel, wash and lift tokens are gone |
| Text | Light: `--color-text` `#161a21` (15.3:1 or more on every ground), `--color-text-muted` `#4f5866` (6.3:1), `--color-text-subtle` `#636c7a` (4.7:1). Dark: `#e8ebef` (11.8:1), `#a6aeba` (6.3:1), `#8b94a1` (4.6:1) |
| Action and brand | `--color-primary` `#1f5bd1` light, `#2563eb` dark, both carrying white (`--color-on-primary`); links `--color-primary-text` `#1f5bd1` / `#7ea6ff`; focus `--color-focus` the same; the brass accent `--color-accent` `#b8892f` / `#d0ab5c`, carrying ink (`--color-on-accent`, 5.5:1 / 8.5:1). §7 had cyan `#38bdf8` and amber `#f59e0b`; UI-1 blue `#3b63f3` and brass `#c8a24a` |
| Charts | `--chart-1`…`6` (blue, teal, brass, violet, coral, slate), set per theme at 3:1 or more on a panel; `--chart-grid`, `--chart-axis`; `--chart-forecast` and `--chart-band` for forecasts and their interval |
| Type scale | 12 / 13 / 14 / 16 / 20 / 24 / 30 / 36px (`--text-xs` … `--text-4xl`) |
| Shape | radius 4 / 6 / 8px (§8; 4 / 8 / 12px before) |
| Motion | durations 80 / 120 / 180 / 280 / 400ms; easings standard, enter, exit. A hover is a 120ms change of colour, edge and shadow (§8; §7's 350ms glide is gone) |
| Layout | sidebar 248px, header 56px, content up to 1440px |

## 3. Typography and fonts

- **Inter** (variable weight) is the interface face. **Source Serif 4** (variable weight and optical size) is used only through `--font-display`: page titles (`h1`), KPI and summary figures, and the sign-in brand.
- Both are self-hosted: `frontend/src/styles/fonts.css` declares them, and `frontend/src/assets/fonts/` holds the files. The CSP allows only `font-src 'self'`, so a font CDN was never an option.
  - The files are woff2 subsets (latin, latin-ext, greek), each with its `unicode-range`. An English page fetches only the two latin files, about 170 KB.
  - Vite hashes them into `/assets/`, which nginx serves `immutable` and does not gzip.
  - `font-display: swap`.
  - SIL OFL 1.1 licences sit beside the files.
  - Source: `@fontsource-variable/inter@5.3.0` and `@fontsource-variable/source-serif-4@5.3.1`.
- Figures use tabular numerals: `td`, `dd` and `.tnum` in `base.css`. In every table, numeric columns are right-aligned, headers included. A specificity bug had left every numeric cell computing `left` until UI-5.

## 4. Shared component architecture

Shared anatomy lives in `frontend/src/components/ui/`, and feature modules take it with CSS Modules'
`composes`. These refactors were verified by SHA-256 digests of every element's computed style
under `<main>`, before and after. The digests were identical.

| Module | Holds | Users |
|---|---|---|
| `Form.module.css` | form column, field grid, label, control, hint, error, actions | 8 form modules |
| `DataTable.module.css` | scroll box, table and header rules, cell vocabulary, the card layout | 12 list modules |
| `VisuallyHidden.module.css` | `srOnly` | 12 modules |
| `Rail.module.css` | `--rail` per Badge tone, for status rails | rooms (table and cards), insights |
| `Button` | variants and sizes; `loading` (busy, disabled, width held) | everywhere |

**Rule: one `composes` path per shared module.** If a module reaches a shared module by two
routes, Vite may emit that rule at a different place from build to build, and the bundle stops
being reproducible. That happened from `6ac7d44` until `52fde7b` (§6).

## 5. Responsive behaviour and accessibility

- **Breakpoints:** 600 / 768 / 1024 / 1280, documented in `tokens.css`.
  - Below 600px: phone layouts.
  - Below 1024px: every list renders as cards (`useIsCompact`, default `max-width: 1023px`), and the sidebar is a drawer.
  - From 1280px: KPI rows four across, and the sticky side panels on booking detail and availability.
  - Details: [frontend/README.md](../frontend/README.md#styling).
- **No sideways scrolling:**
  - The shell's content column is `minmax(0, 1fr)`, so the header's min-content can't widen the page.
  - `<main>` uses `overflow-x: clip` rather than `hidden`, so sticky panels work.
  - UI-10's audit, re-run after the fonts: 17 routes × 375, 768 and 1440px, with no sideways scroll, no escaping element and exactly one `h1` per page.
  - **Automated since A9:** the CI job `responsive-audit` runs the same 51 checks, by the same method, in a digest-pinned Playwright Chromium against the seeded Compose stack (`frontend/e2e/`), and any failing check fails CI.
  - **Known defect, fixed on 2026-11-27:** at 1440px the Analytics expenses table was wider than its box and its last column was clipped. It was not one of the 51 checks, because the page itself did not scroll sideways. Now the category tag may wrap under its code, and the breakdown cards share a line only when both tables fit. On a phone the table scrolls in a focusable region named by its caption. Five gated table checks hold it at 375, 768, 1024, 1280 and 1440px ([project-closure-audit.md §14](project-closure-audit.md#14-addendum-the-expenses-table-clipping-fixed-2026-11-27)).
- **Semantics:**
  - One `h1` per page, and the header title is no longer a heading.
  - Tables carry visually hidden captions.
  - Native selects and radios keep the platform's keyboard behaviour. Selects have one chevron, and forced-colours mode restores the system arrow.
  - Rails and chips only repeat a status already written as text.
- **Automated accessibility checks (A4):** axe-core 4.14.0 runs in the Vitest suite on every route and state: tables and cards, open forms, loading, empty and failure states, and the shell with its landmarks. The helper is `frontend/src/test/axe.ts`, and colour contrast is excluded because jsdom renders nothing. The first run found and fixed genuine defects:
  - skipped heading levels on eight pages;
  - KPI term/value pairs broken on the dashboard and analytics;
  - a prohibited `aria-label` that hid the review rating from some screen readers.
  - Details are in [project-completion-audit.md](project-completion-audit.md) §4.3.
- **Reduced motion:** a global rule in `base.css` cuts animation and transition durations to 0.01ms and disables view transitions. The animations (KPI rise, chart draw, page cross-fade, card fade) use opacity and transform only, so nothing reflows.

## 6. Stages

| Stage | Outcome | Commits |
|---|---|---|
| UI-0 | Read-only baseline: 57 screenshots at 375 / 768 / 1440px and an issue list (kept outside the repository) | — |
| UI-1 | Token foundation; no markup changes | `f7f8c41` |
| UI-2 | Shell: one `h1` per page, translucent header, brass brand mark (8.0:1) and active rail, page cross-fade | `1e60aa1`, `80270a5` |
| UI-3 | Shared form anatomy, composed by eight form modules; digests identical | `d60924b` … `20a922c` |
| UI-4 | One visually-hidden rule; `Button loading` | `52ed3a1`, `3b31953` |
| UI-5 | Cards below 1024px; the DataTable module; numbers right-aligned; the period selector as a 2 × 2 grid on phones; the shell column fix (Administration had been 380px at 375px); one select chevron | `c6f3670` … `ff3eaee` |
| UI-6 | KPI grid in 1 / 2 / 4 columns; eyebrow labels, display figures, delta chips; page titles 24px; trend chart with tokens, area and draw-in; KPI entrance | `1e1b2e3` … `868205f` |
| UI-7 | Forecast chart: the interval in the forecast's own colour; tab underlines on the rule; insight severity rails; copilot as an 820px reading column | `25acc8c` … `9642a65` |
| UI-8 | `<main>` clipped instead of hidden; booking detail with a sticky Operations panel; availability's form beside its answer; room status rails; guest and room records as 880px columns | `e337e46` … `b61fd59` |
| UI-9 | Split-screen sign-in with the brass mark; a not-found state with a mark and a way onward; review figures in the display face | `1175aa3`, `9704e68`, `b1d1b0d` |
| UI-10 | Final audit (51 checks) and report; automated in CI by A9 | `7858c27` (A9) |
| Decisions | Self-hosted Inter and Source Serif 4; the `/intelligence` page titled "Forecasting" | `bf8bcef`, `a08bb95` |
| Fix | The bundle made reproducible again: DataTable's caption states the clip rule itself instead of composing `srOnly`, so no module reaches `VisuallyHidden` by two paths. Local builds went from 4 distinct outputs in 4 to 1 in 6, and CI's image-reproducibility job passed | `52fde7b` |

**Deliberately not done:**
- **A shared HotelGate / StateMessage component:** per-page copy is asserted by tests.
- **Financial totals as tiles:** a six-column comparison reads better as a table.
- **A sliding tab indicator:** it would need JavaScript measurement; the underline eases instead.
- **A settings-page section nav:** two or three sections per page.

The tasks that remain are counted in [project-completion-audit.md](project-completion-audit.md). The
accessibility automation (A4) and the responsive-audit regression test (A9) are both done.

## 7. "Obsidian & bioluminescence" restyle (2026-12-07)

> **Superseded on 2026-12-18 by §8.** Kept as the record of what this pass did.

The owner asked for a sleeker, more luminous look on top of the same console. Styling only: no
component, prop, route, state, API call or handler changed, and no layout rule the responsive audit
holds was touched.

- **Canvas.** Volcanic obsidian `#07080b` under a fixed cyan glow from the top edge (`base.css`).
- **Smoked glass.** Panels, the `Card` component, the table frame, the listing cards, the header
  and the sidebar take `--glass-bg` with `backdrop-filter: blur(20px) saturate(160%)` where the
  browser supports it, and the solid surface where it does not. A white catch-light along the top
  edge and a deep shadow below (`--shadow-glass`) replace the flat look. Sticky table heads and
  raised panels stay solid.
- **Floating filter bars.** The booking, ledger and review filters float on `--shadow-float`, with a
  faint cyan aura beneath.
- **Recessed fields.** Every input, select and textarea is darker than its panel, with an inner
  shadow; focus adds a cyan glow (`--glow-focus`) beside the existing outline, which stays, so focus
  never relies on a shadow that forced-colours mode removes.
- **Cyan primary.** `#38bdf8` carries ink, not white: 9.4:1 idle, 12.0:1 hovered (`#7dd3fc`), 7.2:1
  pressed. That is why hover can now brighten, where UI-1's blue had to darken for its white text.
  Hover adds a neon bloom and `scale(1.02)`; every enabled button presses to `scale(0.98)`.
- **Amber accent.** `#f59e0b` for the brand mark, the active rail and review ratings (8.1:1 at
  worst). Status badges keep their own colours: amber on a badge would read as a warning.
- **Monospace figures.** Numeric cells, timestamps, nights, ledger amounts and dates, and review
  ratings use `--font-mono` with tabular numerals. The KPI and summary figures keep Source Serif 4,
  your decision of 2026-11-20. JetBrains Mono was not added: the system monospace stack needs no
  new dependency (your decision of 2026-12-07).
- **Tactile hover.** Listing cards (bookings, rooms, guests, ledger, reviews and the shared
  `DataTable` cards) rise 6px, light their edge cyan and cast a cyan underglow. Only where something
  can hover (`@media (hover: hover)`), and without the movement under reduced motion. Pills, tabs,
  navigation links and ghost buttons take a white wash, white text and a faint edge, drawn inset so
  nothing shifts.
- **Not applicable.** There are no property images to zoom, and no booking modal or drawer; the
  console has a booking detail page instead.

Every text and control pairing was re-measured against the page, panel, raised panel, hovered panel
and glass; the ratios are beside each token in `tokens.css`, and all are at least 4.5:1 for text and
3:1 for control boundaries.

The twelve README screenshots in [`screenshots/`](screenshots/) were recaptured after this pass, at
1440px against the synthetic demo dataset, the same dataset as before. The analytics page is a full-page capture.

## 8. Light and dark themes (2026-12-18)

The owner asked for a more professional, sharper look -- real shadows and hovers, nothing
futuristic, minimal and clean -- and for a light and a dark theme. Styling and the theme switch
only: no route, API call, form, state or data changed. The markup changes are the switch in the
header and the start-up script in `index.html`; no layout rule the responsive audit holds was
touched.

- **Two themes.** Light is the default; the dark theme sets every colour, chart colour and
  shadow again, and nothing else (§2). The browser's own controls and scrollbars follow the
  theme: `color-scheme` draws date pickers and selects in it, and the scrollbar thumb is the
  strong border's colour.
- **Who decides.** The system's preference (`prefers-color-scheme`) until the user presses the
  switch in the header, named for what it does ("Switch to dark theme"). A choice is remembered
  in `localStorage` (`hotel-intel.theme`) only while it differs from the system's, so choosing
  the system's own theme goes back to following it. Another open tab follows a choice at once;
  where storage is blocked, a choice lasts for the page. The rule is `src/lib/theme.ts`'s.
- **No flash.** `public/theme-init.js` sets `data-theme` on `<html>` before the first paint: a
  classic, blocking script in `<head>`, external because the content security policy runs only
  same-origin scripts. nginx serves it `no-cache`, with the same security headers as every other
  response, so a deployment cannot leave an old copy running. During a switch, transitions are
  off for one frame, so no eased colour trails the rest of the page.
- **Solid panels, real shadows.** Panels are opaque, with a 1px hairline edge. Depth comes from
  two-layer shadows (`--shadow-xs` to `--shadow-lg`), a tight contact shadow under a soft
  ambient one. §7's glass, glows, canvas gradient and floating filter bars are gone: a filter
  bar is a panel, like the list it filters.
- **Hovers that move nothing.** A hover changes colour, edge and shadow; nothing lifts, scales or
  shifts. A listing card darkens its edge and deepens its shadow, only where the pointer can
  hover. A primary button steps to its hover colour and gains a shadow; a secondary one tints
  and its border strengthens; a ghost one tints. Navigation links, tabs and segmented options
  take the hovered panel colour with full-strength text, which reads in both themes: §7's white
  text would vanish on a light panel.
- **Segmented controls.** The chosen option is a control lifted onto a sunken track: its own
  fill, a 3:1 ring and the control shadow, so the choice reads by shape and not by colour alone
  (the dashboard period, the Financials journal, the Availability mode).
- **Fields.** White in the light theme, recessed below the panel in the dark one; the border
  strengthens on hover; a focused field keeps its outline beside its focus-coloured border.
- **Type and shape.** No label is set in capitals or letter-spaced. Figures are back in Inter with
  tabular numerals (§7's monospace figures reverted in 13 rules); booking references and tool
  names keep the monospace face they had before §7. Corners are tighter: 4 / 6 / 8px.
- **The brand.** The brass mark carries ink (5.5:1 light, 8.5:1 dark); the active navigation link
  keeps its brass rail on the hovered panel colour. The sign-in screen's brand half is a plain
  panel beside the sign-in card on the page ground.
- **The header on a phone.** Below 640px it keeps the menu, the hotel picker, the theme switch and
  sign-out; the section label goes, as the area title did in the polish pass. The sidebar's
  section gap went from 24 to 20px, so the whole navigation fits a 900px-high window without
  a scrollbar.

**Measured.** Every text colour is at least 4.5:1 and every control boundary and chart mark at
least 3:1 on the page, the panel, the raised panel and the hovered panel, in both themes, and so
are the status badges on their tints and every fill with its own text colour.
`styles/themes.node.test.ts` recomputes all of them from `tokens.css`, and also holds the solid
panels, the still hovers, the sentence-case labels, the switch's frame without transitions, and
the start-up script, run in a stand-in browser, with its cache header. `lib/theme.test.ts` holds
the rule, and `ThemeToggle.test.tsx` the switch, with axe in both themes. Mutation stage TH: 33
recorded mutations, each caught; OB's seven were re-pinned to the same safeguards as the themes
keep them, and UI-P-M27 was re-anchored ([tests/README.md](../tests/README.md#mutation-checks)).

**Screenshots.** The twelve README screenshots in [`screenshots/`](screenshots/) were recaptured
in the light theme on 2026-12-18, at 1440px, from the production build against a freshly seeded
synthetic dataset (`seed_demo.py --reference-date today`, the same counts as before). The
analytics page is a full-page capture. The availability screenshot searches a one-night stay
three days ahead: seeded as of today, tonight is nearly full, with one room free.
