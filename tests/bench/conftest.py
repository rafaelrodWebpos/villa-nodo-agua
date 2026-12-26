"""Nivel bench — fixtures compartidas (testing/test-plan.yaml, docs/Method/standards/testing.md).

Se ejecuta con el Python del devcontainer:
    /opt/bench-venv/bin/python -m pytest tests/bench -m journey [--firmware-dir DIR]

- El banco se lee de TESTBENCH_URL (.env, nunca versionado).
- El slot del DUT sale de `dut.slot` del plan: un solo hogar por hecho.
- Sin --firmware-dir, el firmware se pide a la CI sobre el commit bajo prueba
  (procedure de JRN-01.0); necesita `gh` autenticado (GH_TOKEN).
"""
import datetime
import json
import os
import pathlib
import re
import subprocess
import time

import pytest
from testbench_driver import TestbenchDriver

import grabado

REPO = pathlib.Path(__file__).resolve().parents[2]
PLAN = REPO / "testing" / "test-plan.yaml"
GH_REPO = "rafaelrodWebpos/villa-nodo-agua"


def pytest_addoption(parser):
    parser.addoption("--firmware-dir", default=None,
                     help="artefacto de build.yml ya descargado (coldflash/ + firmware_v*.bin)")
    parser.addoption("--ci-variant", default="bench", choices=["bench", "production", "bench-sin-receptor"],
                     help="variante que se pide a la CI si no hay --firmware-dir")
    parser.addoption("--parar-si-no-verde", action="store_true",
                     help="no empezar el test siguiente si uno sale rojo o not done (nunca a mitad de un test)")


_SESION = {}


def pytest_sessionstart(session):
    _SESION["s"] = session


def pytest_runtest_logreport(report):
    """--parar-si-no-verde: tras un rojo o un not done, pytest acaba el test en curso y no
    empieza el siguiente (nunca se corta una grabación a medias)."""
    s = _SESION.get("s")
    if s and s.config.getoption("--parar-si-no-verde") and (report.failed or report.skipped):
        s.shouldstop = f"{report.nodeid}: no verde ({report.when}); parado entre tests"


def pytest_configure(config):
    config.addinivalue_line("markers", "journey: paso del recorrido estándar (JRN-*), en orden")
    config.addinivalue_line("markers", "necesita(*capacidades): xfail antes de tocar el banco mientras "
                                       "alguna capacidad del plan siga en available: no")


def _capacidad(nombre: str):
    """(disponible, motivo) de una capacidad del plan, escrita en una línea {what: …, available: …}."""
    m = re.search(rf"^  {re.escape(nombre)}:\s*\{{(.*)\}}\s*$", PLAN.read_text(encoding="utf-8"), re.M)
    assert m, f"la capacidad {nombre} no está en el plan (o no está en una línea)"
    disp = re.search(r"available:\s*([^,}]+)", m.group(1))
    motivo = re.search(r"reason:\s*(.*)$", m.group(1))
    return (disp and disp.group(1).strip() == "yes"), (motivo.group(1).strip() if motivo else "sin motivo")


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_setup(item):
    """Marca necesita(...): mientras falte una capacidad, la prueba queda en xfail en el setup,
    antes de sus fixtures (no graba, no toca el banco ni el candado)."""
    for marca in item.iter_markers("necesita"):
        for cap in marca.args:
            ok, motivo = _capacidad(cap)
            if not ok:
                pytest.xfail(f"{cap} no disponible: {motivo}")
    falta = _paso_viejo(item)
    if falta:
        pytest.skip(f"not done: pasos físicos viejos, bloqueados hasta pasarlos a una ficha (A-41): {falta}")


def _paso_viejo(item):
    """Motivo si esta prueba pide manos con pasos viejos (testing/pruebas-fisicas/config.json); None si no."""
    cfg = json.loads((REPO / "testing/pruebas-fisicas/config.json").read_text(encoding="utf-8"))
    archivo = pathlib.Path(str(item.fspath)).relative_to(REPO).as_posix()
    nombre = getattr(item, "originalname", None) or item.name
    return next((v["falta"] for v in cfg["viejos"] if v["archivo"] == archivo and nombre in v["pruebas"]), None)


def _sin_manos(*_a, **_k):
    raise RuntimeError("los pasos físicos salen solo de una ficha con scripts/bench/candados.py (A-41)")


def _plan_scalar(section: str, key: str) -> str:
    """Lee `section.key` del plan sin depender de PyYAML (no está en el venv)."""
    text = PLAN.read_text(encoding="utf-8")
    block = re.search(rf"^{section}:\n((?:[ #].*\n|\n)+)", text, re.M)
    assert block, f"{section} no está en el plan"
    m = re.search(rf'^  {key}:\s*(?:"([^"]*)"|(\S+))', block.group(1), re.M)
    assert m, f"{section}.{key} no está en el plan"
    return m.group(1) if m.group(1) is not None else m.group(2)


def _git(*args) -> str:
    return subprocess.run(["git", "-C", str(REPO), *args], check=True,
                          capture_output=True, text=True).stdout.strip()


def _gh(*args) -> str:
    return subprocess.run(["gh", *args, "-R", GH_REPO], check=True,
                          capture_output=True, text=True).stdout.strip()


