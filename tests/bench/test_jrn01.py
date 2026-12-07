"""JRN-01 — el recorrido ordinario (testing/test-plan.yaml → tests).

Workflow: los pasos se ejecutan en orden y cada uno parte del estado que deja
el anterior. El fichero es el orden; pytest los recorre de arriba abajo, y un
paso cuyo anterior no pasó queda en not done (skip), nunca en failed.
"""
import pathlib
import re
import threading
import time

import pytest

from benchlib import (_after_last_reset, _boot_capture, _boot_ids, _lines,
                      _nvs_partition, _parse_flash_args, case, ultimo_arranque)

pytestmark = pytest.mark.journey


# --------------------------------------------------------------------------
# JRN-01.0 · clima:C-HW-02
# --------------------------------------------------------------------------
def test_jrn_01_0_flash_ci_image(testbench, dut_slot, firmware, boot_marker,
                                 bench_image_marker, commit_under_test, run_dir, tmp_path):
    """JRN-01.0 · C-HW-02 — la imagen de la CI arranca en el slot del DUT con la NVS borrada; el marcador de banco, según la variante."""
    tb = testbench
    with case(tb, "JRN-01.0", "Grabar la imagen de la CI", run_dir) as c:
        c.note(f"- commit bajo prueba: `{commit_under_test}`",
               f"- imagen: `{firmware['version']}` (variante {firmware['variant']}, run CI {firmware['ci_run']})",
               f"- slot: {dut_slot}", "")
        # Precondiciones
        c.step("Precondiciones: slot presente")
        slot = tb.get_slot(dut_slot)
        if not slot.get("present"):
            pytest.skip(f"not done: {dut_slot} no presente (state {slot.get('state')})")

        # Ejecución: flasheo con los offsets de flash_args + NVS en blanco (P-NVS-ERASE)
        images = _parse_flash_args(firmware["dir"] / "coldflash")
        nvs_off, nvs_size = _nvs_partition()
        assert nvs_off not in images, "flash_args ya escribe en la NVS"
        blank = tmp_path / "nvs_blank.bin"
        blank.write_bytes(b"\xff" * nvs_size)
        images[nvs_off] = str(blank)
        c.note("", "## Flasheo", "", *[f"- `{o}` {pathlib.Path(p).name}"
               for o, p in sorted(images.items(), key=lambda kv: int(kv[0], 16))], "")
        c.step(f"Grabando {len(images)} imágenes en {dut_slot} (NVS en blanco)")
        res = tb.flash(dut_slot, images, chip="esp32s3")
        escritos = [ln.strip() for ln in (res.get("output") or "").splitlines() if ln.strip().startswith("Wrote ")]
        c.note(f"- respuesta: ok={res.get('ok')} returncode={res.get('returncode')}",
               *[f"- {ln}" for ln in escritos], "")
        # grabado.envolver (fixture testbench): «Wrote N bytes» = lo enviado, por offset
        assert "grabado inexacto" not in str(res.get("error", "")), res.get("error")
        assert res.get("ok") and res.get("returncode", 0) == 0, f"flash falló: {res.get('error') or res}"

        # Ejecución: captura del arranque (P-BOOT-CAPTURE)
        c.step(f"Reset y captura del arranque: {bench_image_marker}, {boot_marker}")
        lines = _boot_capture(tb, dut_slot, boot_marker)
        c.note("", "## Arranque", "")
        c.save_log("boot", lines)

        # Resultado
        boot = _after_last_reset(lines)
        assert boot, "la captura no contiene ninguna línea rst: (el reset no se vio)"
        # El bootloader rechaza una imagen alterada al grabarla (piloto, release v0.0.1, 2026-11-15)
        rechazo = next((ln.strip() for ln in boot if "Image hash failed" in ln or "No bootable app partitions" in ln), None)
        assert rechazo is None, (f"el bootloader rechaza la imagen grabada («{rechazo}»): la imagen enviada "
                                 "es válida (CI), así que se alteró al grabarla; revisar /api/flash del banco")
        has_marker = any(bench_image_marker in ln for ln in boot)
        has_init = any(boot_marker in ln for ln in boot)
        ver = next((ln for ln in boot if re.search(r"nodo_agua \S+", ln)), "")
        c.note(f"- tras el último `rst:` ({len(boot)} líneas):",
               f"- `{bench_image_marker}`: {'sí' if has_marker else 'NO'}",
               f"- `{boot_marker}`: {'sí' if has_init else 'NO'}",
               f"- versión en el log: `{ver.strip()}`")
        if firmware["variant"] == "bench":
            assert has_marker, f"{bench_image_marker} no aparece en el arranque de la imagen de banco"
        else:  # verify: imagen de producción del tag (release_verify en el plan)
            assert not has_marker, f"{bench_image_marker} aparece en la imagen de producción (C-LOG-01)"
        assert has_init, f"«{boot_marker}» no aparece en el arranque"
        assert firmware["version"] in ver, f"el log no muestra la versión {firmware['version']}"
        if firmware["commit"]:   # build de la CI pedido por el test: la versión nombra el commit
            c.note(f"- commit en la versión del arranque: `{firmware['commit']}`")
            assert f"-{firmware['commit']}" in ver, f"la placa no corre el commit {firmware['commit']}: «{ver.strip()}»"
        mk = bench_image_marker if firmware["variant"] == "bench" else f"sin {bench_image_marker}"
        c.passed(f"{firmware['version']} arranca: {mk} + {boot_marker}")


