# Rig facial básico (`face_rig`)

Opcional. La clave de receta `face_rig` vale `none` (por defecto: 53 huesos, geometría idéntica a la de siempre) o `basic`.

```bash
python scripts/create.py --out salida --preset ana --face-rig basic --portrait
python scripts/face.py smile        # valores de una expresión
```

## Qué agrega `basic`

- **3 huesos** hijos de `Head`: `Jaw` (articulación temporomandibular a mentón), `LeftEye` y `RightEye` (centro del globo ocular). Izquierda es +x del personaje. El eje X local de estos huesos coincide con el X del mundo: rotar `Jaw` sobre X abre la boca; `LeftEye`/`RightEye` giran sobre Z (guiñada) y X (cabeceo). Total: 56 huesos.
- **Boca abierta en la piel** bajo los labios, con interior: cavidad (`Boca`), dientes superiores e inferiores (`Dientes`) y láminas internas de labio (materiales `Labio` y `Bermellón`). Todo queda detrás de la superficie (margen medido al generar). La piel del rostro conserva toda su resolución en todos los niveles, pero su presupuesto de triángulos se descuenta como antes.
- **Globos oculares** con esclerótica extendida bajo los párpados, para girar ±12° de guiñada y ±10° de cabeceo sin huecos. Sus materiales pesan 1 al hueso del ojo según el signo de x.
- **Pesos de mandíbula** calculados en coordenadas de origen, por lo que siguen a todos los controles del rostro. Labio superior 0, inferior 1, dientes inferiores 1, el resto según una frontera que sigue la línea de los labios y baja hacia el ángulo mandibular.
- **12 morfos** (shape keys / morph targets glTF, nombres ARKit): `eyeBlinkLeft/Right`, `browInnerUp`, `browDownLeft/Right`, `browOuterUpLeft/Right`, `mouthSmileLeft/Right`, `mouthFrownLeft/Right`, `mouthPucker`. Se aplican a piel, cejas, pestañas, labios y barba, nunca a los globos oculares; los de boca tampoco a `Boca` ni `Dientes`.

`report['face']` del `-control.json` lista huesos y morfos. `verify.py` acepta 53 huesos o 56 con los tres nombres bajo `Head` y los 12 morfos en la piel del rostro.

## Expresiones

`presets/face_expressions.json` contiene `neutral, smile, sad, angry, surprised, blink, wink_left, wink_right, pucker, talk_a, talk_o`. Cada una asigna valores a los morfos (0..1) y a `jaw_open` (grados, 0..25), `eye_yaw` (±12, positivo hacia la izquierda del personaje) y `eye_pitch` (±10, positivo hacia arriba).

`face.resolve(spec, presets)` acepta un nombre o un objeto `{"base": "smile", "jaw_open": 6, "strength": 0.5}`. Devuelve valores limitados a su rango y redondeados, y una lista de avisos (clave desconocida, valor fuera de rango, ciclo de bases). Las bases se encadenan. `strength` (0..1) multiplica el resultado.

Para personalizar sin tocar el repositorio, crear un JSON con sus propios presets y pasarlo: `python scripts/face.py mio --presets mios.json` (los nombres repetidos reemplazan a los incluidos). En Blender, `face.apply_pose(None, valores)` pone los shape keys y gira `Jaw` y los ojos del personaje abierto.

## Personalizar más allá de los presets

Los campos de desplazamiento viven en `scripts/face.py` (`field`, `_blink`, `_smile`...) y se evalúan en coordenadas de origen del rostro; agregar un morfo es añadir su nombre a `MORPHS` y un caso en `field`. Los pesos de mandíbula están en `jaw_weights`. Un cambio de control (`mouth`, `eye_size`...) se refleja solo, porque el desplazamiento pasa por la misma cadena de deformaciones que la malla.

## Límites conocidos

- Es un rig básico: la abertura de la boca es angulosa, sin lengua y con dientes en láminas; las comisuras no se separan con la mandíbula tan suavemente como en un rig profesional.
- Con la boca muy abierta (25°) la barbilla puede acercarse al cuello, que sigue a `Head`.
- Los morfos no incluyen `jawOpen` ni la mirada: son huesos.
- Con 30.000 triángulos la abertura es de baja resolución; la piel alrededor de la boca se protege al reducir la malla.
- El cabello no sigue las cejas.
