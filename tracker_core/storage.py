"""Versioned, local-only file storage with no external dependencies."""

from __future__ import annotations

import os
import re
import tempfile
from datetime import date, datetime
from pathlib import Path
from uuid import uuid4

SCHEMA_VERSION = 1


class TrackerError(ValueError):
    pass


def _atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent, text=True)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_name, path)
    except BaseException:
        Path(temp_name).unlink(missing_ok=True)
        raise


def _is_inside_git(path: Path) -> bool:
    return any((ancestor / ".git").exists() for ancestor in (path, *path.parents))


def assert_safe_new_data_dir(data_dir: Path, repo_root: Path) -> Path:
    data_dir = data_dir.expanduser().resolve()
    repo_root = repo_root.resolve()
    if not data_dir.is_absolute():
        raise TrackerError("--data-dir must be an absolute path")
    if data_dir == repo_root or repo_root in data_dir.parents:
        raise TrackerError("data directory must be outside the repository")
    if data_dir.exists() and any(data_dir.iterdir()):
        raise TrackerError("refusing non-empty data directory; use tracker migrate instead")
    if _is_inside_git(data_dir.parent):
        raise TrackerError("refusing a path inside a Git worktree")
    return data_dir


def profile_path(data_dir: Path) -> Path:
    return data_dir / "profile.yaml"


def write_project_pointer(project_dir: Path, data_dir: Path) -> Path:
    pointer = project_dir.resolve() / ".tracker-data-dir"
    if pointer.exists():
        raise TrackerError(f"project data pointer already exists at {pointer}; refusing to overwrite it")
    _atomic_write(pointer, f"{data_dir.resolve()}\n")
    return pointer


def init_data_dir(data_dir: Path, repo_root: Path, profile: dict[str, str]) -> list[Path]:
    data_dir = assert_safe_new_data_dir(data_dir, repo_root)
    paths = [profile_path(data_dir), data_dir / "meals", data_dir / "weights", data_dir / ".gitignore"]
    if data_dir.exists():
        for path in paths:
            if path.exists():
                raise TrackerError("refusing to overwrite existing tracker files")
    data_dir.mkdir(parents=True, exist_ok=True)
    ordered = {
        "schema_version": str(SCHEMA_VERSION),
        "timezone": profile.get("timezone", "Europe/Berlin"),
        "locale": profile.get("locale", "de-DE"),
        "goal": profile.get("goal", "maintain"),
        "daily_calorie_target": profile.get("daily_calorie_target", "2000"),
        "protein_target_g": profile.get("protein_target_g", "150"),
        "weekend_buffer_kcal": profile.get("weekend_buffer_kcal", "0"),
        "calibration_enabled": "true",
    }
    _atomic_write(profile_path(data_dir), "# Sensitive health-related personal data. Keep this directory private.\n" + "".join(f"{k}: {v}\n" for k, v in ordered.items()))
    (data_dir / "meals").mkdir()
    (data_dir / "weights").mkdir()
    _atomic_write(data_dir / ".gitignore", "*\n!.gitignore\n")
    return paths


def load_profile(data_dir: Path) -> dict[str, str]:
    path = profile_path(data_dir)
    if not path.exists():
        raise TrackerError(f"no tracker profile at {path}; run tracker init first")
    result: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if ":" in line and not line.lstrip().startswith("#"):
            key, value = line.split(":", 1)
            result[key.strip()] = value.strip()
    if result.get("schema_version") != str(SCHEMA_VERSION):
        raise TrackerError("unsupported schema version; run tracker migrate")
    return result


def save_profile(data_dir: Path, profile: dict[str, str]) -> None:
    _atomic_write(profile_path(data_dir), "# Sensitive health-related personal data. Keep this directory private.\n" + "".join(f"{k}: {v}\n" for k, v in profile.items()))


def archive_profile(data_dir: Path) -> Path:
    source = profile_path(data_dir)
    target = data_dir / "profile-history" / f"{datetime.now().strftime('%Y%m%dT%H%M%S')}-profile.yaml"
    _atomic_write(target, source.read_text(encoding="utf-8"))
    return target


