import os

import pytest

from priorauth.settings import DEFAULT_EFFORT, DEFAULT_MODEL, SettingsError, load_settings


def test_defaults_when_variables_are_unset():
    settings = load_settings({})

    assert settings.model == DEFAULT_MODEL == "claude-opus-5-6"
    assert settings.effort == DEFAULT_EFFORT


def test_empty_variables_fall_back_to_defaults():
    settings = load_settings({"PRIORAUTH_MODEL": "  ", "PRIORAUTH_EFFORT": ""})

    assert settings.model == DEFAULT_MODEL
    assert settings.effort == DEFAULT_EFFORT


def test_values_from_environment_are_used():
    settings = load_settings({"PRIORAUTH_MODEL": "claude-opus-5-5", "PRIORAUTH_EFFORT": "max"})

    assert settings.model == "claude-opus-5-5"
    assert settings.effort == "max"


def test_invalid_effort_is_rejected_with_a_clear_message():
    with pytest.raises(SettingsError, match="PRIORAUTH_EFFORT must be one of .*'extreme'"):
        load_settings({"PRIORAUTH_EFFORT": "extreme"})


def test_dotenv_file_in_working_directory_is_loaded(tmp_path, monkeypatch):
    (tmp_path / ".env").write_text("PRIORAUTH_MODEL=model-from-file\nPRIORAUTH_EFFORT=low\n")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(os, "environ", {})

    settings = load_settings()

    assert settings.model == "model-from-file"
    assert settings.effort == "low"


def test_shell_variables_take_precedence_over_dotenv_file(tmp_path, monkeypatch):
    (tmp_path / ".env").write_text("PRIORAUTH_EFFORT=low\n")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(os, "environ", {"PRIORAUTH_EFFORT": "max"})

    assert load_settings().effort == "max"
