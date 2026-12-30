"""Local packaging checks, independent of GitHub catalog access."""

import json
import re
from importlib.metadata import version
from pathlib import Path
from struct import unpack

from custom_components.candy_casa.const import DOMAIN, STATE_OPTIONS

ROOT = Path(__file__).parents[1]
PACKAGE = ROOT / "custom_components" / DOMAIN


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_project_layout_and_versions():
    hacs = load(ROOT / "hacs.json")
    manifest = load(PACKAGE / "manifest.json")
    assert manifest["domain"] == DOMAIN and manifest["name"] == hacs["name"]
    assert hacs["homeassistant"] == "2026.12.0"
    assert sorted(p.name for p in PACKAGE.parent.glob("*/manifest.json")) == ["manifest.json"]
    assert manifest["config_flow"] is True
    assert (PACKAGE / "config_flow.py").is_file()
    assert manifest["version"] in (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert set(manifest["connectivity"]) == {"network", "cloud"}
    for pin in manifest["requirements"]:
        package, pinned = pin.split("==")
        assert version(package) == pinned
    for name in ("icon.png", "icon@2x.png"):
        raw = (PACKAGE / "brand" / name).read_bytes()
        assert raw[:8] == bytes.fromhex("89504e470d0a1a0a")
        size = 512 if "@" in name else 256
        assert unpack(">II", raw[16:24]) == (size, size)


def test_translations_have_matching_keys():
    def structure(items):
        if isinstance(items, dict):
            return {k: structure(v) for k, v in items.items()}
        assert isinstance(items, str) and items.strip()
        return str

    locales = [load(PACKAGE / "translations" / f"{language}.json") for language in ("pt", "en")]
    assert structure(locales[0]) == structure(locales[1])
    for locale in locales:
        sensors = locale["entity"]["sensor"]
        assert set(sensors) == {"cycle_state", "progress"}
        assert list(sensors["cycle_state"]["state"]) == STATE_OPTIONS


def test_docs_and_editor_tasks():
    for path in ROOT.glob("*.md"):
        for target in re.findall(r"\]\(([^)]+)\)", path.read_text(encoding="utf-8")):
            if not target.startswith(("https://", "#")):
                assert (ROOT / target).is_file()
    tasks = load(ROOT / ".vscode" / "tasks.json")["tasks"]
    assert {t["label"] for t in tasks[:-1]} == set(tasks[-1]["dependsOn"])
    assert all(t["args"][0] == "-m" for t in tasks[:-1])