# --------------------------------------------------------------------------
# JRN-01.1 · clima:T02, clima:FR-POR-01, FR-ID-01
# --------------------------------------------------------------------------
PORTAL_LIMIT_S = 10          # T02 / FR-POR-01 (D21)
ID_RESETS = 3                # FR-ID-01 (bench): 3 reinicios


def test_jrn_01_1_portal_without_config(testbench, dut_slot, dut_mac, run_dir):
    """JRN-01.1 — sin configuración: ARRANQUE -> PORTAL y AP abierto agua-xxxxxx en ≤ 10 s; id estable en 3 reinicios."""
    tb = testbench
    expected_id = "agua-" + dut_mac.replace(":", "").lower()[-6:]
    with case(tb, "JRN-01.1", "Portal sin configuración", run_dir, requires="JRN-01.0") as c:
        c.note(f"- slot: {dut_slot}; id esperado (FR-ID-01, MAC de dut.identity): `{expected_id}`", "")
        # Precondiciones: la NVS la dejó en blanco JRN-01.0; la radio del banco, libre para escanear
        c.step("Precondiciones: AP del banco apagado (el escaneo comparte la radio)")
        assert not tb.ap_status().get("active"), \
            "el AP del banco está activo: el escaneo no puede correr (no se apaga aquí: no es nuestro)"

        # Ejecución 1: reset y escaneo en paralelo hasta ver el SSID del nodo
        c.step(f"Reset y escaneo hasta ver {expected_id} (≤ {PORTAL_LIMIT_S} s)")
        reset_out = {}
        t0 = time.time()
        rt = threading.Thread(target=lambda: reset_out.update(tb.serial_reset(dut_slot)))
        rt.start()
        # Un escaneo lanzado a la vez que el reset barre el canal antes de que
        # exista el AP (el DUT lo levanta ~0,6 s tras su rst:). Esperar al
        # buffer del banco tampoco sirve: va segundos por detrás. Se escanea
        # desde t0 + 1 s; el tiempo se mide desde t0 (cota superior).
        time.sleep(1.0)
        found, scans = None, []
        while time.time() - t0 < PORTAL_LIMIT_S + 10:
            nets = tb.scan().get("networks") or []
            t_scan = time.time() - t0
            mine = [n for n in nets if n.get("ssid") == expected_id]
            others = [n for n in nets if str(n.get("ssid", "")).startswith("agua-") and n.get("ssid") != expected_id]
            scans.append((round(t_scan, 1), [(n["ssid"], n["auth"]) for n in mine + others]))
            if mine:
                found = (t_scan, mine[0])
                break
        rt.join(30)
        c.note("", "## Escaneos (solo SSID agua-*)", "", *[f"- t={t} s: {v or 'ninguno'}" for t, v in scans], "")

        # Ejecución 2: log del arranque (respuesta del reset + buffer del slot desde t0)
        buf = tb.serial_output(dut_slot, lines=300, since=t0)
        lines = _lines(reset_out) + ["--- buffer del slot ---"] + _lines(buf)
        c.save_log("boot", lines)
        boot = _after_last_reset(_lines(reset_out)) + _lines(buf)

        # Resultado 1 — T02 y FR-POR-01
        assert found, f"{expected_id} no apareció en {len(scans)} escaneos ({PORTAL_LIMIT_S + 10} s)"
        t_found, net = found
        c.note(f"- `{expected_id}` visto a los {t_found:.1f} s (cota superior desde la petición de reset), auth {net['auth']}")
        assert net["auth"] == "OPEN", f"el AP del portal tiene seguridad {net['auth']} (FR-POR-01: abierto)"
        assert t_found <= PORTAL_LIMIT_S, f"SSID a los {t_found:.1f} s > {PORTAL_LIMIT_S} s (T02/FR-POR-01)"
        con_ln = next((ln for ln in boot if "con: ARRANQUE -> PORTAL (fin_arranque)" in ln), None)
        boot_ln = next((ln for ln in boot if re.search(r"boot: \S+ fw=", ln)), None)
        assert con_ln, "falta «con: ARRANQUE -> PORTAL (fin_arranque)» en el log (T02, E0)"
        assert boot_ln, "falta la línea boot: (E1)"
        # T02: el límite se mide desde la línea boot: (FSD §6.6), en el reloj del DUT («I (<ms>)»)
        ms = lambda ln: int(re.match(r"\w \((\d+)\)", ln).group(1))
        t02_ms = ms(con_ln) - ms(boot_ln)
        c.note(f"- T02 en el reloj del DUT: boot: → con: en {t02_ms} ms (límite {PORTAL_LIMIT_S * 1000} ms)")
        assert 0 <= t02_ms <= PORTAL_LIMIT_S * 1000, f"T02 en {t02_ms} ms > {PORTAL_LIMIT_S} s"
        assert not any("wifi: intento" in ln for ln in boot), "T02 prohíbe intentar el STA: hay «wifi: intento»"
        ids = _boot_ids(boot)[:1]   # respuesta del reset y buffer se solapan: un arranque, un id
        assert ids and ids[0] == expected_id, f"boot: muestra {ids[:1]} en lugar de {expected_id} (FR-ID-01)"

        # Ejecución 3 — FR-ID-01 (bench): el id no cambia en 3 reinicios
        for i in range(2, ID_RESETS + 1):
            c.step(f"FR-ID-01: reinicio {i} de {ID_RESETS}")
            lines_i = _boot_capture(tb, dut_slot, "con: ARRANQUE -> PORTAL")
            c.save_log(f"boot{i}", lines_i)
            ids += _boot_ids(_after_last_reset(lines_i))[:1]
        c.note(f"- ids en {ID_RESETS} arranques: {ids}")
        assert len(ids) == ID_RESETS and set(ids) == {expected_id}, f"id inestable o ausente: {ids} (FR-ID-01)"
        c.passed(f"PORTAL en {t_found:.1f} s, {expected_id} abierto, id estable en {ID_RESETS} arranques")


