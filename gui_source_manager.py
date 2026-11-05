import sys
import json
import os
import tempfile
from pathlib import Path
from datetime import datetime

from PySide6.QtCore import QProcess, QUrl
from PySide6.QtGui import QDesktopServices, QTextCursor
from app_paths import project_dir
from config import MASTER_FILE

from PySide6.QtWidgets import (
    QApplication,
    QWidget,
    QVBoxLayout,
    QTableWidget,
    QTableWidgetItem,
    QPushButton,
    QHBoxLayout,
    QDialog,
    QFormLayout,
    QLineEdit,
    QComboBox,
    QMessageBox,
    QSpinBox,
    QCheckBox,
    QTextEdit,
)


PROJECT_DIR = project_dir()
SOURCES_FILE = PROJECT_DIR / "sources.json"
HISTORY_FILE = PROJECT_DIR / "scheduler" / "last_run.json"
WORKBOOK_FILE = PROJECT_DIR / MASTER_FILE


class SourceDialog(QDialog):

    def __init__(self, source=None, parent=None):

        super().__init__(parent)
        self.source = source

        self.setWindowTitle(
            "Edit Source" if source else "Add Source"
        )

        layout = QFormLayout()

        self.name_input = QLineEdit()

        self.type_input = QComboBox()

        self.type_input.addItems([
            "pdf",
            "web",
            "playwright"
        ])

        self.location_input = QLineEdit()
        self.interval_input = QSpinBox()
        self.interval_input.setRange(1, 8760)
        self.interval_input.setValue(3)

        self.name_input.setText(source.get("name", "") if source else "")
        self.type_input.setCurrentText(source.get("type", "pdf") if source else "pdf")
        self.location_input.setText(
            source.get("path", source.get("url", "")) if source else ""
        )
        self.interval_input.setValue(
            int(source.get("interval_hours", 3)) if source else 3
        )

        self.save_btn = QPushButton(
            "Save"
        )

        layout.addRow(
            "Name",
            self.name_input
        )

        layout.addRow(
            "Type",
            self.type_input
        )

        self.location_label = "Path / URL"
        layout.addRow(self.location_label, self.location_input)
        layout.addRow("Update interval (hours)", self.interval_input)

        layout.addWidget(
            self.save_btn
        )

        self.setLayout(
            layout
        )

        self.type_input.currentTextChanged.connect(self.update_location_label)
        self.update_location_label(self.type_input.currentText())

        self.save_btn.clicked.connect(
            self.accept
        )

    def update_location_label(self, source_type):
        self.location_label = "PDF path" if source_type == "pdf" else "URL"
        self.layout().labelForField(self.location_input).setText(self.location_label)


