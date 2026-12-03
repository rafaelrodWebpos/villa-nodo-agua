# Pendientes para el propietario

- 2026-12-03 (H-54) · rama `idf-6.0.3` (último commit 62d1d40, 2026-11-19, «build: ESP-IDF 6.0.3»): ya está entera en main, pero no tiene PR, así que no cumple «fusionada y con su PR cerrado». No la borré. Decide: borrarla o dejarla.
- 2026-12-03 (H-54) · rama `ordenar-ramas-2026-12-03`: tiene este archivo y la lista de ramas borradas. No abrí PR (la tarea lo prohibía), así que no están en main. Decide: abrir el PR o dejarla.
- 2026-12-03 (H-54) · la CI solo corre en push a main y en PR, así que esta rama no tiene CI. Corrí a mano los pasos que tocan este cambio (plan, YAML de los FSD, C-CFG-01, C-HW-07/08, C-LOG-02, pruebas de host en Python): todos ok; las pruebas de host en C no (falta cmake en WSL). El cambio es solo de Markdown en testing/; main estaba verde en 4b367e2. La CI verde llega con el PR, si decides abrirlo.
