# Copyright: Ankitects Pty Ltd and contributors
# License: GNU AGPL, version 3 or later; http://www.gnu.org/licenses/agpl.html

from __future__ import annotations

import json
import re
from typing import Any

from google.protobuf.json_format import MessageToDict

from aqt import mw
from aqt.operations import QueryOp
from aqt.qt import (
    QAction,
    QCheckBox,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QTimer,
    QVBoxLayout,
)
from aqt.utils import showInfo, showWarning, tooltip

MATRIX_FIELDS = (
    "learning_step_transitions",
    "relearning_step_transitions",
    "state_rating_costs",
)
PRESET_SEARCH_RE = re.compile(r'(?<![-\w])preset:(?:"((?:\\.|[^"\\])*)"|([^"\s()]+))')


def _get_config() -> dict[str, Any]:
    config = mw.addonManager.getConfig(__name__) or {}
    config.setdefault("default_preset", "")
    config.setdefault("default_search", "")
    config.setdefault("exclude_suspended", True)
    return config


def _all_preset_names(col) -> list[str]:
    try:
        configs = col.decks.all_config()
    except Exception:
        return []

    names: list[str] = []
    seen: set[str] = set()
    for config in configs:
        name = str(config.get("name", "")).strip()
        if not name or name in seen:
            continue
        seen.add(name)
        names.append(name)
    return sorted(names, key=lambda name: name.lower())


