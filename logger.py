"""Small daily file logger used by the command line and GUI run path."""

from datetime import datetime
from pathlib import Path
import traceback

from app_paths import project_dir

LOG_FOLDER = project_dir() / "logs"
MAX_MESSAGE_LENGTH = 1000


def _short(value):
    text = " ".join(str(value).split())
    if len(text) > MAX_MESSAGE_LENGTH:
        return text[:MAX_MESSAGE_LENGTH] + " …[truncated]"
    return text


def write_log(source, status, records=0, message="", exception=None):
    now = datetime.now()
    log_file = LOG_FOLDER / f"{now:%Y-%m-%d}.log"
    details = _short(message)

    if exception is not None:
        error_text = _short(f"{type(exception).__name__}: {exception}")
        details = f"{details} | {error_text}" if details else error_text

    line = (
        f"{now:%Y-%m-%d %H:%M:%S} | {source} | {status} | "
        f"Records={records} | {details}\n"
    )
    try:
        LOG_FOLDER.mkdir(parents=True, exist_ok=True)
        with log_file.open("a", encoding="utf-8") as file:
            file.write(line)
            if exception is not None and exception.__traceback__ is not None:
                for frame in traceback.extract_tb(exception.__traceback__):
                    file.write(
                        f"    at {frame.filename}:{frame.lineno} in {frame.name}"
                        f" ({_short(frame.line or '')})\n"
                    )
    except OSError as exc:
        print(f"Warning: could not write log file {log_file}: {exc}")
        return None

    return log_file
