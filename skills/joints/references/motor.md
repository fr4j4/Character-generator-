# Leer y aplicar los límites en un motor

## Entrada de un hueso

```json
{"axes": {"flex": [x,y,z], "abd": [x,y,z], "twist": [x,y,z]},
 "neutral": [x,y,z,w], "rest": {"flex": 0, "abd": 0, "twist": 0},
 "range": {"flex": [lo,hi], "abd": [lo,hi], "twist": [lo,hi]}}
```

Cuaterniones `[x, y, z, w]` y ángulos en grados. `rotación_local = reposo · delta`, `delta = neutral · anatómica`. Sentidos de cada eje: tabla "Sentidos" de [docs/joint_limits.md](../../../docs/joint_limits.md).

## three.js

`GLTFLoader` deja la tabla en `gltf.scene.userData.joint_limits` y la entrada de cada hueso en `bone.userData.joint_limit`. `tools/joint_limits.mjs` no tiene dependencias y exporta `clamp`, `clampBone`, `compose`, `decompose`, `clampAngles` y `limitsFromGltf`.

```js
import { clampBone, limitsFromGltf } from './tools/joint_limits.mjs';

const table = limitsFromGltf(gltf);                 // comprobar table.schema y table.version
const rest = new Map();
gltf.scene.traverse((o) => { if (o.isBone) rest.set(o, o.quaternion.clone()); });

function solveStep(chain, target) {
  ikIteration(chain, target);                        // el solucionador propio
  for (const bone of chain) clampBone(bone, rest.get(bone));   // dentro de la iteración
}
```

`clampBone` recorta `bone.quaternion` en el sitio y devuelve el informe (`info.excess` en grados, `info.angles`) o `null` si el hueso no tiene entrada. Con `AnimationMixer`, llamarlo después de `mixer.update(dt)` y antes de dibujar.

## Cualquier otro motor

1. Leer la tabla del GLB (extras de la escena) y comprobar `schema` y `version`.
2. Guardar la rotación de reposo de cada hueso.
3. Tras cada resolución de IK o de animación, para cada hueso con entrada: `delta = conjugado(reposo) · rotación_local`; `anatómica = conjugado(neutral) · delta`; separar giro (alrededor de `axes.twist`) y balanceo; leer `f`, `a` y `t` del balanceo sobre `axes.flex` y `axes.abd`; recortar `t` a `range.twist` y `(f, a)` a la elipse por cuadrante; recomponer y deshacer los pasos. El detalle exacto, con casos límite, está en la sección "Recorte" del contrato y en `scripts/joint_limits.py` (`decompose`, `clamp_angles`, `compose`), que es la referencia.
4. Portar con una prueba de paridad: mismos cuaterniones de entrada y salida que `scripts/joint_limits.py`. `tests/test_joint_limits.py` hace eso con la versión JavaScript.

## Python

```python
import sys; sys.path.insert(0, f'{ROOT}/scripts')
import joint_limits as J
table = J.load_limits('personaje.glb')          # también -control.json o la tabla suelta
entry = table['joints']['RightLowerArm']
delta, info = J.clamp(entry, delta_local)       # info['excess'], info['angles']
```

`J.compose(entry, flex, abd, twist)` arma un delta desde ángulos anatómicos y `J.clamp_angles` recorta los ángulos sin pasar por cuaterniones. Con `joint_limits.py` en Blender, el delta `[x, y, z, w]` de la tabla es el `rotation_quaternion` `(w, x, y, z)` del hueso de pose sin conversión de ejes (se verifica en `tests/test_joint_limits_sheet.py`).
