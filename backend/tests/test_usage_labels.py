"""Model usage records what asked for each call, not just which model answered it.

The table held provider, model, tokens and seconds. With SCRIBE-01 and the studios sharing a model it
could say that model cost 190,000 tokens but not what spent them - which is most of the question when
one SCRIBE-01 round fills an 8,192-token reply ceiling.
"""
import database
import generator as G


class _Resp:
    status_code = 200
    headers = {}

    def raise_for_status(self):
        pass

    def json(self):
        return {"choices": [{"message": {"content": '{"say": "ok"}'}, "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 11, "completion_tokens": 22}}


def _call(monkeypatch, task):
    monkeypatch.setattr(G.requests, "post", lambda *a, **k: _Resp())
    monkeypatch.setenv("LOCAL_OPENAI_BASE_URL", "http://127.0.0.1:9/v1")
    G._request("local", "m", "x", task=task)


def test_each_task_is_counted_separately(monkeypatch):
    for task in ("helper", "card", "extract"):
        _call(monkeypatch, task)
    rows = {r["task"]: r for r in database.usage_summary(1)}
    for task in ("helper", "card", "extract"):
        assert task in rows, f"{task} was not recorded separately: {sorted(rows)}"
        assert rows[task]["prompt_tokens"] >= 11 and rows[task]["completion_tokens"] >= 22


def _calls_for(task):
    return next((r["calls"] for r in database.usage_summary(1) if r["task"] == task), 0)


def test_an_unlabelled_call_is_still_counted(monkeypatch):
    """Calls recorded before this existed, and any site not yet labelled, must not vanish.

    Counted in the unlabelled bucket alone, not against the table's total: another test in this suite
    restores a database backup, so a total taken before and after is not comparing the same rows."""
    before = _calls_for("")
    _call(monkeypatch, "")
    assert _calls_for("") == before + 1


def test_the_label_rides_along_on_last_call_usage(monkeypatch):
    """The helper reads last_call_usage to build its per-answer meta line."""
    _call(monkeypatch, "helper")
    assert G.last_call_usage().get("task") == "helper"


def test_a_long_task_name_cannot_overflow_the_column(monkeypatch):
    _call(monkeypatch, "x" * 200)
    assert all(len(r["task"]) <= 32 for r in database.usage_summary(1))
