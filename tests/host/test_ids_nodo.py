"""Pruebas de host de scripts/ci/ids_nodo.py, con negativos y un repo git temporal."""
import pathlib, subprocess, sys, tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "scripts" / "ci"))
import ids_nodo  # noqa: E402

fallos = 0


def espera(cond, msg):
    global fallos
    print(("ok   " if cond else "FALLA"), msg)
    fallos += 0 if cond else 1


r = ids_nodo.ids_reales
A = "agua" + "-"   # armado aquí para que este archivo no traiga IDs que el escáner marque
espera(r("sitio1/zona1/" + A + "12ab3f/status") == [A + "12ab3f"], "detecta un ID real en un tópico")
espera(r("clima" + "-ABCDEF y sauna" + "-0a0b0c") == ["clima" + "-ABCDEF", "sauna" + "-0a0b0c"], "otros nodos y mayúsculas")
espera(r("agua-ddeeff agua-000bf0 agua-a1b2c3 agua-xxxxxx") == [], "los marcadores no cuentan")
espera(r("fw 0.0.0-2daa51a-bench") == [], "un SHA de 7 no es un ID")
espera(r(A + "12ab3f7") == [] and r("x" + A + "12ab3f") == [], "no corta palabras más largas")
espera(r("nodo-" + A + "12ab3f") == [A + "12ab3f"], "el ID dentro de un nombre más largo sí cuenta")

with tempfile.TemporaryDirectory() as d:
    g = lambda *a: subprocess.run(["git", "-C", d, *a], check=True, capture_output=True)
    g("init", "-q"); g("config", "user.email", "ci@example.com"); g("config", "user.name", "ci")
    p = pathlib.Path(d)
    (p / "a.txt").write_text("viejo " + A + "12ab3f\n"); g("add", "a.txt"); g("commit", "-qm", "base")
    base = subprocess.run(["git", "-C", d, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    espera(ids_nodo.main([d]) == 0, "árbol con IDs viejos: avisa sin fallar")
    (p / "b.txt").write_text("marcador agua-xxxxxx\n"); g("add", "b.txt"); g("commit", "-qm", "limpio")
    espera(ids_nodo.main(["--diff", base, d]) == 0, "PR sin IDs nuevos: pasa (el viejo no cuenta)")
    (p / "c.txt").write_text("nuevo " + A + "34cd5e\n"); g("add", "c.txt"); g("commit", "-qm", "sucio")
    espera(ids_nodo.main(["--diff", base, d]) == 1, "PR que agrega un ID real: falla")

print("fallos:", fallos)
sys.exit(1 if fallos else 0)
