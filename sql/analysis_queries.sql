-- Spotify Listening Behavior Analysis
-- Run against data/processed/spotify.db
-- Centerpiece question: what predicts a skip (<30s play)?
-- Supporting questions: listening volume trends, artist concentration, discovery.

-- ============================================================
-- 1. Overall skip rate
-- ============================================================
SELECT
    ROUND(100.0 * SUM(is_skip) / COUNT(*), 2) AS skip_rate_pct,
    COUNT(*) AS total_plays
FROM streams;

-- ============================================================
-- 2. Skip rate by hour of day (when are you most likely to bail on a track?)
-- ============================================================
SELECT
    hour,
    COUNT(*) AS plays,
    ROUND(100.0 * SUM(is_skip) / COUNT(*), 2) AS skip_rate_pct
FROM streams
GROUP BY hour
ORDER BY hour;

-- ============================================================
-- 3. Skip rate: weekday vs weekend
-- ============================================================
SELECT
    CASE WHEN is_weekend THEN 'Weekend' ELSE 'Weekday' END AS day_type,
    COUNT(*) AS plays,
    ROUND(100.0 * SUM(is_skip) / COUNT(*), 2) AS skip_rate_pct,
    ROUND(AVG(minutes_played), 2) AS avg_minutes_played
FROM streams
GROUP BY day_type;

-- ============================================================
-- 4. Skip rate by artist (min. 20 plays, worst offenders)
-- ============================================================
SELECT
    artist_name,
    COUNT(*) AS plays,
    ROUND(100.0 * SUM(is_skip) / COUNT(*), 2) AS skip_rate_pct
FROM streams
GROUP BY artist_name
HAVING COUNT(*) >= 20
ORDER BY skip_rate_pct DESC
LIMIT 20;

-- ============================================================
-- 5. Monthly listening volume trend (hours + unique artists)
-- ============================================================
SELECT
    month,
    ROUND(SUM(minutes_played) / 60.0, 1) AS hours_listened,
    COUNT(DISTINCT artist_name) AS unique_artists,
    COUNT(*) AS plays
FROM streams
GROUP BY month
ORDER BY month;

-- ============================================================
-- 6. Artist concentration (Pareto / 80-20 check)
-- ============================================================
WITH artist_minutes AS (
    SELECT artist_name, SUM(minutes_played) AS minutes
    FROM streams
    GROUP BY artist_name
),
ranked AS (
    SELECT
        artist_name,
        minutes,
        SUM(minutes) OVER (ORDER BY minutes DESC) AS running_total,
        SUM(minutes) OVER () AS grand_total,
        ROW_NUMBER() OVER (ORDER BY minutes DESC) AS artist_rank
    FROM artist_minutes
)
SELECT
    artist_rank,
    artist_name,
    ROUND(minutes, 1) AS minutes_listened,
    ROUND(100.0 * running_total / grand_total, 1) AS cumulative_pct_of_total
FROM ranked
ORDER BY artist_rank
LIMIT 30;

-- ============================================================
-- 7. New-artist discovery per month (first time each artist appears)
-- ============================================================
WITH first_play AS (
    SELECT artist_name, MIN(date) AS first_play_date
    FROM streams
    GROUP BY artist_name
)
SELECT
    strftime('%Y-%m', first_play_date) AS month,
    COUNT(*) AS new_artists_discovered
FROM first_play
GROUP BY month
ORDER BY month;

-- ============================================================
-- 8. [HEADLINE FINDING] Library-saved tracks vs. everything else:
-- are the tracks you bothered to save the ones you actually engage with?
-- Validated with a chi-square test in scripts/02_stats_test.py
-- (p ~ 1.33e-240, Cramer's V = 0.18): saved tracks are played to
-- completion (>=30s) at ~30% vs. ~11% for everything else.
-- ============================================================
SELECT
    CASE WHEN l.track_name IS NOT NULL THEN 'Saved to Library' ELSE 'Not Saved' END AS saved_status,
    COUNT(*) AS plays,
    ROUND(AVG(s.minutes_played), 2) AS avg_minutes_played,
    ROUND(100.0 * SUM(CASE WHEN s.ms_played >= 30000 THEN 1 ELSE 0 END) / COUNT(*), 2) AS engaged_rate_pct
FROM streams s
LEFT JOIN library_tracks l
    ON s.artist_name = l.artist_name AND s.track_name = l.track_name
GROUP BY saved_status;

-- ============================================================
-- 8b. Engagement tiers overall (swipe <5s / skip 5-30s / engaged >=30s)
-- Most raw "plays" in this export are near-instant swipes through Spotify's
-- short-form discovery feed, not deliberate listens - they inflate a naive
-- play count without meaningfully contributing to listening time.
-- ============================================================
SELECT
    engagement_tier,
    COUNT(*) AS plays,
    ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM streams), 1) AS pct_of_plays,
    ROUND(SUM(minutes_played), 1) AS total_minutes,
    ROUND(100.0 * SUM(minutes_played) / (SELECT SUM(minutes_played) FROM streams), 1) AS pct_of_minutes
FROM streams
GROUP BY engagement_tier
ORDER BY CASE engagement_tier WHEN 'swipe' THEN 1 WHEN 'skip' THEN 2 ELSE 3 END;

-- ============================================================
-- 9. Top 10 tracks by total listening time
-- ============================================================
SELECT
    artist_name,
    track_name,
    COUNT(*) AS play_count,
    ROUND(SUM(minutes_played), 1) AS total_minutes
FROM streams
GROUP BY artist_name, track_name
ORDER BY total_minutes DESC
LIMIT 10;

-- ============================================================
-- 10. Day-of-week x hour heatmap source (for Tableau)
-- ============================================================
SELECT
    day_of_week,
    hour,
    COUNT(*) AS plays,
    ROUND(SUM(minutes_played), 1) AS minutes_listened
FROM streams
GROUP BY day_of_week, hour;
