# FieldShift Research Institute
## Brand Identity System — Reference Document
**Version 1.0 | 2025**

---

## 1. Brand Overview

**FieldShift Research Institute** is a scientific research organization advancing state-based science across complex systems. The brand identity must convey the same qualities as the institution's work: rigor, precision, intellectual seriousness, and timeless credibility. The visual language draws on the traditions of IAS Princeton, Santa Fe Institute, MIT, and Oxford — institutions whose identities feel equally at home on a century-old letterhead and a modern dashboard.

The brand avoids: startup hype, cyberpunk, crypto iconography, military aesthetics, overly futuristic aesthetics, gradient-heavy decoration, and any visual language that would embarrass a researcher presenting at an academic conference.

---

## 2. Mission, Vision, and Voice

**Mission:** To advance the science of state — the rigorous study of how systems occupy, transition between, and are characterized by their states.

**Vision:** A world in which complex systems — democratic, biological, computational, financial — are understood, monitored, and governed through the lens of their underlying state dynamics.

**Research focus:**
- Fractal State Theory (FST) and state-based inference
- Observer theory and state-dependent measurement
- Early warning systems for democratic fragility and state transitions
- AI systems through a state-theoretic lens
- Complex systems: biological, financial, computational, social

**Voice:** Authoritative, precise, dry, understated. Statements of fact, not aspiration. Avoids superlatives, hype, and marketing register. Writes as a scientist writes.

---

## 3. Logo System

### 3.1 Primary Logo (Horizontal)

File: `/assets/logo/fieldshift-logo-primary.svg`

The primary mark consists of:
1. The **hexagon symbol** (left)
2. The **wordmark** "FieldShift" (serif bold, white/gold) with subtitle "RESEARCH INSTITUTE" (sans, spaced caps, pale blue)
3. A thin **gold rule** separating the wordmark from the tagline
4. The **tagline** "Advancing the Science of State" (serif italic, pale blue)

**Proportions:** The symbol occupies approximately 25% of the horizontal width. The wordmark zone occupies the remaining 75%. Do not adjust this proportion.

**Minimum width:** 180px (digital), 50mm (print). Below this size, use the icon mark only.

**Clear space:** Maintain a minimum margin equal to the cap-height of the wordmark on all sides.

### 3.2 Stacked Logo (Vertical)

File: `/assets/logo/fieldshift-logo-stacked.svg`

Use for: square or near-square contexts — book covers, presentation title slides, website hero backgrounds, conference badges, merchandise.

The symbol appears above the wordmark, which appears above the rule, which appears above the tagline. All elements are centered.

### 3.3 Monochrome — Black on White

File: `/assets/logo/fieldshift-logo-mono-black.svg`

Use for: print documents where color printing is unavailable, fax/scan, photocopying, legal filings, visa documents, partnership letterhead.

In this version, the hexagon is filled solid black with white interior details.

### 3.4 Monochrome — White (No Background)

File: `/assets/logo/fieldshift-logo-mono-white.svg`

Use for: placement on any dark or colored background — dark slides, colored section headers, embossing/foil specifications.

No background rectangle. All marks are white. This file is transparent.

### 3.5 Prohibited Alterations

Do not:
- Recolor the wordmark in any color other than the approved palette
- Separate "Field" from "Shift" in the wordmark
- Scale the symbol independently of the wordmark
- Add drop shadows, glows, or outer strokes to the logo
- Place the full logo at sizes below the minimum clear-space requirement
- Rotate the logo
- Use the logo on backgrounds with insufficient contrast (minimum 4.5:1 ratio)

### 3.6 Web Logo Lockup: FieldShift / Research Institute / Expanding Humanity's Atlas

*Added 2026-12-04 at the owner's request; name form per FSRI-B16, tagline per FSRI-B08. The trademark sign was removed from the site on 2026-12-08 at the owner's request.*

The lockup has three rows, ranked by size. FieldShift is the most prominent, RESEARCH INSTITUTE comes second, and the tagline is clearly the smallest.