# --------------------------------------------------------------------------
# JRN-01.2 · clima:T04, clima:T05, clima:FR-POR-06; tras el reinicio, T01 y la línea de T08
# --------------------------------------------------------------------------
REINICIO_LIMIT_S = 5          # T05 / FR-POR-06: desde con: VALIDANDO -> ARRANQUE (wifi_up)
UNION_LIMIT_S = 30            # T08 tras el reinicio (margen de observación del piloto, JRN-01.3)
AP_PRUEBA = {}                # SSID y clave del AP desechable que el DUT guardó en JRN-01.2 (solo en memoria)
BROKER_BANCO = "192.168.4.1"  # broker mosquitto del banco visto desde su AP (bench-mqtt-broker); sin autenticación


def test_jrn_01_2_provision(testbench, dut_slot, dut_mac, run_dir):
    """JRN-01.2 — el banco aprovisiona por el portal con su AP desechable: T04, T05, el reinicio en ≤ 5 s,
    y tras el reinicio el nodo se une al AP del banco (con: CONECTANDO_WIFI -> CONECTANDO_BROKER), sin broker."""
    from urllib.parse import urlencode
    from benchlib import credenciales_desechables, esperar_lineas, primera, redactar, unirse_al_portal
    tb = testbench
    ap_ssid, ap_clave = credenciales_desechables()
    AP_PRUEBA.update(ssid=ap_ssid, clave=ap_clave)   # JRN-01.3 levanta este mismo AP
    secretos = [(ap_clave, "<clave-de-prueba>"), (ap_ssid, "<ssid-de-prueba>")]
    ssid = "agua-" + dut_mac.replace(":", "").lower()[-6:]
    with case(tb, "JRN-01.2", "Aprovisionar por el portal", run_dir, requires="JRN-01.1") as c:
        c.secretos = secretos
        c.note("- AP desechable del banco con SSID y clave aleatorios de esta ejecución (redactados en la evidencia)",
               f"- broker `{BROKER_BANCO}:1883` (el del banco en la red de su AP, JRN-01.3), sitio `sitio1`, zona `zona1` (ficticios, NFR-SEC-01)", "")
        c.step("Precondiciones: AP y broker del banco apagados; el DUT sigue en PORTAL (JRN-01.1)")
        assert not tb.ap_status().get("active"), "el AP del banco está activo: no es nuestro, no se toca"
        assert not tb.mqtt_status().get("running"), "el broker del banco está activo: T11 no debe ocurrir en este paso"
        form = {"wifi_ssid": ap_ssid, "wifi_pass": ap_clave, "mqtt_host": BROKER_BANCO, "mqtt_port": "1883",
                "mqtt_user": "", "mqtt_pass": "", "sitio": "sitio1", "zona": "zona1"}
        t_envio = time.time()
        joined, ap_on = False, False
        try:
            unirse_al_portal(tb, ssid, c)
            joined = True
            c.step("POST / con los datos del AP desechable")
            r = tb.http_request("POST", "http://192.168.4.1/", headers={"Content-Type": "application/x-www-form-urlencoded"},
                                body=urlencode(form).encode(), timeout=10)
            probando = 'id="estado-probando"' in r.text
            c.note(f"- respuesta al envío: HTTP {r.status_code}, probando={probando}")
            assert r.status_code == 200 and probando, "el envío válido no responde «Probando la conexión…»"
            # Un solo radio: el banco no espera el resultado del portal, deja el AP del DUT y levanta el suyo
            tb.sta_leave(); joined = False
            c.step("El banco levanta su AP desechable (canal 1); el DUT debe unirse, guardar y reiniciar")
            tb.ap_start(ap_ssid, ap_clave, channel=1); ap_on = True
            vistas = esperar_lineas(tb, dut_slot, t_envio, ["con: VALIDANDO -> ARRANQUE (wifi_up)"], timeout=40)
            # El reinicio llega 4 s después de T05 (H-41): se espera un rst:/boot: posterior a T05,
            # no cualquier boot: (el del arranque anterior ya está en el buffer)
            t05_ = primera(vistas, "con: VALIDANDO -> ARRANQUE (wifi_up)")
            fin = time.time() + REINICIO_LIMIT_S + 10
            while t05_ and time.time() < fin and not (primera(vistas, "rst:", desde_ts=t05_["ts"])
                                                     and primera(vistas, "boot: ", desde_ts=t05_["ts"])):
                time.sleep(1)
                vistas = esperar_lineas(tb, dut_slot, t_envio, [], timeout=0)
            # Tras el reinicio, con el AP del banco arriba: T01 y la línea de T08 (≤ 30 s)
            if t05_:
                fin = time.time() + UNION_LIMIT_S
                while time.time() < fin and not primera(vistas, "con: CONECTANDO_WIFI -> CONECTANDO_BROKER (wifi_up)",
                                                         desde_ts=t05_["ts"]):
                    time.sleep(1)
                    vistas = esperar_lineas(tb, dut_slot, t_envio, [], timeout=0)
        finally:
            if ap_on:
                tb.ap_stop()
            if joined:
                tb.sta_leave()
        c.save_log("log", [redactar(e["text"], secretos) for e in vistas])
        t04 = primera(vistas, "con: PORTAL -> VALIDANDO (envío)")
        nvs = primera(vistas, "nvs: config escrita")
        t05 = primera(vistas, "con: VALIDANDO -> ARRANQUE (wifi_up)")
        assert t04, "falta con: PORTAL -> VALIDANDO (envío) (T04)"
        assert primera(vistas, "portal: POST / -> probando"), "el log no registra la página «probando» servida al envío"
        assert not primera(vistas, "con: VALIDANDO -> PORTAL"), "T06: el DUT no se unió al AP del banco"
        assert t05, "falta con: VALIDANDO -> ARRANQUE (wifi_up) (T05)"
        assert nvs and nvs["ts"] <= t05["ts"], "T05 sin nvs: config escrita antes de reiniciar"
        rst = primera(vistas, "rst:", desde_ts=t05["ts"])
        boot = primera(vistas, "boot: ", desde_ts=t05["ts"])
        assert rst and boot, "el DUT no reinició tras T05"
        dt = rst["ts"] - t05["ts"]
        c.note(f"- T04 → T05 en {t05['ts'] - t04['ts']:.1f} s; reinicio (rst:) a los {dt:.1f} s de T05 (límite {REINICIO_LIMIT_S} s)")
        assert dt <= REINICIO_LIMIT_S, f"reinicio a los {dt:.1f} s de T05"
        tras = vistas[vistas.index(boot):]
        assert primera(tras, "cfg: sitio=sitio1 zona=zona1"), "falta cfg: sitio=sitio1 zona=zona1 (E2) tras el reinicio"
        assert primera(tras, "con: ARRANQUE -> CONECTANDO_WIFI (fin_arranque)"), "falta T01 tras el reinicio"
        t08 = primera(tras, "con: CONECTANDO_WIFI -> CONECTANDO_BROKER (wifi_up)")
        assert t08, f"el nodo no se unió al AP del banco en {UNION_LIMIT_S} s tras el reinicio (T08)"
        assert not primera(tras, "con: ARRANQUE -> PORTAL"), "el nodo configurado volvió a PORTAL"
        assert not primera(tras, "con: CONECTANDO_BROKER -> OPERATIVO"), "OPERATIVO sin broker"
        c.note(f"- tras el reinicio: T01 y T08 a los {t08['ts'] - boot['ts']:.1f} s del boot:")
        c.passed(f"aprovisionado: T04 → T05, reinicio a los {dt:.1f} s, unido al AP del banco (T08)")


