"""Isolated operator H3 readiness button: never submit a provider job."""

from types import SimpleNamespace

from vscs.infrastructure.production_execution.h3_resolution import H3ResolutionPlan
from vscs.presentation.widgets import production_execution_workspace as ui


def _operator(qtbot, backend):
    workspace = ui.ProductionExecutionWorkspace(lambda: SimpleNamespace(backend=backend))
    qtbot.addWidget(workspace)
    workspace._selected_task_id = "PT-ISOLATED"
    return workspace, workspace.summary


def test_operator_h3_preflight_blocks_missing_configuration(monkeypatch, tmp_path, qtbot):
    from vscs.infrastructure.production_execution import ltx25_keyframe_backend as local

    backend = local.LocalComfyUIProductionExecutionBackend(
        tmp_path, endpoint="http://127.0.0.1:8188", comfyui_output_directory=None
    )
    monkeypatch.setattr(backend, "require_scheduled_h3", lambda *_: None)

    def forbidden(*args, **kwargs):
        raise AssertionError("No H3 service may be constructed without configuration")

    monkeypatch.setattr(local, "MiniMaxH3AutomatedExecutionService", forbidden)
    workspace, status = _operator(qtbot, backend)
    workspace._verify_h3_operator_readiness()
    assert "BLOCKED" in status.text()
    assert "No provider request was sent" in status.text()


def test_operator_h3_preflight_ready_never_executes(qtbot):
    calls = []

    class Service:
        def preflight(self, task_id):
            calls.append(("preflight", task_id))
            return SimpleNamespace(
                span_count=2,
                provider_profile_id="minimax-h3-ref2va-v1",
                resolution=H3ResolutionPlan(1280, 720),
                governed_frame_counts=(360, 51),
                native_frame_counts=(362, 56),
            )

        def hardware_readiness(self):
            calls.append(("hardware", None))
            return SimpleNamespace(label=lambda: "H3 hardware inventory PASS; GPU fit unverified.")

        def execute(self, *args, **kwargs):
            raise AssertionError("Read-only operator action must never execute H3")

    def construct(task_id, profile):
        assert task_id == "PT-ISOLATED"
        calls.append(("factory", profile))
        return Service()

    workspace, status = _operator(qtbot, SimpleNamespace(scheduled_h3_service=construct))
    workspace._verify_h3_operator_readiness()
    assert calls == [
        ("factory", "production"),
        ("preflight", "PT-ISOLATED"),
        ("hardware", None),
    ]
    assert "READY" in status.text()
    assert "no provider job submitted" in status.text()

    assert "360/362" in status.text()
    assert "hardware inventory PASS" in status.text()
    assert "GPU fit unverified" in status.text()


def test_operator_hardware_block_does_not_claim_live_readiness(qtbot):
    def blocked():
        raise ui.MiniMaxH3AutomatedExecutionError("queue is not idle")

    service = SimpleNamespace(
        preflight=lambda task_id: SimpleNamespace(
            span_count=1,
            provider_profile_id="minimax-h3-ref2va-v1",
            resolution=H3ResolutionPlan(1280, 720),
            governed_frame_counts=(360,),
            native_frame_counts=(362,),
        ),
        hardware_readiness=blocked,
    )
    workspace, status = _operator(qtbot, SimpleNamespace(scheduled_h3_service=lambda *_: service))
    workspace._verify_h3_operator_readiness()
    assert "H3 authority READY" in status.text()
    assert "H3 hardware BLOCKED" in status.text()
    assert "queue is not idle" in status.text()
    assert "inventory PASS" not in status.text()
    assert "No provider job submitted" in status.text()
