# Límites articulares del cuerpo (formato `character-joint-limits`, versión 1)

El generador calcula, para cada hueso del rig, cuánto puede girar su articulación según la anatomía de un adulto, escala esos rangos con `joint_laxity` y los guarda dentro del GLB. Cualquier motor (three.js, Godot, Unity, Blender) puede leerlos para que un IK, un retarget o una animación procedural no deje un brazo detrás de la espalda ni una muñeca doblada al revés.

Este documento es el contrato. El código que lo produce está en `scripts/joints.py`, el resolvedor de referencia en `scripts/joint_limits.py` (Python) y `tools/joint_limits.mjs` (JavaScript, sin dependencias).

## Dónde están los datos

| Lugar | Contenido |
|---|---|
| `scenes[0].extras.joint_limits` del GLB | Cabecera y tabla completa: `{"schema": "character-joint-limits", "version": 1, "laxity": 1.0, "units": "deg", "rotation": "local_delta", "joints": {nombre: entrada}}` |
| `nodes[i].extras.joint_limit` del GLB | La entrada de ese hueso (la misma de la tabla). En three.js queda en `bone.userData.joint_limit` |
| `<nombre>-control.json` | Copia de la tabla en `joint_limits` de cada LOD (es la misma en todos) |

En three.js, `GLTFLoader` deja la tabla en `gltf.scene.userData.joint_limits`.

Un lector debe comprobar `schema` y `version`. Una versión mayor distinta no es compatible. Los campos nuevos que no conozca se ignoran.

## Convención de rotación

Las rotaciones se expresan en el espacio local de cada hueso (el nodo del GLB), como un **delta respecto del reposo** (la pose con que se exportó el GLB):

```
rotación_local = rotación_de_reposo · delta
delta          = neutral · anatómica
```

- `rotación_de_reposo` es la `rotation` del nodo en el GLB.
- `neutral` (en la entrada) es el delta que lleva el hueso del reposo a la **posición anatómica neutra** de esa articulación (ángulos 0 de la tabla). Para los huesos que ya están en neutro es la identidad.
- `anatómica` es la rotación medida desde el neutro, en el marco del hueso ya en neutro. Es la que se limita.

Los cuaterniones van como `[x, y, z, w]`, igual que en glTF.

### Ejes y descomposición

Cada entrada trae tres ejes unitarios en ese marco (`axes.flex`, `axes.abd`, `axes.twist`). `twist` es el eje del hueso (de la cabeza a la cola, o al revés cuando hace falta que el giro positivo cumpla la tabla de Sentidos en ese lado: por ejemplo, la rotación interna del brazo derecho es contraria a la del izquierdo); `flex` y `abd` son perpendiculares a él y entre sí.

La rotación anatómica se descompone en **giro y balanceo** (swing-twist) alrededor de `twist`:

```
anatómica = balanceo · giro
giro      = rotación alrededor de axes.twist en el ángulo t
balanceo  = rotación cuyo vector (eje · ángulo, en radianes) es f·axes.flex + a·axes.abd
```

`f`, `a` y `t` en grados son los ángulos anatómicos `flex`, `abd` y `twist` de la articulación. Para componer, se hace al revés: giro primero, balanceo después.

### Recorte (clamp)

1. `t` se recorta a `range.twist`.
2. `(f, a)` se recorta a una **elipse por cuadrante**: el semieje de flex es `range.flex[1]` si `f ≥ 0` y `−range.flex[0]` si `f < 0`; lo mismo para abd. Si el punto queda fuera, se lleva al borde en línea recta hacia el origen. Si un semieje es 0, esa componente queda en 0 y la otra se recorta a su intervalo.
3. Se recompone y `delta = neutral · anatómica_recortada`.

Todo rango contiene el 0, así que el neutro siempre es válido.

## Entrada por hueso

```json
{
  "axes":    {"flex": [x, y, z], "abd": [x, y, z], "twist": [x, y, z]},
  "neutral": [x, y, z, w],
  "rest":    {"flex": 0.0, "abd": 0.0, "twist": 0.0},
  "range":   {"flex": [lo, hi], "abd": [lo, hi], "twist": [lo, hi]}
}
```

- `rest`: ángulos anatómicos de la pose de reposo, en grados (informativo: es la inversa de `neutral`).
- `range`: grados desde el neutro, ya multiplicados por `laxity`.
- Los huesos sin límite (`Root`, `Hips`) llevan `{"free": true}` y nada más.

Los números se redondean: ejes y cuaterniones a 6 decimales, ángulos a 0,01°. La misma receta da los mismos bytes.

## Sentidos

Valor positivo de cada eje, con el personaje de frente (su izquierda es +X en el generador, su frente +Y y arriba +Z; en el GLB: izquierda +X, arriba +Y, frente +Z). "Hacia afuera" es alejándose de la línea media del cuerpo en ese lado.

