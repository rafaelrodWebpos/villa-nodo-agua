#!/usr/bin/env python3
"""A-10 · genera docs/UserDocumentation/Guia-avisos-agua.md desde ha/avisos_texto.yaml (eventos y avisos de lectura),
con el mismo formato que las guías de seguridad, tablero y piloto.

  python3 scripts/guias/generar_guia_avisos.py             # escribe la guía
  python3 scripts/guias/generar_guia_avisos.py --comprobar # CI: la guía del repo es la que sale del yaml (código 1 si no)

Reglas: «hoy» → sección 🔴; «visita» → próxima visita; «info» → solo informan. Los marcadores {hora}, {v}, {gal}…
se cambian por una frase («el valor del aviso»). Sin «bar» ni datos de ninguna casa; presión en psi."""
import pathlib
import re
import sys

import yaml

R = pathlib.Path(__file__).resolve().parents[2]
YAML = R / "ha/avisos_texto.yaml"
GUIA = R / "docs/UserDocumentation/Guia-avisos-agua.md"

NOMBRES = {
    "fuga": "fuga", "falla_valvula": "falla de la válvula", "movimiento_manual": "movimiento manual",
    "falla_sonda": "falla de una sonda", "falla_adc": "falla del convertidor",
    "falla_vref": "falla de la referencia de medición", "ciego": "sin visibilidad de las sondas (ciego)", "bomba_seco": "bomba sin agua (seco)",
    "bomba_bloqueada": "bomba bloqueada", "ciclado_anormal": "bomba arrancando y parando (ciclado)",
    "bateria_baja": "batería baja", "bateria_critica": "batería crítica", "orden_rechazada": "orden rechazada",
    "flotador_falla": "falla del flotador", "flotador_pegado": "flotador pegado", "medidor_falla": "medidor sin pulsos",
    "falla_nvs": "falla de la memoria (NVS)", "casa_cerrada": "casa cerrada activada o desactivada",
    "consumo_casa_cerrada": "consumo con la casa cerrada", "sondas_config": "sondas de fuga inactivas",
    "consumo_permitido": "consumo permitido", "consumo_anormal": "consumo de agua anormal", "corte_config": "ajuste del corte por consumo",
    "nivel_invalido": "nivel inválido", "presion_invalida": "presión inválida", "nivel_atascado": "nivel atascado",
    "nivel_baja_sin_causa": "el nivel baja sin causa", "consumo_nocturno": "agua de madrugada",
    "nivel_deriva": "nivel con deriva",
}
MARCAS = [("motivo {motivo}", "con el motivo que dice el aviso"), ("{gal} gal", "los galones que dice el aviso"),
          ("{ventana_min} min", "los minutos que dice el aviso"), ("hasta las {hasta}", "hasta la hora que dice el aviso"),
          ("ahora {v}", "ahora activado o desactivado"), ("{inactivas}", "las que dice el aviso"),
          ("{motivo}", "el que dice el aviso")]
# Avisos de otros paquetes de HA (ventana de mantenimiento y ejercicio de la válvula, FR-MAN-02/03): no salen del yaml
EXTRAS_INFO = [
    ("ventana de mantenimiento", "El primer sábado del mes, de 8:00 a 10:00 a. m., hay pruebas del mes: mojar una sonda con un trapo, apagar 5 minutos el vigilante, comparar flotador y presión, revisar borneras con salitre.", "Haga las pruebas que dice el aviso.", "Llame si alguna prueba falla."),
    ("ejercicio de la válvula hecho", "La válvula cerró y abrió bien, con los tiempos que dice el aviso. Si dice «RECHAZADO» o «no respondió», la válvula no hizo el ejercicio.", "Si dice «RECHAZADO» o «no respondió», revise la válvula en la próxima visita.", "Llame si se repite."),
]

