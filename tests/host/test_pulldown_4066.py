"""Nivel host de scripts/bench/pulldown_4066.py (las 32 pull-down de 10 kΩ de los CD4066, SIP-9).
Bus I²C simulado: cada línea con pull-down lee 0 con el pull-up interno; sin ella, 1. Corre con
`python3 tests/host/test_pulldown_4066.py`."""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "scripts" / "bench"))
import pulldown_4066 as pd  # noqa: E402

# Igual que pi/config/stim.json del fork (rama villa-2): 0x20 y 0x21 los lazos, 0x23 finales y entradas
CFG = {"bus": 1,
       "loops": [{"loop": n, "address": 0x20 if n <= 4 else 0x21, "series": 3 * ((n - 1) % 4),
                  "wet": 3 * ((n - 1) % 4) + 1, "short": 3 * ((n - 1) % 4) + 2} for n in range(1, 9)],
       "limits": [{"limit": "abierta", "address": 0x23, "cut": 0, "force": 1},
                  {"limit": "cerrada", "address": 0x23, "cut": 2, "force": 3}],
       "inputs": [{"input": "flotador", "address": 0x23, "contact": 4, "reset": "abierto"},
                  {"input": "red", "address": 0x23, "contact": 5, "reset": "cerrado"},
                  {"input": "boton", "address": 0x23, "contact": 6, "reset": "abierto"},
                  {"input": "medidor", "address": 0x23, "contact": 7, "reset": "abierto"}]}   # CR-TB-27


class Bus:
    """MCP23017 simulados: `faltan` = {(dir, pin)} sin pull-down; `alto` = pull-up tan fuerte que vence a todas."""
    def __init__(self, faltan=(), salidas=(), alto=False, gppu=0):
        self.faltan, self.alto = set(faltan), alto
        self.reg = {a: {pd.IODIRA: 0xFFFF, pd.GPPUA: gppu, pd.OLATA: 0} for a in (0x20, 0x21, 0x23)}
        for a, p in salidas:
            self.reg[a][pd.IODIRA] &= ~(1 << p)
        self.escrituras = []

    def read_i2c_block_data(self, addr, reg, n):
        if reg == pd.GPIOA:
            pu, v = self.reg[addr][pd.GPPUA], 0
            for p in range(16):
                if pu >> p & 1 and ((addr, p) in self.faltan or self.alto):
                    v |= 1 << p
            return [v & 0xFF, v >> 8]
        v = self.reg[addr][reg]
        return [v & 0xFF, v >> 8]

    def write_i2c_block_data(self, addr, reg, datos):
        self.escrituras.append((addr, reg))
        self.reg[addr][reg] = datos[0] | (datos[1] << 8)


class TestPulldown(unittest.TestCase):
    def test_son_32_lineas(self):
        ls = pd.lineas(CFG)
        self.assertEqual(len(ls), 32)
        self.assertEqual(len(set((a, p) for a, p, _ in ls)), 32, "dos funciones en el mismo pin")

    def test_todas_presentes(self):
        res, motivo = pd.comprobar(CFG, Bus(), espera_s=0)
        self.assertIsNone(motivo)
        texto, cod = pd.informe(res)
        self.assertEqual(cod, 0)
        self.assertIn("32/32", texto)

    def test_cada_falta_se_ve_en_su_linea(self):
        for addr, pin, nombre in pd.lineas(CFG):
            res, _ = pd.comprobar(CFG, Bus(faltan={(addr, pin)}), espera_s=0)
            malas = [r[0] for r in res if not r[5]]
            self.assertEqual(malas, [nombre])
            self.assertEqual(pd.informe(res)[1], 1)

    def test_no_toca_nada_con_el_portal_en_marcha(self):
        b = Bus(salidas={(0x21, 4)})
        res, motivo = pd.comprobar(CFG, b, espera_s=0)
        self.assertEqual(res, [])
        self.assertIn("para el portal", motivo)
        self.assertEqual(b.escrituras, [])

    def test_devuelve_el_pullup_como_estaba(self):
        b = Bus(gppu=0x8000)                 # GPB7, pin sin usar, con pull-up de antes
        pd.comprobar(CFG, b, espera_s=0)
        for a in (0x20, 0x21, 0x23):
            self.assertEqual(b.reg[a][pd.GPPUA], 0x8000)

    def test_la_que_falta_queda_en_0_y_las_demas_como_estaban(self):
        b = Bus(faltan={(0x21, 4)})
        pd.comprobar(CFG, b, espera_s=0)
        self.assertEqual(b.reg[0x21][pd.IODIRA], 0xFFFF & ~(1 << 4))
        self.assertEqual(b.reg[0x21][pd.OLATA] >> 4 & 1, 0)
        self.assertEqual(b.reg[0x20][pd.IODIRA], 0xFFFF)
        self.assertEqual({r for _, r in b.escrituras if _ != 0x21}, {pd.GPPUA})

    def test_todas_en_1_no_es_concluyente(self):
        res, _ = pd.comprobar(CFG, Bus(alto=True), espera_s=0)
        texto, cod = pd.informe(res)
        self.assertEqual(cod, 2)
        self.assertIn("NO CONCLUYENTE", texto)


if __name__ == "__main__":
    unittest.main(verbosity=1)