# --------------------------------------------------------------------------
# JRN-01.3 · clima:T11, clima:FR-MQTT-08, FR-HA-A1, FR-PUB-02 (parte sin E/S)
# --------------------------------------------------------------------------
# Entidades de §14 (componente de HA, objeto); FSD 0.4.0: sin entidad de % de batería; FSD 0.8.19: total y caudal del medidor
ENTIDADES_14 = [("valve", "valvula"), ("switch", "bomba")] + [("binary_sensor", f"fuga_{n}") for n in range(1, 9)] + [
    ("binary_sensor", "flotador"), ("binary_sensor", "red"), ("sensor", "nivel"), ("sensor", "nivel_pct"),
    ("sensor", "presion"), ("sensor", "corriente_bomba"), ("sensor", "vbat"), ("sensor", "estado_bateria"),
    ("sensor", "medidor_total"), ("sensor", "medidor_caudal"), ("button", "rearmar_bomba"),
    ("button", "ejercicio"), ("event", "evento")]
T11_ESPERA_S = 60             # margen de observación desde el reset hasta OPERATIVO (no es un límite del FSD)
TRAS_T11_S = 10               # tiempo de escucha tras OPERATIVO
RESET_VALORES = {"poweron", "ext", "sw", "panic", "task_wdt", "int_wdt", "wdt", "deepsleep",
                 "brownout", "usb", "jtag", "otro"}                                      # §9.3