def iso_week(day: date) -> str:
    year, week, _ = day.isocalendar()
    return f"{year}-KW{week:02d}"


def meal_file(data_dir: Path, day: date) -> Path:
    return data_dir / "meals" / f"{iso_week(day)}.md"


def add_meal(data_dir: Path, *, when: datetime, name: str, kcal: float, protein_g: float, status: str, source: str) -> str:
    if status not in {"actual", "estimated", "planned"}:
        raise TrackerError("status must be actual, estimated, or planned")
    record_id = str(uuid4())
    path = meal_file(data_dir, when.date())
    if not path.exists():
        _atomic_write(path, f"# Meals {iso_week(when.date())}\n\n<!-- schema_version: {SCHEMA_VERSION} -->\n\n| id | local_time | name | kcal | protein_g | status | source |\n|---|---|---|---:|---:|---|---|\n")
    row = f"| {record_id} | {when.isoformat(timespec='minutes')} | {name.replace('|', '/')} | {kcal:.2f} | {protein_g:.2f} | {status} | {source.replace('|', '/')} |\n"
    with path.open("a", encoding="utf-8") as handle:
        handle.write(row)
    return record_id


def _table_rows(path: Path) -> list[list[str]]:
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.startswith("|") or "---" in line or " id " in line:
            continue
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if cells:
            rows.append(cells)
    return rows


def all_meals(data_dir: Path) -> list[dict[str, str]]:
    records = []
    for path in sorted((data_dir / "meals").glob("*.md")):
        for row in _table_rows(path):
            if len(row) == 7:
                records.append(dict(zip(("id", "local_time", "name", "kcal", "protein_g", "status", "source"), row)))
    return records


def confirm_meal(data_dir: Path, record_id: str) -> None:
    for path in (data_dir / "meals").glob("*.md"):
        text = path.read_text(encoding="utf-8")
        pattern = rf"(\|\s*{re.escape(record_id)}\s*\|[^\n]*?\|\s*)planned(\s*\|)"
        updated, count = re.subn(pattern, r"\1actual\2", text)
        if count:
            _atomic_write(path, updated)
            return
    raise TrackerError("planned meal record not found")


def weight_file(data_dir: Path, day: date) -> Path:
    return data_dir / "weights" / f"{day.year}.md"


def add_weight(data_dir: Path, *, when: datetime, kg: float, condition: str, body_fat_percent: float | None = None) -> str:
    record_id = str(uuid4())
    path = weight_file(data_dir, when.date())
    if not path.exists():
        _atomic_write(path, f"# Weights {when.year}\n\n<!-- schema_version: {SCHEMA_VERSION}; body composition values are device estimates -->\n\n| id | local_time | kg | body_fat_percent | condition |\n|---|---|---:|---:|---|\n")
    bfp = "" if body_fat_percent is None else f"{body_fat_percent:.2f}"
    with path.open("a", encoding="utf-8") as handle:
        handle.write(f"| {record_id} | {when.isoformat(timespec='minutes')} | {kg:.2f} | {bfp} | {condition.replace('|', '/')} |\n")
    return record_id


def all_weights(data_dir: Path) -> list[dict[str, str]]:
    records = []
    for path in sorted((data_dir / "weights").glob("*.md")):
        for row in _table_rows(path):
            if len(row) == 5:
                records.append(dict(zip(("id", "local_time", "kg", "body_fat_percent", "condition"), row)))
    return sorted(records, key=lambda item: item["local_time"])


def validate_data(data_dir: Path) -> None:
    load_profile(data_dir)
    for row in all_meals(data_dir):
        try:
            datetime.fromisoformat(row["local_time"])
            float(row["kcal"])
            float(row["protein_g"])
        except ValueError as error:
            raise TrackerError(f"invalid meal record {row['id']}: {error}") from error
        if row["status"] not in {"actual", "estimated", "planned"}:
            raise TrackerError(f"invalid meal status for {row['id']}")
    for row in all_weights(data_dir):
        try:
            datetime.fromisoformat(row["local_time"])
            float(row["kg"])
            if row["body_fat_percent"]:
                float(row["body_fat_percent"])
        except ValueError as error:
            raise TrackerError(f"invalid weight record {row['id']}: {error}") from error