class SourceManagerGUI(QWidget):

    def __init__(self):

        super().__init__()

        self.setWindowTitle(
            "PortEasy Source Manager"
        )

        self.resize(1100, 700)

        layout = QVBoxLayout()

        self.table = QTableWidget()

        layout.addWidget(
            self.table
        )

        button_layout = QHBoxLayout()

        self.add_btn = QPushButton(
            "Add Source"
        )

        self.edit_btn = QPushButton(
            "Edit Source"
        )

        self.delete_btn = QPushButton(
            "Delete Source"
        )

        self.toggle_btn = QPushButton(
            "Enable / Disable"
        )

        self.run_btn = QPushButton("Run Due Sources")
        self.open_excel_btn = QPushButton("Open Workbook")
        self.open_excel_btn.setToolTip(
            "Open the PortEasy workbook using the Windows default app for .xlsx files."
        )
        self.choose_workbook_app_btn = QPushButton("Choose Workbook App")
        self.choose_workbook_app_btn.setToolTip(
            "Choose from Windows' installed apps for opening this workbook."
        )
        self.continuous_checkbox = QCheckBox("Keep checking for due sources")
        self.run_output = QTextEdit()
        self.run_output.setReadOnly(True)
        self.run_output.setPlaceholderText("Run output and errors will appear here.")
        self.process = QProcess(self)
        self.process.setWorkingDirectory(str(PROJECT_DIR))
        self.process.readyReadStandardOutput.connect(self.read_process_output)
        self.process.readyReadStandardError.connect(self.read_process_error)
        self.process.finished.connect(self.process_finished)
        self.process.errorOccurred.connect(self.process_error)
        self.run_btn.clicked.connect(self.run_or_stop)
        self.open_excel_btn.clicked.connect(self.open_excel_workbook)
        self.choose_workbook_app_btn.clicked.connect(self.choose_workbook_app)

        button_layout.addWidget(
            self.add_btn
        )

        button_layout.addWidget(
            self.edit_btn
        )

        button_layout.addWidget(
            self.delete_btn
        )

        button_layout.addWidget(
            self.toggle_btn
        )

        button_layout.addWidget(self.run_btn)
        button_layout.addWidget(self.open_excel_btn)
        button_layout.addWidget(self.choose_workbook_app_btn)

        layout.addLayout(
            button_layout
        )

        layout.addWidget(self.continuous_checkbox)
        layout.addWidget(self.run_output)

        self.setLayout(
            layout
        )

        self.load_sources()

        self.add_btn.clicked.connect(
            self.add_source
        )

        self.delete_btn.clicked.connect(
            self.delete_source
        )

        self.toggle_btn.clicked.connect(
            self.toggle_source
        )

        self.edit_btn.clicked.connect(self.edit_source)

    def load_sources(self):

        sources = self.read_sources()

        self.table.setRowCount(
            len(sources)
        )

        self.table.setColumnCount(4)

        self.table.setHorizontalHeaderLabels(
            [
                "Name",
                "Type",
                "Enabled",
                "Interval (hours)"
            ]
        )

        for row, source in enumerate(
                sources):

            self.table.setItem(
                row,
                0,
                QTableWidgetItem(
                    source["name"]
                )
            )

            self.table.setItem(
                row,
                1,
                QTableWidgetItem(
                    source["type"]
                )
            )

            self.table.setItem(
                row,
                2,
                QTableWidgetItem(
                    str(
                        source["enabled"]
                    )
                )
            )

            self.table.setItem(
                row,
                3,
                QTableWidgetItem(str(source.get("interval_hours", "")))
            )

        self.table.resizeColumnsToContents()

    def add_source(self):
        dialog = SourceDialog(parent=self)
        if not dialog.exec():
            return

        sources = self.read_sources()
        new_source = self.dialog_values(dialog)
        if not self.validate_source(new_source, sources):
            return

        new_source["enabled"] = True
        sources.append(new_source)
        self.write_sources(sources)
        QMessageBox.information(self, "Success", "Source Added Successfully")
        self.load_sources()

    def edit_source(self):
        current_row = self.table.currentRow()
        if current_row < 0:
            QMessageBox.warning(self, "Warning", "Please select a source first.")
            return

        source_name = self.table.item(current_row, 0).text()
        sources = self.read_sources()
        source = next((item for item in sources if item["name"] == source_name), None)
        if source is None:
            QMessageBox.warning(self, "Source Not Found", "Reload the source list and try again.")
            self.load_sources()
            return

        dialog = SourceDialog(source=source, parent=self)
        if not dialog.exec():
            return

        values = self.dialog_values(dialog)
        if not self.validate_source(values, sources, original_name=source_name):
            return

        updated_source = dict(source)
        updated_source.update(values)
        updated_source.pop("path", None)
        updated_source.pop("url", None)
        location_key = "path" if values["type"] == "pdf" else "url"
        updated_source[location_key] = values[location_key]
        sources[sources.index(source)] = updated_source
        self.write_sources(sources)

        if source_name != values["name"]:
            self.rename_scheduler_history(source_name, values["name"])

        QMessageBox.information(self, "Success", "Source Updated Successfully")
        self.load_sources()

    @staticmethod
    def dialog_values(dialog):
        source_type = dialog.type_input.currentText()
        location_key = "path" if source_type == "pdf" else "url"
        return {
            "name": dialog.name_input.text().strip(),
            "type": source_type,
            location_key: dialog.location_input.text().strip(),
            "interval_hours": dialog.interval_input.value()
        }

    def validate_source(self, values, sources, original_name=None):
        if not values["name"]:
            QMessageBox.warning(self, "Invalid Source", "Source name cannot be empty.")
            return False
        if not values.get("path", values.get("url")):
            QMessageBox.warning(self, "Invalid Source", "Path or URL cannot be empty.")
            return False
        if any(
            item["name"] == values["name"] and item["name"] != original_name
            for item in sources
        ):
            QMessageBox.warning(self, "Invalid Source", "A source with this name already exists.")
            return False
        return True

    @staticmethod
    def read_sources():
        with SOURCES_FILE.open("r", encoding="utf-8") as file:
            return json.load(file)

    @staticmethod
    def write_sources(sources):
        SourceManagerGUI.write_json_atomically(SOURCES_FILE, sources)

    @staticmethod
    def write_json_atomically(path, data):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temporary_name = tempfile.mkstemp(
            prefix=f".{path.name}_", suffix=".tmp", dir=path.parent
        )
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as file:
                json.dump(data, file, indent=2)
                file.flush()
                os.fsync(file.fileno())
            os.replace(temporary_name, path)
        finally:
            if os.path.exists(temporary_name):
                os.remove(temporary_name)

    @staticmethod
    def rename_scheduler_history(old_name, new_name):
        history_path = HISTORY_FILE
        try:
            with history_path.open("r", encoding="utf-8") as file:
                history = json.load(file)
        except FileNotFoundError:
            return

        if old_name in history:
            history[new_name] = history.pop(old_name)
            SourceManagerGUI.write_json_atomically(history_path, history)

    def run_or_stop(self):
        if self.process.state() != QProcess.ProcessState.NotRunning:
            self.process.terminate()
            if not self.process.waitForFinished(3000):
                self.process.kill()
            self.run_output.append("Stopped the PortEasy process.")
            return

        self.run_output.clear()
        if getattr(sys, "frozen", False):
            self.process.setProgram(sys.executable)
            arguments = ["--watch"] if self.continuous_checkbox.isChecked() else ["--run-due"]
        else:
            self.process.setProgram(sys.executable)
            arguments = ["-u", str(PROJECT_DIR / "main.py")]
            if self.continuous_checkbox.isChecked():
                arguments.append("--watch")
        self.process.setArguments(arguments)
        self.process.start()
        self.run_btn.setText("Stop Run")
        self.continuous_checkbox.setEnabled(False)
        self.open_excel_btn.setEnabled(False)
        if getattr(sys, "frozen", False):
            self.run_output.append(
                "PortEasy is running in the background. Run details will appear here when it finishes."
            )

    def open_excel_workbook(self):
        if not WORKBOOK_FILE.is_file():
            QMessageBox.warning(
                self,
                "Workbook Not Found",
                f"The PortEasy workbook was not found at:\n{WORKBOOK_FILE}",
            )
            return

        try:
            if sys.platform == "win32":
                os.startfile(str(WORKBOOK_FILE))
            elif not QDesktopServices.openUrl(QUrl.fromLocalFile(str(WORKBOOK_FILE))):
                raise OSError("No application is registered to open this workbook")
        except OSError as exc:
            QMessageBox.critical(
                self,
                "Could Not Open Workbook",
                f"The system could not open the workbook:\n{WORKBOOK_FILE}\n\n{exc}",
            )

    def choose_workbook_app(self):
        if not WORKBOOK_FILE.is_file():
            QMessageBox.warning(
                self,
                "Workbook Not Found",
                f"The PortEasy workbook was not found at:\n{WORKBOOK_FILE}",
            )
            return

        if sys.platform != "win32":
            QMessageBox.information(
                self,
                "Choose Workbook App",
                "Use your operating system's file settings to choose the app for .xlsx files.",
            )
            return

        if not QProcess.startDetached(
            "rundll32.exe",
            ["shell32.dll,OpenAs_RunDLL", str(WORKBOOK_FILE)],
        ):
            QMessageBox.critical(
                self,
                "Could Not Show App Picker",
                "Windows could not start its app chooser. Confirm that "
                "rundll32.exe is available, then try again.",
            )

    def read_process_output(self):
        output = bytes(self.process.readAllStandardOutput()).decode("utf-8", errors="replace")
        if output:
            self.run_output.moveCursor(QTextCursor.MoveOperation.End)
            self.run_output.insertPlainText(output)

    def read_process_error(self):
        output = bytes(self.process.readAllStandardError()).decode("utf-8", errors="replace")
        if output:
            self.run_output.moveCursor(QTextCursor.MoveOperation.End)
            self.run_output.insertPlainText(output)

    def process_finished(self, exit_code, _exit_status):
        self.run_btn.setText("Run Due Sources")
        self.continuous_checkbox.setEnabled(True)
        self.open_excel_btn.setEnabled(True)
        if getattr(sys, "frozen", False):
            self.append_recent_logs()
        self.run_output.append(f"\nPortEasy process finished (exit code {exit_code}).")

    def append_recent_logs(self):
        log_path = PROJECT_DIR / "logs" / f"{datetime.now():%Y-%m-%d}.log"
        if not log_path.exists():
            return
        try:
            lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError as exc:
            self.run_output.append(f"Could not read run log: {exc}")
            return
        self.run_output.append("\nRecent run log:")
        self.run_output.append("\n".join(lines[-30:]))

    def process_error(self, error):
        self.run_output.append(f"Could not run PortEasy: {self.process.errorString()}")
        if error == QProcess.ProcessError.FailedToStart:
            self.process_finished(-1, QProcess.ExitStatus.CrashExit)

    def closeEvent(self, event):
        if self.process.state() != QProcess.ProcessState.NotRunning:
            self.process.terminate()
            if not self.process.waitForFinished(3000):
                self.process.kill()
                self.process.waitForFinished(1000)
        event.accept()

    def delete_source(self):

        current_row = (
            self.table.currentRow()
        )

        if current_row < 0:

            QMessageBox.warning(
                self,
                "Warning",
                "Please select a source first."
            )

            return

        source_name = self.table.item(
            current_row,
            0
        ).text()

        reply = QMessageBox.question(
            self,
            "Delete Source",
            f"Delete '{source_name}' ?",
            QMessageBox.Yes |
            QMessageBox.No
        )

        if reply == QMessageBox.No:
            return

        sources = self.read_sources()
        updated_sources = [source for source in sources if source["name"] != source_name]
        self.write_sources(updated_sources)

        QMessageBox.information(
            self,
            "Success",
            "Source Deleted Successfully"
        )

        self.load_sources()

    def toggle_source(self):

        current_row = (
            self.table.currentRow()
        )

        if current_row < 0:

            QMessageBox.warning(
                self,
                "Warning",
                "Please select a source first."
            )

            return

        source_name = self.table.item(
            current_row,
            0
        ).text()

        sources = self.read_sources()

        for source in sources:

            if source["name"] == source_name:

                source["enabled"] = (
                    not source["enabled"]
                )

                status = (
                    "Enabled"
                    if source["enabled"]
                    else "Disabled"
                )

                break

        self.write_sources(sources)

        QMessageBox.information(
            self,
            "Success",
            f"{source_name} {status}"
        )

        self.load_sources()


if __name__ == "__main__":
    if "--run-due" in sys.argv or "--watch" in sys.argv:
        if sys.stdout is None:
            sys.stdout = open(os.devnull, "w")
        if sys.stderr is None:
            sys.stderr = open(os.devnull, "w")
        from main import main as run_cli

        run_cli()
    else:
        app = QApplication(sys.argv)
        window = SourceManagerGUI()
        window.show()
        sys.exit(app.exec())
