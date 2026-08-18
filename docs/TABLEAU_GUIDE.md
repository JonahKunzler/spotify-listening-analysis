# Tableau Build Guide

Step-by-step for building the dashboard from `data/processed/tableau/*.csv`.
Follow in order — each sheet takes 5-15 min. Tick items off as you go.

## 0. Setup

- Download **Tableau Public Desktop** (free): https://public.tableau.com/en-us/s/download
- Open it. You'll connect to CSVs directly (no server needed).

## 1. Connect your data sources

These 8 CSVs are **independent** (different grains — don't let Tableau
auto-join them). Connect each as its own data source:

`Home → Connect → To a File → Text File →` browse to
`data/processed/tableau/<file>.csv`

After the first connection, use `Data (menu) → New Data Source` to add the
next one. Repeat for all 8. Rename each in the Data Source tab (bottom-left)
to something readable, e.g. `Monthly Trend`, `Saved vs Engagement`,
`Engagement Tiers`, `Day/Hour Heatmap`, `Skip by Hour`, `Artist
Concentration`, `New Artists`, `Top Tracks`.

## 2. Build the sheets

### Page 1 — Overview

**Sheet: Monthly Trend** (data source: `Monthly Trend`)
1. Right-click in the Data pane → `Create Parameter`. Name it `Metric`,
   data type `String`, list of values: `Hours Listened`, `Unique Artists`,
   `Plays`.
2. Create a calculated field `Selected Metric`:
   ```
   CASE [Metric]
     WHEN "Hours Listened" THEN [hours_listened]
     WHEN "Unique Artists" THEN [unique_artists]
     WHEN "Plays" THEN [plays]
   END
   ```
3. Drag `month` to Columns, `Selected Metric` to Rows → line chart.
4. Right-click the `Metric` parameter in the Data pane → `Show Parameter`.

**Sheet: KPI tiles** (quick "big number" text tiles)
- One small sheet per stat, each just a single number in large text:
  total hours (`SUM(hours_listened)` from Monthly Trend), total plays
  (`SUM(plays)`), total unique artists (row count of `Artist Concentration`).
  Format → increase font size, put the label as a subtitle text box.

### Page 2 — Engagement (your headline finding — lead with this page)

**Sheet: Saved vs. Engagement** (data source: `Saved vs Engagement`)
1. `saved_status` → Columns, `engaged_rate_pct` → Rows → bar chart.
2. Color by `saved_status`.
3. Add the stat line as an annotation: right-click the chart →
   `Annotate → Area`, text: *"χ² = 1097.2, p ≈ 1.3×10⁻²⁴⁰, Cramér's V =
   0.18"*.

**Sheet: Engagement Tiers** (data source: `Engagement Tiers`)
1. `engagement_tier` → Columns.
2. Put `pct_of_plays` and `pct_of_minutes` both on Rows (dual bars) so the
   contrast is visible: swipes are ~64% of plays but ~2% of minutes.
3. Sort tiers manually: swipe → skip → engaged (right-click axis → Sort →
   manual order).

### Page 3 — When You Listen

**Sheet: Day/Hour Heatmap** (data source: `Day/Hour Heatmap`)
1. `hour` → Columns, `day_of_week` → Rows.
2. Marks type: `Square`. Drag `minutes_listened` to Color.
3. Fix the day order: right-click the `day_of_week` axis/pill → `Sort` →
   manual order Mon–Sun (default alphabetical is wrong here).

**Sheet: Skip Rate by Hour** (data source: `Skip by Hour`)
- `hour` → Columns, `skip_rate_pct` → Rows → line or bar chart.

### Page 4 — Who You Listen To

**Sheet: Artist Concentration (Pareto)** (data source: `Artist
Concentration`)
- Fastest option: `artist_rank` → Columns (continuous), dual-axis with
  `minutes_listened` as bars and the precomputed `cumulative_pct_of_total`
  as a line (`Synchronize Axis` on the line's right axis).
- To demonstrate Tableau's own calc engine instead of relying on the
  precomputed SQL column: replace the line with a **table calculation** —
  drag `minutes_listened` to the line, right-click → `Quick Table
  Calculation → Running Total`, then right-click again → `Add Secondary
  Calculation → Percent of Total`. Either approach is legitimate; the table
  calc version is a slightly stronger Tableau-skill signal if you have
  time.
- Consider filtering to top 30-50 artists (`artist_rank <= 50`) so the bar
  chart stays readable — 2,207 artists on one axis is unreadable.

**Sheet: New Artists by Month** (data source: `New Artists`)
- `month` → Columns, `new_artists_discovered` → Rows → bar chart.

## 3. Assemble the dashboards

`Dashboard (menu) → New Dashboard` — one per page above (4 total).
- Drag the 1-2 sheets for that page onto the canvas.
- Add a title text box at the top (e.g. "Engagement: Saved vs. Not Saved").
- Dashboard size: `Fixed size → Automatic` or a fixed `1366 x 768` if you
  want consistent export/screenshot dimensions.
- On Page 1's dashboard, show the `Metric` parameter control so it's
  interactive.

Order the 4 dashboard tabs at the bottom to match the page order above —
that's the narrative order you want a recruiter clicking through.

## 4. Publish to Tableau Public

`File → Save to Tableau Public As...` → sign in (free account if you don't
have one) → name the workbook (e.g. "Personal Spotify Listening Behavior
Analysis") → Publish.

Grab the shareable link from your Tableau Public profile page afterward.

## 5. Last step

Send me the published link — I'll add it plus a screenshot to the repo
README and finalize the resume bullet wording against what actually shipped.