CABECERA = """# Avisos del agua — guía corta para el propietario

Cada aviso del nodo de agua llega a su teléfono por Telegram, desde Home Assistant. El nodo **no** manda Telegram solo: si no llega nada, también puede ser que la casa esté sin internet. Esta guía dice qué significa cada aviso, qué hacer y cuándo llamar a mantenimiento. El texto exacto puede variar un poco; el nombre de la columna «Aviso» es la palabra clave. Los textos salen de `ha/avisos_texto.yaml`.

Los avisos de «nivel inválido», «presión inválida», «nivel atascado» y «nivel con deriva» no los manda el nodo: los calcula Home Assistant o el servidor de la casa con lo que el nodo publica.

**Lo más importante:**
- **El nodo protege solo.** Si algo falla, prefiere **cerrar el agua o cortar la bomba** antes que arriesgar.
- Un aviso de falla casi nunca significa que haya que correr: significa que hay que revisar en la próxima visita, salvo los marcados con 🔴.
- **No abra el gabinete del nodo** por un aviso. Mantenimiento tiene su propia hoja de pasos para cada falla.
"""
PIE = """## Si no llega ningún aviso
- Si el panel de Home Assistant no muestra el estado del agua o el nodo figura «sin conexión», es probable que haya caído la red, el servidor o la corriente. **El nodo sigue protegiendo solo** y cuando vuelva la conexión manda lo que pasó (con la hora en que ocurrió).
- Si pasan más de unas horas, llame a mantenimiento.

## Cuando llame a mantenimiento, dígale
1. El nombre del aviso y la hora en que llegó.
2. Qué vio al mirar (válvula abierta o cerrada, agua en el piso, nivel de la cisterna).
3. Si la casa estaba cerrada y si había luz de la red.
"""
SECCIONES = [("hoy", "Avisos que piden acción hoy (🔴)"), ("visita", "Avisos para la próxima visita"),
             ("info", "Avisos que solo informan")]


def limpio(texto):
    t = re.sub(r"\s*\(\{hora\}\)", "", texto)
    t = t.replace("{hora}", "")
    for m, frase in MARCAS:
        t = t.replace(m, frase)
    return re.sub(r"\s+", " ", t).strip()


def celda(texto):
    return texto.replace("|", "/").strip()


def generar():
    d = yaml.safe_load(YAML.read_text(encoding="utf-8"))
    todos = {**d["eventos"], **d["avisos_lectura"]}
    faltan = [k for k in todos if k not in NOMBRES]
    if faltan:
        raise SystemExit(f"falta el nombre en NOMBRES para: {faltan}")
    out = [CABECERA]
    for urg, titulo in SECCIONES:
        filas = [(k, v) for k, v in todos.items() if v["urgencia"] == urg]
        out.append(f"## {titulo}\n")
        out.append("| Aviso | Qué significa | Qué hacer | ¿Llamar a mantenimiento? |\n|---|---|---|---|")
        for k, v in filas:
            marca = "🔴 " if urg == "hoy" else ""
            out.append(f"| {marca}**{NOMBRES[k]}** | {celda(limpio(v['texto']))} | {celda(v['que_hacer'])} | {celda(v['mantenimiento'])} |")
        if urg == "info":
            for n, q, h, m in EXTRAS_INFO:
                out.append(f"| **{n}** | {q} | {h} | {m} |")
        out.append("")
    out.append("## Lo que dice el sistema cuando pierde visibilidad\n")
    out.append("Cuando el sistema deja de ver algo y toma una medida de seguridad, o vuelve a verlo con el agua todavía cerrada, el mensaje es una sola frase, igual por Telegram, en las tablets y en el diagnóstico. Si hay dos causas a la vez, la fuga va siempre primero; después sale la primera de esta lista, y el lector de medidas gana a la referencia porque lo cuenta todo. Si la válvula no está cerrada, la frase lo dice: «ojo: el agua puede estar abierta, revisa la válvula».\n")
    out.append("| Cuando… | Dice |\n|---|---|")
    for r in d["frases_visibilidad"]:
        out.append(f"| {celda(r['descripcion'])} | «{celda(r['frase'])}» |")
    b = d["buena_noticia"]
    out.append(f"| {celda(b['descripcion'])} | «{celda(b['frase'])}» |")
    out.append("\nLas dos buenas noticias («Ya puedo leer…» y «ya se leen bien») llegan al teléfono cuando las sondas llevan 10 minutos seguidos sin falla, y como mucho una vez por hora. Si el agua se cerró por una falla muy corta de las sondas, «Ya puedo leer…» llega enseguida.\n")
    out.append(PIE)
    return "\n".join(out).rstrip("\n") + "\n"


if __name__ == "__main__":
    nuevo = generar()
    if "--comprobar" in sys.argv:
        if not GUIA.exists() or GUIA.read_text(encoding="utf-8") != nuevo:
            print(f"{GUIA.relative_to(R)} no coincide con ha/avisos_texto.yaml: corra python3 scripts/guias/generar_guia_avisos.py")
            sys.exit(1)
        print(f"{GUIA.relative_to(R)}: coincide con ha/avisos_texto.yaml")
    else:
        GUIA.write_text(nuevo, encoding="utf-8")
        print("escrita", GUIA.relative_to(R))
