"""A reply cut off at its token ceiling is reported as that, not as a malformed model response.

A model that reaches max_tokens stops mid-JSON. json_repair then patches the fragment into an object,
so generation appears to succeed while the answer silently lacks whatever had not been written. The
old notice - "model returned malformed response" - blamed the model's formatting and pointed nowhere.
"""
import generator as G


CUT_OFF = '{"name": "Dante", "description": "A demon hunter who'      # stops mid-string, as a ceiling does


class _Resp:
    status_code = 200
    headers = {}

    def __init__(self, reason):
        self._reason = reason

    def raise_for_status(self):
        pass

    def json(self):
        return {"choices": [{"message": {"content": CUT_OFF}, "finish_reason": self._reason}],
                "usage": {"prompt_tokens": 2278, "completion_tokens": 8192}}


def test_a_cut_off_reply_names_the_ceiling_and_the_setting(monkeypatch, capsys):
    monkeypatch.setattr(G.requests, "post", lambda *a, **k: _Resp("length"))
    monkeypatch.setenv("LOCAL_OPENAI_BASE_URL", "http://127.0.0.1:9/v1")
    out = G._request("local", "m", "x", task="helper")
    assert out.get("name") == "Dante"                     # still returns what it could salvage
    log = capsys.readouterr().out
    assert "cut off" in log, log
    assert "Reply Length Limit" in log, log
    assert "malformed" not in log, "a ceiling is not the model formatting badly: " + log


def test_genuinely_malformed_json_still_says_malformed(monkeypatch, capsys):
    """The old message is right when the model simply wrote bad JSON and stopped of its own accord."""
    monkeypatch.setattr(G.requests, "post", lambda *a, **k: _Resp("stop"))
    monkeypatch.setenv("LOCAL_OPENAI_BASE_URL", "http://127.0.0.1:9/v1")
    G._request("local", "m", "x")
    log = capsys.readouterr().out
    assert "malformed" in log, log
    assert "cut off" not in log, log


def test_the_cut_off_flag_reaches_last_call_usage(monkeypatch):
    """So a per-answer meta line can show it without re-reading the log."""
    monkeypatch.setattr(G.requests, "post", lambda *a, **k: _Resp("length"))
    monkeypatch.setenv("LOCAL_OPENAI_BASE_URL", "http://127.0.0.1:9/v1")
    G._request("local", "m", "x", task="helper")
    assert G.last_call_usage().get("cut_off") is True
    assert G.last_call_usage().get("finish_reason") == "length"


def test_a_normal_reply_is_not_flagged(monkeypatch):
    class Good(_Resp):
        def json(self):
            return {"choices": [{"message": {"content": '{"name": "ok"}'}, "finish_reason": "stop"}],
                    "usage": {"prompt_tokens": 1, "completion_tokens": 2}}
    monkeypatch.setattr(G.requests, "post", lambda *a, **k: Good("stop"))
    monkeypatch.setenv("LOCAL_OPENAI_BASE_URL", "http://127.0.0.1:9/v1")
    G._request("local", "m", "x")
    assert G.last_call_usage().get("cut_off") is False


def test_the_provider_spellings_all_count_as_cut_off():
    for reason in ("length", "max_tokens", "MAX_OUTPUT_TOKENS", " length "):
        assert G.was_cut_off(reason), reason
    for reason in ("stop", "", None, "content_filter", "tool_calls"):
        assert not G.was_cut_off(reason), reason


def test_scribe_names_the_setting_that_actually_governs_her_room():
    """Her room is helper_reply_tokens, so Max Tokens would not lift it - the old advice said Max tokens."""
    from helper import cut_off_notice
    msg = cut_off_notice(8192)
    assert "Reply Length Limit" in msg
    assert "SCRIBE-01" in msg
    assert "Max tokens" not in msg
    assert "8,192" in msg, "the ceiling it hit should be in the message: " + msg


def test_the_notice_names_the_setting_that_belongs_to_the_caller():
    """_extract_json_object runs for every call, so a notice naming SCRIBE-01 would reach a lore crawl."""
    from generator import _repair_notice
    assert "SCRIBE-01" in _repair_notice("length", task="helper")
    assert "Deep Extraction" in _repair_notice("length", task="extract")
    studio = _repair_notice("length", task="lore")
    assert "Max Tokens" in studio and "SCRIBE-01" not in studio
    assert "SCRIBE-01" not in _repair_notice("length")        # unlabelled: the generic dial
