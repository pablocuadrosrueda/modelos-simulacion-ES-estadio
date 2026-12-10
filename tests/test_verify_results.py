"""Detecta tablas incoherentes sin volver a simular toda la campaña."""

import ast
import hashlib
import importlib.util
import json
import shutil
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def verifier(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    spec = importlib.util.spec_from_file_location(
        "verify_results", ROOT / "scripts/verify_results.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def campaign(verifier, tmp_path):
    for name in [f"{table}.csv" for table in verifier.FILES] + [
        "manifest.json",
        verifier.CODE_DIGESTS,
    ]:
        shutil.copyfile(ROOT / "results/final" / name, tmp_path / name)
    return tmp_path


def test_final_campaign_verifies_and_inputs_are_unchanged(verifier, campaign):
    before = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in campaign.iterdir()}
    result = verifier.verify(campaign)
    assert result["replicas"] == 2965 and result["scenarios"] == 19
    assert result["replays"] == []
    assert result["inputs"] == before
    assert before == {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in campaign.iterdir()
    }
    output = campaign / "informe.md"
    assert verifier.main(["--data", str(campaign), "--output", str(output)]) == 0
    report = output.read_text(encoding="utf-8")
    assert "No ejecutada" in report
    assert "Evidencia existente y límites" in report


@pytest.mark.parametrize(
    ("table", "column", "value", "message"),
    [
        ("audit", "n_exited", 0, "conservación ordinaria"),
        ("audit", "stop_time_min", 110, "reloj de salida"),
        ("zones", "share_pct", 101, "porcentajes de zona"),
        ("summary", "wait_mean_min_mean", 999, "summary: valores distintos"),
        ("comparisons", "wait_mean_min_mean", 999, "comparisons: valores distintos"),
        ("precision", "relative_halfwidth_pct", 0, "Precisión: relative"),
        ("kpis", "late_pct", 101, "Rango inválido"),
        ("kpis", "exit_time_min", float("nan"), "falta P5"),
    ],
)
def test_rejects_corruption(verifier, campaign, table, column, value, message):
    path = campaign / f"{table}.csv"
    frame = pd.read_csv(path)
    # Comparisons no contiene una fila de X0; las otras tablas sí.
    index = frame.index[frame.scenario.eq("X0_base")][0] if table != "comparisons" else 0
    frame.loc[index, column] = value
    frame.to_csv(path, index=False)
    with pytest.raises(ValueError, match=message):
        verifier.verify(campaign)


def test_rejects_duplicate_cohorts(verifier, campaign):
    path = campaign / "groups.csv"
    frame = pd.read_csv(path)
    frame.iloc[0] = frame.iloc[1]
    frame.to_csv(path, index=False)
    with pytest.raises(ValueError, match="Colectivos P4: identificadores duplicados"):
        verifier.verify(campaign)


def test_reordering_rows_does_not_change_pairing(verifier, campaign):
    for name in verifier.FILES:
        path = campaign / f"{name}.csv"
        frame = pd.read_csv(path)
        frame.iloc[::-1].to_csv(path, index=False)
    assert verifier.verify(campaign)["replicas"] == 2965


def test_bad_replay_is_rejected_instead_of_reporting_success(verifier, campaign, monkeypatch):
    from sanmames.entities import SPECTATOR_COLUMNS

    monkeypatch.setattr(
        verifier, "run_replica", lambda cfg, seed: pd.DataFrame(columns=SPECTATOR_COLUMNS)
    )
    with pytest.raises(ValueError, match="identidades del runner"):
        verifier.verify(campaign, replay=True)


def test_failure_preserves_previous_report(verifier, campaign):
    (campaign / "manifest.json").write_text('{"completed":false}', encoding="utf-8")
    output = campaign / "informe.md"
    output.write_text("Informe anterior", encoding="utf-8")
    with pytest.raises(SystemExit) as exc:
        verifier.main(["--data", str(campaign), "--output", str(output)])
    assert exc.value.code == 2
    assert output.read_text(encoding="utf-8") == "Informe anterior"


def test_model_digest_ignores_crlf_but_detects_code_changes(verifier, tmp_path):
    source = tmp_path / "source.py"
    source.write_bytes(b"x = 1\ny = 2\n")
    expected = verifier.model_digest(source)
    source.write_bytes(b"x = 1\r\ny = 2\r\n")
    assert verifier.model_digest(source) == expected
    source.write_bytes(b"x = 3\r\ny = 2\r\n")
    assert verifier.model_digest(source) != expected


@pytest.fixture
def model_copy(verifier, monkeypatch, tmp_path):
    """Copia de src/ con la que el verificador compara huellas, sin tocar el repo."""
    root = tmp_path / "repo"
    shutil.copytree(ROOT / "src", root / "src", ignore=shutil.ignore_patterns("__pycache__"))
    monkeypatch.setattr(verifier, "ROOT", root)
    monkeypatch.setattr(
        verifier, "run_replica", lambda cfg, seed: pd.DataFrame(columns=verifier.SPECTATOR_COLUMNS)
    )
    return root / "src/sanmames"


def test_capacity_is_analysis_only_and_not_imported_by_the_model(verifier):
    """Justifica ANALYSIS_ONLY: ningún otro módulo de src/ importa capacity."""
    for path in (ROOT / "src/sanmames").glob("*.py"):
        if path.name == "capacity.py":
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.ImportFrom):
                names = [node.module or ""] + [a.name for a in node.names]
            elif isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            else:
                continue
            assert not any(n.split(".")[-1] == "capacity" for n in names), path
    manifest = json.loads((ROOT / "results/final/manifest.json").read_text(encoding="utf-8"))
    assert set(verifier.ANALYSIS_ONLY) <= set(manifest["source_sha256"])


