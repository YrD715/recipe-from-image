"""Desktop front end for the local recipe scanner."""
import sys
import traceback
from pathlib import Path

from PyQt6.QtCore import QThread, Qt, QUrl, pyqtSignal
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import (
    QApplication, QCheckBox, QFileDialog, QFormLayout, QFrame, QGridLayout,
    QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMessageBox, QPlainTextEdit,
    QProgressBar, QPushButton, QVBoxLayout, QWidget,
)

from extract_recipes import APP, OUTPUT, main as scan

STATS = [
    ("recipe", "Recipes"), ("review", "Needs review"),
    ("other_text", "Other text"), ("no_text", "No text"),
    ("cached", "Reused"), ("error", "Errors"),
]


class ScanThread(QThread):
    progress = pyqtSignal(dict)
    outcome = pyqtSignal(int, str)

    def __init__(self, args, parent=None):
        super().__init__(parent)
        self.args = args

    def run(self):
        try:
            code = scan(self.args, progress=self.progress.emit,
                        should_stop=self.isInterruptionRequested)
            self.outcome.emit(code, "")
        except BaseException:
            self.outcome.emit(2, traceback.format_exc())


class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Recipe from Image")
        self.resize(850, 620)
        self.setMinimumSize(600, 480)
        self.worker = None
        self.result = (2, "Scanner did not return a result.")
        self.close_after_scan = False
        self.stop_requested = False
        self.test_mode = False

        panel = QWidget()
        self.setCentralWidget(panel)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)

        title = QLabel("Recipe Finder")
        title.setStyleSheet("font-size: 24px; font-weight: 600;")
        layout.addWidget(title)
        intro = QLabel("Find recipes in your pictures and save them as text. "
                       "Everything runs on this computer; your original photos stay untouched.")
        intro.setWordWrap(True)
        layout.addWidget(intro)

        folder_row = QHBoxLayout()
        self.source = QLineEdit(str(APP.parent))
        self.source.setPlaceholderText("Main picture folder")
        self.source.setAccessibleName("Main picture folder")
        self.browse = QPushButton("Browse...")
        self.browse.clicked.connect(self.choose_source)
        folder_row.addWidget(self.source, 1)
        folder_row.addWidget(self.browse)
        form = QFormLayout()
        form.addRow("Picture folder:", folder_row)
        layout.addLayout(form)

        self.recursive = QCheckBox("Include all subfolders (Camera, Facebook, Google Photos, etc.)")
        self.recursive.setChecked(True)
        self.review_all = QCheckBox("Also save unrelated recognized text for manual review")
        self.rescan = QCheckBox("Reprocess previously scanned pictures")
        for widget in (self.recursive, self.review_all, self.rescan):
            layout.addWidget(widget)

        buttons = QHBoxLayout()
        self.start = QPushButton("Scan / Resume")
        self.start.setMinimumHeight(36)
        self.start.clicked.connect(lambda: self.start_scan(False))
        self.test = QPushButton("Test 20 images")
        self.test.clicked.connect(lambda: self.start_scan(True))
        self.stop = QPushButton("Stop after current image")
        self.stop.clicked.connect(self.stop_scan)
        self.stop.setEnabled(False)
        for widget in (self.start, self.test, self.stop):
            buttons.addWidget(widget)
        layout.addLayout(buttons)

        self.status = QLabel("Ready to scan.")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.bar = QProgressBar()
        self.bar.setRange(0, 1)
        self.bar.setValue(0)
        self.bar.setFormat("%v / %m pictures")
        layout.addWidget(self.bar)

        stats = QGridLayout()
        self.values = {}
        for i, (key, name) in enumerate(STATS):
            card = QFrame()
            card.setFrameShape(QFrame.Shape.StyledPanel)
            inner = QVBoxLayout(card)
            label = QLabel(name)
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            value = QLabel("0")
            value.setAlignment(Qt.AlignmentFlag.AlignCenter)
            value.setStyleSheet("font-size: 22px; font-weight: 600;")
            inner.addWidget(label)
            inner.addWidget(value)
            self.values[key] = value
            stats.addWidget(card, i // 3, i % 3)
        layout.addLayout(stats)

        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(300)
        self.log.setPlaceholderText("Scan activity and errors appear here.")
        layout.addWidget(self.log, 1)

        output_row = QHBoxLayout()
        for label, group in (("Open recipes", "Recipes"),
                             ("Needs review", "Needs Review"),
                             ("All results", "")):
            button = QPushButton(label)
            button.clicked.connect(lambda checked=False, g=group: self.open_output(g))
            output_row.addWidget(button)
        layout.addLayout(output_row)

    def choose_source(self):
        chosen = QFileDialog.getExistingDirectory(self, "Select main picture folder",
                                                   self.source.text())
        if chosen:
            self.source.setText(chosen)

    def open_output(self, group):
        path = Path(self.source.text()).expanduser() / OUTPUT
        if group:
            path = path / group
        if not path.is_dir():
            QMessageBox.information(self, "No results yet",
                                    "This results folder has not been created yet.")
            return
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.resolve()))):
            QMessageBox.warning(self, "Cannot open folder", str(path))

    def set_busy(self, busy):
        for widget in (self.source, self.browse, self.recursive, self.review_all,
                       self.rescan, self.start, self.test):
            widget.setEnabled(not busy)
        self.stop.setEnabled(busy)

    def start_scan(self, test):
        if self.worker is not None:
            return
        source = Path(self.source.text().strip()).expanduser()
        if not self.source.text().strip() or not source.is_dir():
            QMessageBox.warning(self, "Select a folder", "Choose an existing picture folder.")
            return
        source = source.resolve()
        self.source.setText(str(source))
        args = ["--source", str(source)]
        if not self.recursive.isChecked():
            args.append("--top-level-only")
        if self.review_all.isChecked():
            args.append("--review-all")
        if self.rescan.isChecked():
            args.append("--rescan")
        if test:
            args.extend(["--limit", "20"])
        self.test_mode = test
        self.stop_requested = False
        self.close_after_scan = False
        self.result = (2, "Scanner did not return a result.")
        self.log.clear()
        self.log.appendPlainText(f"Scanning: {source}")
        self.status.setText("Finding pictures...")
        self.bar.setRange(0, 0)
        for value in self.values.values():
            value.setText("0")
        self.set_busy(True)
        self.worker = ScanThread(args, self)
        self.worker.progress.connect(self.on_progress)
        self.worker.outcome.connect(self.on_outcome)
        self.worker.finished.connect(self.on_finished)
        self.worker.start()

    def on_progress(self, data):
        phase = data.get("phase")
        if phase == "discovering":
            return
        total = data.get("total", 0)
        done = data.get("done", 0)
        self.bar.setRange(0, max(1, total))
        self.bar.setValue(done)
        self.bar.setFormat(f"{done:,} / {total:,} pictures")
        counts = data.get("counts", {})
        for key, value in self.values.items():
            value.setText(f"{counts.get(key, 0):,}")
        current = data.get("current", "")
        if phase == "ready":
            self.log.appendPlainText(f"Found {total:,} pictures.")
        elif phase == "loading":
            self.log.appendPlainText("Loading OCR engine. First use may download models.")
        elif phase == "reading":
            self.log.appendPlainText(f"Reading: {current}")
        elif phase == "processed" and counts.get("error", 0) > getattr(self, "last_errors", 0):
            self.log.appendPlainText(f"Could not process: {current} (see errors.txt)")
        self.last_errors = counts.get("error", 0)
        if self.stop_requested:
            self.status.setText("Stopping safely after the current image...")
        elif phase == "loading":
            self.status.setText("Loading OCR engine...")
        elif phase in ("reading", "processed"):
            self.status.setText(f"Processing: {current}")
        else:
            self.status.setText(f"{done:,} of {total:,} pictures checked.")

    def stop_scan(self):
        if self.worker is not None:
            self.stop_requested = True
            self.stop.setEnabled(False)
            self.status.setText("Stopping safely after the current image...")
            self.worker.requestInterruption()

    def on_outcome(self, code, details):
        self.result = (code, details)

    def on_finished(self):
        worker = self.worker
        self.worker = None
        worker.deleteLater()
        self.set_busy(False)
        self.rescan.setChecked(False)
        code, details = self.result
        if code == 130:
            message = "Stopped. Click Scan / Resume to continue."
        elif code == 0:
            message = ("Test finished. Check your results, then click Scan / Resume."
                       if self.test_mode else "Scan complete. Open your recipes to review them.")
        elif code == 1 and not details:
            message = "Finished with errors. See errors.txt in All results."
        else:
            message = "Scan failed. See the details below."
        self.status.setText(message)
        self.log.appendPlainText(message)
        if details:
            self.log.appendPlainText(details)
        if self.bar.maximum() == 0:
            self.bar.setRange(0, 1)
            self.bar.setValue(0)
            self.bar.setFormat("%v / %m pictures")
        if self.close_after_scan:
            self.close()

    def closeEvent(self, event):
        if self.worker is None:
            event.accept()
            return
        answer = QMessageBox.question(
            self, "Scan in progress",
            "Stop safely after the current picture and close the application?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        if answer == QMessageBox.StandardButton.Yes:
            self.close_after_scan = True
            self.stop_scan()
        event.ignore()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setApplicationName("Recipe from Image")
    window = Window()
    window.show()
    sys.exit(app.exec())
