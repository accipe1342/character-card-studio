"""The ceiling CONFIG puts on simultaneous model calls, and that it reaches every fan-out point.

A provider that allows two requests at once rate-limits the third. Text Studio's "Chunks at once"
slider is useState, so it resets to 3 on every reload and is scoped to one studio: a limit enforced
only there stops existing the next time the page is refreshed. So the ceiling lives in CONFIG and is
applied on the backend.

These tests drive the three routes that actually fan out and check what the thread pool was handed,
because a ceiling the resolver returns correctly but nobody passes on is worth nothing. Each route
test asserts a pool was reached at all first - without that guard it would report success on a run
that never got as far as fanning out.
"""
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor as RealPool

import pytest

import app as A
import critic_tools as C
import generator
import text_module as T


def _cap(monkeypatch, value):
    """Pretend CONFIG holds this ceiling. Patched rather than written, so the real settings.json is
    never touched; the round-trip test below covers the file itself."""
    cfg = {"use_templates": False, "temperature": 0.7, "max_tokens": 4096}
    if value is not _ABSENT:
        cfg["max_parallel"] = value
    monkeypatch.setattr(generator, "load_runtime_config", lambda: cfg)


_ABSENT = object()


def _record_pool(monkeypatch, module, seen):
    """Note every max_workers a module asks a pool for, then build the real pool."""
    def make(*a, max_workers=None, **kw):
        seen.append(max_workers)
        return RealPool(*a, max_workers=max_workers, **kw)
    monkeypatch.setattr(module, "ThreadPoolExecutor", make)


def _wait(client, H, job):
    for _ in range(200):
        j = client.get(f"/api/job/{job}", headers=H).get_json()
        if j.get("status") in ("done", "failed"):
            return j
        time.sleep(0.05)
    raise AssertionError("job never finished")


# ---------------------------------------------------------------- the resolver

def test_no_ceiling_configured_behaves_exactly_as_2_9_x(monkeypatch):
    _cap(monkeypatch, _ABSENT)
    # 0 and None both mean "the request did not say", as before; anything over the hard maximum caps there
    assert [generator.resolve_workers(v) for v in (None, 0, 1, 3, 6, 99)] == [3, 3, 1, 3, 6, 6]


def test_the_ceiling_caps_what_was_asked_for(monkeypatch):
    _cap(monkeypatch, 2)
    assert [generator.resolve_workers(v) for v in (1, 2, 3, 6, 99)] == [1, 2, 2, 2, 2]
    _cap(monkeypatch, 1)
    assert [generator.resolve_workers(v) for v in (1, 3, 6)] == [1, 1, 1]


def test_a_junk_or_out_of_range_ceiling_falls_back_safely(monkeypatch):
    for bad, expected in (("two", 6), (None, 6), (0, 1), (-3, 1), (99, 6)):
        _cap(monkeypatch, bad)
        assert generator.resolve_workers(6) == expected, f"ceiling {bad!r}"


def test_junk_in_the_request_falls_back_to_the_default(monkeypatch):
    _cap(monkeypatch, 6)
    assert [generator.resolve_workers(v) for v in ("x", None, "", [])] == [3, 3, 3, 3]
    _cap(monkeypatch, 2)
    assert generator.resolve_workers("x") == 2       # the default is capped too


# ------------------------------------------------- the ceiling reaches the pools

@pytest.fixture
def project(client, H, monkeypatch):
    """A project of several chunks, extracted with a model that is not called."""
    monkeypatch.setattr(T, "extract_chunk", lambda chunk, provider, model, mode: {
        "chapter_summary": f"Part {chunk['idx']}.", "entities": [], "beats": [], "stats": {}})
    text = "\n\n".join(f"Chapter {n}\n\n" + " ".join(f"w{n}x{k}" for k in range(400)) for n in range(1, 5))
    pid = client.post("/api/text/ingest", json={"name": "Ceiling", "text": text, "chunk_chars": 2000},
                      headers=H).get_json()["id"]
    return pid


def test_the_ceiling_reaches_the_extract_pool(client, H, monkeypatch, project):
    _cap(monkeypatch, 2)
    seen = []
    _record_pool(monkeypatch, T, seen)
    job = client.post(f"/api/text/project/{project}/extract",
                      json={"mode": "quick", "parallel": 6, "condense": False, "force": True},
                      headers=H).get_json()["job_id"]
    _wait(client, H, job)
    assert seen, "the extract never fanned out, so this test proves nothing about the ceiling"
    assert max(seen) == 2, f"asked for 6 with a ceiling of 2, pool got {seen}"


