"""Per-source due checks and durable completion timestamps."""

import json
import os
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

from app_paths import project_dir


PROJECT_DIR = project_dir()
SOURCES_FILE = PROJECT_DIR / "sources.json"
LAST_RUN_FILE = PROJECT_DIR / "scheduler" / "last_run.json"
SUPPORTED_TYPES = {"pdf", "web", "playwright"}


def validate_sources(sources):
    if not isinstance(sources, list):
        raise ValueError("sources.json must contain a list of sources")
    seen = set()
    for position, source in enumerate(sources, start=1):
        prefix = f"Source #{position}"
        if not isinstance(source, dict):
            raise ValueError(f"{prefix} must be a JSON object")
        name = source.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"{prefix} is missing a nonempty name")
        name = name.strip()
        if name in seen:
            raise ValueError(f"Duplicate source name: {name}")
        seen.add(name)

        source_type = source.get("type")
        if source_type not in SUPPORTED_TYPES:
            raise ValueError(f"{name}: unsupported source type {source_type!r}")
        if not isinstance(source.get("enabled"), bool):
            raise ValueError(f"{name}: enabled must be true or false")
        interval = source.get("interval_hours")
        if isinstance(interval, bool) or not isinstance(interval, (int, float)) or interval <= 0:
            raise ValueError(f"{name}: interval_hours must be a positive number")
        required_location = "path" if source_type == "pdf" and "url" not in source else "url"
        if not isinstance(source.get(required_location), str) or not source[required_location].strip():
            raise ValueError(f"{name}: missing {required_location}")
    return sources


class Scheduler:
    def __init__(self, sources_file=SOURCES_FILE, last_run_file=LAST_RUN_FILE):
        self.sources_file = Path(sources_file)
        self.last_run_file = Path(last_run_file)
        self.sources = []
        self.last_run = {}

    def load_sources(self):
        try:
            with self.sources_file.open("r", encoding="utf-8") as file:
                sources = json.load(file)
        except (OSError, json.JSONDecodeError) as exc:
            raise RuntimeError(f"Cannot load {self.sources_file}: {exc}") from exc
        self.sources = validate_sources(sources)
        return self.sources

    def load_last_run(self):
        if not self.last_run_file.exists():
            self.last_run = {}
            return self.last_run
        try:
            with self.last_run_file.open("r", encoding="utf-8") as file:
                history = json.load(file)
        except (OSError, json.JSONDecodeError) as exc:
            raise RuntimeError(f"Cannot load {self.last_run_file}: {exc}") from exc
        if not isinstance(history, dict):
            raise ValueError(f"{self.last_run_file} must contain a JSON object")
        self.last_run = history
        return self.last_run

    def save_last_run(self):
        self.last_run_file.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temporary_name = tempfile.mkstemp(
            prefix=f".{self.last_run_file.name}_",
            suffix=".tmp",
            dir=self.last_run_file.parent,
        )
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as file:
                json.dump(self.last_run, file, indent=2)
                file.flush()
                os.fsync(file.fileno())
            os.replace(temporary_name, self.last_run_file)
        finally:
            if os.path.exists(temporary_name):
                os.remove(temporary_name)

    def is_due(self, source, now=None):
        if not source["enabled"]:
            return False
        name = source["name"]
        if name not in self.last_run:
            return True
        try:
            last_time = datetime.fromisoformat(self.last_run[name])
        except (TypeError, ValueError):
            # A damaged timestamp should not prevent other sources from running.
            return True
        current_time = now or datetime.now()
        if last_time.tzinfo is not None and current_time.tzinfo is None:
            current_time = datetime.now(last_time.tzinfo)
        elif last_time.tzinfo is None and current_time.tzinfo is not None:
            current_time = current_time.replace(tzinfo=None)
        return current_time >= last_time + timedelta(hours=source["interval_hours"])

    def get_due_sources(self):
        sources = self.load_sources()
        self.load_last_run()
        current_time = datetime.now()
        return [source for source in sources if self.is_due(source, current_time)]

    def mark_completed(self, source_name):
        # Reload to avoid overwriting a newer timestamp written by another run.
        self.load_last_run()
        self.last_run[source_name] = datetime.now().isoformat(timespec="seconds")
        self.save_last_run()


scheduler = Scheduler()