def test_changing_capacity_does_not_block_replay(verifier, campaign, model_copy):
    with (model_copy / "capacity.py").open("a", encoding="utf-8") as f:
        f.write("\n\ndef nueva_funcion_de_analisis():\n    return 1\n")
    # Pasa la comprobación de huellas y llega a la réplica (falseada a propósito).
    with pytest.raises(ValueError, match="identidades del runner"):
        verifier.verify(campaign, replay=True)


def test_changing_runner_code_still_blocks_replay(verifier, campaign, model_copy):
    with (model_copy / "runner.py").open("a", encoding="utf-8") as f:
        f.write("\nCAMBIO_EN_EL_MODELO = 1\n")
    with pytest.raises(ValueError, match="Modelo distinto del cálculo original: .*runner.py"):
        verifier.verify(campaign, replay=True)


def test_comment_and_docstring_changes_pass_replay_hash(verifier, campaign, model_copy):
    path = model_copy / "runner.py"
    text = path.read_text(encoding="utf-8")
    path.write_text('"""Docstring nuevo."""\n# comentario nuevo\n' + text.split('"""', 2)[2])
    # Pasa la comprobación de huellas y llega a la réplica (falseada a propósito).
    with pytest.raises(ValueError, match="identidades del runner"):
        verifier.verify(campaign, replay=True)


def test_without_code_digests_any_byte_change_blocks_replay(verifier, campaign, model_copy):
    (campaign / verifier.CODE_DIGESTS).unlink()
    with (model_copy / "runner.py").open("a", encoding="utf-8") as f:
        f.write("\n# cambio en un comentario\n")
    with pytest.raises(ValueError, match="Modelo distinto del cálculo original: src/"):
        verifier.verify(campaign, replay=True)


def test_code_digests_match_manifest(verifier):
    final = ROOT / "results/final"
    manifest = json.loads((final / "manifest.json").read_text(encoding="utf-8"))
    digests = json.loads((final / verifier.CODE_DIGESTS).read_text(encoding="utf-8"))
    modules = {
        name
        for name in manifest["source_sha256"]
        if name.startswith("src/") and name not in verifier.ANALYSIS_ONLY
    }
    assert set(digests) - {"note"} == modules
    for name in modules:
        assert digests[name]["sha256"] == manifest["source_sha256"][name]
        assert verifier.code_digest(ROOT / name) == digests[name]["code_sha256"], name


@pytest.mark.parametrize(
    ("module", "message"),
    [
        ("src/sanmames/capacity.py", "identidades del runner"),
        ("src/sanmames/runner.py", "Modelo distinto"),
    ],
)
def test_replay_hash_excludes_only_analytical_capacity(
    verifier, campaign, monkeypatch, module, message
):
    from sanmames.entities import SPECTATOR_COLUMNS

    path = campaign / "manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    manifest["source_sha256"][module] = "0" * 64
    path.write_text(json.dumps(manifest), encoding="utf-8")
    monkeypatch.setattr(
        verifier, "run_replica", lambda cfg, seed: pd.DataFrame(columns=SPECTATOR_COLUMNS)
    )
    with pytest.raises(ValueError, match=message):
        verifier.verify(campaign, replay=True)


def test_code_digest_ignores_comments_docstrings_and_crlf(verifier, tmp_path):
    base, other = tmp_path / "base.py", tmp_path / "other.py"
    base.write_text('"""Doc."""\nX = 1\n\n\ndef f():\n    """Doc."""\n    return X\n')
    other.write_bytes(
        b'"""Otro doc."""\r\n# comentario\r\nX = 1  # otro\r\n"""Atributo."""\r\n\r\n\r\n'
        b'def f():\r\n    """Otro."""\r\n    return X\r\n'
    )
    assert verifier.code_digest(base) == verifier.code_digest(other)
    other.write_text('"""Doc."""\nX = 2\n\n\ndef f():\n    """Doc."""\n    return X\n')
    assert verifier.code_digest(base) != verifier.code_digest(other)


def test_code_digest_is_the_same_in_every_python_version(verifier, tmp_path):
    """Valor fijo, comprobado en Python 3.11 y 3.13: no depende de ``ast.dump``."""
    path = tmp_path / "snippet.py"
    path.write_text(
        "class A:\n    x: int = 1\n\n\nasync def f(a, *args, b=2, **kw):\n    try:\n"
        "        return [a + b for _ in range(3)] if a else None\n    finally:\n        pass\n"
    )
    expected = "446141ed0dee52fa3e1f965273a7c4d854c7295f58b4e5a86333535b457ab2bf"
    assert verifier.code_digest(path) == expected
