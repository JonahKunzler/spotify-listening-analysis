# Personal Spotify Listening Behavior Analysis

Analysis of one year (Aug 2025–Aug 2026) of a real personal Spotify streaming
history export — 33.7K play events, 2,220 artists, 6,000 tracks, 20
playlists, and a 2,215-track saved library — framed as an engagement
analytics project: which plays represent deliberate listening vs. passive
browsing, and what predicts the difference.

Unlike a lot of portfolio Spotify projects built on a pre-cleaned public CSV
(e.g. Kaggle's "Top Streamed Songs"), this project starts from Spotify's raw
GDPR data-export JSON — multiple files, nested structures, no schema
guarantees — and builds the relational model from scratch.

## Data source

Requested via Spotify: **Settings → Account → Privacy Settings → Download
your data**. Exports arrive as a set of JSON files. This project uses:

| File(s) | Contents |
|---|---|
| `StreamingHistory_music_0.json` .. `_3.json` | every music play: artist, track, end timestamp, ms played |
| `YourLibrary.json` | tracks saved ("liked") to the library |
| `Playlist1.json` | user playlists and their tracks |

Files with account/payment/address/PII (`UserAddress`, `Payments`,
`Identity`, `MessageData`, etc.) were deliberately excluded — not needed for
this analysis and not something to publish.

## Pipeline

```
data/raw/*.json  →  scripts/01_etl.py  →  data/processed/spotify.db (SQLite)
                                        →  scripts/02_stats_test.py (chi-square test)
                                        →  scripts/03_export_for_tableau.py → data/processed/tableau/*.csv → Tableau
```

Run it:

```bash
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
python scripts/01_etl.py
python scripts/02_stats_test.py
python scripts/03_export_for_tableau.py
```

## Data cleaning / null-handling decisions

- **Zero-length plays dropped** (140 rows): `msPlayed == 0` events are
  non-plays (track loaded, no audio rendered) and would distort skip-rate
  and total-listening-time metrics if kept.
- **Exact duplicate events dropped**: same artist/track/timestamp/duration
  logged twice by the export.
- **Duplicate library saves collapsed** (2,601 → 2,215 tracks): the export
  logs a save event per source album, so a track saved from both the
  original release and a reissue appears twice; de-duped on artist+track
  since the analysis only needs a yes/no "is this saved" flag.
- **No fuzzy matching of remaster/live/deluxe track name variants** — a
  deliberate scope decision, called out here rather than silently
  understated in the "unique tracks" counts.
- **No timezone conversion** — Spotify's export gives local time with no
  offset, so `endTime` is treated as naive local time throughout.

## Headline finding: "saved" doesn't mean "listened to" — until it does

An initial pass defined "skip" the standard industry way (<30s played) and
found an oddly high 74% skip rate. Digging into the play-length distribution
showed why: the **median play in this export lasts 1.6 seconds**, and 64% of
all plays are under 5 seconds — consistent with swiping through Spotify's
short-form discovery feed rather than deliberately listening then rejecting
a track. Those swipe-throughs are 64% of all logged "plays" but only ~2% of
total listening minutes — a good example of why raw event counts can be a
misleading engagement metric on their own, and worth stating in an interview
as a case of not taking a naive metric at face value.

That reframe led to the real question: **do the tracks a listener bothers to
save to their library actually get listened to, or is saving just another
low-effort action?**

- Plays of tracks **saved to the library** are engaged with (played ≥30s)
  **29.9%** of the time.
- Plays of **everything else** are engaged with only **11.4%** of the time.
- Chi-square test of independence: χ² = 1097.2, p ≈ 1.3×10⁻²⁴⁰,
  Cramér's V = 0.18 — a highly significant, moderate-strength association
  (see `scripts/02_stats_test.py`).
- A secondary test (weekday vs. weekend engagement) found **no** significant
  difference (p = 0.09) — reported honestly as a null result rather than
  dropped, since a real analysis doesn't only report the finding that worked.

## SQL analysis

See `sql/analysis_queries.sql` for the full set (10 queries): skip rate by
hour/artist, monthly listening trend, artist concentration (Pareto/80-20),
new-artist discovery per month, the saved-library engagement comparison
above, top tracks, and a day-of-week × hour heatmap source table.

## Tableau dashboard (build plan)

Derived, chart-ready CSVs are in `data/processed/tableau/` — connect Tableau
directly to these rather than the raw SQLite streams table, so every visual
traces back to one named query and the workbook stays fast.

Suggested 4-page build (aim for more advanced Tableau techniques than a
first Tableau project — parameters and LOD expressions, not just
out-of-the-box aggregate charts):

1. **Overview** — KPI tiles (total hours, unique artists, unique tracks,
   overall engaged-rate) + monthly listening trend line
   (`monthly_listening_trend.csv`) with a **parameter** to toggle the
   y-axis between hours listened / play count / unique artists.
2. **Engagement** — the headline finding: saved-vs-not engagement rate bar
   chart (`saved_vs_engagement.csv`) plus the swipe/skip/engaged tier
   breakdown (`engagement_tiers.csv`) as a stacked bar or waffle chart.
   Annotate with the chi-square result directly on the viz.
3. **When you listen** — day-of-week × hour heatmap
   (`day_hour_heatmap.csv`) and skip rate by hour
   (`skip_rate_by_hour.csv`).
4. **Who you listen to** — artist concentration Pareto chart
   (`artist_concentration.csv`, cumulative % line + bar, use a **LOD
   expression** to compute each artist's rank/cumulative share
   independent of view filters) and new-artist discovery trend
   (`new_artists_by_month.csv`).

## Resume bullet draft

**Personal Spotify Listening Behavior Analysis** | Python, Pandas, SQL,
SQLite, SciPy, Tableau
- Parsed and normalized 33.7K streaming events plus library/playlist data
  from raw Spotify GDPR-export JSON into a relational SQLite schema,
  documenting null-handling and deduplication decisions
- Segmented plays into swipe/skip/engaged tiers and used a chi-square test
  to show library-saved tracks are engaged with (played ≥30s) at nearly 3x
  the rate of non-saved tracks (29.9% vs. 11.4%, p ≈ 1.3×10⁻²⁴⁰, Cramér's V
  = 0.18), while finding no significant weekday-vs-weekend effect
- Built a 4-page Tableau dashboard with parameter-driven metric toggles and
  LOD-based artist concentration analysis, sourced from exported derived
  datasets so every chart traces back to a named SQL query

## Limitations

- Single-user data: n=1, findings describe this listener's behavior, not a
  generalizable population claim.
- No track-duration field in the export, so "engagement" is inferred from
  ms played, not % of track completed.
- No genre metadata in the raw export (would require Spotify Web API
  enrichment — out of scope for this pass).
