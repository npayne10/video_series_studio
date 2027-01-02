"""Per-user, per-project suggestions for explicit human decisions."""

from __future__ import annotations

import hashlib
from typing import Any

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QInputDialog, QMessageBox

from vscs.application.operator_identity import correct_own_name


def _key(workspace: Any) -> str:
    projects = getattr(workspace, "projects", None) or getattr(
        getattr(workspace, "universal_compiler", None), "projects", None
    )
    root = getattr(projects, "project_directory", None)
    if root is None:
        return ""
    return "operators/" + hashlib.sha256(str(root).encode()).hexdigest()


def operator_name(workspace: Any) -> str:
    key = _key(workspace)
    if not key:
        return ""
    return str(QSettings("VSCS", "ProductionPlanning").value(key, "") or "").strip()


def check_operator(workspace: Any, name: str) -> bool:
    saved = operator_name(workspace)
    if not saved or not name.strip() or name.strip() == saved:
        return True
    QMessageBox.warning(
        workspace,
        "Check reviewer",
        f"The saved operator is {saved}. Use Set Operator in Universal Description to switch or clear the operator before signing as another reviewer.",
    )
    return False


def _suggestion(workspace: Any) -> str:
    saved = operator_name(workspace)
    if saved:
        return saved
    service = getattr(workspace, "production_review_service", None)
    shot = getattr(workspace, "_selected_shot_id", None)
    if service is not None and shot:
        selector = getattr(workspace, "provider_selector", None)
        provider = (selector.currentData() if selector is not None else None) or "comfyui"
        try:
            review = service.current_review(shot, provider)
        except (OSError, RuntimeError, ValueError):
            review = None
        if review and review.status.name == "APPROVED" and review.reviewed_by.strip():
            return str(review.reviewed_by).strip()
    return str(workspace._project_author_default())


def set_operator(workspace: Any) -> None:
    key = _key(workspace)
    if not key:
        return
    name, ok = QInputDialog.getText(
        workspace,
        "Set Operator",
        "Your name for this project on this Windows account. Clear to forget.",
        text=_suggestion(workspace),
    )
    if not ok or key != _key(workspace):
        return
    settings = QSettings("VSCS", "ProductionPlanning")
    settings.setValue(key, name.strip())
    settings.sync()
    if settings.status() != QSettings.Status.NoError:
        QMessageBox.warning(workspace, "Set Operator", "Unable to save your operator preference.")
        return
    suggested = operator_name(workspace) or workspace._project_author_default()
    if not workspace.universal_approved_by.isReadOnly():
        workspace.universal_approved_by.setText(suggested)
    if (
        hasattr(workspace, "production_review_reviewer")
        and workspace.production_review_changes_button.isEnabled()
    ):
        workspace.production_review_reviewer.setText(suggested)
    workspace.operator_button.setToolTip(operator_name(workspace) or "No saved operator")


def correct_name(workspace: Any) -> None:
    history = workspace.displayed_approval
    if history is None:
        return
    name = operator_name(workspace)
    if not name:
        set_operator(workspace)
        name = operator_name(workspace)
    if not name:
        return
    if name == history.name:
        QMessageBox.information(
            workspace,
            "Correct My Name",
            "Your saved operator matches this approval. Use Set Operator to change your spelling.",
        )
        return
    answer = QMessageBox.question(
        workspace,
        "Correct My Name",
        f"{history.shot_id} · {history.approved_at}\n{history.name} → {name}\n\n"
        "Do you confirm you made this approval and only your name was misspelled? "
        "The original approval stays on file. Existing tasks and separate production reviews stay unchanged.",
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        QMessageBox.StandardButton.No,
    )
    if answer != QMessageBox.StandardButton.Yes:
        return
    try:
        if workspace._selected_shot_id != history.shot_id or operator_name(workspace) != name:
            raise ValueError("Selection changed. Review the current approval.")
        correct_own_name(
            workspace.universal_compiler,
            history,
            name,
            "Reviewer confirmed spelling correction",
            confirmed=True,
        )
    except (OSError, RuntimeError, ValueError) as exc:
        QMessageBox.warning(workspace, "Correct My Name", str(exc))
        return
    workspace.refresh()
