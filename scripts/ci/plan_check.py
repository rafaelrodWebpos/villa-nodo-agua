"""Carga testing/test-plan.yaml y comprueba lo mínimo para que el plan sea legible:
YAML válido, ids de test únicos y cada need declarado en capabilities. Un plan
roto pone la CI en rojo (petición del propietario, 2026-11-04)."""
import sys, yaml
class _Estricto(yaml.SafeLoader):
    """Una clave repetida en un mismo bloque es un error (un merge mal resuelto fundió dos pruebas el 16-dic)."""
def _mapa(loader, nodo, deep=False):
    claves = [loader.construct_object(k, deep=deep) for k, _ in nodo.value]
    rep = sorted({k for k in claves if claves.count(k) > 1}, key=str)
    if rep and "id" in claves:        # una prueba con una clave repetida: error
        raise yaml.YAMLError(f"clave repetida {rep} en la línea {nodo.start_mark.line + 1}")
    if rep:                           # fuera de las pruebas (capacidades): aviso, gana la última
        print(f"::warning title=plan::clave repetida {rep} en la línea {nodo.start_mark.line + 1}; gana la última")
    return yaml.SafeLoader.construct_mapping(loader, nodo, deep)
_Estricto.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _mapa)
try:
    p = yaml.load(open(sys.argv[1], encoding="utf-8"), Loader=_Estricto)
except yaml.YAMLError as e:
    print("::error title=plan::testing/test-plan.yaml no carga:", str(e).replace("\n", " ")); sys.exit(1)
caps, tests = p["capabilities"], p["tests"]
ids = [t["id"] for t in tests]
dup = sorted({i for i in ids if ids.count(i) > 1})
undef = [(t["id"], n) for t in tests for n in t.get("needs", []) if n not in caps]
print(f"plan: {len(tests)} tests, {len(caps)} capacidades")
if dup or undef:
    print("::error title=plan::ids repetidos", dup, "needs sin capacidad", undef); sys.exit(1)
