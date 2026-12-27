"""A-50 PR 2: los candados de la OTA tienen que ponerse en rojo cuando deben. Imágenes y llaves inventadas."""
import base64
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "scripts" / "ci"))
import ota_candados as oc  # noqa: E402

APAGADA = "# CONFIG_NODO_OTA is not set\n# CONFIG_NODO_BENCH_BUILD is not set\n"
BANCO = "CONFIG_NODO_BENCH_BUILD=y\n# CONFIG_NODO_OTA is not set\n"
OTA = "CONFIG_NODO_BENCH_BUILD=y\nCONFIG_NODO_OTA=y\n"
DER_BANCO, DER_PROD = bytes(range(10, 130)), bytes(range(130, 250))


def pem(der, tipo="PUBLIC KEY"):
    t = base64.b64encode(der).decode()
    return "-----BEGIN %s-----\n%s\n-----END %s-----\n" % (tipo, "\n".join(t[i:i + 64] for i in range(0, len(t), 64)), tipo)


class Candados(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.raiz = pathlib.Path(d.name)

    def escribir(self, nombre, texto):
        (self.raiz / nombre).write_text(texto)
        return nombre

    def r(self, sdk=APAGADA, elf=b"", imagen=b"", variante="production", archivos=()):
        return oc.revisar(sdk, elf, imagen, variante, self.raiz, list(archivos))

    def test_produccion_y_banco_de_hoy_pasan(self):
        self.assertEqual(self.r(), [])
        self.assertEqual(self.r(BANCO, variante="bench"), [])

    def test_ota_solo_en_sus_variantes_y_de_banco(self):
        self.assertEqual(self.r(OTA, variante="ota-banco"), [])
        self.assertEqual(self.r(OTA, variante="ota-mala"), [])
        for v in ("production", "bench"):
            self.assertTrue(self.r(OTA, variante=v), v)
        sola = "CONFIG_NODO_OTA=y\n# CONFIG_NODO_BENCH_BUILD is not set\n"
        self.assertTrue(self.r(sola, variante="ota-banco"))
        self.assertEqual(len(self.r(sola, variante="production")), 2)

    def test_la_descarga_no_entra_sin_ota(self):
        for simbolo in oc.DESCARGA:
            self.assertTrue(self.r(elf=b"\0" + simbolo + b"\0"), simbolo)
            self.assertEqual(self.r(OTA, elf=simbolo, variante="ota-banco"), [])

    def test_la_llave_de_banco_no_entra_en_produccion(self):
        a = [self.escribir("ota_banco.pem", pem(DER_BANCO))]
        for dentro in (DER_BANCO, pem(DER_BANCO).split("\n")[1].encode()):
            self.assertTrue(self.r(imagen=b"xx" + dentro + b"yy", archivos=a))
            self.assertEqual(self.r(BANCO, imagen=dentro, variante="bench", archivos=a), [])
        self.assertEqual(self.r(imagen=DER_PROD, archivos=a), [])
        (self.raiz / "cert-bench.der").write_bytes(DER_PROD)
        self.assertTrue(self.r(imagen=DER_PROD, archivos=["cert-bench.der"]))

    def test_llaves_privadas_e_iguales(self):
        privada = self.escribir("x.txt", pem(DER_BANCO, "EC PRIVATE KEY"))
        self.assertTrue(self.r(archivos=[privada]))
        a = [self.escribir("ota_banco.pem", pem(DER_BANCO)), self.escribir("ota_produccion.pem", pem(DER_PROD))]
        self.assertEqual(self.r(archivos=a), [])
        self.escribir("ota_produccion.pem", pem(DER_BANCO))
        self.assertTrue(self.r(archivos=a))

    def test_la_ci_lo_corre_sobre_la_imagen(self):
        raiz = pathlib.Path(__file__).resolve().parents[2]
        flujo = (raiz / ".github" / "workflows" / "build.yml").read_text()
        self.assertIn('python3 scripts/ci/ota_candados.py build "$APP_NAME" "${{ steps.plan.outputs.variant }}"', flujo)


if __name__ == "__main__":
    unittest.main()
