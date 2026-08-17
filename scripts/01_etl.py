"""
ETL: raw Spotify GDPR export JSON -> cleaned SQLite database.

Sources (data/raw/):
  StreamingHistory_music_0.json .. _3.json  -> per-play streaming events
  YourLibrary.json                          -> saved ("liked") tracks
  Playlist1.json                            -> user playlists + their tracks

Output: data/processed/spotify.db (SQLite)

Null / data-quality decisions (documented, mirrors the Netflix project's
null-handling write-up):
  - msPlayed == 0 rows are dropped: these are non-plays (app opened/closed
    on a track with no audio actually rendered) and would distort skip-rate
    and listening-time metrics if kept.
  - Exact duplicate rows (same artist/track/endTime/msPlayed) are dropped;
    Spotify's export occasionally double-logs an event.
  - endTime is parsed as UTC-naive local time per Spotify's export format
    ("YYYY-MM-DD HH:MM"); no timezone conversion is applied since the
    export does not include a timezone.
  - Track/artist names are kept as-is (no fuzzy de-duplication of remaster/
    live versions) - that's a deliberate scope decision, not an oversight,
    and is called out in the README as a limitation.
"""
import json
import sqlite3
from pathlib import Path

import pandas as pd

RAW = Path(__file__).resolve().parent.parent / "data" / "raw"
PROCESSED = Path(__file__).resolve().parent.parent / "data" / "processed"
DB_PATH = PROCESSED / "spotify.db"

SKIP_THRESHOLD_MS = 30_000  # <30s counted as a skip (industry-common definition)
SWIPE_THRESHOLD_MS = 5_000  # <5s: near-instant, consistent with swiping past a
                             # track in Spotify's short-form discovery feed
                             # rather than a deliberate listen-then-reject


def load_streaming_history() -> pd.DataFrame:
    frames = []
    for f in sorted(RAW.glob("StreamingHistory_music_*.json")):
        with open(f, encoding="utf-8") as fh:
            frames.append(pd.DataFrame(json.load(fh)))
    df = pd.concat(frames, ignore_index=True)

    before = len(df)
    df = df[df["msPlayed"] > 0].copy()
    dropped_zero = before - len(df)

    before = len(df)
    df = df.drop_duplicates(subset=["artistName", "trackName", "endTime", "msPlayed"])
    dropped_dupes = before - len(df)

    df["endTime"] = pd.to_datetime(df["endTime"], format="%Y-%m-%d %H:%M")
    df["date"] = df["endTime"].dt.date
    df["hour"] = df["endTime"].dt.hour
    df["day_of_week"] = df["endTime"].dt.day_name()
    df["is_weekend"] = df["endTime"].dt.dayofweek >= 5
    df["month"] = df["endTime"].dt.to_period("M").astype(str)
    df["minutes_played"] = df["msPlayed"] / 60_000
    df["is_skip"] = df["msPlayed"] < SKIP_THRESHOLD_MS
    df["engagement_tier"] = pd.cut(
        df["msPlayed"],
        bins=[-1, SWIPE_THRESHOLD_MS, SKIP_THRESHOLD_MS, float("inf")],
        labels=["swipe", "skip", "engaged"],
    ).astype(str)

    df = df.rename(columns={
        "artistName": "artist_name",
        "trackName": "track_name",
        "endTime": "end_time",
        "msPlayed": "ms_played",
    })

    print(f"[streaming_history] loaded {before + dropped_zero + dropped_dupes} raw rows, "
          f"dropped {dropped_zero} zero-length plays, {dropped_dupes} exact duplicates, "
          f"kept {len(df)}")

    return df[[
        "artist_name", "track_name", "end_time", "date", "hour", "day_of_week",
        "is_weekend", "month", "ms_played", "minutes_played", "is_skip", "engagement_tier",
    ]]


def load_library() -> pd.DataFrame:
    with open(RAW / "YourLibrary.json", encoding="utf-8") as fh:
        data = json.load(fh)
    df = pd.DataFrame(data.get("tracks", []))
    before = len(df)
    df = df.dropna(subset=["track", "artist"])
    dropped_null = before - len(df)

    # The export logs a save event per (track, source album) combo, so the
    # same track can appear several times (e.g. saved from a deluxe reissue
    # and the original album). De-dupe on artist+track since downstream
    # analysis treats "is this track saved?" as a yes/no flag, not a count.
    before_dedupe = len(df)
    df = df.drop_duplicates(subset=["artist", "track"])
    dropped_dupes = before_dedupe - len(df)

    print(f"[library_tracks] loaded {before} rows, dropped {dropped_null} missing track/artist "
          f"and {dropped_dupes} duplicate saves, kept {len(df)}")
    return df.rename(columns={"artist": "artist_name", "track": "track_name", "album": "album_name"})


def load_playlists() -> tuple[pd.DataFrame, pd.DataFrame]:
    with open(RAW / "Playlist1.json", encoding="utf-8") as fh:
        data = json.load(fh)

    playlists_rows = []
    items_rows = []
    for p in data["playlists"]:
        name = p.get("name")
        if not name:
            continue  # unnamed/system playlists carry no analytical value
        playlists_rows.append({
            "playlist_name": name,
            "last_modified_date": p.get("lastModifiedDate"),
            "num_followers": p.get("numberOfFollowers", 0),
            "num_tracks": len(p.get("items", [])),
        })
        for item in p.get("items", []):
            track = item.get("track")
            if not track:
                continue
            items_rows.append({
                "playlist_name": name,
                "artist_name": track.get("artistName"),
                "track_name": track.get("trackName"),
                "album_name": track.get("albumName"),
                "added_date": item.get("addedDate"),
            })

    playlists_df = pd.DataFrame(playlists_rows)
    items_df = pd.DataFrame(items_rows).dropna(subset=["artist_name", "track_name"])
    print(f"[playlists] {len(playlists_df)} playlists, {len(items_df)} playlist-track rows")
    return playlists_df, items_df


def main():
    PROCESSED.mkdir(parents=True, exist_ok=True)
    streams = load_streaming_history()
    library = load_library()
    playlists, playlist_tracks = load_playlists()

    conn = sqlite3.connect(DB_PATH)
    streams.to_sql("streams", conn, if_exists="replace", index=False)
    library.to_sql("library_tracks", conn, if_exists="replace", index=False)
    playlists.to_sql("playlists", conn, if_exists="replace", index=False)
    playlist_tracks.to_sql("playlist_tracks", conn, if_exists="replace", index=False)

    conn.execute("CREATE INDEX IF NOT EXISTS idx_streams_date ON streams(date)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_streams_artist ON streams(artist_name)")
    conn.commit()
    conn.close()

    print(f"\nWrote {DB_PATH}")
    print(f"  streams:          {len(streams):,} rows")
    print(f"  library_tracks:   {len(library):,} rows")
    print(f"  playlists:        {len(playlists):,} rows")
    print(f"  playlist_tracks:  {len(playlist_tracks):,} rows")


if __name__ == "__main__":
    main()
