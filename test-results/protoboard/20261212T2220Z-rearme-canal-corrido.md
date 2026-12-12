# Rearme del protoboard: nivel leído en el canal equivocado (12-dic-2026)

DAC MCP4728 canal A → A0 del ADS1115 0x4A (continuidad comprobada; A0 ↔ A1 sin continuidad).
Consola de la ES32 del SLOT2 (fw 0.0.0-b44201e-bench), corridas paradas a los 2–4 min:

| Hora | DAC | niv (A0) | p (A1) | vbat (A2) | tensión A0 / A1 / A2 |
|---|---|---|---|---|---|
| 22:21Z | 0,84 V | 81 cm | 27,5 psi | 5,04 V | 0,98 / 0,840 / 0,840 V |
| 22:24Z | 0,84 V | 64 cm | 27,6 psi | 5,04 V | 0,88 / 0,840 / 0,840 V |
| 22:32Z | ~1,0 V | 57 cm | 36,2 psi | 6,00 V | 0,87 / 1,00 / 1,00 V |

La tensión del DAC aparece en A1 (y A2 la copia); A0 deriva como entrada al aire.
Hipótesis: `es_hw_ads_leer()` espera `vTaskDelay(pdMS_TO_TICKS(2))` con CONFIG_FREERTOS_HZ=100 →
0 ticks: lee el registro de conversión antes de que termine y devuelve la conversión del canal
anterior (corrimiento de un canal en los 3 ADS1115).
