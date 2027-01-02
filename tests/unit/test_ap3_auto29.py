from dataclasses import asdict
from types import SimpleNamespace

import pytest

from vscs.application.operator_identity import correct_own_name, identity_history


@pytest.fixture
def setup_identity(tmp_path):
    approval = SimpleNamespace(
        shot_id="EP-001-SCN-002-SHT-001",
        approved_by="Neill Pyne",
        approved_at="2027-01-02T07:13:19+00:00",
        reviewed_authority_fingerprint="a" * 64,
    )
    package = SimpleNamespace(
        shot_id=approval.shot_id,
        validation={"universal_description_complete": True, "cross_authority_consistent": True},
        universal_description={
            "approval": {k: v for k, v in vars(approval).items() if k != "shot_id"}
        },
    )
    compiler = SimpleNamespace(
        projects=SimpleNamespace(project_directory=tmp_path),
        packages=SimpleNamespace(current_package=lambda _: package),
        draft=lambda _: SimpleNamespace(status=SimpleNamespace(value="ready")),
        is_current=lambda _: True,
        approval_history=lambda _: identity_history(tmp_path, approval),
    )
    return compiler, approval, package


def test_correction_immutable_and_bound(setup_identity, tmp_path):
    compiler, approval, package = setup_identity
    original = repr(package)
    history = identity_history(tmp_path, approval)
    correct_own_name(compiler, history, "Neill Payne", "Spelling", confirmed=True)
    corrected = identity_history(tmp_path, approval)
    assert corrected.name == "Neill Payne"
    assert corrected.original == "Neill Pyne"
    assert corrected.corrections[0][2] == "Spelling"
    assert repr(package) == original
    with pytest.raises(ValueError):
        correct_own_name(compiler, history, "Other", "Stale", confirmed=True)
    correct_own_name(compiler, corrected, "NEILL PAYNE", "Case", confirmed=True)
    assert len(identity_history(tmp_path, approval).corrections) == 2
    assert asdict(history)["corrections"] == ()
    approval.approved_at = "later"
    assert identity_history(tmp_path, approval) == type(history)(
        approval.shot_id, history.fingerprint, "later", history.original
    )


@pytest.mark.parametrize(
    "issue", ["cancel", "blank", "unchanged", "reason", "draft", "stale", "package", "fingerprint"]
)
def test_no_write(setup_identity, tmp_path, issue):
    compiler, approval, package = setup_identity
    history = identity_history(tmp_path, approval)
    if issue == "draft":
        compiler.draft = lambda _: SimpleNamespace(status=SimpleNamespace(value="draft"))
    if issue == "stale":
        compiler.is_current = lambda _: False
    if issue == "package":
        package.validation["cross_authority_consistent"] = False
    if issue == "fingerprint":
        package.universal_description["approval"]["reviewed_authority_fingerprint"] = "b" * 64
    with pytest.raises(ValueError):
        correct_own_name(
            compiler,
            history,
            {"blank": " ", "unchanged": history.name}.get(issue, "Neill Payne"),
            "" if issue == "reason" else "Spelling",
            confirmed=issue != "cancel",
        )
    assert not list(tmp_path.iterdir())


def test_corruption_blocks(setup_identity, tmp_path):
    compiler, approval, _ = setup_identity
    correct_own_name(
        compiler, identity_history(tmp_path, approval), "Neill Payne", "Spelling", confirmed=True
    )
    next(tmp_path.rglob("*.json")).write_text("{}")
    with pytest.raises(ValueError):
        identity_history(tmp_path, approval)