| Hueso | flex + | abd + | twist + |
|---|---|---|---|
| Spine, Chest, UpperChest, Neck, Head | se inclina hacia adelante | se inclina hacia la izquierda del personaje | gira la cara hacia la izquierda del personaje |
| Shoulder (clavícula) | protracción: la punta va hacia adelante | elevación: la punta sube | rotación hacia adelante del borde superior |
| UpperArm (hombro) | el codo va hacia adelante | el codo va hacia afuera | rotación interna: con el codo a 90°, la mano va hacia el vientre |
| LowerArm (codo y antebrazo) | flexión: la muñeca se acerca al hombro | (sin movimiento) | pronación: desde el pulgar arriba, la palma mira hacia abajo |
| Hand (muñeca) | flexión hacia la palma | desviación cubital: hacia el meñique | (sin movimiento) |
| Dedos y pulgar | los de `scripts/hand.py`: flex hacia la palma; abd hacia el pulgar (dedos) o fuera del plano de la palma (pulgar, carpometacarpiana) | | (sin movimiento) |
| UpperLeg (cadera) | la rodilla va hacia adelante | la rodilla va hacia afuera | rotación interna: la punta del pie va hacia adentro |
| LowerLeg (rodilla) | flexión: el talón va hacia atrás | (sin movimiento) | rotación interna |
| Foot (tobillo) | flexión plantar: la punta baja | aducción: la punta va hacia adentro | inversión: la planta mira hacia adentro |
| Toes | flexión: la punta de los dedos baja | (sin movimiento) | (sin movimiento) |
| Jaw | abre la boca | lateral hacia la izquierda del personaje | (sin movimiento) |
| LeftEye, RightEye | mira hacia abajo | mira hacia la izquierda del personaje | (sin movimiento) |

## Neutros

| Hueso | Posición neutra |
|---|---|
| Columna, cuello y cabeza | La del reposo (erguido) |
| Shoulder | La del reposo |
| UpperArm | Brazo colgando vertical junto al cuerpo; el eje de flexión del codo es horizontal y transversal (el antebrazo flexionado iría hacia adelante) |
| LowerArm | Codo extendido en línea con el brazo; antebrazo en posición media (pulgar hacia adelante con el brazo colgando) |
| Hand y dedos | Los ejes y ángulos de reposo de `scripts/hand.py` (`axes`, `rest_flex`, `rest_abd`) |
| UpperLeg | Muslo vertical; rótula hacia adelante |
| LowerLeg | Rodilla extendida en línea con el muslo |
| Foot | Pie a 90° de la pierna, apuntando hacia adelante |
| Toes, Jaw, ojos | La del reposo |

## Rangos de un adulto con `joint_laxity` 1,0

Grados desde el neutro. Rangos activos típicos de adulto; la columna y el cuello reparten su rango total entre sus huesos.

| Hueso | flex | abd | twist |
|---|---|---|---|
| Spine | −10 … 25 | −10 … 10 | −5 … 5 |
| Chest | −10 … 20 | −10 … 10 | −12 … 12 |
| UpperChest | −8 … 15 | −8 … 8 | −15 … 15 |
| Neck | −30 … 25 | −25 … 25 | −40 … 40 |
| Head | −25 … 20 | −15 … 15 | −35 … 35 |
| Shoulder | −15 … 25 | −10 … 35 | −10 … 10 |
| UpperArm | −50 … 170 | −30 … 170 | −90 … 70 |
| LowerArm | 0 … 145 | 0 … 0 | −85 … 80 |
| Hand | −70 … 80 | −20 … 30 | 0 … 0 |
| Dedos y pulgar | los de `hand.JOINTS` | los de `hand.JOINTS` (0 … 0 si no tiene) | 0 … 0 |
| UpperLeg | −20 … 120 | −25 … 45 | −45 … 40 |
| LowerLeg | 0 … 140 | 0 … 0 | −10 … 10 |
| Foot | −20 … 50 | −10 … 20 | −15 … 35 |
| Toes | −60 … 40 | 0 … 0 | 0 … 0 |
| Jaw | 0 … 30 | −8 … 8 | 0 … 0 |
| LeftEye, RightEye | −25 … 25 | −35 … 35 | 0 … 0 |

`joint_laxity` (0,85 a 1,15) multiplica los dos extremos de cada rango. Un 0 queda en 0, así que un codo nunca se hiperextiende.

## Validar y corregir

```bash
python3 scripts/joint_limits.py check personaje.glb                 # animaciones del propio GLB
python3 scripts/joint_limits.py check animacion.glb --limits personaje.glb
python3 scripts/joint_limits.py fix animacion.glb --limits personaje.glb --out corregida.glb
python3 scripts/joint_limits.py pose pose.json --limits personaje-control.json
```

`check` informa, por clip, hueso y cuadro, los ángulos anatómicos y cuántos grados sobran en cada eje. `fix` recorta cada cuadro clave de rotación y escribe un GLB nuevo. `pose` revisa un JSON `{hueso: [x, y, z, w]}` de rotaciones locales.

En three.js:

```js
import { clampBone } from './tools/joint_limits.mjs';
// Después de cada iteración del IK, para cada hueso que movió:
clampBone(bone, restQuaternions.get(bone));
```