| Row | Text | Style | Size (relative to the FieldShift word) |
|---|---|---|---|
| 1 | FieldShift | Serif bold. "Field" light `#f0ece4`, only "Shift" gold `#e8c96e`. No trademark sign | 1 |
| 2 | RESEARCH INSTITUTE | Sans-serif bold capitals, tracked +0.2em, light `#f0ece4` | 0.62 |
| 3 | Expanding Humanity's Atlas | Serif italic, gold `#e8c96e` | 0.52 |

Variants:
- **Horizontal** (first choice in wide headers and mastheads): row 1 and row 2 share one line, written "FieldShift Research Institute" at size 1, with the tagline below at 0.52.
- **Stacked dark** (footers, mobile headers, narrow places): three rows on navy.
- **Stacked light**: the same proportions on paper, with "Field" and RESEARCH INSTITUTE in navy `#0d2247`. On light backgrounds "Shift" and the tagline use the dark gold `#7A5F1C` (owner decision 2026-12-05): the light gold `#e8c96e` has a contrast of only 1.6:1 against white, while `#7A5F1C` gives 6.0:1 against white and 5.5:1 against the light grey `#F3F5F6`, which meets WCAG 2.2 AA for small text. On dark backgrounds the gold stays `#e8c96e`.

On the website these proportions are CSS tokens in `website/assets/fsri.css`:
- `--lockup-size`
- `--lockup-ri-scale: 0.62`
- `--lockup-tagline-scale: 0.52`
- `--lockup-ri-color`
- `--lockup-tagline-color`

Every new use of the lockup takes its sizes from these tokens, never from fixed values.

---

## 4. Symbol (The Hexagon Mark)

### 4.1 Conceptual meaning

The FieldShift symbol is a layered geometric mark encoding the institute's core scientific concepts:

**Outer hexagon (flat-top):** The bounded system — a state space with defined structure. Hexagonal geometry is found throughout nature (crystal lattices, biological tissue, honeycomb), suggesting the universal applicability of state-based science. The flat-top orientation gives stability and weight.

**Inner hexagon (pointy-top, rotated 30°, lower opacity):** Nested state space — a system within a system. The rotation encodes transformation; the reduced opacity suggests an underlying or latent structure, not immediately visible to the observer.

**Radial spokes (three, to alternating vertices):** State transition graph — the network of possible transitions between discrete states. Three spokes rather than six preserve visual openness while suggesting connectivity.

**Threshold polyline (horizontal step-function):** The FieldShift signature — a horizontal baseline that rises sharply through a central step. This represents: state transition (the moment a system crosses a threshold), field shift (regime change), the fundamental phenomenon the institute studies. The step is the scientific event at the heart of all FST research.

**Observer dot (filled circle at inflection point):** The observer — a point within or watching the system. The small halo ring around it suggests a lens, an eye, or a measurement instrument. Position at the inflection point signals that observation must be state-aware: the observer must know where in the system's trajectory they are measuring.

### 4.2 Symbol-only usage

File: `/assets/icon/fieldshift-icon.svg`

Use the symbol alone (without wordmark) only when the FieldShift brand is already established in context — e.g., within an app interface after the user has signed in, as a watermark on internal presentations, or as a repeated decorative element.

Never use the symbol alone as a first-impression or external-facing primary identifier without the wordmark nearby.

---

## 5. Academic Seal

File: `/assets/seal/fieldshift-seal.svg`

The seal is for formal institutional use: diplomas, certificates, faculty appointment letters, legal documents, official correspondence, official publications. It follows the tradition of university seals — circular form, text around the ring, institutional mark at center.

**Ring text (outer):** FIELDSHIFT RESEARCH INSTITUTE  
**Ring text (inner, italic):** Advancing the Science of State  
**Bottom text:** EST. MMXXV  
**Center:** The hexagon mark

The seal should not be used as a substitute for the logo in standard communications. It connotes official, formal, or ceremonial weight.

---

