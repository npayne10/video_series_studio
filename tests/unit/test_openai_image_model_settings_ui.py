"""AP1: model discovery populates the independent editable image model selector."""

from unittest.mock import Mock

from PySide6.QtWidgets import QMessageBox

from vscs.infrastructure.configuration import AIProvider, ConfigurationService
from vscs.presentation.dialogs.settings_dialog import SettingsDialog


def test_image_model_discovery_preserves_manual_and_disabled_values(qtbot, tmp_path, monkeypatch):
    config = ConfigurationService(tmp_path / "settings.yaml")
    config.load()
    config.settings.ai.provider = AIProvider.OPENAI
    config.settings.ai.openai_image_model = "custom-image-model"
    credentials = Mock()
    credentials.get_openai_api_key.return_value = "test-key"
    monkeypatch.setattr(
        "vscs.presentation.dialogs.settings_dialog.AICredentialStore", lambda: credentials
    )
    dialog = SettingsDialog(config)
    qtbot.addWidget(dialog)
    assert dialog.openai_image_model.isEditable()
    assert dialog.openai_image_model.currentText() == "custom-image-model"
    models = ("gpt-image-1", "gpt-image-2", "gpt-text", "text-embedding-3-small", "whisper-1")
    original_text_model = dialog.openai_model.currentText()
    dialog._models_loaded(models)
    assert dialog.openai_model.currentText() == original_text_model
    assert dialog.openai_image_model.currentText() == "custom-image-model"
    assert [
        dialog.openai_image_model.itemText(index)
        for index in range(dialog.openai_image_model.count())
    ] == ["", "gpt-image-1", "gpt-image-2"]
    dialog.openai_image_model.setCurrentText("")
    dialog._models_loaded(models)
    assert dialog.openai_image_model.currentText() == ""
    dialog.openai_image_model.setCurrentText("gpt-image-2")
    monkeypatch.setattr(QMessageBox, "information", Mock())
    dialog._save()
    assert config.settings.ai.openai_image_model == "gpt-image-2"
    assert config.settings.ai.openai_model == original_text_model
    reopened = SettingsDialog(config)
    qtbot.addWidget(reopened)
    assert reopened.openai_image_model.currentText() == "gpt-image-2"
