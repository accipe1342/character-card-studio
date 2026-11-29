"""A cut-off reply that lost its tool call must not look like a considered answer.

The silent failure, through the real request code: the model spends its reply ceiling on prose, stops
before the "actions" list, json_repair salvages the prose alone, _parse turns the missing list into
[], and the loop breaks after one round. The user gets a long answer, an empty CHANGES panel and no
error anywhere. Seen three times in one evening before anything reported it.
"""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

import generator
import helper as HLP

SCRIPT, SEEN = [], []


class Fake(BaseHTTPRequestHandler):
    """Like test_helper's, but each scripted item may carry a finish_reason - which is the whole point."""

    def log_message(self, *a):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        SEEN.append(body)
        item = SCRIPT.pop(0) if SCRIPT else {"content": '{"say": "Report: nothing scripted.", "actions": []}'}
        content, reason = item["content"], item.get("finish_reason")
        out = json.dumps({"choices": [{"message": {"content": content}, "finish_reason": reason}],
                          "usage": {"prompt_tokens": 100, "completion_tokens": 8192}}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)


@pytest.fixture(scope="module")
def server():
    srv = HTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}/v1"
    srv.shutdown()


@pytest.fixture(autouse=True)
def real_model(server, monkeypatch):
    monkeypatch.setattr(HLP, "_request", generator._request)
    monkeypatch.setenv("LOCAL_OPENAI_BASE_URL", server)
    monkeypatch.setattr(generator, "_RETRY_BACKOFF_SECONDS", [0, 0])
    SCRIPT.clear(); SEEN.clear()


def chat(client, H, message):
    return client.post("/api/helper/chat",
                       json={"message": message, "provider": "local", "model": "m"}, headers=H)


# A reply that ran out of room part-way through writing the card into "say". No actions survive.
CUT_OFF_PROSE = {"content": '{"say": "Report: here is the card.\\n\\nname: Dante\\ndescription: Son of Sparda, a devil hunter who',
                 "finish_reason": "length"}
GOOD_ACTION = {"content": json.dumps({"say": "Report: made it.", "actions": [
    {"tool": "create_card", "args": {"fields": {"name": "Dante", "description": "Son of Sparda."}}}]})}


def test_a_lost_tool_call_is_retried_and_the_card_is_saved(client, H):
    SCRIPT[:] = [CUT_OFF_PROSE, GOOD_ACTION]
    d = chat(client, H, "Make me a card for Dante").get_json()
    # three calls: the round that was cut off, the retry that carries the action, and the round after
    # it that reports - running an action never ends the loop, it continues to the next step.
    assert len(SEEN) == 3, f"the lost round was not retried: {len(SEEN)} call(s)"
    assert d["changes"], "the retry produced no change, so nothing was saved"
    assert any("Dante" in str(c.get("label", "")) for c in d["changes"]), d["changes"]


def test_the_retry_tells_the_model_what_went_wrong_and_what_to_do(client, H):
    SCRIPT[:] = [CUT_OFF_PROSE, GOOD_ACTION]
    chat(client, H, "Make me a card for Dante")
    second = SEEN[1]["messages"][-1]["content"]
    assert "cut off" in second
    assert "actions FIRST" in second, "asking again unchanged would overflow the same way"
    assert "one short sentence" in second


def test_when_the_retry_also_fails_the_reply_says_nothing_was_saved(client, H):
    """The case that was invisible: text that reads like an answer, and an empty CHANGES panel."""
    SCRIPT[:] = [CUT_OFF_PROSE, CUT_OFF_PROSE]
    d = chat(client, H, "Make me a card for Dante").get_json()
    assert not d["changes"]
    assert "nothing was saved" in d["reply"], d["reply"]
    assert "Reply Length Limit" in d["reply"]


def test_the_retry_is_spent_once_so_it_cannot_eat_the_step_budget(client, H):
    """A model that overflows every time must not turn one message into max_steps retries."""
    SCRIPT[:] = [CUT_OFF_PROSE] * 8
    d = chat(client, H, "Make me a card").get_json()
    assert len(SEEN) == 2, f"expected the first round plus one retry, got {len(SEEN)}"
    assert d["steps"] <= 2


def test_a_cut_off_reply_that_still_carried_its_action_is_not_retried(client, H):
    """Cut off mid-action, json_repair salvages the call - that one ran, so asking again would duplicate it."""
    truncated_but_usable = {
        "content": '{"say": "Report: drafting.", "actions": [{"tool": "create_card", "args": {"fields": '
                   '{"name": "Vergil", "description": "Dante\'s brother, and',
        "finish_reason": "length"}
    SCRIPT[:] = [truncated_but_usable, {"content": '{"say": "Report: done.", "actions": []}'}]
    d = chat(client, H, "Make me a card for Vergil").get_json()
    assert d["changes"], "the salvaged action should still have run"
    assert any("Vergil" in str(c.get("label", "")) for c in d["changes"])
    assert "part of this may be unfinished" in d["reply"], d["reply"]
    assert "nothing was saved" not in d["reply"]


# --- which provider her calls go to -------------------------------------------------------------
# Her model comes from CONFIG -> Model presets -> SCRIBE-01; her provider used to come from whatever
# studio was on screen when that field was blank. Opening a card made on OpenRouter therefore sent a
# NanoGPT model name to OpenRouter. The panel now sends no provider at all in that case.

def test_no_provider_resolves_to_one_that_is_configured(client, H, monkeypatch):
    """It used to default to the literal "nanogpt", so an OpenRouter-only user had every call misaimed."""
    import generator as G
    monkeypatch.setattr(G, "get_nanogpt_key", lambda: "")
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-test")
    assert G._resolve_provider("") == "openrouter"


def test_a_named_provider_is_still_honoured(client, H, monkeypatch):
    import generator as G
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-test")
    assert G._resolve_provider("local") == "local"
    assert G._resolve_provider("openrouter") == "openrouter"


def test_the_panel_does_not_borrow_the_studio_provider_for_a_pinned_model():
    """The rule lives in HelperPanel: a pinned model must not be paired with the studio's provider."""
    import pathlib
    src = pathlib.Path(__file__).resolve().parents[2] / "frontend/src/components/HelperPanel.jsx"
    line = next(l for l in src.read_text(encoding="utf-8").splitlines()
                if "const provider =" in l and "preset" in l)
    assert 'preset?.model ? (preset.provider || "")' in line, line
