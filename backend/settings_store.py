"""Where CONFIG lives: what the app ships with, and what this machine has chosen.

They used to be one tracked file. That meant two problems at once. Saving CONFIG dirtied a file under
version control, so `git pull` conflicted on upgrade - already hit once, which is why `max_parallel`
had to be taken back out of the committed copy. And whatever the person building a release happened
to have set travelled into every clone and every portable zip: a `model_presets.helper` naming a
NanoGPT model reached downloaders who may have no NanoGPT key, pointing SCRIBE-01 at a model they
cannot call.

So: `settings.default.json` is tracked and is the product's own defaults - including `use_templates`,
which switches on the prompt templates shipped in `prompts.json`. `settings.json` is this machine's
choices, is gitignored, and does not exist until something is saved. Reads merge the two, user over
default; writes only ever touch the user file.
"""
import json
from pathlib import Path
from typing import Any, Dict

CONFIG_DIR = Path(__file__).resolve().parent / "config"
DEFAULTS_PATH = CONFIG_DIR / "settings.default.json"      # tracked: ships with the app
USER_PATH = CONFIG_DIR / "settings.json"                  # gitignored: this machine only


def _load(path: Path) -> Dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def read_settings() -> Dict[str, Any]:
    """The shipped defaults with this machine's choices over the top."""
    out = _load(DEFAULTS_PATH)
    out.update(_load(USER_PATH))
    return out


def user_settings() -> Dict[str, Any]:
    """Only what this machine has chosen - what a save reads before patching it."""
    return _load(USER_PATH)


def update_settings(patch: Dict[str, Any]) -> Dict[str, Any]:
    """Apply `patch` to the user file and return it. Keys not in `patch` keep their saved value, and
    keys never saved keep falling through to the defaults."""
    data = user_settings()
    data.update(patch or {})
    USER_PATH.parent.mkdir(parents=True, exist_ok=True)
    USER_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return data
