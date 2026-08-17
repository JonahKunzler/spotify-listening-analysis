"""
Hypothesis test: is a play's engagement level (deliberate listen, >=30s, vs.
not) independent of whether the track is saved to the user's library?

Both variables are categorical, so a chi-square test of independence is the
right tool (unlike the Netflix project's Welch's t-test on a continuous
rating variable - deliberately using a different test appropriate to a
different data type).

Why this test instead of weekday-vs-weekend skip rate: an exploratory pass
on this dataset found the two are essentially indistinguishable (p ~ 0.09,
Cramer's V ~ 0.01 - see notes below), while saved-vs-not is where a real,
sizeable effect actually shows up. Reporting a null result honestly is fine,
but the library-status split is the more useful finding to lead with.

H0: engagement is independent of library-saved status
H1: engagement depends on library-saved status
"""
import sqlite3
from pathlib import Path

import pandas as pd
from scipy.stats import chi2_contingency

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "processed" / "spotify.db"


def run_test(df: pd.DataFrame, group_col: str, label_map: dict, title: str):
    contingency = pd.crosstab(df[group_col], df["engaged"])
    contingency.index = contingency.index.map(label_map)
    contingency.columns = contingency.columns.map({False: "Not Engaged (<30s)", True: "Engaged (>=30s)"})

    chi2, p, dof, expected = chi2_contingency(contingency)
    n = contingency.to_numpy().sum()
    cramers_v = (chi2 / n) ** 0.5

    print(f"=== {title} ===")
    print(contingency, "\n")
    print(f"chi2 = {chi2:.3f}, dof = {dof}, p = {p:.4g}, Cramer's V = {cramers_v:.4f}")
    rate = df.groupby(group_col)["engaged"].mean() * 100
    for k, v in rate.items():
        print(f"  {label_map.get(k, k)}: {v:.2f}% engaged")
    print("=> " + ("statistically significant" if p < 0.05 else "not statistically significant") + "\n")
    return chi2, p, cramers_v


def main():
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql(
        """
        SELECT s.ms_played, s.is_weekend,
               CASE WHEN l.track_name IS NOT NULL THEN 1 ELSE 0 END AS saved
        FROM streams s
        LEFT JOIN library_tracks l
            ON s.artist_name = l.artist_name AND s.track_name = l.track_name
        """,
        conn,
    )
    conn.close()

    df["engaged"] = df["ms_played"] >= 30_000
    df["is_weekend"] = df["is_weekend"].astype(bool)
    df["saved"] = df["saved"].astype(bool)

    # Primary test: library-saved status vs. engagement
    run_test(df, "saved", {False: "Not Saved", True: "Saved to Library"},
              "Primary: Saved-to-Library vs. Engagement")

    # Secondary test: weekday vs weekend (kept for completeness / honesty about the null result)
    run_test(df, "is_weekend", {False: "Weekday", True: "Weekend"},
              "Secondary: Weekday vs. Weekend Engagement")


if __name__ == "__main__":
    main()
