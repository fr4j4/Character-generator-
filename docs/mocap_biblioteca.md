# Biblioteca de captura de movimiento

Toda la captura vive en una sola carpeta padre, con cada fuente separada y documentada. La herramienta `tools/mocap_library.py` la crea y la mantiene. `tools/motion_bake.py --mocap <biblioteca>` lee las tomas directamente de ella.

## Estructura

```
<biblioteca>/                  p. ej. /mnt/data2/mocap
  README.md                    tabla de fuentes, licencias, uso y reglas (se regenera)
  fuentes.json                 lo mismo para programas: estado y cantidad de archivos (se regenera)
  fuentes/
    cmu/
      FUENTE.md                nombre, página, licencia, atribución, uso permitido, historial de descargas
      manifest.json            cada archivo de datos/ con tamaño y sha256, más el origen de cada descarga
      original/                lo descargado tal cual (zip); no se toca
      datos/                   listo para leer (asf/amc, bvh, glb); no se edita
    100style/  accad/  hdm05/  quaternius-ual1/  quaternius-ual2/  mixamo/
  catalogo/                    índice de tomas y vistas previas (lo genera el catálogo)
```

Lo que se hace con los datos (recortar, espejar, cambiar velocidad, reparar) va en la receta de horneado y la salida queda en la carpeta del proyecto. Así la biblioteca queda igual a lo descargado y se puede volver a bajar o verificar en cualquier momento.

## Fuentes

El registro está en `presets/mocap_sources.json`: nombre, página, licencia, atribución, formato, enlaces de descarga y uso permitido. Una fuente nueva se agrega primero ahí.

| id | Licencia | Uso | Cómo se baja |
| --- | --- | --- | --- |
| cmu | Libre (no revender la base) | motor | `add` (base completa) o `add --takes` (tomas sueltas) |
| 100style | CC BY 4.0 | motor | a mano desde Zenodo, después `add --from` |
| accad | CC BY 3.0 | motor | a mano desde la página, después `add --from` |
| hdm05 | CC BY-SA 3.0 (lo derivado, igual) | motor | a mano desde la página, después `add --from` |
| quaternius-ual1, quaternius-ual2 | CC0 | motor | `add` |
| mixamo | Términos de Adobe | proyecto | a mano con cuenta de Adobe, después `add --from` |

- **motor**: se puede usar, modificar y redistribuir lo derivado, con la atribución. Puede ir al repo y al pack del motor.
- **proyecto**: solo dentro de un video o proyecto propio. Los archivos no salen de la máquina: nunca al repo, al pack ni a un archivo compartido.

Rechazadas por licencia: SFU (solo investigación), Bandai Namco y LaFAN1 (CC BY-NC-ND), AMASS (investigación).

## Comandos

```
python3 tools/mocap_library.py init   /mnt/data2/mocap
python3 tools/mocap_library.py add    /mnt/data2/mocap cmu                     # base completa de CMU
python3 tools/mocap_library.py add    /mnt/data2/mocap cmu --takes 02_09 35_22 # tomas sueltas
python3 tools/mocap_library.py add    /mnt/data2/mocap quaternius-ual2
python3 tools/mocap_library.py add    /mnt/data2/mocap accad --from ~/Descargas/accad
python3 tools/mocap_library.py adopt  /mnt/data2/mocap cmu /carpeta/vieja      # archivos que ya estaban en otro lado
python3 tools/mocap_library.py check  /mnt/data2/mocap
python3 tools/mocap_library.py readme /mnt/data2/mocap
```

- `add` descarga con reintentos y continuación, guarda el archivo en `original/`, extrae solo los formatos de datos a `datos/`, anota el origen en el manifiesto y regenera `FUENTE.md`, `README.md` y `fuentes.json`.
- `adopt` copia archivos que ya existían (no pisa los que están) y anota de dónde vinieron.
- `check` revisa que cada carpeta de `fuentes/` esté en el registro y tenga `FUENTE.md`, `manifest.json` y `datos/`. También revisa que no sobren archivos y que cada archivo de `datos/` coincida con su suma. Si algo no calza, termina con error.
- Si un archivo de `datos/` cambió, `add` y `adopt` se niegan a seguir hasta que se restaure.

## Hornear desde la biblioteca

`motion_bake.py --mocap /mnt/data2/mocap` busca cada toma por nombre dentro de `fuentes/<source>/datos/`, donde `source` es el campo de la receta. Da igual si la fuente usa subcarpetas, como el zip completo de CMU. Con una carpeta común en vez de una biblioteca, las rutas siguen siendo relativas a ella, como antes. Los clips horneados llevan en sus metadatos la fuente, la licencia y la atribución. Al publicar, la atribución va en los créditos.