## 6. Favicons and Social Assets

### 6.1 Favicon (32×32)

File: `/assets/icon/fieldshift-favicon.svg`

Simplified symbol: outer hexagon, inner hexagon (subtle), threshold polyline, observer dot. No text. Optimized for legibility at 32×32 and 16×16 (browser tab, bookmark). Also export as `.ico` (multi-resolution) and `favicon-32×32.png` for production.

### 6.2 Social Profile Icon (400×400)

File: `/assets/icon/fieldshift-social.svg`

The symbol mark centered on a deep navy background, at maximum size. A subtle "FIELDSHIFT" wordmark in gold at the base of the circle. Use for: GitHub organization profile, LinkedIn institutional page, Twitter/X, ResearchGate, conference program listings.

---

## 7. Typography

### 7.1 Primary Typefaces

| Role | Family | Weight | Notes |
|------|---------|--------|-------|
| Logo wordmark | Libre Baskerville | Bold 700 | Already in use — keep |
| Headings (H1–H3) | Libre Baskerville | Regular 400, Bold 700 | Authoritative serif |
| Headings (H4–H6) | EB Garamond | Regular 400, Semibold 600 | Lighter academic serif |
| Body text | Source Sans 3 | Regular 400, Semibold 600 | Already in use — keep |
| Monospace / data / code | JetBrains Mono | Regular 400, Medium 500 | Already in use — keep |
| Pull quotes | Libre Baskerville | Italic 400 | Generous leading (1.75) |
| Paper / LaTeX context | Latin Modern Roman (LaTeX) | — | Standard academic |

Google Fonts CDN import:
```
https://fonts.googleapis.com/css2?family=Libre+Baskerville:ital,wght@0,400;0,700;1,400&family=EB+Garamond:ital,wght@0,400;0,600;1,400&family=Source+Sans+3:wght@300;400;600&family=JetBrains+Mono:wght@400;500&display=swap
```

### 7.2 Type Scale (Major Third, 1.25×)

| Token | Size | Use |
|-------|------|-----|
| `--text-4xl` | ~61px | Display / hero headline |
| `--text-3xl` | ~49px | H1 — Section title |
| `--text-2xl` | ~39px | H2 — Subsection |
| `--text-xl`  | ~31px | H3 — Sub-subsection |
| `--text-lg`  | ~25px | H4 — Card title |
| `--text-md`  | ~20px | H5 / Intro paragraph |
| `--text-base`| 16px  | Body text |
| `--text-sm`  | ~13px | Captions, metadata |
| `--text-xs`  | ~10px | Labels, micro-copy, badge text |

### 7.3 Typography Rules

- **Headings** use `font-family: var(--font-serif)`, color `var(--text-primary)`, `letter-spacing: var(--tracking-tight)` at display sizes.
- **Body** uses `font-family: var(--font-sans)`, `line-height: var(--leading-normal)` (1.6).
- **Captions, metadata, data labels** use `font-family: var(--font-mono)`, `font-size: var(--text-xs)`, `letter-spacing: var(--tracking-wider)`, `text-transform: uppercase`.
- **Pull quotes and italic emphasis** use `Libre Baskerville Italic`, generous leading (1.75+), left border in gold.
- **Never** use bold Libre Baskerville for body text. Bold weight is reserved for headings and the wordmark.
- **Paper context:** For academic PDFs, defer to LaTeX defaults (Latin Modern); do not attempt to replicate the web typeface stack in LaTeX. The PDF identity is established through the header/logo placement, not the body typeface.

---

## 8. Color Palette

See full token definitions in: `/assets/colors/fieldshift-tokens.css`

### 8.1 Brand Primaries

| Name | Hex | Role |
|------|-----|------|
| Primary Navy | `#0d2247` | Primary dark surface, dark backgrounds |
| Navy Mid | `#1a3a6b` | Secondary surfaces, cards on dark |
| Navy Accent | `#1e4a8a` | Interactive elements, hex symbol fill |
| Primary Gold | `#b8922a` | Strokes, rules, accents, borders |
| Light Gold | `#e8c96e` | Highlights, wordmark "Shift", observer dot |

