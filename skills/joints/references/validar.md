# Validar, corregir y mostrar

## `check`, `fix` y `pose`

| Comando | Qué hace | Código de salida |
|---|---|---|
| `check A.glb [--limits L] [--tolerance 0.5] [--json] [--all]` | Informa por clip, hueso y cuadro los ángulos y cuántos grados sobran en cada eje, peor primero | 0 sin violaciones, 1 con violaciones, 2 por error (archivo, tabla o versión) |
| `fix A.glb [--limits L] --out B.glb` | Recorta cada cuadro clave de rotación y escribe un GLB nuevo; el original no se toca | 0 (2 por error) |
| `pose P.json --limits L (--rest R.glb \| --delta) [--json] [--all]` | Revisa un JSON `{hueso: [x, y, z, w]}`; con `--rest` son rotaciones locales, con `--delta` ya son deltas | 0, 1 o 2 igual que `check` |

Sin `--limits`, `check` y `fix` usan la tabla del propio archivo. Una animación exportada desde otra herramienta suele no traerla: pasar el GLB del personaje con `--limits`. Los huesos se emparejan por nombre de nodo y la rotación del nodo en ese archivo es el reposo. `fix` normaliza los cuaterniones, mantiene su continuidad de signo y deja intactos los cuadros que ya estaban dentro.

En un flujo automático: `check` y, si sale 1, `fix` y `check` de nuevo sobre la salida. Con `--json` el informe trae `violation_count`, `bones` y `violations` (clip, hueso, cuadro, tiempo, ángulos y `excess`).

## Lámina de poses extremas

```bash
bash "$ROOT/tools/joint_limits_sheet.sh" CARPETA_DEL_PERSONAJE "$PWD/limites"
```

`CARPETA_DEL_PERSONAJE` es la salida de `scripts/create.py`, con `<nombre>-<triángulos>.blend` y el `.glb` del mismo nombre. Toma el `.blend` de menos triángulos (o el que dé `--blend`). Escribe `lamina_limites.png`, un PNG por celda (`<pose>_pedido.png`, `<pose>_limites.png`) e `informe.json` con los ángulos y el exceso de cada hueso. La lámina pone en la misma fila "pedido" (ángulos sin recortar) y "con límites", con el exceso máximo en grados.

| Opción | Efecto | Por omisión |
|---|---|---|
| `--poses ARCHIVO` | Poses propias en el formato de `examples/Limites/poses_extremas.json` | las ocho extremas de ese archivo |
| `--size N` | Ancho de cada celda en px (el alto es 1,25 veces) | 360 |
| `--samples N` | Muestras de Cycles | 12 |
| `--only a,b` | Solo esas poses (nombres del archivo) | todas |
| `--blend ARCHIVO` | Un `.blend` concreto | el de menos triángulos |

Calidad alta, por ejemplo en una máquina con GPU (se usa si Blender la encuentra; si no, CPU):

```bash
bash "$ROOT/tools/joint_limits_sheet.sh" CARPETA_DEL_PERSONAJE "$PWD/limites_hq" --size 800 --samples 128
```

A 360 px y 12 muestras, las ocho poses (16 imágenes) tardan del orden de 20 s en CPU de 4 núcleos con un personaje de 30 000 triángulos.

Una pose del archivo es `{"name", "title", "camera": {"azimuth", "elevation"}, "bones": {hueso: {"flex", "abd", "twist"}}}`. Los ángulos son anatómicos, en grados desde el neutro; los que se omiten valen 0 y los huesos que no se listan quedan en el reposo. El azimut 0 mira al personaje de frente, +90 desde su izquierda y −90 desde su derecha. Elegir la cámara para que el problema se vea: de costado para flexiones, de frente para giros y abducciones. Los nombres de hueso son los de la tabla (`RightUpperArm`, `LeftLowerLeg`, `Head`, `Spine`...); la herramienta rechaza un hueso que no exista o sea libre.

## Revisar la lámina

Abrir el PNG y comprobar: las celdas "con límites" muestran una pose humana (brazo atrás hasta unos 50°, codo recto, cabeza girada unos 35°, columna casi recta), las de "pedido" muestran el defecto y la etiqueta de cada celda dice un exceso mayor que 0 en "pedido" y 0 en "con límites".

## Comprobación de ejes

`python3 -B -m unittest discover -s tests -p "test_joint_limits_sheet.py"` incluye la prueba que compara, para las poses del archivo, la posición de cada articulación en Blender contra la cinemática del GLB (`reposo · delta`): coinciden por debajo de una centésima de milímetro. Para repetirla a mano sobre un personaje: `blender -b X.blend -P "$ROOT/tools/joint_limits_sheet.py" -- SALIDA --verify-axes`.
