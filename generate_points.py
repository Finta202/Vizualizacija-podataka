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


def generate_points(year):
    schedule = fastf1.get_event_schedule(year)
    schedule = schedule[schedule["EventFormat"] != "testing"]

    totals = {}
    driver_info = {}
    races = []
    race_rows = []

    for _, event in schedule.iterrows():
        round_number = int(event["RoundNumber"])
        event_name = event["EventName"]

        if round_number == 0:
            continue

        races.append({
            "round": round_number,
            "race": event_name
        })

        # Sprint bodovi, ako postoje
        sprint_results = load_session_results(year, round_number, "S")
        if sprint_results is not None and "Points" in sprint_results.columns:
            for _, row in sprint_results.iterrows():
                code = row.get("Abbreviation")
                if not code:
                    continue

                points = safe_float(row.get("Points", 0))

                driver_info[code] = {
                    "code": code,
                    "name": row.get("FullName", code),
                    "team": row.get("TeamName", "Unknown")
                }

                totals[code] = totals.get(code, 0) + points

                race_rows.append({
                    "round": round_number,
                    "race": event_name,
                    "driver": code,
                    "session": "Sprint",
                    "points": points,
                    "total": totals[code]
                })

        # Race bodovi
        race_results = load_session_results(year, round_number, "R")
        if race_results is None or "Points" not in race_results.columns:
            continue

        for _, row in race_results.iterrows():
            code = row.get("Abbreviation")
            if not code:
                continue

            points = safe_float(row.get("Points", 0))

            driver_info[code] = {
                "code": code,
                "name": row.get("FullName", code),
                "team": row.get("TeamName", "Unknown")
            }

            totals[code] = totals.get(code, 0) + points

            race_rows.append({
                "round": round_number,
                "race": event_name,
                "driver": code,
                "session": "Race",
                "points": points,
                "total": totals[code]
            })

    all_drivers = []

    for code, info in driver_info.items():
        all_drivers.append({
            "driver": code,
            "name": info["name"],
            "team": info["team"],
            "points": totals.get(code, 0)
        })

    standings = sorted(
        all_drivers,
        key=lambda d: d["points"],
        reverse=True
    )

    champion_code = standings[0]["driver"] if standings else None

    series = []

    for driver in standings:
        code = driver["driver"]
        current_total = 0
        values = []

        for race in races:
            round_number = race["round"]

            round_points = sum(
                row["points"]
                for row in race_rows
                if row["driver"] == code and row["round"] == round_number
            )

            current_total += round_points

            values.append({
                "round": round_number,
                "race": race["race"],
                "points": round_points,
                "total": current_total
            })

        series.append({
            "driver": code,
            "name": driver["name"],
            "team": driver["team"],
            "finalPoints": driver["points"],
            "isChampion": code == champion_code,
            "values": values
        })

    output = {
        "year": year,
        "races": races,
        "champion": standings[0] if standings else None,
        "standings": standings,
        "series": series
    }

    output_path = DATA_DIR / f"points_{year}.json"

    with output_path.open("w", encoding="utf-8") as file:
        json.dump(output, file, ensure_ascii=False, indent=2)

    print(f"Generated: {output_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--year", type=int, default=2024)
    args = parser.parse_args()

    generate_points(args.year)