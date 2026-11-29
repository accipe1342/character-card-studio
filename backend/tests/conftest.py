"""Shared test setup: a throwaway database and the Flask test client.

Run from the project root:   python -m pytest backend/tests -q
(needs: pip install -r requirements-dev.txt)
"""
import json
import os
import pathlib
import sys
import tempfile

import pytest

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BACKEND)

import database  # noqa: E402

database.DB_PATH = os.path.join(tempfile.mkdtemp(), "test.db")   # never touch data/fandom_chars.db

# Nor this machine's CONFIG. Tests used to read the real backend/config/settings.json, so answers
# changed with whatever the developer had saved - a reply ceiling set in the UI showed up in test
# requests. The shipped defaults are still read, since those are the product's.
import settings_store  # noqa: E402

settings_store.USER_PATH = pathlib.Path(tempfile.mkdtemp()) / "settings.json"

import app as app_module  # noqa: E402
import text_module  # noqa: E402

HEADERS = {"Host": "localhost:5000"}   # the local-only guard rejects other hosts


@pytest.fixture(scope="session")
def client():
    app_module.app.config["TESTING"] = True
    return app_module.app.test_client()


@pytest.fixture(scope="session")
def H():
    return HEADERS


@pytest.fixture
def config_file(monkeypatch, tmp_path):
    """Point the settings writer at a throwaway file and hand back a reader for it.

    Tests used to redirect `app.BASE_DIR`, which only ever moved the writer - the GET read through
    generator, which computes its own path, so an assertion could silently be about this machine's
    real settings.json. Saving now goes through settings_store, so there is one place to redirect.
    """
    path = tmp_path / "settings.json"
    monkeypatch.setattr(settings_store, "USER_PATH", path)
    monkeypatch.setattr(settings_store, "DEFAULTS_PATH", tmp_path / "settings.default.json")

    def write(data):
        path.write_text(json.dumps(data), encoding="utf-8")

    def read():
        return json.loads(path.read_text(encoding="utf-8"))

    read.write = write
    read.path = path
    return read
