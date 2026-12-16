# Flujo de trabajo

- Crea una rama desde la versión actualizada de `main` para cada cambio independiente. Incluye sus pruebas y documentación en el mismo PR.
- Ejecuta las comprobaciones que correspondan al cambio y registra los resultados en el PR. Para cambios del generador, ejecuta `python -B -m unittest discover -s tests`. Si cambia la geometría, revisa los renders y el GLB animado.
- Abre el PR hacia `main`, revisa el diff y resuelve los fallos de validación. Integra el PR cuando cumpla los requisitos del repositorio. Evita los pushes directos a `main`.
- Verifica la integración y actualiza la copia local de `main` con `git pull --ff-only` si hay un checkout vinculado. Parte de esa versión para el siguiente cambio.
