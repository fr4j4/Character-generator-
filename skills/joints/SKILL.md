---
name: character-joints
description: Respetar los límites articulares anatómicos de los personajes del generador al animarlos con cualquier método (IK, retarget, animación procedural, captura de movimiento o cuadros clave) y en cualquier motor (three.js, Godot, Unity, Blender). Usar cuando el pedido toca el movimiento del cuerpo, brazos, piernas, cabeza, columna, muñecas o pies, cuando una animación deja un brazo detrás de la espalda, una muñeca o un codo al revés, un cuello girado de más, o cuando hay que validar o corregir un GLB animado, o mostrar el antes y después de los límites.
---

# Límites articulares

Cada personaje lleva dentro del GLB cuánto puede girar cada articulación (rangos de un adulto escalados por `joint_laxity`). Quien anima sin esos límites obtiene brazos tras la espalda, codos hiperextendidos y muñecas imposibles. La regla es una: **recortar cada rotación con los límites del propio personaje antes de mostrarla o exportarla**.

## Cuándo usarla

Siempre que algo mueva huesos de un personaje generado y no sea el reposo: IK, retarget desde otro rig, animación procedural, mocap, cuadros clave a mano o clips de otra fuente, en el motor que sea. No hace falta para las poses de mano de `--poses` (el generador ya las recorta, ver [character-hands](../hands/SKILL.md)).

## Dónde están los datos

| Lugar | Contenido |
|---|---|
| `scenes[0].extras.joint_limits` del GLB | Tabla completa con cabecera (`schema`, `version`, `laxity`, `joints`) |
| `nodes[i].extras.joint_limit` del GLB | La entrada de ese hueso. En three.js: `bone.userData.joint_limit` |
| `<nombre>-control.json` | La misma tabla en `joint_limits` de cada LOD |
| Propiedad `joint_limits` del objeto armadura del `.blend` | La tabla como texto JSON (`json.loads(arm['joint_limits'])`) |

Comprobar `schema` y `version` antes de usarla. El contrato completo (ejes, neutros, sentidos, rangos) está en [docs/joint_limits.md](../../docs/joint_limits.md). Los huesos `Root` y `Hips` son libres.

## Preparación

1. `ROOT` es la carpeta del generador, dos niveles arriba de este archivo: la que contiene `scripts/` y `tools/`. Asignar su ruta absoluta y usar rutas absolutas.
2. Para validar o corregir basta `python3` con `numpy`. Para la lámina hace falta además `blender` (4.3) y `pillow`.
3. El personaje debe venir de una versión del generador que embebe los límites. Si falta la tabla, `scripts/joint_limits.py` lo dice (`el GLB no trae scenes[0].extras.joint_limits`): regenerar el personaje.

## Camino rápido

| Pedido | Qué hacer |
|---|---|
| Animar con IK o procedural en three.js | `clampBone` de `tools/joint_limits.mjs` después de cada iteración ([references/motor.md](references/motor.md)) |
| Otro motor | Portar el recorte de la sección "Recorte" del contrato; sus pasos son pocos y no dependen de nada ([references/motor.md](references/motor.md)) |
| Saber si un GLB animado respeta los límites | `python3 -B "$ROOT/scripts/joint_limits.py" check animacion.glb --limits personaje.glb` |
| Corregir ese GLB | `python3 -B "$ROOT/scripts/joint_limits.py" fix animacion.glb --limits personaje.glb --out corregida.glb` |
| Revisar una pose suelta | `python3 -B "$ROOT/scripts/joint_limits.py" pose pose.json --limits personaje.glb --rest personaje.glb` |
| Mostrar el antes y después | `bash "$ROOT/tools/joint_limits_sheet.sh" CARPETA_DEL_PERSONAJE "$PWD/limites"` |
| Persona más rígida o más laxa | `--joint-laxity 0.9` o `1.1` al generar (`joint_laxity`, de 0,85 a 1,15); la tabla ya sale escalada |

## Flujo

1. Cargar la tabla del personaje que se anima, no una de otro. Cada receta tiene la suya porque `joint_laxity` cambia los rangos y el reposo cambia el neutro.
2. Guardar la rotación de reposo de cada hueso al cargar el modelo, antes de aplicar ninguna animación. Es la `rotation` del nodo en el GLB.
3. En el bucle de animación: resolver (IK, retarget, mezcla), recortar cada hueso movido con la entrada de su propio nombre y recién entonces dibujar o muestrear. En un IK iterativo se recorta dentro de cada iteración, no al final: si no, el solucionador converge a una pose que el recorte deshace y el efector queda lejos del objetivo.
4. Tratar un recorte como información: si el efector no llega al objetivo, la pose pedía algo imposible. Cambiar el objetivo, mover la cadena de arriba (cadera, tronco) o aceptar que no llega. No ensanchar los rangos.
5. Al exportar un clip, validarlo con `check` (sale con código 1 si hay violaciones) y, si el recorte es aceptable, corregirlo con `fix`. Un GLB corregido vuelve a pasar `check` con código 0.
6. Para entregar prueba visual, generar la lámina y abrir el PNG ([references/validar.md](references/validar.md)).

## Criterios de calidad

- `check` con la tolerancia por omisión (0,5°) termina con código 0 en todo clip entregado.
- Ningún recorte deja la pose irreconocible: si `fix` cambia más de unos pocos grados en muchos cuadros, el clip viene de un rig con otras proporciones y conviene rehacer el retarget.
- El recorte se aplica a todos los huesos con entrada, incluidos cuello, cabeza, columna, pies y dedos.
- Las poses extremas de la lámina quedan dentro de los rangos y se leen como humanas.

## Límites

- Los rangos son los activos típicos de un adulto, por articulación. No hay límites entre articulaciones (el codo no sabe dónde está el hombro) ni colisiones del cuerpo con sí mismo: un brazo dentro de rango puede igualmente atravesar el torso.
- Los cuadros clave se recortan uno a uno; la interpolación entre dos cuadros válidos puede salir apenas del rango. Muestrear a la tasa final y volver a validar.
- `fix` solo recorta rotaciones de huesos con entrada; no cambia traslaciones ni escalas.
- La lámina usa la cámara y la luz del `.blend`, con la pose aplicada por hueso. No simula ropa ni cabello: son parte de la malla y siguen al hueso.