OTA_VALOR = re.compile(r"^(ninguno|en_curso|ok|rechazado:(payload|host|ruta|misma_version|ocupado)"
                       r"|error:(redirecciones|tls|imagen|http|red))$")                 # §9.3


def _tipos_status(st):
    """Errores de §9.3 en un status: los 9 campos con su tipo (bool no cuenta como entero),
    `eventos_perdidos` de FR-PUB-05 y los tres de G2 (§13.3: caidas_red, caidas_broker, ultima_caida)."""
    def entero(v): return isinstance(v, int) and not isinstance(v, bool)
    reglas = {
        "estado": lambda v: v == "online",
        "fw": lambda v: isinstance(v, str) and v != "",
        "rssi": lambda v: entero(v) and v < 0,
        "reset": lambda v: v in RESET_VALORES,
        "uptime_s": lambda v: entero(v) and v >= 0,
        "lecturas": lambda v: entero(v) and v >= 0,
        "err_sensor": lambda v: entero(v) and v >= 0,
        "ota": lambda v: isinstance(v, str) and bool(OTA_VALOR.match(v)),
        "hora_valida": lambda v: isinstance(v, bool),
        "eventos_perdidos": lambda v: entero(v) and v >= 0,      # FR-PUB-05 (FSD §13.2)
        "caidas_red": lambda v: entero(v) and v >= 0,            # G2, FR-CAI-A1 (FSD 0.8.20, §13.3)
        "caidas_broker": lambda v: entero(v) and v >= 0,         # G2, FR-CAI-A1
        "ultima_caida": lambda v: v is None or (isinstance(v, dict) and v.get("tipo") in ("red", "broker")),
    }
    errores = [f"{k} ausente" for k in reglas if k not in st]
    errores += [f"{k}={st[k]!r}" for k, ok in reglas.items() if k in st and not ok(st[k])]
    errores += [f"campo extra {k}" for k in st if k not in reglas]
    return errores