def _escape_search_value(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def _search_for_preset(preset_name: str, exclude_suspended: bool) -> str:
    search = f'preset:"{_escape_search_value(preset_name)}"'
    if exclude_suspended:
        search += " -is:suspended"
    return search


def _unescape_search_value(value: str) -> str:
    return re.sub(r"\\(.)", r"\1", value)


def _preset_name_from_search(search: str) -> str:
    match = PRESET_SEARCH_RE.search(search)
    if not match:
        return ""
    quoted, unquoted = match.groups()
    if quoted is not None:
        return _unescape_search_value(quoted).strip()
    return _unescape_search_value(unquoted or "").strip()


def _reshape_3x4(values) -> list[list[float]]:
    values = list(values)
    return [values[i : i + 4] for i in range(0, len(values), 4)]


def _active_fsrs_params(config: dict[str, Any]) -> tuple[list[float], str]:
    for key, source in (
        ("fsrsParams6", "fsrsParams6"),
        ("fsrsParams5", "fsrsParams5"),
        ("fsrsWeights", "fsrsWeights"),
    ):
        values = config.get(key) or []
        if values:
            return list(values), source
    return [], ""


def _preset_info(col, preset_name: str) -> dict[str, Any]:
    for config in col.decks.all_config():
        if str(config.get("name", "")).strip() != preset_name:
            continue
        fsrs_params, source = _active_fsrs_params(config)
        return {
            "id": config.get("id"),
            "name": config.get("name"),
            "fsrs_params": fsrs_params,
            "fsrs_params_source": source,
            "desired_retention": config.get("desiredRetention"),
        }
    raise ValueError(f"Preset not found: {preset_name}")


def _response_to_json(resp, preset: dict[str, Any]) -> str:
    data = MessageToDict(resp, preserving_proto_field_name=True)
    for field in MATRIX_FIELDS:
        data[field] = _reshape_3x4(getattr(resp, field))
    data["preset"] = preset
    return json.dumps(data, indent=2, ensure_ascii=False)


def _export_simulation_config(col, search: str, selected_preset: str) -> str:
    resp = col._backend.get_optimal_retention_parameters(search)
    preset_name = _preset_name_from_search(search) or selected_preset
    if not preset_name:
        raise ValueError("Select a preset or include preset:\"...\" in the search.")
    return _response_to_json(resp, _preset_info(col, preset_name))


class SimulationConfigExporterDialog(QDialog):
    def __init__(self) -> None:
        super().__init__(mw)
        self.setWindowTitle("Export Simulation Config")
        self.resize(920, 680)
        self.config = _get_config()
        self.preset_names = _all_preset_names(mw.col)
        self._setup_ui()

    def _setup_ui(self) -> None:
        layout = QVBoxLayout()

        preset_row = QHBoxLayout()
        preset_row.addWidget(QLabel("Preset"))
        self.preset_combo = QComboBox()
        for preset_name in self.preset_names:
            self.preset_combo.addItem(preset_name, preset_name)
        self._select_default_preset()
        self.preset_combo.currentIndexChanged.connect(self._update_generated_search)
        self.preset_combo.setEnabled(bool(self.preset_names))
        preset_row.addWidget(self.preset_combo, 1)

        self.exclude_suspended_checkbox = QCheckBox("Exclude suspended cards")
        self.exclude_suspended_checkbox.setChecked(
            bool(self.config.get("exclude_suspended", True))
        )
        self.exclude_suspended_checkbox.toggled.connect(
            self._update_generated_search
        )
        preset_row.addWidget(self.exclude_suspended_checkbox)
        layout.addLayout(preset_row)

        search_row = QHBoxLayout()
        search_row.addWidget(QLabel("Search"))
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText('preset:"Japanese" -is:suspended')
        search_row.addWidget(self.search_edit, 1)
        layout.addLayout(search_row)

        default_search = str(self.config.get("default_search", "")).strip()
        if default_search:
            self.search_edit.setText(default_search)
        else:
            self._update_generated_search()

        button_row = QHBoxLayout()
        self.export_button = QPushButton("Export")
        self.export_button.setDefault(True)
        self.export_button.clicked.connect(self.export)
        button_row.addWidget(self.export_button)

        self.copy_button = QPushButton("Copy JSON")
        self.copy_button.setAutoDefault(False)
        self.copy_button.clicked.connect(self.copy_json)
        button_row.addWidget(self.copy_button)

        self.save_button = QPushButton("Save Defaults")
        self.save_button.setAutoDefault(False)
        self.save_button.clicked.connect(self.save_defaults)
        button_row.addWidget(self.save_button)
        button_row.addStretch()
        layout.addLayout(button_row)

        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        try:
            self.output.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        except AttributeError:
            self.output.setLineWrapMode(QPlainTextEdit.NoWrap)
        layout.addWidget(self.output, 1)

        self.setLayout(layout)
        QTimer.singleShot(0, self.search_edit.setFocus)

    def _select_default_preset(self) -> None:
        default_preset = str(self.config.get("default_preset", "")).strip()
        if not default_preset:
            return
        for index in range(self.preset_combo.count()):
            if self.preset_combo.itemData(index) == default_preset:
                self.preset_combo.setCurrentIndex(index)
                return

    def _current_preset(self) -> str:
        preset = self.preset_combo.currentData()
        return str(preset or "").strip()

    def _generated_search(self) -> str:
        preset_name = self._current_preset()
        if not preset_name:
            return ""
        return _search_for_preset(
            preset_name, self.exclude_suspended_checkbox.isChecked()
        )

    def _update_generated_search(self) -> None:
        self.search_edit.setText(self._generated_search())

    def _selected_config(self) -> dict[str, Any]:
        return {
            "default_preset": self._current_preset(),
            "default_search": self.search_edit.text().strip(),
            "exclude_suspended": self.exclude_suspended_checkbox.isChecked(),
        }

    def _set_running(self, running: bool) -> None:
        self.export_button.setEnabled(not running)
        self.copy_button.setEnabled(not running)
        self.save_button.setEnabled(not running)
        self.preset_combo.setEnabled(not running and bool(self.preset_names))
        self.exclude_suspended_checkbox.setEnabled(not running)
        self.search_edit.setEnabled(not running)

    def save_defaults(self) -> None:
        config = self._selected_config()
        if not config["default_search"]:
            showWarning("Enter a search before saving defaults.", parent=self)
            return
        mw.addonManager.writeConfig(__name__, config)
        self.config = config
        showInfo("Defaults saved.", parent=self)

    def export(self) -> None:
        search = self.search_edit.text().strip()
        if not search:
            showWarning("Enter an Anki search before exporting.", parent=self)
            return

        selected_preset = self._current_preset()
        self.output.setPlainText("Exporting...")
        self._set_running(True)

        QueryOp(
            parent=self,
            op=lambda col, search=search, selected_preset=selected_preset: (
                _export_simulation_config(col, search, selected_preset)
            ),
            success=self.on_export_done,
        ).failure(self.on_export_failed).with_progress(
            "Exporting simulation config..."
        ).run_in_background()

    def on_export_done(self, text: str) -> None:
        self.output.setPlainText(text)
        self._set_running(False)

    def on_export_failed(self, exc: Exception) -> None:
        message = str(exc)
        self.output.setPlainText(message)
        self._set_running(False)
        showWarning(message, parent=self)

    def copy_json(self) -> None:
        text = self.output.toPlainText().strip()
        if not text or text == "Exporting...":
            showWarning("No JSON to copy yet.", parent=self)
            return
        mw.app.clipboard().setText(text)
        tooltip("JSON copied to clipboard.", parent=self)


def on_export_simulation_config() -> None:
    if not mw.col:
        showWarning("No collection is open.", parent=mw)
        return
    dialog = SimulationConfigExporterDialog()
    dialog.exec()


def setup() -> None:
    action = QAction("Export Simulation Config", mw)
    action.triggered.connect(on_export_simulation_config)
    mw.form.menuTools.addAction(action)


setup()
