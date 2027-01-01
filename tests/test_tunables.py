"""Expert settings: each one is a constant the code reads when it needs it, so changing it changes the app."""

import ast
from pathlib import Path

from djmidi import noisy_ports, software_start, tunables
from djmidi.plugins import PluginPreferences

SRC = Path(__file__).resolve().parents[1] / "src" / "djmidi"


def _bound_names(tree: ast.AST) -> set[str]:
    """Names copied at definition time: default arguments, class-level defaults, `from … import NAME`."""
    found = set()
    for node in ast.walk(tree):
        values = []
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            values = node.args.defaults + [d for d in node.args.kw_defaults if d is not None]
        elif isinstance(node, ast.ClassDef):
            values = [b.value for b in node.body if isinstance(b, ast.AnnAssign | ast.Assign) and b.value is not None]
        elif isinstance(node, ast.ImportFrom) and (node.module or "").startswith("djmidi"):
            found |= {alias.name for alias in node.names}
        for value in values:
            if isinstance(value, ast.Lambda | ast.Call) and getattr(value, "func", None) is not None and getattr(value.func, "id", "") == "field":
                continue  # field(default_factory=lambda: NAME) reads it when an instance is made
            found |= {n.id for n in ast.walk(value) if isinstance(n, ast.Name)}
    return found


def test_no_tunable_is_copied_at_definition_time():
    names = {tunable.name for tunable in tunables.TUNABLES}
    offenders = []
    for path in SRC.rglob("*.py"):
        hit = names & _bound_names(ast.parse(path.read_text(encoding="utf-8")))
        offenders += [f"{path.relative_to(SRC)}: {name}" for name in sorted(hit)]
    assert offenders == []


def test_apply_sets_the_values_clamped_and_the_defaults_for_the_rest():
    try:
        changed = tunables.apply({"power_on.QUIET_S": 99, "noisy_ports.WINDOW_S": 12.6, "nope.X": 1})
        assert changed == {"power_on.QUIET_S": 20.0, "noisy_ports.WINDOW_S": 13}
        assert noisy_ports.NoiseMeter().window == 13  # read when a meter is made
        assert software_start.SoftwareStartWatch().delays == (15.0, 45.0)
        tunables.apply({"software_start.FIRST_RESEND_S": 5})
        assert software_start.SoftwareStartWatch().delays == (5.0, 45.0)
        from djmidi import power_on

        assert power_on.QUIET_S == 3.0  # back to its default
    finally:
        tunables.apply({})


def test_preferences_keep_only_what_differs_from_the_default(tmp_path):
    path = tmp_path / "prefs.json"
    prefs = PluginPreferences(tunables=tunables.only_changed({"power_on.QUIET_S": 3.0, "set_insights.GAP_MIN_S": 45, "x.Y": 2}))
    prefs.save(path)
    assert PluginPreferences.load(path).tunables == {"set_insights.GAP_MIN_S": 45}
