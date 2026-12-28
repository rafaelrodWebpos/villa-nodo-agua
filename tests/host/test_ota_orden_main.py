"""TC-OTA-A9 — main/main.c llama a la confirmación de la imagen nueva en el orden que hace falta (FR-OTA-A2, FR-OTA-A7).
app_main no se puede compilar en host: aquí se lee el fuente, con CONFIG_NODO_OTA encendida y apagada, y se comprueba el
orden. Al final se estropea a propósito cada paso, y la comprobación tiene que verlo."""
import pathlib
import re
import sys

MAIN = (pathlib.Path(__file__).resolve().parents[2] / "main" / "main.c").read_text(encoding="utf-8")


def preparar(src, ota):
    """Sin comentarios y con las ramas de CONFIG_NODO_OTA ya elegidas; los demás #if se dejan enteros."""
    src = re.sub(r"/\*.*?\*/|//[^\n]*", " ", src, flags=re.S)
    sale, pila = [], []                                   # pila: None = otro #if; bool = esta rama vale
    for ln in src.splitlines():
        m = re.match(r"\s*#\s*(if|ifdef|ifndef|elif|else|endif)\b\s*(.*)", ln)
        if m:
            d, cond = m.group(1), m.group(2).strip()
            if d in ("if", "ifdef", "ifndef"):
                pila.append({"CONFIG_NODO_OTA": ota, "!CONFIG_NODO_OTA": not ota}.get(cond) if d == "if" else None)
                assert pila[-1] is not None or "NODO_OTA" not in cond, f"condición que esta prueba no entiende: {ln}"
            elif d == "endif":
                pila.pop()
            elif pila[-1] is not None:
                assert d == "else", ln
                pila[-1] = not pila[-1]
        elif all(p is not False for p in pila):
            sale.append(ln)
    return "\n".join(sale)


def cuerpo(src, firma):
    i = src.index("{", src.index(firma))
    n = 0
    for j in range(i, len(src)):
        n += {"{": 1, "}": -1}.get(src[j], 0)
        if n == 0:
            return src[i:j + 1]
    raise ValueError(firma)


def revisar(src):
    malos = []

    def orden(donde, texto, pasos):
        pos = 0
        for p in pasos:
            m = re.compile(p).search(texto, pos)
            if not m:
                malos.append(f"{donde}: falta «{p}» en su sitio")
                return
            pos = m.end()

    si, no = preparar(src, True), preparar(src, False)
    orden("app_main", cuerpo(si, "void app_main(void)"), [
        r"\n\s*ota_confirma_tarea_iniciar\(\);",                              # antes que «gestor», que la usa
        r"xTaskCreate\(tarea_gestor,",
        r"err = nvs_flash_init\(\);",
        r"conservar = ota_confirma_tarea_nvs\(err\);",                        # antes de que nadie borre o escriba la NVS
        r"if \(!conservar && \(err == ESP_ERR_NVS_NO_FREE_PAGES \|\| err == ESP_ERR_NVS_NEW_VERSION_FOUND\)\)",
        r"nvs_flash_erase\(\)",
        r"\n\s*proteccion_iniciar\(.*\.conectado = conectado_para_proteccion",
        r"\n\s*ota_confirma_tarea_proteccion\(\);",                           # la foto ya existe
        r"transicion\(CON_EV_FIN_ARRANQUE",
    ])
    antes = cuerpo(si, "void app_main(void)").split("ota_confirma_tarea_nvs(err)")[0]
    if re.search(r"nvs_flash_erase|proteccion_iniciar|nvs_set_|nvs_open", antes):
        malos.append("app_main: algo toca la NVS o arranca la protección antes de ota_confirma_tarea_nvs")
    orden("conectado_para_proteccion", cuerpo(si, "bool conectado_para_proteccion(void)"),
          [r"op = s_estado == CON_OPERATIVO;", r"ota_confirma_tarea_latido\(op\);", r"return op;"])
    orden("tarea_gestor", cuerpo(si, "void tarea_gestor(void *arg)"),
          [r"for \(;;\)", r"esp_task_wdt_reset\(\);", r"ota_confirma_tarea_espera_ms\(WDT_ALIMENTO_MS\)", r"xQueueReceive\(s_eventos_mqtt, &ev, espera\) == pdTRUE\)"
           r"\n\s*transicion\(ev, [^;]*;\s*\n\s*ota_confirma_tarea_paso\(\);"])
    if "esp_ota_mark_app_valid" in si:
        malos.append("con la OTA, main.c da la imagen por buena sin pasar por la confirmación")
    for f in ("iniciar", "nvs", "proteccion", "latido", "paso"):
        if len(re.findall(rf"ota_confirma_tarea_{f}\(", si)) != 1:
            malos.append(f"ota_confirma_tarea_{f} no se llama una sola vez")
    if "ota_confirma" in no:
        malos.append("con la OTA apagada queda código de la confirmación")
    if "esp_ota_mark_app_valid_cancel_rollback();" not in cuerpo(no, "void mqtt_listo(void)"):
        malos.append("con la OTA apagada ya no se valida la imagen al llegar al broker")
    return malos


