---
name: character-hands
description: Posar y animar las manos de un personaje del generador con anatomía real (puño, señalar, pinza, OK, pulgar arriba, paz, garra, contar con los dedos, gestos propios y transiciones entre poses), hornear las poses como clips del GLB, revisar la piel de dedos, uñas y membranas en primeros planos y grabar videos de manos. Usar cuando el pedido menciona manos, dedos, un gesto de la mano, agarrar, señalar, saludar o contar, para un personaje ya generado o por generar. Para que el personaje hable mientras gesticula, usar también character-face.
---

# Manos de personajes

Las manos se posan con datos, no a mano en Blender. Una pose es un JSON con valores entre 0 y 1 por dedo y ángulos opcionales. El generador la convierte a grados, recorta lo que la anatomía no permite y la hornea como clip del GLB.

## Qué se puede hacer

| Capacidad | Herramienta | Guía |
|---|---|---|
| Usar 10 poses incluidas: `relaxed`, `open`, `flat`, `fist`, `point`, `pinch`, `ok`, `thumbs_up`, `peace`, `claw` | `presets/hand_poses.json` | [poses.md](references/poses.md) |
| Crear gestos propios por dedo, muñeca o articulación | `scripts/hand.py` | [poses.md](references/poses.md) |
| Animar: clips con llaves para la mano derecha, la izquierda o las dos | `create.py --poses` | [poses.md](references/poses.md) |
| Revisar piel, uñas y membranas de cerca | `tools/hand_closeups.sh` | [verificacion.md](references/verificacion.md) |
| Grabar videos: muestra de poses, catálogo con textos, piedra, papel o tijera | `tools/hand_video.sh`, `tools/hand_scenes.sh` | [videos.md](references/videos.md) |
| Gesticular mientras el personaje habla | Clip de mano más pista de habla | [cara-y-manos.md](../face/references/cara-y-manos.md) |

## Preparación

1. `ROOT` es la carpeta del generador, dos niveles arriba de este archivo: la que contiene `scripts/`, `tools/` y `presets/`. Asignar su ruta absoluta (`ROOT=/ruta/al/generador`) y usar rutas absolutas.
2. Comprobar `python3 -c "import numpy,scipy,PIL"`, `blender -v` (4.3 de preferencia) y, para videos, `ffmpeg -version`.
3. Trabajar en una carpeta de salida nueva, fuera del repositorio. `create.py` no escribe sobre un personaje que ya existe en la carpeta.

## Camino rápido

En los comandos, `X.blend` es el archivo generado, por ejemplo `salida/Ana-150000.blend`.

| Pedido | Qué hacer |
|---|---|
| Ver qué poses hay | `python3 -B "$ROOT/scripts/create.py" --list-poses` |
| Probar una pose sin Blender | `python3 -B "$ROOT/scripts/hand.py" '{"preset":"fist","index":{"curl":0}}'` |
| Saber si la pose pide algo imposible | Agregar `--strict`: falla y dice qué articulación se pasa |
| Personaje con poses horneadas | `python3 -B "$ROOT/scripts/create.py" --out "$PWD/salida" --preset ana --triangles 150000 --poses "$PWD/poses.json"` |
| Probar con el archivo de ejemplo | El mismo comando con `--poses "$ROOT/examples/Manos/poses.json"` (clips `gallery`, `grab` y `count`) |
| Presets propios | En `"presets"` del archivo de clips, o en un JSON aparte con `--pose-presets /ruta/presets.json` |
| Persona más rígida o más laxa | `--joint-laxity 0.9` o `--joint-laxity 1.1` (receta `joint_laxity`, de 0,85 a 1,15; escala todo el cuerpo, no solo la mano) |
| Revisar la piel de cerca | `bash "$ROOT/tools/hand_closeups.sh" X.blend "$PWD/revision" rest,2,3,4 gallery` (cuadros del clip `gallery` del ejemplo: `open`, `flat` y `fist`) |
| Video de muestra de poses | `bash "$ROOT/tools/hand_video.sh" "$PWD/video"` |
| Catálogo de poses con textos | `bash "$ROOT/tools/hand_scenes.sh" catalog "$PWD/video"` |
| Dos manos jugando piedra, papel o tijera | `bash "$ROOT/tools/hand_scenes.sh" rps "$PWD/video"` |

