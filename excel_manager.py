"""Workbook updates with backups, preserved sheets, and atomic replacement."""

import os
import tempfile
from datetime import datetime
from pathlib import Path

import pandas as pd
from openpyxl import Workbook, load_workbook
from openpyxl.utils import get_column_letter

from backup_manager import create_backup
from config import MASTER_FILE as CONFIGURED_MASTER_FILE
from app_paths import project_dir
from processor import merge_source_records, normalize_schedule


PROJECT_DIR = project_dir()
MASTER_FILE = PROJECT_DIR / CONFIGURED_MASTER_FILE
SYSTEM_SHEETS = {"Dashboard", "Master Data"}


def auto_resize(sheet):
    for column in sheet.columns:
        letter = get_column_letter(column[0].column)
        length = max((len(str(cell.value)) for cell in column if cell.value is not None), default=0)
        sheet.column_dimensions[letter].width = min(max(length + 2, 10), 60)


def get_workbook():
    MASTER_FILE.parent.mkdir(parents=True, exist_ok=True)
    if MASTER_FILE.exists():
        _assert_workbook_unlocked()
        try:
            return load_workbook(MASTER_FILE)
        except PermissionError as exc:
            raise PermissionError(
                f"Cannot open {MASTER_FILE}; check that it is accessible."
            ) from exc

    workbook = Workbook()
    workbook.active.title = "Dashboard"
    workbook.create_sheet("Master Data")
    return workbook


def _assert_workbook_unlocked():
    lock_files = (
        MASTER_FILE.parent / f".~lock.{MASTER_FILE.name}#",
        MASTER_FILE.parent / f"~${MASTER_FILE.name}",
    )
    active_locks = [path for path in lock_files if path.exists()]
    if active_locks:
        raise PermissionError(
            f"{MASTER_FILE.name} appears to be open in Excel or LibreOffice. "
            "Close the workbook before PortEasy updates it."
        )


def _valid_sheet_name(name):
    if not name or len(name) > 31 or any(char in name for char in "[]:*?/\\"):
        raise ValueError(f"Invalid Excel worksheet name: {name!r}")
    if name in SYSTEM_SHEETS:
        raise ValueError(f"{name!r} is reserved for a workbook summary sheet")


def _existing_source_data(sheet):
    rows = list(sheet.values)
    if len(rows) < 2 or not rows[0]:
        return pd.DataFrame()
    headers = list(rows[0])
    data = [row for row in rows[1:] if any(value is not None for value in row)]
    if not data:
        return pd.DataFrame(columns=headers)
    return pd.DataFrame(data, columns=headers)


def _cell_value(value):
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    if hasattr(value, "item") and callable(value.item):
        try:
            value = value.item()
        except (ValueError, TypeError):
            pass
    return value


def _write_dataframe(sheet, df):
    # Clear old values while keeping worksheet identity, styles, widths, and
    # other sheet-level features intact.
    for row in sheet.iter_rows():
        for cell in row:
            cell.value = None

    if df is None:
        return

    for column_index, column_name in enumerate(df.columns, start=1):
        sheet.cell(row=1, column=column_index, value=str(column_name))

    for row_index, values in enumerate(df.itertuples(index=False, name=None), start=2):
        for column_index, raw_value in enumerate(values, start=1):
            value = _cell_value(raw_value)
            cell = sheet.cell(row=row_index, column=column_index, value=value)
            # External schedule text should never become an Excel formula.
            if isinstance(value, str) and value.startswith("="):
                cell.data_type = "s"

    auto_resize(sheet)


def _get_or_create_sheet(workbook, name, index=None):
    if name in workbook.sheetnames:
        return workbook[name]
    return workbook.create_sheet(name, index=index)


def _read_old_dashboard(workbook):
    if "Dashboard" not in workbook.sheetnames:
        return {}
    rows = list(workbook["Dashboard"].values)
    if not rows:
        return {}
    headers = [str(value or "").strip() for value in rows[0]]
    positions = {header: index for index, header in enumerate(headers)}
    result = {}
    for row in rows[1:]:
        if not row or not row[0]:
            continue
        name = str(row[positions.get("Source", 0)])
        result[name] = {
            "Status": row[positions["Status"]] if "Status" in positions and len(row) > positions["Status"] else "Not updated",
            "Last Updated": row[positions["Last Updated"]] if "Last Updated" in positions and len(row) > positions["Last Updated"] else "",
        }
    return result


def _rebuild_master_data(workbook):
    master_sheet = _get_or_create_sheet(workbook, "Master Data", index=1)
    frames = []
    for name in workbook.sheetnames:
        if name in SYSTEM_SHEETS:
            continue
        data = _existing_source_data(workbook[name])
        if data.empty:
            continue
        if "SOURCE" in data.columns:
            data = data.drop(columns=["SOURCE"])
        data.insert(0, "SOURCE", name)
        frames.append(data)

    if frames:
        combined = pd.concat(frames, ignore_index=True, sort=False)
        _write_dataframe(master_sheet, combined)
    else:
        _write_dataframe(master_sheet, pd.DataFrame())


def _update_dashboard(workbook, updated_source):
    previous = _read_old_dashboard(workbook)
    sheet = _get_or_create_sheet(workbook, "Dashboard", index=0)
    now = datetime.now().strftime("%d-%m-%Y %H:%M")
    values = [("Source", "Records", "Status", "Last Updated")]
    for name in workbook.sheetnames:
        if name in SYSTEM_SHEETS:
            continue
        records = len(_existing_source_data(workbook[name]))
        if name == updated_source:
            status, last_updated = "Success", now
        else:
            old = previous.get(name, {})
            status = old.get("Status") or "Not updated"
            last_updated = old.get("Last Updated") or ""
        values.append((name, records, status, last_updated))
    values.append(("Total Records", sum(row[1] for row in values[1:]), "", ""))
    _write_dataframe(sheet, pd.DataFrame(values[1:], columns=values[0]))


def _save_atomically(workbook):
    MASTER_FILE.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{MASTER_FILE.stem}_", suffix=MASTER_FILE.suffix, dir=MASTER_FILE.parent
    )
    os.close(descriptor)
    try:
        workbook.save(temporary_name)
        _assert_workbook_unlocked()
        os.replace(temporary_name, MASTER_FILE)
    except PermissionError as exc:
        raise PermissionError(
            f"Cannot replace {MASTER_FILE}. Close it in Excel and try again."
        ) from exc
    finally:
        if os.path.exists(temporary_name):
            os.remove(temporary_name)


def complete_update(source_name, df):
    _valid_sheet_name(source_name)
    incoming = normalize_schedule(df, source_name)
    _assert_workbook_unlocked()
    workbook = get_workbook()

    backup_file = create_backup(MASTER_FILE)
    source_sheet = _get_or_create_sheet(workbook, source_name)
    old = _existing_source_data(source_sheet)
    if not old.empty:
        old = normalize_schedule(old, source_name)
    combined = merge_source_records(old, incoming)

    _write_dataframe(source_sheet, combined)
    _rebuild_master_data(workbook)
    # Preserve prior dashboard timestamps for sources not updated now.
    _update_dashboard(workbook, source_name)

    _save_atomically(workbook)
    return {
        "rows": len(combined),
        "backup": str(backup_file) if backup_file else None,
    }