def test_the_ceiling_reaches_the_sweep_pool(client, H, monkeypatch, project):
    _cap(monkeypatch, 2)
    seen = []
    _record_pool(monkeypatch, C, seen)
    monkeypatch.setattr(T, "_request", lambda *a, **k: {
        "score": 7, "scores": {"Pacing": 8}, "summary": "ok", "worst": "", "quote": "", "fix": "", "best": ""})
    job = client.post(f"/api/text/project/{project}/critique/sweep",
                      json={"provider": "local", "model": "m", "parallel": 6},
                      headers=H).get_json()["job_id"]
    _wait(client, H, job)
    assert seen, "the sweep never fanned out, so this test proves nothing about the ceiling"
    assert max(seen) == 2, f"asked for 6 with a ceiling of 2, pool got {seen}"


def test_the_ceiling_reaches_the_critique_notes_pool(client, H, monkeypatch, project):
    _cap(monkeypatch, 2)
    seen = []
    _record_pool(monkeypatch, T, seen)
    # _request is this module's documented stand-in point: _ask_text routes through it, so one fake
    # serves both the per-part notes pass (reads "summary") and the critic's own pass (reads "verdict")
    monkeypatch.setattr(T, "_request", lambda *a, **k: {
        "summary": "These notes came from no model.",
        "verdict": ["Solid start.", "Dialogue drags."],
        "scores": {"Pacing": "6/10"}, "strengths": "Clear setting", "top3": "Cut filler",
        "problems": {"title": "Slow middle", "fix": "Cut."}})
    job = client.post(f"/api/text/project/{project}/critique",
                      json={"provider": "local", "model": "m", "parallel": 6},
                      headers=H).get_json()["job_id"]
    # the notes pool is reached before the critic's own call, so a job that failed afterwards would
    # leave this test depending on where the failure landed. The fake above finishes the job instead.
    assert _wait(client, H, job)["status"] == "done"
    assert seen, "the critique never fanned out over its parts, so this test proves nothing"
    assert max(seen) == 2, f"asked for 6 with a ceiling of 2, pool got {seen}"


# ------------------------------------------------------------- the config route

def test_the_config_route_round_trips_and_clamps_the_ceiling(client, H, monkeypatch, tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "prompts.json").write_text("{}", encoding="utf-8")
    (tmp_path / "config" / "settings.json").write_text(
        json.dumps({"use_templates": True, "temperature": 0.7, "max_tokens": 4096, "max_parallel": 6}), encoding="utf-8")
    monkeypatch.setattr(A, "BASE_DIR", tmp_path)
    read = lambda: json.loads((tmp_path / "config" / "settings.json").read_text(encoding="utf-8"))
    # BASE_DIR only redirects the writer. The GET reads through load_runtime_config, which computes
    # its own path from generator's location - so without this the assertion below silently tests
    # the real settings.json and changes answer depending on what is saved on this machine.
    monkeypatch.setattr(A, "load_runtime_config", read)

    assert client.get("/api/config/prompts", headers=H).get_json()["max_parallel"] == 6
    assert client.post("/api/config/prompts", headers=H, json={"max_parallel": 2}).status_code == 200
    assert read()["max_parallel"] == 2
    client.post("/api/config/prompts", headers=H, json={"max_parallel": 99})
    assert read()["max_parallel"] == generator.MAX_PARALLEL_HARD      # never above the hard maximum
    client.post("/api/config/prompts", headers=H, json={"max_parallel": 0})
    assert read()["max_parallel"] == 1                               # and never below one

    client.post("/api/config/prompts", headers=H, json={"max_parallel": 2})
    client.post("/api/config/prompts", headers=H, json={"temperature": 0.4})   # a body without the key
    assert read()["max_parallel"] == 2 and read()["temperature"] == 0.4

    r = client.post("/api/config/prompts", headers=H, json={"max_parallel": "two"})
    assert r.status_code == 400 and "numbers" in r.get_json()["error"]


def test_a_non_numeric_parallel_no_longer_breaks_the_critic_routes(client, H, monkeypatch, project):
    """2.9.x clamped inline with int(d.get("parallel") or 3). The extract route wrapped that in a
    try/except; the sweep and critique routes did not, so {"parallel": "x"} raised ValueError inside
    the view. Going through one resolver gave all three the same coercion."""
    _cap(monkeypatch, _ABSENT)
    monkeypatch.setattr(T, "_request", lambda *a, **k: {
        "summary": "notes", "score": 7, "scores": {"Pacing": "6/10"}, "verdict": ["Fine."],
        "strengths": "s", "top3": "t", "problems": {"title": "p", "fix": "f"}})
    for route in ("critique/sweep", "critique"):
        r = client.post(f"/api/text/project/{project}/{route}",
                        json={"provider": "local", "model": "m", "parallel": "x"}, headers=H)
        assert r.status_code == 200, f"{route}: {r.status_code} {r.get_data(as_text=True)[:120]}"
        _wait(client, H, r.get_json()["job_id"])


# ------------------------------------------------------- the app-wide ceiling