def test_jrn_01_3_broker_status_discovery(testbench, dut_slot, dut_mac, run_dir):
    """JRN-01.3 — con el AP y el broker del banco arriba, el nodo pasa a OPERATIVO (T11); el
    primer mensaje es status online con los 9 campos de clima §9.3, retenido, y después llegan
    retenidas las configuraciones de Discovery de §14, sin duplicados."""
    import json
    from benchlib import esperar_lineas, primera, suscriptor_mqtt
    tb = testbench
    nodo = "agua-" + dut_mac.replace(":", "").lower()[-6:]
    base = f"sitio1/zona1/{nodo}"
    discovery = [f"homeassistant/{comp}/{nodo}/{obj}/config" for comp, obj in ENTIDADES_14]
    with case(tb, "JRN-01.3", "Conectar al broker y publicar status", run_dir, requires="JRN-01.2") as c:
        assert AP_PRUEBA, "JRN-01.2 no dejó las credenciales del AP desechable"
        c.secretos = [(AP_PRUEBA["clave"], "<clave-de-prueba>"), (AP_PRUEBA["ssid"], "<ssid-de-prueba>")]
        c.note(f"- broker del banco (abierto); tópicos bajo `{base}/`", "")
        c.step("Precondiciones: AP y broker del banco apagados")
        assert not tb.ap_status().get("active"), "el AP del banco está activo: no es nuestro, no se toca"
        assert not tb.mqtt_status().get("running"), "el broker del banco está activo: no es nuestro, no se toca"
        ap_on = broker_on = False
        vivo, retenido, vistas = [], [], []
        try:
            c.step("Arrancar el broker, borrar los retenidos del nodo y suscribirse a sitio1/zona1/# y a su Discovery")
            tb.mqtt_start(); broker_on = True
            with suscriptor_mqtt(tb, ["sitio1/zona1/#", f"homeassistant/+/{nodo}/+/config"], limpiar=[f"{base}/{m}" for m in
                                 ("status",)] + discovery) as sub:
                # Reset ANTES de levantar el AP: el DUT de JRN-01.3 sigue reintentando el Wi-Fi y,
                # con el AP arriba, se uniría y publicaría antes del reset (sesión que no cuenta)
                c.step("Resetear el DUT y levantar el AP desechable (canal 1)")
                t0 = time.time()
                tb.serial_reset(dut_slot)
                tb.ap_start(AP_PRUEBA["ssid"], AP_PRUEBA["clave"], channel=1); ap_on = True
                vistas = esperar_lineas(tb, dut_slot, t0, ["con: CONECTANDO_BROKER -> OPERATIVO (mqtt_up)"],
                                        timeout=T11_ESPERA_S)
                time.sleep(TRAS_T11_S)
                vivo = sub.mensajes()
            c.step("Suscriptor nuevo: status y Discovery deben estar retenidos")
            with suscriptor_mqtt(tb, [f"{base}/status", f"homeassistant/+/{nodo}/+/config"]) as sub2:
                time.sleep(3)
                retenido = sub2.mensajes()
            vistas = esperar_lineas(tb, dut_slot, t0, [], timeout=0)
        finally:
            if ap_on:
                tb.ap_stop()
            if broker_on:
                tb.mqtt_stop()
        c.save_log("serie", [e["text"] for e in vistas])
        c.save_log("mqtt", [f"{m['t'] - t0:+.2f} s retain={m['retain']} qos={m['qos']} {m['topic']} {m['payload']}"
                            for m in vivo + retenido])
        ult = ultimo_arranque(vistas)   # el último arranque, aunque llegue sin rst: (CR-TB-12)
        assert ult is not None, "la captura no contiene el inicio del arranque tras el reset"
        vistas = vistas[ult:]
        t11 = primera(vistas, "con: CONECTANDO_BROKER -> OPERATIVO (mqtt_up)")
        assert t11, f"sin con: CONECTANDO_BROKER -> OPERATIVO (mqtt_up) en {T11_ESPERA_S} s (T11)"
        del_nodo = [m for m in vivo if m["topic"].startswith(base + "/") and m["payload"] and m["t"] >= t0]
        assert del_nodo, f"ningún mensaje del nodo bajo {base}/ tras T11"
        primero = del_nodo[0]
        # Sesiones MQTT en la ventana: cada status online abre una; un Last Will cierra la anterior
        sesiones = [m for m in del_nodo if m["topic"] == f"{base}/status" and '"online"' in m["payload"]]
        lwt = [m for m in del_nodo if m["payload"] == '{"estado":"offline"}']
        c.note("", "## Resultado", "", f"- primer mensaje: `{primero['topic']}` qos={primero['qos']} a {primero['t'] - t0:+.2f} s del reset",
               f"- payload: `{primero['payload']}`", f"- mensajes del nodo en la ventana: {len(del_nodo)}",
               f"- status online: {len(sesiones)}; Last Will offline: {len(lwt)} (informativo: un segundo arranque daría 2 y 1)")
        assert primero["topic"] == f"{base}/status", f"el primer mensaje es {primero['topic']}, no status (FR-MQTT-06)"
        st = json.loads(primero["payload"])
        errores = _tipos_status(st)
        assert not errores, f"status no cumple §9.3: {errores} (FR-MQTT-08)"
        assert st["uptime_s"] <= primero["t"] - t0 + 2, f"uptime_s={st['uptime_s']}: el status no es de este arranque"
        assert primero["qos"] == 1, f"status con QoS {primero['qos']} (§9.2: QoS 1)"
        ret = [m for m in retenido if m["payload"] and m["topic"] == f"{base}/status"]
        assert ret and ret[0]["retain"], "status no quedó retenido en el broker (§9.2)"
        assert json.loads(ret[-1]["payload"]).get("estado") == "online", "el status retenido no dice online"
        # FR-HA-A1 / clima:FR-HA-01: una configuración por entidad de §14, después de status, retenida
        cfg_vivo = [m for m in vivo if m["topic"].startswith("homeassistant/") and m["payload"] and m["t"] >= t0]
        cfg_ret = {m["topic"]: m for m in retenido if m["topic"].startswith("homeassistant/") and m["payload"] and m["retain"]}
        faltan = [t for t in discovery if t not in cfg_ret]
        sobran = [t for t in cfg_ret if t not in discovery]
        uids = [json.loads(m["payload"]).get("unique_id") for m in cfg_ret.values()]
        c.note(f"- Discovery retenido: {len(cfg_ret)} de {len(discovery)}; faltan {faltan}; sobran {sobran}")
        assert not faltan, f"faltan configuraciones de Discovery retenidas: {faltan} (FR-HA-A1)"
        assert not sobran, f"configuraciones de Discovery que §14 no lista: {sobran}"
        assert len(set(uids)) == len(uids) and all(u and u.startswith(nodo + "_") for u in uids), \
            f"unique_id repetido o sin el id del nodo: {uids} (FR-HA-A1)"
        assert cfg_vivo and min(m["t"] for m in cfg_vivo) >= primero["t"], "Discovery antes de status (clima:FR-HA-01)"
        c.passed(f"T11, status online con los 9 campos (fw={st['fw']}, reset={st['reset']}) retenido; "
                 f"{len(cfg_ret)} configuraciones de Discovery retenidas, sin duplicados")


