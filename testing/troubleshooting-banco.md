# Troubleshooting del banco del agua

**Nivel de riesgo:** IMPORTANTE · **Regla que lo permite:** 4.1 y 4.11. Aplica al banco de juguete (protoboard y dupont), no a la instalación de la casa.

## Las sondas parpadean entre «seca» y «mojada» (o pasan a «abierta») sin agua

**Síntoma.** En el registro del nodo salen muchas líneas `son: sN mojada` y `son: sN seca` seguidas, y `eve: fuga sN`, sin que nadie moje nada.

**Qué mirar por software, sin tocar nada** (en Ubuntu, no PowerShell):

```
cd ~/villa/villa-nodo-agua && scripts/bench/leer_udplog.sh --todo
```

Debes ver: «Guardado:» y la ruta del archivo. En ese archivo, mira **cuáles** sondas cambian:

| Cuáles cambian | Dónde mirar primero | Seguridad del dato |
|---|---|---|
| Las 8 a la vez | Lo que comparten: el divisor (dos resistencias de 10K, columnas 61, 50 y 53) | Deducido del cableado y del código, no probado provocándolo |
| Solo s1–s4 | La Azul-1 (0x48): su alimentación o masa (columnas 28 y 29) | Deducido, no probado. Una resistencia del divisor, que es común, no explica por sí sola que cambien solo cuatro |
| Solo s5–s8 | La Azul-2 (0x49): columnas 40 y 41 | Deducido, no probado |
| Una sola | El cable de esa entrada (tabla en `pasos-banco-niv-22dic.md`, parte B) | Deducido, no probado |

Para saber si los tres convertidores contestan (esto **reinicia** la ES32-A, sin grabar): `scripts/bench/capturar_arranque.sh`. Debes ver: «responden 0x48,0x49,0x4a».

**Única acción física** (un solo intento de 15 min, regla 4.11): con un dedo, reasentar las puntas de las dos resistencias de 10K del divisor (columnas 61, 50 y 53). Sin mover ningún cable USB. Debes ver: las puntas hundidas en su hueco.

**Cómo se sabe si quedó.** Se declara antes de medir: 10 minutos, s1–s8 en «seca» y **cero** líneas `son:` nuevas. Una sola línea nueva es «no pasa». Se repite como mucho **una** vez, y la ronda mala se anota. Si vuelve a fallar, las sondas que cambian se aparcan y lo que dependa de ellas queda NO CONCLUYENTE. Se corre con `scripts/bench/sondas_quietas.sh`.

## Antecedente (23-dic-2026)

Tras el traslado, s1–s4 parpadearon. Se reasentó la 10K del divisor; la primera ventana de 10 min falló y la segunda salió limpia. **La causa quedó «no determinada»** (decisión de Rafael): este antecedente no prueba que la resistencia fuera la causa.
