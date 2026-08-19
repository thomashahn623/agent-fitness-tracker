from __future__ import annotations

import argparse
import os
import sys
from datetime import datetime
from pathlib import Path

from .storage import TrackerError, add_meal, add_weight, all_meals, all_weights, archive_profile, confirm_meal, init_data_dir, load_profile, save_profile, validate_data, write_project_pointer

REPO_ROOT = Path(__file__).resolve().parents[1]


def _data_dir(value: str | None) -> Path:
    if value:
        return Path(value).expanduser().resolve()
    if configured := os.environ.get("TRACKER_DATA_DIR"):
        return Path(configured).expanduser().resolve()
    for directory in (Path.cwd(), *Path.cwd().parents):
        pointer = directory / ".tracker-data-dir"
        if pointer.exists():
            target = Path(pointer.read_text(encoding="utf-8").strip()).expanduser()
            if target.is_absolute():
                return target.resolve()
            raise TrackerError(f"project data pointer must contain an absolute path: {pointer}")
    raise TrackerError("no data directory configured; run tracker init here or pass --data-dir")


def _now(value: str | None) -> datetime:
    return datetime.fromisoformat(value) if value else datetime.now().astimezone()


def _profile_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--timezone", default="Europe/Berlin")
    parser.add_argument("--locale", default="de-DE")
    parser.add_argument("--goal", choices=("lose", "maintain", "gain"), default="maintain")
    parser.add_argument("--daily-calorie-target", type=int, default=2000)
    parser.add_argument("--protein-target-g", type=int, default=150)
    parser.add_argument("--weekend-buffer-kcal", type=int, default=0)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="tracker", description="Private, local-first calorie and weight tracker")
    sub = parser.add_subparsers(dest="command", required=True)
    init = sub.add_parser("init", help="create a new private tracker data directory")
    init.add_argument("--data-dir", required=True)
    init.add_argument("--no-project-pointer", action="store_true", help="do not write a local .tracker-data-dir pointer in the current project")
    _profile_args(init)
    meal = sub.add_parser("meal", help="record meals")
    meal_sub = meal.add_subparsers(dest="meal_command", required=True)
    add = meal_sub.add_parser("add")
    add.add_argument("--data-dir"); add.add_argument("--name", required=True)
    add.add_argument("--kcal", type=float, required=True); add.add_argument("--protein-g", type=float, required=True)
    add.add_argument("--status", choices=("actual", "estimated", "planned"), default="actual")
    add.add_argument("--source", default="user"); add.add_argument("--at")
    confirm = meal_sub.add_parser("confirm"); confirm.add_argument("--data-dir"); confirm.add_argument("record_id")
    weight = sub.add_parser("weight", help="record weights")
    weight_sub = weight.add_subparsers(dest="weight_command", required=True)
    weight_add = weight_sub.add_parser("add")
    weight_add.add_argument("--data-dir"); weight_add.add_argument("--kg", type=float, required=True)
    weight_add.add_argument("--condition", default="condition not documented"); weight_add.add_argument("--body-fat-percent", type=float); weight_add.add_argument("--at")
    status = sub.add_parser("status", help="show current actual/forecast totals")
    status.add_argument("--data-dir")
    calibration = sub.add_parser("calibrate", help="produce or apply a conservative budget proposal")
    calibration.add_argument("--data-dir"); calibration.add_argument("--dry-run", action="store_true"); calibration.add_argument("--apply", action="store_true"); calibration.add_argument("--yes", action="store_true")
    validate = sub.add_parser("validate", help="validate tracker files")
    validate.add_argument("--data-dir")
    return parser


