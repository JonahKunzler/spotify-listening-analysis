"""
Run the analysis queries and export each result as a CSV Tableau can connect
to directly (data/processed/tableau/*.csv). Keeping Tableau on flat derived
tables - rather than pointing it at raw SQLite - keeps the dashboard fast and
makes each chart traceable back to one named, version-controlled query.
"""
import sqlite3
from pathlib import Path

import pandas as pd

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "processed" / "spotify.db"
OUT_DIR = Path(__file__).resolve().parent.parent / "data" / "processed" / "tableau"

QUERIES = {
    "skip_rate_by_hour": """
        SELECT hour, COUNT(*) AS plays,
               ROUND(100.0 * SUM(is_skip) / COUNT(*), 2) AS skip_rate_pct
        FROM streams GROUP BY hour ORDER BY hour
    """,
    "monthly_listening_trend": """
        SELECT month, ROUND(SUM(minutes_played) / 60.0, 1) AS hours_listened,
               COUNT(DISTINCT artist_name) AS unique_artists, COUNT(*) AS plays
        FROM streams GROUP BY month ORDER BY month
    """,
    "artist_concentration": """
        WITH artist_minutes AS (
            SELECT artist_name, SUM(minutes_played) AS minutes
            FROM streams GROUP BY artist_name
        ), ranked AS (
            SELECT artist_name, minutes,
                   SUM(minutes) OVER (ORDER BY minutes DESC) AS running_total,
                   SUM(minutes) OVER () AS grand_total,
                   ROW_NUMBER() OVER (ORDER BY minutes DESC) AS artist_rank
            FROM artist_minutes
        )
        SELECT artist_rank, artist_name, ROUND(minutes, 1) AS minutes_listened,
               ROUND(100.0 * running_total / grand_total, 1) AS cumulative_pct_of_total
        FROM ranked ORDER BY artist_rank
    """,
    "new_artists_by_month": """
        WITH first_play AS (
            SELECT artist_name, MIN(date) AS first_play_date
            FROM streams GROUP BY artist_name
        )
        SELECT strftime('%Y-%m', first_play_date) AS month,
               COUNT(*) AS new_artists_discovered
        FROM first_play GROUP BY month ORDER BY month
    """,
    "saved_vs_engagement": """
        SELECT CASE WHEN l.track_name IS NOT NULL THEN 'Saved to Library' ELSE 'Not Saved' END AS saved_status,
               COUNT(*) AS plays,
               ROUND(AVG(s.minutes_played), 2) AS avg_minutes_played,
               ROUND(100.0 * SUM(CASE WHEN s.ms_played >= 30000 THEN 1 ELSE 0 END) / COUNT(*), 2) AS engaged_rate_pct
        FROM streams s
        LEFT JOIN library_tracks l ON s.artist_name = l.artist_name AND s.track_name = l.track_name
        GROUP BY saved_status
    """,
    "engagement_tiers": """
        SELECT engagement_tier, COUNT(*) AS plays,
               ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM streams), 1) AS pct_of_plays,
               ROUND(SUM(minutes_played), 1) AS total_minutes,
               ROUND(100.0 * SUM(minutes_played) / (SELECT SUM(minutes_played) FROM streams), 1) AS pct_of_minutes
        FROM streams GROUP BY engagement_tier
    """,
    "top_tracks": """
        SELECT artist_name, track_name, COUNT(*) AS play_count,
               ROUND(SUM(minutes_played), 1) AS total_minutes
        FROM streams GROUP BY artist_name, track_name
        ORDER BY total_minutes DESC LIMIT 25
    """,
    "day_hour_heatmap": """
        SELECT day_of_week, hour, COUNT(*) AS plays,
               ROUND(SUM(minutes_played), 1) AS minutes_listened
        FROM streams GROUP BY day_of_week, hour
    """,
}


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    for name, query in QUERIES.items():
        df = pd.read_sql(query, conn)
        out_path = OUT_DIR / f"{name}.csv"
        df.to_csv(out_path, index=False)
        print(f"  {out_path.name}: {len(df)} rows")
    conn.close()
    print(f"\nExported {len(QUERIES)} datasets to {OUT_DIR}")


if __name__ == "__main__":
    main()
