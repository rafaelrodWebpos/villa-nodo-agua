"""scripts/casa/ha_agua.py: paquete de HA de las sondas desde el archivo de la casa (D25), sin HA real."""
import copy
import pathlib
import subprocess
import sys

import yaml

RAIZ = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "scripts" / "casa"))
import casa_agua  # noqa: E402
import ha_agua  # noqa: E402

EJEMPLO = yaml.safe_load((RAIZ / "casa/casa.ejemplo.yaml").read_text(encoding="utf-8"))


def test_una_entrada_por_sonda_instalada():
    c = ha_agua.paquete(EJEMPLO)["homeassistant"]["customize"]
    instaladas = [s["n"] for s in EJEMPLO["nodo_agua"]["sondas"] if s["zona"]]
    assert list(c) == [f"binary_sensor.agua_fuga_{n}" for n in instaladas]


def test_clase_explicita_o_del_tipo():
    c = ha_agua.paquete(EJEMPLO)["homeassistant"]["customize"]
    assert c["binary_sensor.agua_fuga_2"]["zona_clase"] == "restringida"     # servicio → restringida
    assert c["binary_sensor.agua_fuga_4"]["zona_clase"] == "restringida"     # tecnico, explícita
    assert c["binary_sensor.agua_fuga_1"]["zona_tipo"] == "comun"


def test_las_entidades_son_las_de_la_vista():
    vista = (RAIZ / "ha/vistas/agua.yaml").read_text(encoding="utf-8")
    casa = copy.deepcopy(EJEMPLO)
    for s in casa["nodo_agua"]["sondas"]:
        s["zona"] = "z_coc"
    for ent in ha_agua.paquete(casa)["homeassistant"]["customize"]:
        assert ent in vista


def test_tipo_fuera_del_esquema_no_genera(tmp_path):
    casa = copy.deepcopy(EJEMPLO)
    casa["zonas"][0]["tipo"] = "cocina"
    assert any("tipo" in e for e in casa_agua.validar(casa))
    f = tmp_path / "casa.yaml"
    f.write_text(yaml.safe_dump(casa, allow_unicode=True), encoding="utf-8")
    r = subprocess.run([sys.executable, str(RAIZ / "scripts/casa/ha_agua.py"), str(f), str(tmp_path / "p.yaml")],
                       capture_output=True, text=True)
    assert r.returncode == 1 and not (tmp_path / "p.yaml").exists()


def test_cli_escribe_un_paquete_valido(tmp_path):
    salida = tmp_path / "agua_sondas.yaml"
    r = subprocess.run([sys.executable, str(RAIZ / "scripts/casa/ha_agua.py"),
                        str(RAIZ / "casa/casa.ejemplo.yaml"), str(salida)], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout
    p = yaml.safe_load(salida.read_text(encoding="utf-8"))
    assert set(p) == {"homeassistant", "template"} and len(p["homeassistant"]["customize"]) == 4


def test_ningun_paquete_del_repo_nombra_una_zona_del_ejemplo():
    nombres = [z["nombre"] for z in EJEMPLO["zonas"]]
    for f in (RAIZ / "ha/paquetes").glob("*.yaml"):
        txt = f.read_text(encoding="utf-8")
        for n in nombres:
            assert f"'{n}'" not in txt and f'"{n}"' not in txt, (f.name, n)