def status(data_dir: Path) -> str:
    profile = load_profile(data_dir)
    meals = all_meals(data_dir)
    today = datetime.now().date().isoformat()
    today_rows = [row for row in meals if row["local_time"].startswith(today)]
    actual = [row for row in today_rows if row["status"] in {"actual", "estimated"}]
    planned = [row for row in today_rows if row["status"] == "planned"]
    kcal = sum(float(row["kcal"]) for row in actual); protein = sum(float(row["protein_g"]) for row in actual)
    forecast = kcal + sum(float(row["kcal"]) for row in planned)
    weights = all_weights(data_dir)
    latest = weights[-1]["kg"] if weights else "no weight logged"
    return (f"Today actual: {kcal:.0f} kcal / {protein:.1f} g protein; target {profile['daily_calorie_target']} kcal / {profile['protein_target_g']} g. "
            f"Planned forecast: {forecast:.0f} kcal. Latest weight: {latest} kg.")


def calibrate(data_dir: Path, apply: bool, yes: bool) -> str:
    profile = load_profile(data_dir); weights = all_weights(data_dir); meals = all_meals(data_dir)
    actual = [row for row in meals if row["status"] in {"actual", "estimated"}]
    meal_days = {row["local_time"][:10] for row in actual}
    if len(weights) < 3 or len(meal_days) < 21:
        return "Calibration needs at least three weigh-ins and 21 actual/estimated meal records; no changes made."
    first = datetime.fromisoformat(weights[0]["local_time"]); last = datetime.fromisoformat(weights[-1]["local_time"])
    if (last - first).days < 20:
        return "Calibration needs a weight span of at least 21 days; no changes made."
    avg_intake = sum(float(row["kcal"]) for row in actual) / len(actual)
    weekly_rate = (float(weights[-1]["kg"]) - float(weights[0]["kg"])) / ((last - first).days / 7)
    estimated_tdee = round(avg_intake + weekly_rate * 1100)
    old = int(profile["daily_calorie_target"])
    proposal = max(old - 150, min(old + 150, estimated_tdee - (350 if profile["goal"] == "lose" else 0)))
    text = f"Proposal: {proposal} kcal/day (current {old}); estimated TDEE {estimated_tdee}; observed rate {weekly_rate:.2f} kg/week."
    if not apply:
        return text + " Dry run only; no changes made."
    if not yes:
        raise TrackerError(text + " Re-run with --apply --yes to confirm.")
    archive_profile(data_dir)
    profile["daily_calorie_target"] = str(proposal)
    profile["calibrated_at"] = datetime.now().date().isoformat()
    save_profile(data_dir, profile)
    return text + " Applied after explicit confirmation."


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "init":
            data_dir = _data_dir(args.data_dir)
            paths = init_data_dir(data_dir, REPO_ROOT, {key: str(getattr(args, key)) for key in ("timezone", "locale", "goal", "daily_calorie_target", "protein_target_g", "weekend_buffer_kcal")})
            if not args.no_project_pointer:
                paths.append(write_project_pointer(Path.cwd(), data_dir))
            print("Created private tracker data:\n" + "\n".join(str(path) for path in paths))
        elif args.command == "meal" and args.meal_command == "add":
            print(add_meal(_data_dir(args.data_dir), when=_now(args.at), name=args.name, kcal=args.kcal, protein_g=args.protein_g, status=args.status, source=args.source))
        elif args.command == "meal":
            confirm_meal(_data_dir(args.data_dir), args.record_id); print("Meal confirmed as actual.")
        elif args.command == "weight":
            print(add_weight(_data_dir(args.data_dir), when=_now(args.at), kg=args.kg, condition=args.condition, body_fat_percent=args.body_fat_percent))
        elif args.command == "status":
            print(status(_data_dir(args.data_dir)))
        elif args.command == "calibrate":
            print(calibrate(_data_dir(args.data_dir), args.apply, args.yes))
        else:
            validate_data(_data_dir(args.data_dir)); print("Tracker files are valid.")
        return 0
    except TrackerError as error:
        print(f"Error: {error}", file=sys.stderr); return 2


if __name__ == "__main__":
    raise SystemExit(main())
