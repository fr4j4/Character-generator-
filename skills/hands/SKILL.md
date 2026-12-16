---
name: character-hands
description: Posar y animar las manos de un personaje del generador con anatomía real (puño, señalar, pinza, OK, gestos propios y transiciones), revisar la piel de dedos, uñas y membranas en primeros planos y grabar videos de manos. Usar cuando el pedido es sobre manos o gestos de un personaje ya generado o por generar.
---

# Manos de personajes

Las manos se posan con datos, no a mano en Blender. Una pose es un JSON con valores entre 0 y 1 por dedo y ángulos opcionales. El generador la convierte a grados, recorta lo que la anatomía no permite y la hornea como clip del GLB. Esta skill usa el generador de la skill general `crear-personajes-3d`.

## Preparación

1. `SKILL` es la carpeta de este archivo y `ROOT` la carpeta dos niveles arriba, la del generador. Usar rutas absolutas.
2. Comprobar `python3 -c "import numpy,scipy,PIL"`, `blender -v` (4.3 de preferencia) y, para videos, `ffmpeg -version`.
3. Trabajar en una carpeta de salida nueva, fuera del repositorio.

## Camino rápido

| Pedido | Qué hacer |
|---|---|
| Ver qué poses hay | `python3 -B "$ROOT/scripts/create.py" --list-poses` |
| Probar una pose sin Blender | `python3 -B "$ROOT/scripts/hand.py" '{"preset":"fist","index":{"curl":0}}'` |
| Personaje con poses horneadas | `python3 -B "$ROOT/scripts/create.py" --out "$PWD/salida" --preset ana --poses /ruta/poses.json` |
| Fallar en vez de recortar | Agregar `--strict` |
| Presets propios | Agregar `--pose-presets /ruta/presets.json` |
| Persona más rígida o más laxa | `joint_laxity` en la receta (0.8 rígida, 1.2 laxa) |
| Revisar la piel de cerca | `bash "$ROOT/tools/hand_closeups.sh" salida/X.blend revision rest,1,35` |
| Video de poses de una mano | `bash "$ROOT/tools/hand_video.sh" video` |
| Catálogo de poses con textos | `bash "$ROOT/tools/hand_scenes.sh" catalog video` |
| Dos manos jugando piedra, papel o tijera | `bash "$ROOT/tools/hand_scenes.sh" rps video` |

## Flujo

1. Leer [references/poses.md](references/poses.md) antes de la primera pose: capas, rangos, acoplamientos y formato de clips.
2. Partir del preset más cercano y cambiar solo lo pedido: un dedo con `curl`, la apertura con `spread`, el pulgar con `opposition`, un ángulo con `overrides`. Un preset es un punto de partida, no un límite.
3. Resolver la pose con `scripts/hand.py`. Si devuelve avisos `POSE_LIMIT` o `POSE_COUPLING`, la pose pedía algo imposible: cambiar la pose. No ampliar los rangos de `scripts/hand.py` para que pase.
4. Escribir el archivo de clips y generar con `--poses`. Cada clip queda como acción `pose_<clip>` en el `.blend` y en el GLB.
5. Leer `hands` en `*-control.json`: `warnings` debe estar vacío y `contacts` bajo los topes (3 mm entre dedos, 6 mm del pulgar contra un dedo, 4 mm contra la palma). Un contacto mayor significa que la piel se atraviesa: abrir un poco el dedo o bajar su `curl`.
6. Revisar en primeros planos con `tools/hand_closeups.sh` cada pose entregada. Seguir la lista de [references/verificacion.md](references/verificacion.md).
7. Para animación o video, seguir [references/videos.md](references/videos.md). Las transiciones se interpolan en ángulos anatómicos, así que una pose intermedia también respeta los rangos.

## Usar las poses en otro motor

El GLB trae cada clip. Para posar en tiempo real sin clips, el informe da por hueso `flex_axis`, `abd_axis`, `rest_flex` y `rest_abd`. Girar el hueso `θ − rest` grados sobre su eje da el ángulo anatómico `θ`: primero flexión y después abducción, ambas sobre los ejes del reposo. Con `scripts/hand.py` se obtienen los ángulos de cualquier pose.

## Entregar

Entregar el GLB, el `.blend`, el archivo de poses y la lámina de primeros planos. Decir qué poses se recortaron y por qué. Si hay video, informar duración y resolución.

## Límites

- Sin hueso de giro del antebrazo: pronación y supinación se aproximan con la muñeca.
- La palma no se ahueca: faltan los metacarpianos de anular y meñique.
- Agarrar un objeto, señalar un punto o tocar con la yema se escriben hoy como poses. No hay solucionador automático.
- Los videos de `tools/` posan la mano derecha del personaje (y la de un segundo jugador en `rps`).