def mover(src, linea, tras):
    """Quita la línea que contiene `linea` y la pone detrás de la que contiene `tras` (o en ningún sitio)."""
    ls = src.splitlines(keepends=True)
    i = [k for k, x in enumerate(ls) if linea in x]
    assert len(i) == 1, linea
    x = ls.pop(i[0])
    if tras:
        j = [k for k, y in enumerate(ls) if tras in y]
        assert len(j) == 1, tras
        ls[j[0] + 1:j[0] + 1] = ["#if CONFIG_NODO_OTA\n", x, "#endif\n"]
    return "".join(ls)


def cambiar(src, a, b):
    assert src.count(a) == 1, a
    return src.replace(a, b)


LATIDO, PASO = "    ota_confirma_tarea_latido(op);", "        ota_confirma_tarea_paso();"
ESTROPEAR = {
    "iniciar después de crear «gestor»": lambda s: mover(s, "    ota_confirma_tarea_iniciar();", "xTaskCreate(tarea_gestor,"),
    "sin iniciar": lambda s: mover(s, "    ota_confirma_tarea_iniciar();", None),
    "protección avisada antes de arrancar": lambda s: mover(s, "    ota_confirma_tarea_proteccion();", "int nvs_estado = PNVS_OK;"),
    "sin avisar de la protección": lambda s: mover(s, "    ota_confirma_tarea_proteccion();", None),
    "la NVS se borra aunque haya que conservarla": lambda s: cambiar(s, "if (!conservar && (err", "if ((err"),
    "la NVS se borra antes de mirarla": lambda s: cambiar(s, "    esp_err_t err = nvs_flash_init();", "    esp_err_t err = nvs_flash_init();\n    if (err) nvs_flash_erase();"),
    "se mira la NVS tras arrancar la protección": lambda s: cambiar(cambiar(s, "ota_confirma_tarea_nvs(err);", "false;"),
                                                                    "    ota_confirma_tarea_proteccion();", "    ota_confirma_tarea_nvs(err);\n    ota_confirma_tarea_proteccion();"),
    "sin latido": lambda s: mover(s, LATIDO, None),
    "latido siempre en OPERATIVO": lambda s: cambiar(s, "ota_confirma_tarea_latido(op);", "ota_confirma_tarea_latido(true);"),
    "gestor sin paso": lambda s: mover(s, PASO, None),
    "paso solo si hay un evento": lambda s: cambiar(s, "== pdTRUE)\n            transicion(ev, (con_guardas_t){0});\n#if CONFIG_NODO_OTA\n" + PASO,
                                                    "== pdTRUE) {\n            transicion(ev, (con_guardas_t){0});\n#if CONFIG_NODO_OTA\n    " + PASO.replace("paso();", "paso(); }")),
    "gestor espera de más": lambda s: cambiar(s, "pdMS_TO_TICKS(ota_confirma_tarea_espera_ms(WDT_ALIMENTO_MS))", "ES_TICKS(WDT_ALIMENTO_MS)"),
    "se valida al llegar al broker": lambda s: cambiar(s, "#if !CONFIG_NODO_OTA", "#if 1"),
    "código de la OTA con ella apagada": lambda s: cambiar(s, "#if CONFIG_NODO_OTA\n    ota_confirma_tarea_latido", "#if 1\n    ota_confirma_tarea_latido"),
}

fallos = [f"main.c: {x}" for x in revisar(MAIN)]
for nombre, f in ESTROPEAR.items():
    try:
        visto = revisar(f(MAIN))
    except (AssertionError, ValueError) as e:             # el fuente cambió de forma: hay que revisar la prueba
        fallos.append(f"no se pudo estropear «{nombre}»: {e}")
        continue
    if not visto:
        fallos.append(f"no ve el error «{nombre}»")
for x in fallos:
    print("FALLO:", x)
print(f"TC-OTA-A9: {len(ESTROPEAR)} errores a propósito, {len(fallos)} fallos")
sys.exit(1 if fallos else 0)
