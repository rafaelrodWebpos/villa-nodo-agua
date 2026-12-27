"""El proceso del hub contra un mosquitto real y desechable (no corre en la CI).

Se ejecuta donde haya `mosquitto`, `mosquitto_pub`, `mosquitto_sub`, paho-mqtt y PyYAML, por ejemplo en un contenedor sin red:
    python3 tests/host/probar_hub_broker.py
Tarda unos cuatro minutos.
"""
import json
import os
import pathlib
import socket
import subprocess
import sys
import tempfile
import threading
import time

RAIZ = pathlib.Path(__file__).resolve().parents[2]
PUERTO = "18830"
B = "sitio/zona/agua-0001"


def pub(tema, dato, retener):
    subprocess.run(["mosquitto_pub", "-p", PUERTO, "-q", "1", "-t", f"{B}/{tema}", "-m", json.dumps(dato)]
                   + (["-r"] if retener else []), check=True)


def frase(espera=2):
    """El `hub/frase` retenido del broker, o None."""
    r = subprocess.run(["mosquitto_sub", "-p", PUERTO, "-t", f"{B}/hub/frase", "-C", "1", "-W", str(espera)],
                       capture_output=True, text=True)
    return json.loads(r.stdout) if r.stdout.strip() else None


def retenido(tema, espera=2):
    r = subprocess.run(["mosquitto_sub", "-p", PUERTO, "-t", f"{B}/{tema}", "-C", "1", "-W", str(espera)],
                       capture_output=True, text=True)
    return json.loads(r.stdout) if r.stdout.strip() else None


def hasta(condicion, segundos):
    fin = time.monotonic() + segundos
    while time.monotonic() < fin:
        f = frase(1)
        if f is not None and condicion(f):
            return f
        time.sleep(0.5)
    raise AssertionError(f"no llegó en {segundos} s; retenido: {frase(1)}")


def main():
    d = pathlib.Path(tempfile.mkdtemp())
    (d / "m.conf").write_text(f"listener {PUERTO} 127.0.0.1\nallow_anonymous true\nlog_type error\n")
    avisos = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
    avisos.bind(str(d / "systemd"))
    textos = []
    threading.Thread(target=lambda: [textos.append(avisos.recv(100)) for _ in iter(int, 1)], daemon=True).start()
    entorno = {**os.environ, "HUB_MQTT_PUERTO": PUERTO, "NOTIFY_SOCKET": str(d / "systemd"),
               "HUB_ESTADO": str(d / "estado.json")}
    procesos = []

    def arrancar(args):
        p = subprocess.Popen(args, env=entorno)
        procesos.append(p)
        time.sleep(1)
        return p

    broker = ["mosquitto", "-c", str(d / "m.conf")]
    hub = [sys.executable, str(RAIZ / "diagnostico" / "hub_frases.py")]
    try:
        m = arrancar(broker)
        pub("config/state", {"casa_cerrada": True}, True)
        pub("valvula/state", {"estado": "cerrada", "cerrada_por": "sondas", "bloqueo_fuga": False}, True)
        h = arrancar(hub)
        time.sleep(13)
        pub("evento", {"tipo": "falla_vref"}, False)
        uno = hasta(lambda f: f["id"] == 3, 30)
        print("1. frase 3 publicada y retenida: bien")

        h.terminate()
        assert h.wait(10) == 0
        h = arrancar(hub)
        time.sleep(15)
        assert frase()["episodio"] == uno["episodio"], frase()
        print("2. reinicio del hub: no repite ni borra la frase: bien")

        h.kill()                                     # sin despedirse: la sesión persistente guarda el evento
        h.wait(10)
        pub("evento", {"tipo": "falla_adc", "ads": "0x4A"}, False)
        h = arrancar(hub)
        hasta(lambda f: f["activas"]["adc"], 40)          # con la referencia caída sigue la 3 (P48)
        print("3. evento publicado con el hub caído: llega al volver: bien")

        ultima = frase()
        m.terminate()
        m.wait(10)
        time.sleep(3)
        arrancar(broker)                             # sin persistencia: el broker perdió los retenidos
        assert hasta(lambda f: True, 45)["episodio"] >= ultima["episodio"]
        print("4. broker reiniciado sin retenidos: el hub vuelve a publicar: bien")

        antes = frase()
        for p in procesos:                           # corte de luz: caen juntos y el broker vuelve vacío
            p.kill()
            p.wait(10)
        m = arrancar(broker)
        h = arrancar(hub)
        time.sleep(40)
        ahora_ = frase()
        assert (ahora_["id"], ahora_["episodio"]) == (antes["id"], antes["episodio"]), (antes, ahora_)
        print("5. corte de luz con el broker vacío: ni fin falso ni aviso nuevo: bien")

        aviso = {"aviso": "nivel_atascado", "episodio": 1_700_000_000_000, "t": 1_700_000_000, "evidencia": {}}
        h.terminate()
        assert h.wait(10) == 0
        pub("hub/aviso/nivel_atascado", aviso, True)
        h = arrancar(hub)
        time.sleep(15)
        vivo = retenido("hub/vivo")
        assert abs(vivo["t"] - time.time()) < 60 and vivo["disco"] == "ok", vivo
        assert vivo["reglas"] == {"nivel_atascado": "ok", "nivel_deriva": "apagada", "nivel_baja_sin_causa": "apagada",
                                  "consumo_nocturno": "apagada"}, vivo
        m.kill()                                     # vuelve sin retenidos: no guarda nada en disco
        m.wait(10)
        arrancar(broker)
        time.sleep(45)
        assert retenido("hub/aviso/nivel_atascado") == aviso
        time.sleep(35)
        assert retenido("hub/vivo")["t"] > vivo["t"]
        print("5b. latido con las reglas, y el broker vacío recupera el aviso con el mismo episodio: bien")

        texto = b"\n".join(textos)
        assert b"READY=1" in texto and texto.count(b"WATCHDOG=1") > 30, texto[:200]
        print("6. avisa a systemd (READY y WATCHDOG): bien")
    finally:
        for p in procesos:
            if p.poll() is None:
                p.terminate()


if __name__ == "__main__":
    main()
