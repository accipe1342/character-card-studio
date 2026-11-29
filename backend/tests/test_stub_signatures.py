"""Every hand-rolled stand-in for a model call must tolerate new keyword arguments.

`generator._request` gains keywords as the app grows - `timeout`, `on_retry`, `task` - and each one
breaks any stub that pins the exact positional signature. That happened three times in a single
evening, in three different files, each time only discovered by the suite that used it:

  backend/tests/test_generator.py   fake(provider, model, prompt, system=None, max_tokens=None)
  backend/tests/test_world_info.py  lambda p, m, prompt: ...
  tests/e2e/mock_backend.py         lambda provider, model, prompt: ...      (cast cards stopped)

The e2e one is the dangerous shape, because the browser tests are the slowest to run and the easiest
to skip - that stub shipped broken through a push. This is a convention check, not a behaviour test:
it reads the sources rather than calling them, because the point is to catch the next stub written
the old way before anyone runs the suite it belongs to.
"""
import ast
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
STUBBED = {"_request", "_gen_request", "_req", "_assist", "_helper"}
FILES = sorted(ROOT.glob("backend/tests/*.py")) + sorted(ROOT.glob("tests/e2e/*.py"))


def _takes_kwargs(node):
    return node.args.kwarg is not None


def _stubs_in(path):
    """(line, name, accepts_kwargs) for every stand-in *bound to a model-call name*.

    Bound to, not merely named like one: an earlier version matched any function called fake* and
    flagged `fake_post` and `fake_get`, which stub `requests` and have nothing to do with this.
    """
    tree = ast.parse(path.read_text(encoding="utf-8"))
    funcs = {n.name: n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
    found = []

    def record(line, name, value):
        if isinstance(value, ast.Lambda):
            found.append((line, name, _takes_kwargs(value)))
        elif isinstance(value, ast.Name) and value.id in funcs:
            found.append((line, name, _takes_kwargs(funcs[value.id])))

    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):                       # M._request = <stub>
            for t in node.targets:
                if isinstance(t, ast.Attribute) and t.attr in STUBBED:
                    record(node.lineno, t.attr, node.value)
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) \
                and node.func.attr == "setattr" and len(node.args) >= 3 \
                and isinstance(node.args[1], ast.Constant) and node.args[1].value in STUBBED:
            record(node.lineno, node.args[1].value, node.args[2])   # monkeypatch.setattr(M, "_request", <stub>)
    return found


@pytest.mark.parametrize("path", FILES, ids=lambda p: str(p.relative_to(ROOT)))
def test_every_model_call_stub_accepts_new_keywords(path):
    rigid = [f"{path.relative_to(ROOT)}:{line} {name}(...) has no **kwargs"
             for line, name, ok in _stubs_in(path) if not ok]
    assert not rigid, (
        "These stand-ins pin the exact signature of a model call, so the next keyword added to "
        "generator._request breaks them:\n  " + "\n  ".join(rigid))


def test_the_check_can_actually_see_a_bad_stub(tmp_path):
    """Guard the guard: an empty scan passing for the wrong reason is the failure mode here."""
    bad = tmp_path / "x.py"
    bad.write_text("import m\nm._gen_request = lambda provider, model, prompt: {}\n", encoding="utf-8")
    assert _stubs_in(bad) == [(2, "_gen_request", False)]
    good = tmp_path / "y.py"
    good.write_text("import m\nm._gen_request = lambda provider, model, prompt, **k: {}\n", encoding="utf-8")
    assert _stubs_in(good) == [(2, "_gen_request", True)]

    named = tmp_path / "z.py"                       # a def passed to monkeypatch.setattr counts too
    named.write_text("def fake(p, m, prompt):\n    return {}\n"
                     "def t(monkeypatch):\n    monkeypatch.setattr(m, '_request', fake)\n", encoding="utf-8")
    assert _stubs_in(named) == [(4, "_request", False)]

    unrelated = tmp_path / "w.py"                   # stubbing requests is not this check's business
    unrelated.write_text("def fake_post(url, **k):\n    return 1\n"
                         "def t(monkeypatch):\n    monkeypatch.setattr(r, 'post', fake_post)\n", encoding="utf-8")
    assert _stubs_in(unrelated) == []
