"""SCRIBE's step limit, reply room and per-attempt timeout, and saying out loud when it retries.

All three were constants. A slow model meant six steps, each able to spend 180s x 3 attempts before
giving up - nine minutes to fail one step, fifty-five for one message - with the console showing a
quiet "step 2 of 6" the whole time, because the retry was only ever written to the backend terminal.
"""
import json

import pytest
from requests.exceptions import Timeout

import app as A
import generator as G
import helper as H


def _cfg(monkeypatch, cfg):
    monkeypatch.setattr(G, "load_runtime_config", lambda: cfg)


def test_nothing_saved_keeps_the_old_behaviour(monkeypatch):
    _cfg(monkeypatch, {})
    assert H._limits() == (H.MAX_STEPS, H.MIN_REPLY_TOKENS, H.HELPER_TIMEOUT)


def test_config_can_trim_all_three(monkeypatch):
    _cfg(monkeypatch, {"helper_max_steps": 2, "helper_reply_tokens": 2048, "helper_timeout": 30})
    assert H._limits() == (2, 2048, 30)


@pytest.mark.parametrize("cfg", [
    {"helper_max_steps": 99, "helper_timeout": 1},
    {"helper_max_steps": -4, "helper_timeout": 99999},
    {"helper_max_steps": "x", "helper_reply_tokens": None},
])
def test_junk_or_out_of_range_never_escapes_the_bounds(monkeypatch, cfg):
    _cfg(monkeypatch, cfg)
    steps, room, timeout = H._limits()
    assert 1 <= steps <= 12 and 1024 <= room <= 131072 and 15 <= timeout <= 600


def test_a_studio_max_tokens_cannot_raise_her_ceiling(monkeypatch):
    """It used to take max(hers, max_tokens), so raising Max Tokens for the studios re-broke her.

    Her room is for one reply, and a big reply is what lets her write a card into "say" instead of
    calling create_card. Nothing in CONFIG would have explained why she stopped using her tools."""
    _cfg(monkeypatch, {"helper_reply_tokens": 2048, "max_tokens": 32768})
    assert H._limits()[1] == 2048


def test_her_default_reply_room_holds_a_card_plus_prose(monkeypatch):
    """A create_card action built from real cards is 174-2,587 tokens before any "say" prose, and the
    tool asks for mes_example and structured_profile in the same reply - so the default must leave
    room for both. It was briefly 4096; see the note on MIN_REPLY_TOKENS for why that was wrong."""
    _cfg(monkeypatch, {})
    assert H._limits()[1] == 8192
    _cfg(monkeypatch, {"max_tokens": 131072})
    assert H._limits()[1] == 8192, "a studio setting must not move her ceiling, up or down"


# ------------------------------------------------- the retry is announced

def test_a_timed_out_call_tells_the_caller_it_is_retrying(monkeypatch):
    seen = []
    attempts = {"n": 0}

    def fake_post(*a, **k):
        attempts["n"] += 1
        raise Timeout("too slow")

    monkeypatch.setattr(G.requests, "post", fake_post)
    monkeypatch.setattr(G, "_RETRY_BACKOFF_SECONDS", [0, 0])
    monkeypatch.setenv("LOCAL_OPENAI_BASE_URL", "http://127.0.0.1:9/v1")

    with pytest.raises(Exception):
        G._request("local", "m", "hello", on_retry=lambda *args: seen.append(args))

    assert attempts["n"] == G._RETRY_MAX_ATTEMPTS
    assert len(seen) == G._RETRY_MAX_ATTEMPTS - 1, seen   # announced before each retry, not the first try
    attempt, of, why, wait = seen[0]
    assert attempt == 2 and of == G._RETRY_MAX_ATTEMPTS and "timed out" in why


def test_the_callers_timeout_is_the_one_used(monkeypatch):
    seen = {}

    def fake_post(url, headers=None, json=None, timeout=None):
        seen["timeout"] = timeout
        raise Timeout("x")

    monkeypatch.setattr(G.requests, "post", fake_post)
    monkeypatch.setattr(G, "_RETRY_BACKOFF_SECONDS", [0, 0])
    monkeypatch.setenv("LOCAL_OPENAI_BASE_URL", "http://127.0.0.1:9/v1")
    with pytest.raises(Exception):
        G._request("local", "m", "hello", timeout=30)
    assert seen["timeout"] == 30, "the helper's shorter timeout was ignored"


def test_a_bad_on_retry_cannot_break_the_request(monkeypatch):
    monkeypatch.setattr(G.requests, "post", lambda *a, **k: (_ for _ in ()).throw(Timeout("x")))
    monkeypatch.setattr(G, "_RETRY_BACKOFF_SECONDS", [0, 0])
    monkeypatch.setenv("LOCAL_OPENAI_BASE_URL", "http://127.0.0.1:9/v1")
    with pytest.raises(Exception) as e:
        G._request("local", "m", "hi", on_retry=lambda *a: 1 / 0)
    assert "division" not in str(e.value).lower()


# ------------------------------------------------------------ config route

def test_the_config_route_round_trips_the_helper_limits(client, H, monkeypatch, tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "prompts.json").write_text("{}", encoding="utf-8")
    (tmp_path / "config" / "settings.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(A, "BASE_DIR", tmp_path)
    read = lambda: json.loads((tmp_path / "config" / "settings.json").read_text(encoding="utf-8"))

    client.post("/api/config/prompts", headers=H,
                json={"helper_max_steps": 3, "helper_reply_tokens": 4096, "helper_timeout": 45})
    assert read()["helper_max_steps"] == 3
    assert read()["helper_reply_tokens"] == 4096
    assert read()["helper_timeout"] == 45

    client.post("/api/config/prompts", headers=H, json={"helper_max_steps": 99, "helper_timeout": 1})
    assert read()["helper_max_steps"] == 12 and read()["helper_timeout"] == 15

    client.post("/api/config/prompts", headers=H, json={"temperature": 0.4})      # a body without them
    assert read()["helper_max_steps"] == 12 and read()["helper_timeout"] == 15
