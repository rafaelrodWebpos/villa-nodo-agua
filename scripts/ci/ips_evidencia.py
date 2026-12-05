"""S1-G-01 (auditoría S1 G2/G6, H-99): ninguna IP de una casa ni de otra red en la evidencia
del repo público. Busca IPv4 en testing/** y test-results/**; solo valen las del AP del banco
(192.168.4.x), las de documentación (RFC 5737), las máscaras, 0.0.0.0 y 127.0.0.1.
Uso: python3 ips_evidencia.py [raíz]"""
import ipaddress, pathlib, re, sys

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".")
IP = re.compile(r"(?<![\d.])(\d{1,3}(?:\.\d{1,3}){3})(?![\d.])")
PERMITIDAS = [ipaddress.ip_network(n) for n in
              ("192.168.4.0/24", "192.0.2.0/24", "198.51.100.0/24", "203.0.113.0/24", "127.0.0.1/32", "0.0.0.0/32")]
MASCARAS = {f"255.255.{a}.{b}" for a in (0, 255) for b in (0, 128, 192, 224, 240, 248, 252, 254, 255)} | {"255.0.0.0"}

mal = []
for carpeta in ("testing", "test-results"):
    for f in sorted((root / carpeta).rglob("*")):
        if not f.is_file():
            continue
        try:
            texto = f.read_text(errors="ignore")
        except OSError:
            continue
        for n, ln in enumerate(texto.splitlines(), 1):
            for txt in IP.findall(ln):
                try:
                    ip = ipaddress.ip_address(txt)
                except ValueError:
                    continue                     # 192.0.2.300 y parecidos: no es una IP
                if txt in MASCARAS or any(ip in r for r in PERMITIDAS):
                    continue
                mal.append(f"{f.relative_to(root)}:{n}: IP fuera del banco «{txt}»")
print("IPs en la evidencia:", "sin hallazgos" if not mal else f"{len(mal)} hallazgo(s)")
for m in mal: print("  ", m)
sys.exit(1 if mal else 0)