### 8.2 Paper Palette

| Name | Hex | Role |
|------|-----|------|
| Paper | `#f9f6f1` | Main background (light mode) |
| Paper 2 | `#f2ede5` | Raised cards, panels |
| Paper 3 | `#e8e0d4` | Borders, rules, dividers |
| Rule | `#d8cfc3` | Light mode horizontal rules |

### 8.3 Ink Scale

`#1a1a1a` (body) → `#4a4a4a` (secondary) → `#7a7a7a` (tertiary/captions) → `#b0b0b0` (disabled) → `#e8e4de` (surface)

### 8.4 Scientific Accent Palette (Charts / State Diagrams)

These colors are for data visualization, state diagrams, and technical figures only — not for UI chrome.

| Name | Hex | Use |
|------|-----|-----|
| Teal | `#2a7f7a` | State A / category 1 |
| Sage | `#4a7a50` | State B / category 2 |
| Terracotta | `#a04a38` | State C / stress |
| Slate | `#5a6a7a` | Neutral / reference |
| Gold | `#b8922a` | Transition / threshold |

All accent colors are muted and desaturated. Never use neon, saturated primaries (red/green/blue at full saturation), or rainbow palettes in research figures.

### 8.5 Status Colors (FSI / SCIA Dashboards)

| State | Hex | Background tint |
|-------|-----|-----------------|
| Danger | `#c0392b` | `rgba(192,57,43,0.08)` |
| Warning | `#d68910` | `rgba(214,137,16,0.08)` |
| OK | `#1e8449` | `rgba(30,132,73,0.08)` |
| Info | `#1a5276` | `rgba(26,82,118,0.08)` |

---

## 9. Tagline System

### 9.1 Approved taglines

| Tagline | Context |
|---------|---------|
| **Advancing the Science of State** | Primary institutional — website, papers, presentations, full logo |
| **Before interpreting a signal, determine the state of the system that generated it.** | Scientific motto — about pages, paper abstracts, colophons |
| **State Matters** | Short merchandise, apparel, pins, merchandise without tagline space |
| **State Before Signal** | Technical audience merchandise, internal swag, sticker |
| *(none)* | Favicon, icon-only, app navigation bars |

### 9.2 Rules

- The primary tagline appears in Libre Baskerville Italic, tracked at +0.04em, in `--color-navy-100` on dark backgrounds or `--text-secondary` on light backgrounds.
- The motto is always rendered as a complete sentence. Never truncate it.
- Taglines are **not** reversed in color — they are always lighter/more recessed than the wordmark.
- Never use the motto as a headline in gold — it is a secondary, scholarly element.

---

## 10. Figure and Diagram Style

### 10.1 Research figures (charts, graphs, state diagrams)

- Background: white (`#ffffff`) or paper (`#f9f6f1`) for print; dark navy (`#0d2247`) for slides
- Grid lines: `#e8e4de` (light mode) or `rgba(255,255,255,0.08)` (dark mode) — subtle, not dominant
- Axis labels: Source Sans 3, 11–12px, `#4a4a4a`
- Figure captions: italic, 11px, `#7a7a7a`, below figure, left-aligned
- Color series: use the scientific accent palette — teal, sage, terracotta, slate, gold
- Threshold / critical state lines: gold (`#b8922a`), dashed, labeled in italic serif
- Annotation text: JetBrains Mono, small, `#4a4a4a`

### 10.2 Avoid in figures

- 3D effects on 2D data
- Pie charts (use bar or area charts)
- Drop shadows on chart elements
- Saturated rainbow color series
- Chartjunk (decorative gridlines, redundant legend boxes)

---

## 11. Publication Design

### 11.1 Academic papers (PDF)