class _FakeResp:
    """One provider answer, shaped so extraction, the sweep and the critic can all read it."""
    status_code = 200
    headers = {}

    def raise_for_status(self):
        pass

    def json(self):
        return {"choices": [{"message": {"content": json.dumps({
            "chapter_summary": "s", "entities": [], "beats": [], "stats": {},
            "score": 7, "scores": {"Pacing": "6/10"}, "summary": "n", "verdict": ["v"],
            "strengths": "s", "top3": "t", "problems": {"title": "p", "fix": "f"}})},
            "finish_reason": "stop"}], "usage": {"prompt_tokens": 1, "completion_tokens": 1}}


def _counting_post(monkeypatch, hold=0.2):
    """Stand in for the one outbound provider call, recording how many overlap."""
    state = {"now": 0, "peak": 0}
    lock = threading.Lock()

    def post(*a, **k):
        with lock:
            state["now"] += 1
            state["peak"] = max(state["peak"], state["now"])
        time.sleep(hold)
        with lock:
            state["now"] -= 1
        return _FakeResp()

    monkeypatch.setattr(generator.requests, "post", post)
    return state


def test_the_ceiling_holds_across_jobs_running_at_the_same_time(client, H, monkeypatch, tmp_path):
    """resolve_workers sizes one pool, which is not enough: an extract and a chapter sweep running
    together each got a pool of 2 and the app reached 4 provider calls at once. The gate in _request
    is what makes the ceiling mean anything, so this drives both jobs at once and counts overlap at
    the one call every provider request passes through."""
    _cap(monkeypatch, 2)
    monkeypatch.setenv("LOCAL_OPENAI_BASE_URL", "http://127.0.0.1:9/v1")
    seen = _counting_post(monkeypatch)
    text = "\n\n".join(f"Chapter {n}\n\n" + " ".join(f"w{n}x{k}" for k in range(400)) for n in range(1, 7))
    pa = client.post("/api/text/ingest", json={"name": "GateA", "text": text, "chunk_chars": 2000},
                     headers=H).get_json()["id"]
    pb = client.post("/api/text/ingest", json={"name": "GateB", "text": text, "chunk_chars": 2000},
                     headers=H).get_json()["id"]
    j1 = client.post(f"/api/text/project/{pa}/extract",
                     json={"mode": "quick", "parallel": 6, "condense": False,
                           "provider": "local", "model": "m"}, headers=H).get_json()["job_id"]
    j2 = client.post(f"/api/text/project/{pb}/critique/sweep",
                     json={"provider": "local", "model": "m", "parallel": 6}, headers=H).get_json()["job_id"]
    for job in (j1, j2):
        assert _wait(client, H, job)["status"] == "done"
    assert seen["peak"] > 1, "the two jobs never overlapped, so this proves nothing about the ceiling"
    assert seen["peak"] == 2, f"ceiling of 2, but {seen['peak']} provider calls were in flight at once"


def test_the_gate_lets_the_configured_number_through_at_once(monkeypatch):
    _cap(monkeypatch, 3)
    now = peak = 0
    lock = threading.Lock()

    def worker():
        nonlocal now, peak
        with generator._request_slot():
            with lock:
                now += 1
                peak = max(peak, now)
            time.sleep(0.15)
            with lock:
                now -= 1

    threads = [threading.Thread(target=worker) for _ in range(8)]
    for t_ in threads:
        t_.start()
    for t_ in threads:
        t_.join(10)
    assert peak == 3, f"ceiling of 3, peak was {peak}"


def test_the_gate_is_reentrant_so_a_nested_call_cannot_deadlock(monkeypatch):
    """A ceiling of one plus a provider call made from inside another would wait on itself forever."""
    _cap(monkeypatch, 1)
    done = []

    def worker():
        with generator._request_slot():
            with generator._request_slot():       # same thread, already holding the only slot
                done.append(True)

    t_ = threading.Thread(target=worker)
    t_.start()
    t_.join(5)
    assert not t_.is_alive(), "the gate deadlocked on a nested call from the same thread"
    assert done == [True]


def test_the_gate_releases_its_slot_when_a_call_raises(monkeypatch):
    """A leaked slot wedges the app: at a ceiling of one nothing would ever get a slot again.

    Proven by acquiring again from ANOTHER thread, not by reading _in_flight twice - a background job
    from an earlier test can move that counter between the two reads, and a same-thread re-acquire
    would pass straight through the re-entrant branch even if the slot really had leaked."""
    _cap(monkeypatch, 1)
    with pytest.raises(RuntimeError):
        with generator._request_slot():
            raise RuntimeError("provider blew up")
    got = threading.Event()

    def again():
        with generator._request_slot():
            got.set()

    t_ = threading.Thread(target=again)
    t_.start()
    t_.join(5)
    assert got.is_set(), "a failed call leaked its slot; nothing can acquire one again"
