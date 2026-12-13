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
    espera(ids_nodo.main([d]) == 1, "árbol con un ID real: falla (cubre la evidencia directa a main)")
    (p / "b.txt").write_text("marcador agua-xxxxxx\n"); g("add", "b.txt"); g("commit", "-qm", "limpio")
    espera(ids_nodo.main(["--diff", base, d]) == 0, "PR sin IDs nuevos: pasa (el viejo no cuenta)")
    (p / "c.txt").write_text("nuevo " + A + "34cd5e\n"); g("add", "c.txt"); g("commit", "-qm", "sucio")
    espera(ids_nodo.main(["--diff", base, d]) == 1, "PR que agrega un ID real: falla")

    espera(ids_nodo.main(["--redactar", str(p / "a.txt"), str(p / "c.txt")]) == 0 and ids_nodo.main([d]) == 0,
           "tras --redactar, el árbol pasa")
    espera((p / "a.txt").read_text() == "viejo agua-xxxxxx\n", "--redactar deja «agua-xxxxxx»")
    (p / "n.log").write_bytes(b"\x00\xff boot: " + A.encode() + b"12ab3f\n")
    ids_nodo.main(["--redactar", str(p / "n.log")])
    espera((p / "n.log").read_bytes() == b"\x00\xff boot: agua-xxxxxx\n", "log con NUL y bytes no UTF-8: se redacta sin dañar el resto")

d_ = ids_nodo.redactar
espera(d_("t " + A + "12ab3f/status y " + A + "ddeeff") == "t agua-xxxxxx/status y agua-ddeeff",
       "redactar(): el real se tapa, el marcador se queda")
espera(d_("clima" + "-0A1B2C fw 0.0.0-2daa51a") == "clima-xxxxxx fw 0.0.0-2daa51a", "otros nodos y mayúsculas; un SHA no se toca")
espera(d_(A + "12ab3f7") == A + "12ab3f7", "no corta palabras más largas")

U = "agua" + "_"   # entity_id de HA
espera(r('"unique_id":"' + A + '12ab3f_presion"') == [A + "12ab3f"], "unique_id de HA <id>_<sensor>: detectado")
espera(d_('"unique_id":"' + A + '12ab3f_presion"') == '"unique_id":"agua-xxxxxx_presion"', "unique_id de HA: tapado, el sensor se queda")
espera(r("sensor." + U + "12ab3f_presion") == [U + "12ab3f"], "entity_id de HA (agua_<id>_<sensor>): detectado")
espera(d_("sensor." + U + "12ab3f_presion") == "sensor.agua_xxxxxx_presion", "entity_id de HA: tapado con su «_»")
espera(r("sensor." + U + "ddeeff_presion") == [] and r(U + "12ab3f7") == [], "entity_id: marcador y palabra larga no cuentan")

print("fallos:", fallos)
sys.exit(1 if fallos else 0)