- Header: FieldShift logo (mono-black variant) top-left; volume/issue info top-right in JetBrains Mono
- Font stack: Latin Modern (via LaTeX) or Libre Baskerville / Source Sans 3 (web PDF)
- Abstract box: light gold tint (`#fbf5e0`) background, gold left border, no rounded corners
- Section headers: Libre Baskerville Bold, numbered, full-width, 2px gold underline rule
- Footnotes: Source Sans 3, 9pt, `#4a4a4a`
- DOI / metadata line: JetBrains Mono, 9pt, `#7a7a7a`
- Page margin: 25mm all sides; header/footer in page margin zone
- Do not use drop caps except in the opening paragraph of major reports

### 11.2 Working papers and reports

- Cover: Dark navy background, stacked logo (white variant) centered, title in Libre Baskerville 32pt+ white, author list in Source Sans 3 14pt pale
- Inside pages: paper background, black text, gold section rules
- Headers: logo small, top-right, mono-black variant (on white pages)

### 11.3 Presentations (slides)

- Title slide: full navy background, stacked logo, title large serif white, subtitle mono-light
- Content slides: paper background, heading in navy serif, body in sans
- Data slides: dark navy background, figures with dark theme (white axes, gold threshold lines)
- Footer: logo mark (symbol only), slide number in mono, institute name small
- Do not use PowerPoint default themes. Build from these specs.

---

## 12. Website and App UI

### 12.1 Masthead

- Background: `--brand-navy` (`#0d2247`)
- Bottom border: 3px solid `--brand-gold` (`#b8922a`)
- Logo: horizontal primary variant (SVG, not PNG unless performance demands it)
- Navigation: Source Sans 3, 13px, spaced caps, `--color-paper-4`; hover in `--brand-gold-light`

### 12.2 Page structure

- Max content width: 1400px
- Body background: `--surface-canvas` (`#f9f6f1`)
- Section rules: 2px solid `--border-strong`, not gold (gold rules are accent elements, not structural separators)
- Cards/panels: white background, 1px `--border-subtle`, no border-radius by default (or 2px maximum)
- Serif headings for section titles; sans for navigation, labels, UI chrome

### 12.3 Dashboard / data application

- Maintain the existing color variable system (already established in index.html)
- Status indicators use the FSI status palette (danger/warn/ok/info)
- Metric cards: paper background, serif number (large, navy), sans label (small, secondary ink)
- Charts follow the figure style guide (section 10)

### 12.4 Dark mode

- Use `data-theme="dark"` attribute or `prefers-color-scheme: dark`
- All semantic tokens automatically update via CSS; do not hardcode colors in component CSS
- Dark mode background: `#0a0f1a` (deeper than primary navy, prevents eye strain)

---

## 13. Merchandise and Apparel

### 13.1 Approved configurations

| Context | Mark | Tagline |
|---------|------|---------|
| Dark hoodie / sweatshirt | Stacked logo (white/gold) | "Advancing the Science of State" or "State Matters" |
| Hat / cap (embroidered) | Symbol mark only | None |
| Tote bag (dark) | Stacked logo (white/gold) | Optional |
| Tote bag (natural/cream) | Mono-black logo | Optional |
| Mug (dark) | Stacked logo or seal | "State Matters" |
| Sticker | Symbol mark (full color on dark, or mono-black on white) | "State Before Signal" or none |
| Conference lanyard | Seal or symbol only | None |
| Pin / enamel | Symbol mark only | None |

### 13.2 Rules for merchandise

- Do not place the full logo on a bright colored background (red, orange, green). Use navy or dark backgrounds.
- Embroidery: use the favicon-simplified mark (fewer detail lines); minimum embroidery size 20mm diameter.
- Screen print: full detail mark is acceptable at 40mm+ width.
- Do not combine "State Matters" with any other tagline on a single item.

---

## 14. Do / Don't Reference