def test_operator_ui(qtbot, monkeypatch, tmp_path, setup_identity):
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QLineEdit, QMessageBox, QPushButton, QWidget

    from vscs.presentation.widgets import operator_identity as ui

    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    monkeypatch.setattr(
        ui,
        "QSettings",
        type("TestSettings", (), {"Status": QSettings.Status, "__new__": lambda *_: settings}),
    )
    compiler, approval, _ = setup_identity
    widget = QWidget()
    qtbot.addWidget(widget)
    widget.projects = compiler.projects
    widget._project_author_default = lambda: ""
    widget.universal_approved_by = QLineEdit(widget)
    widget.operator_button = QPushButton(widget)
    widget.universal_compiler = compiler
    widget._selected_shot_id = approval.shot_id
    widget.displayed_approval = identity_history(tmp_path, approval)
    widget.refresh = lambda: None
    monkeypatch.setattr(ui.QInputDialog, "getText", lambda *a, **k: ("Neill Payne", True))
    ui.set_operator(widget)
    assert widget.universal_approved_by.text() == "Neill Payne"
    widget.projects.project_directory = tmp_path / "other"
    assert ui.operator_name(widget) == ""
    widget.projects.project_directory = tmp_path
    monkeypatch.setattr(ui.QMessageBox, "warning", lambda *a: None)
    assert not ui.check_operator(widget, "Neill Pyne")
    assert ui.check_operator(widget, "Neill Payne")
    monkeypatch.setattr(ui.QMessageBox, "question", lambda *a: QMessageBox.StandardButton.No)
    ui.correct_name(widget)
    assert identity_history(tmp_path, approval).name == "Neill Pyne"
    monkeypatch.setattr(ui.QMessageBox, "question", lambda *a: QMessageBox.StandardButton.Yes)
    ui.correct_name(widget)
    assert identity_history(tmp_path, approval).name == "Neill Payne"


def test_legacy_approval_to_new_task(tmp_path, monkeypatch):
    from vscs.application import universal_approval_provenance as provenance
    from vscs.application.production_tasks.compiler import (
        ProductionTaskCompilationContext,
        ProductionTaskCompilationError,
        ProductionTaskCompilerService,
    )

    class Service:
        def return_to_draft(self, shot):
            raise AssertionError("No reapproval")

    monkeypatch.setattr(provenance, "UniversalProductionDescriptionCompilerService", Service)
    provenance.install_universal_approval_provenance()
    service = Service()
    shot = "EP-001-SCN-002-SHT-001"
    service.projects = SimpleNamespace(project_directory=tmp_path)
    draft = provenance.UniversalProductionDescriptionDraft(
        shot,
        "pkg",
        "dep",
        {"shot": shot},
        status=provenance.UniversalProductionDescriptionStatus.READY,
    )
    service.draft = lambda _: draft
    service.is_current = lambda _: True
    store = provenance.UniversalProductionDescriptionApprovalStore(service.projects)
    original = store.establish(draft, "Neill Pyne")
    source = store.approval_file.read_bytes()
    package = SimpleNamespace(
        shot_id=shot,
        package_id="pkg",
        validation={"universal_description_complete": True, "cross_authority_consistent": True},
        universal_description={
            "approval": {k: v for k, v in asdict(original).items() if k != "shot_id"}
        },
    )
    service.packages = SimpleNamespace(
        current_package=lambda _: package, require_current_package=lambda _: package
    )
    tasks = ProductionTaskCompilerService(service, service.packages)

    def compile_task(name):
        return tasks.compile_shot(
            shot, ProductionTaskCompilationContext("PROD", "EP-001", name, 1, "SCN-002")
        )[0]

    before = compile_task(original.approved_by)
    correct_own_name(
        service, service.approval_history(shot), "Neill Payne", "Spelling", confirmed=True
    )
    with pytest.raises(ProductionTaskCompilationError):
        compile_task(original.approved_by)
    after = compile_task(service.approval_provenance(shot).approved_by)
    assert after.authority.approved_by == "Neill Payne"
    assert before.authority.fingerprint == after.authority.fingerprint
    assert before.task_id == after.task_id
    assert source == store.approval_file.read_bytes()
    assert store.current_for(draft) == original