## Flujo

1. Leer [references/poses.md](references/poses.md) antes de la primera pose: tabla de gestos, capas, rangos, acoplamientos y formato de clips.
2. Partir del preset más cercano y cambiar solo lo pedido: un dedo con `curl`, la apertura con `spread`, el pulgar con `opposition`, la muñeca con `wrist`, un ángulo con `overrides`. Un preset es un punto de partida, no un límite.
3. Resolver la pose con `scripts/hand.py`. Si devuelve avisos `POSE_LIMIT` o `POSE_COUPLING`, la pose pedía algo imposible: cambiar la pose. No ampliar los rangos de `scripts/hand.py` para que pase.
4. Escribir el archivo de clips y generar con `--poses`. Cada clip queda como acción `pose_<clip>` en el `.blend` y como animación en el GLB.
5. Leer `hands` en `*-control.json` con el programa de [references/verificacion.md](references/verificacion.md): `warnings` debe estar vacío y `contacts` bajo los topes (3 mm entre dedos, 6 mm del pulgar contra un dedo, 4 mm contra la palma). Un contacto mayor significa que la piel se atraviesa: abrir un poco el dedo o bajar su `curl`.
6. Revisar en primeros planos con `tools/hand_closeups.sh` cada pose entregada y abrir la lámina. Seguir la lista de [references/verificacion.md](references/verificacion.md).
7. Para animación o video, seguir [references/videos.md](references/videos.md). Probar unos cuadros sueltos antes de grabar todo.

## Criterios de calidad

- La pose se reconoce de un vistazo y desde el ángulo del plano: un `point` de frente a la cámara no se lee, de lado sí.
- Una mano viva no es un bloque: los dedos se escalonan (el meñique cierra algo más que el índice) y el pulgar toma su lugar. Los presets ya lo hacen; conservarlo al retocar.
- La muñeca acompaña al gesto: extendida al abrir o frenar (`flex` negativo), algo flexionada al cerrar o pinzar.
- Entre gestos la mano vuelve a `relaxed`, nunca a `flat`, que se ve rígida.
- Las transiciones duran al menos 12 cuadros a 24 fps y cada pose se sostiene lo suficiente para leerse.
- `warnings` vacío, contactos bajo los topes y ningún defecto de la lista visual.

## Usar las poses en otro motor

El GLB trae cada clip como animación `pose_<clip>`. Para posar en tiempo real sin clips, el informe da por hueso `flex_axis`, `abd_axis`, `rest_flex` y `rest_abd`. Girar el hueso `θ − rest` grados sobre su eje da el ángulo anatómico `θ`: primero flexión y después abducción, ambas sobre los ejes del reposo. Con `scripts/hand.py` se obtienen los ángulos de cualquier pose.

## Entregar

Entregar el GLB, el `.blend`, el archivo de poses y la lámina de primeros planos. Decir qué poses se recortaron y por qué. Si hay video, informar duración, resolución y muestras.

## Límites

- Los clips mueven la muñeca y los dedos. El brazo no se anima: las herramientas de `tools/` lo levantan a una posición fija para mostrar la mano.
- Sin hueso de giro del antebrazo: pronación y supinación no existen, y la muñeca solo flexiona y se desvía.
- La palma no se ahueca: faltan los metacarpianos de anular y meñique.
- Agarrar un objeto, señalar un punto o tocar con la yema se escriben como poses. No hay solucionador automático ni contacto con objetos.
- Las herramientas de `tools/` muestran la mano derecha (y la de un segundo jugador en `rps`). La mano izquierda se posa igual, con `left` o `both`, y se comprueba con los contactos del informe.
- `hand_video.sh` y `hand_scenes.sh` usan a Mateo y los planes de `examples/Manos/`. Para otro personaje u otro plan se llama a Blender directamente ([references/videos.md](references/videos.md)).