@pytest.fixture(scope="session")
def testbench():
    url = os.environ.get("TESTBENCH_URL")
    if not url:
        pytest.skip("not done: TESTBENCH_URL no definido (precondición)")
    tb = TestbenchDriver(url)
    tb.human_interaction = _sin_manos   # A-41: por si una prueba nueva los pide aquí
    grabado.envolver(tb)   # bytes exactos en /api/flash y «Wrote N bytes» revisado (2026-11-15)
    try:
        tb.info()
    except Exception as e:  # banco apagado = precondición, no fallo del firmware
        pytest.skip(f"not done: banco no alcanzable ({type(e).__name__})")
    return tb


@pytest.fixture(scope="session")
def dut_slot():
    return _plan_scalar("dut", "slot")


@pytest.fixture(scope="session")
def dut_mac():
    """MAC de la unidad del banco: DUT_MAC del entorno o de .env (nunca versionado; regla del
    propietario, 2026-12-12: ninguna MAC en el repo). El plan solo lleva el marcador."""
    mac = os.environ.get("DUT_MAC")
    env = REPO / ".env"
    if not mac and env.is_file():
        m = re.search(r"^\s*(?:export\s+)?DUT_MAC=[\"']?([0-9A-Fa-f:]{17})", env.read_text(encoding="utf-8"), re.M)
        mac = m.group(1) if m else None
    if not mac:
        pytest.skip("not done: DUT_MAC no está en el entorno ni en .env (precondición)")
    assert re.fullmatch(r"(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}", mac), "DUT_MAC con formato inválido"
    assert mac.lower() != "aa:bb:cc:dd:ee:ff", "DUT_MAC es el marcador de .env.example, no la MAC del DUT"
    return mac


@pytest.fixture(scope="session")
def boot_marker():
    return _plan_scalar("dut", "boot_marker")


@pytest.fixture(scope="session")
def bench_image_marker():
    return _plan_scalar("dut", "bench_image_marker")


@pytest.fixture(scope="session")
def commit_under_test():
    return _git("rev-parse", "HEAD")


@pytest.fixture(scope="session")
def run_dir(commit_under_test):
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    d = REPO / "test-results" / f"{stamp}-{commit_under_test[:7]}"
    d.mkdir(parents=True, exist_ok=True)
    return d


@pytest.fixture(scope="session")
def firmware(request, commit_under_test, tmp_path_factory):
    """Devuelve {dir, version, variant, ci_run}; dir contiene coldflash/flash_args."""
    given = request.config.getoption("--firmware-dir")
    if given:
        d = pathlib.Path(given).resolve()
        ci_run = os.environ.get("GITHUB_RUN_ID")
    else:
        variant = request.config.getoption("--ci-variant")
        # La CI construye lo que hay en GitHub: el commit bajo prueba tiene que estar subido.
        if _git("status", "--porcelain", "--untracked-files=no"):
            pytest.skip("not done: hay cambios sin commit; la CI no construiría lo que se prueba")
        remote = _git("ls-remote", "origin", "refs/heads/main").split()[0]
        if remote != commit_under_test:
            pytest.skip("not done: HEAD no es origin/main; sube el commit antes de pedir el build")
        # La versión lleva el commit: el log del arranque prueba qué commit corre en la placa
        ver_ci = f"0.0.0-{commit_under_test[:7]}"
        since = time.time() - 5
        _gh("workflow", "run", "build.yml", "--ref", "main",
            "-f", f"variant={variant}", "-f", f"version={ver_ci}")
        ci_run = None
        for _ in range(60):  # workflow_dispatch no devuelve el id: se busca el run nuevo
            time.sleep(3)
            runs = json.loads(_gh("run", "list", "-w", "build.yml", "-e", "workflow_dispatch",
                                  "-L", "5", "--json", "databaseId,headSha,createdAt"))
            for r in runs:
                created = datetime.datetime.fromisoformat(r["createdAt"].replace("Z", "+00:00"))
                if r["headSha"] == commit_under_test and created.timestamp() >= since:
                    ci_run = str(r["databaseId"])
                    break
            if ci_run:
                break
        assert ci_run, "la CI no creó el run del workflow_dispatch en 180 s"
        subprocess.run(["gh", "run", "watch", ci_run, "--exit-status", "-R", GH_REPO],
                       check=True, capture_output=True)
        d = tmp_path_factory.mktemp("fw")
        name = f"firmware-v{ver_ci}-{variant}" if variant != "production" else f"firmware-v{ver_ci}"
        _gh("run", "download", ci_run, "-n", name, "-D", str(d))
    bins = sorted(d.glob("firmware_v*.bin"))
    assert len(bins) == 1 and (d / "coldflash" / "flash_args").is_file(), \
        f"artefacto incompleto en {d}: {[p.name for p in d.iterdir()]}"
    version = bins[0].stem[len("firmware_v"):]
    # commit: el que la versión tiene que nombrar (None con --firmware-dir: la del tag)
    return {"dir": d, "version": version,
            "variant": next((v for v in ("bench-sin-receptor", "bench") if version.endswith("-" + v)), "production"),
            "ci_run": ci_run, "commit": None if given else commit_under_test[:7]}