| Do | Don't |
|----|-------|
| Use Libre Baskerville for headlines | Use Impact, Futura, or sans-only for headline |
| Maintain navy/gold palette | Introduce brand-new accent colors for UI chrome |
| Use the observer dot at inflection | Reposition or remove the observer dot |
| Keep the step-function as a horizontal rise | Make it look like a lightning bolt or zigzag |
| Use flat color mark when in doubt | Default to gradient version everywhere |
| Choose muted teal/sage for chart series | Use saturated primary colors (R/G/B at full chroma) |
| Place logo on dark navy or paper backgrounds | Place logo on brights (red, lime, orange) |
| Maintain minimum clear space | Crowd the logo with other text or icons |
| Use the seal for formal/ceremonial documents | Use the seal as a general logo substitute |
| Use JetBrains Mono for data/metadata | Use Courier New or Times New Roman for code |

---

## 15. File Naming and Export Specifications

### 15.1 Asset file naming convention

```
fieldshift-[asset-type]-[variant]-[colormode].[ext]
```

Examples:
- `fieldshift-logo-primary.svg` — horizontal, full color
- `fieldshift-logo-stacked.svg` — vertical, full color
- `fieldshift-logo-mono-black.svg` — mono, black on white
- `fieldshift-logo-mono-white.svg` — mono, white, no bg
- `fieldshift-icon.svg` — symbol mark 100×100
- `fieldshift-favicon.svg` — favicon 32×32
- `fieldshift-social.svg` — social profile 400×400
- `fieldshift-seal.svg` — academic circular seal

### 15.2 Export specifications by context

| Context | Format | Size | Notes |
|---------|--------|------|-------|
| Web / app | SVG | (native viewBox) | Primary format — always prefer SVG |
| Web fallback | PNG @2x | 2× intended display size | For SVG-unsupported contexts |
| Favicon | ICO + SVG | 16, 32, 48px (ICO); 32×32 (SVG) | ICO for legacy browsers |
| Social profile | PNG | 400×400 @2x = 800×800px export | No transparency on social |
| Print (letterhead) | PDF or EPS | 100mm wide minimum | Embed fonts; no raster at print |
| Print (seal) | PDF | 60mm diameter minimum | At 60mm+, all text remains legible |
| Embroidery | PNG | 300dpi at final emb. size | Simplify inner hex and spokes |
| LaTeX | PDF (logo-only page, cropped) | — | Use `\includegraphics` |

### 15.3 Color modes by context

| Background | Logo variant |
|------------|-------------|
| Dark navy (`#0d2247`) | Primary (full color) |
| Mid navy (`#1a3a6b`) | Primary or mono-white |
| Paper / white | Mono-black |
| Colored (any) | Mono-black (light BG) or mono-white (dark BG) |
| Projection / slide dark | Primary or mono-white |
| Newspaper / B&W print | Mono-black |

---

## 16. Asset Directory Structure

```
/assets/
├── logo/
│   ├── fieldshift-logo-primary.svg       — horizontal, full color, dark bg
│   ├── fieldshift-logo-stacked.svg       — vertical, full color, dark bg
│   ├── fieldshift-logo-mono-black.svg    — horizontal, mono black on white
│   └── fieldshift-logo-mono-white.svg    — horizontal, mono white, no bg
├── icon/
│   ├── fieldshift-icon.svg               — symbol only, 100×100
│   ├── fieldshift-favicon.svg            — favicon, 32×32
│   └── fieldshift-social.svg             — social profile, 400×400
├── seal/
│   └── fieldshift-seal.svg               — academic seal, 300×300
├── colors/
│   └── fieldshift-tokens.css             — full design token system
├── fonts/
│   └── (place self-hosted font files here if not using CDN)
└── README.md                             — asset usage guide
```

---

## 17. Brand Governance

This document is the authoritative reference for FieldShift visual identity. Questions about permitted uses should be resolved by consulting this document before creating new materials.

**Version history:**
- v1.0 (2025): Initial brand system — logo, symbol, seal, tokens, guidelines

**Updates:** Revise only when there is a clear institutional need. The brand system is designed to be stable over years, not months.

---

*FieldShift Research Institute — "Before interpreting a signal, determine the state of the system that generated it."*
