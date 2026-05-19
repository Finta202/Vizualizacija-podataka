import argparse
import json
from pathlib import Path

import fastf1
import pandas as pd


DATA_DIR = Path("data")
CACHE_DIR = Path("cache")

DATA_DIR.mkdir(exist_ok=True)
CACHE_DIR.mkdir(exist_ok=True)

fastf1.Cache.enable_cache(str(CACHE_DIR))


CONSTRUCTOR_ADJUSTMENTS = {
    2020: {
        "Racing Point": -15
    }
}


def safe_float(value):
    try:
        if pd.isna(value):
            return 0.0
        return float(value)
    except Exception:
        return 0.0


def load_session_results(year, round_number, session_type):
    try:
        session = fastf1.get_session(year, round_number, session_type)
        session.load(laps=False, telemetry=False, weather=False, messages=False)
        return session.results
    except Exception as error:
        print(f"Preskačem {year} round {round_number} session {session_type}: {error}")
        return None


def generate_constructors(year):
    schedule = fastf1.get_event_schedule(year)
    schedule = schedule[schedule["EventFormat"] != "testing"]

    races = []
    constructor_totals = {}
    constructor_values = {}

    for _, event in schedule.iterrows():
        round_number = int(event["RoundNumber"])
        event_name = event["EventName"]

        if round_number == 0:
            continue

        races.append({
            "round": round_number,
            "race": event_name
        })

        points_by_team = {}

        for session_type in ["S", "R"]:
            results = load_session_results(year, round_number, session_type)

            if results is None or "Points" not in results.columns:
                continue

            for _, row in results.iterrows():
                team = row.get("TeamName", "Unknown")
                points = safe_float(row.get("Points", 0))

                if not team:
                    continue

                points_by_team[team] = points_by_team.get(team, 0) + points

        for team, points in points_by_team.items():
            constructor_totals[team] = constructor_totals.get(team, 0) + points

        for team in constructor_totals.keys():
            constructor_values.setdefault(team, [])

            constructor_values[team].append({
                "round": round_number,
                "race": event_name,
                "points": points_by_team.get(team, 0),
                "total": constructor_totals[team]
            })

    adjustments = CONSTRUCTOR_ADJUSTMENTS.get(year, {})

    constructors = []

    for team, values in constructor_values.items():
        adjustment = adjustments.get(team, 0)

        if adjustment != 0 and values:
            values[-1]["total"] += adjustment

        constructors.append({
            "team": team,
            "finalPoints": values[-1]["total"] if values else 0,
            "values": values
        })

    constructors = sorted(
        constructors,
        key=lambda d: d["finalPoints"],
        reverse=True
    )

    output = {
        "year": year,
        "races": races,
        "constructors": constructors
    }

    output_path = DATA_DIR / f"constructors_{year}.json"

    with output_path.open("w", encoding="utf-8") as file:
        json.dump(output, file, ensure_ascii=False, indent=2)

    print(f"Generated: {output_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--year", type=int, default=2024)
    args = parser.parse_args()

    generate_constructors(args.year)