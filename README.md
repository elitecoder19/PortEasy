# PortEasy

PortEasy automates vessel schedule extraction and updates a local Excel workbook. It includes a Windows GUI and scheduled execution support.

## About

PortEasy is a Windows desktop tool for collecting vessel schedule information from configured PDF and web sources, then updating a local Excel workbook. The GUI lets users manage schedule sources and open the workbook. A Windows scheduled task can run due updates automatically.
## Privacy and required local data

This repository intentionally excludes credentials, customer workbooks, downloaded schedules, logs, backups, and populated source configuration. Do not commit those files. The Windows installer build expects local `config.json`, `sources.json`, `excel/Master_Port_Data.xlsx`, and any PDFs referenced by `sources.json`; obtain or create those files separately and confirm you are authorized to use them before building or sharing an installer.

Start from `config.example.json` and `sources.example.json`. Never put service account keys, tokens, passwords, or private spreadsheet identifiers into GitHub. Keep `cloud/service_account.json` local.

## Development

Use 64-bit Python 3.12 on Windows. Install runtime requirements with:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m playwright install chromium
```

Provide the required local configuration and workbook data before running `python gui_source_manager.py` or `python main.py`.

## Windows installer

The build script uses Python 3.12, PyInstaller, and Inno Setup 6:

```powershell
.\build_windows_app.ps1
```

It writes the installer under `build/release/PortEasySetup.exe`. Review the package contents for customer data and credentials before distributing it. The installer is not committed to this repository.
