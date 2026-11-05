"""Create timestamped copies of the workbook before a write."""

from datetime import datetime
from pathlib import Path
from shutil import copy2

from app_paths import project_dir
from config import MASTER_FILE as CONFIGURED_MASTER_FILE


PROJECT_DIR = project_dir()
DEFAULT_MASTER_FILE = PROJECT_DIR / CONFIGURED_MASTER_FILE
BACKUP_FOLDER = PROJECT_DIR / "backups"


def create_backup(master_file=DEFAULT_MASTER_FILE):
    source_file = Path(master_file)
    if not source_file.exists():
        return None

    BACKUP_FOLDER.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    backup_file = BACKUP_FOLDER / f"{source_file.stem}_{timestamp}{source_file.suffix}"
    copy2(source_file, backup_file)
    return backup_file
