"""CONFIG is two files: what the app ships with, and what this machine chose.

They were one tracked file, which did two kinds of harm. Saving CONFIG dirtied a file under version
control, so upgrading conflicted - already hit once over `max_parallel`. And the release builder's
own settings travelled into every clone and portable zip: a `model_presets.helper` naming a NanoGPT
model reached people who may have no NanoGPT key, pointing SCRIBE-01 at a model they cannot call.
"""
import json

import pytest

import settings_store as S


@pytest.fixture
def store(monkeypatch, tmp_path):
    monkeypatch.setattr(S, "DEFAULTS_PATH", tmp_path / "settings.default.json")
    monkeypatch.setattr(S, "USER_PATH", tmp_path / "settings.json")
    S.DEFAULTS_PATH.write_text(json.dumps({"use_templates": True, "temperature": 0.7, "max_tokens": 4096}))
    return tmp_path


def test_a_fresh_install_gets_the_shipped_defaults(store):
    """No user file yet: the product's own settings, including the prompt templates being on."""
    assert not S.USER_PATH.exists()
    assert S.read_settings() == {"use_templates": True, "temperature": 0.7, "max_tokens": 4096}


def test_a_fresh_install_carries_nobody_elses_model_preset(store):
    assert "model_presets" not in S.read_settings()


def test_saving_writes_only_the_user_file(store):
    before = S.DEFAULTS_PATH.read_text()
    S.update_settings({"temperature": 0.9})
    assert S.DEFAULTS_PATH.read_text() == before, "the tracked defaults must never be rewritten"
    assert json.loads(S.USER_PATH.read_text()) == {"temperature": 0.9}


def test_a_choice_overrides_the_default_and_the_rest_still_falls_through(store):
    S.update_settings({"temperature": 0.9})
    merged = S.read_settings()
    assert merged["temperature"] == 0.9
    assert merged["use_templates"] is True and merged["max_tokens"] == 4096


def test_saving_twice_keeps_what_the_second_save_did_not_mention(store):
    S.update_settings({"temperature": 0.9})
    S.update_settings({"max_parallel": 2})
    assert json.loads(S.USER_PATH.read_text()) == {"temperature": 0.9, "max_parallel": 2}


def test_unreadable_files_do_not_take_the_app_down(store):
    S.USER_PATH.write_text("{ not json")
    assert S.read_settings()["use_templates"] is True       # defaults still answer
    S.DEFAULTS_PATH.write_text("[]")                        # a list is not a settings object
    assert S.read_settings() == {}


def test_a_missing_defaults_file_is_survivable(store):
    S.DEFAULTS_PATH.unlink()
    S.update_settings({"temperature": 0.5})
    assert S.read_settings() == {"temperature": 0.5}
