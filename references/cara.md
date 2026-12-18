# Rig facial básico (`face_rig`)

Opcional. La clave de receta `face_rig` vale `none` (por defecto: 53 huesos, geometría idéntica a la de siempre) o `basic`.

```bash
python scripts/create.py --out salida --preset ana --face-rig basic --portrait
python scripts/face.py smile        # valores de una expresión
```

## Qué agrega `basic`

- **3 huesos** hijos de `Head`: `Jaw` (articulación temporomandibular a mentón), `LeftEye` y `RightEye` (centro del globo ocular). Izquierda es +x del personaje. El eje X local de estos huesos coincide con el X del mundo: rotar `Jaw` sobre X abre la boca; `LeftEye`/`RightEye` giran sobre Z (guiñada) y X (cabeceo). Total: 56 huesos.
- **Boca abierta en la piel** bajo los labios, con interior anatómico (medidas de un adulto medio, en cm): arcadas dentales en semielipse (estrechas y profundas, la inferior detrás de la superior) con 12 dientes por arcada (incisivos, caninos, premolares y primer molar; 8 por arcada bajo 50.000 triángulos), cada uno una superelipsoide con borde incisal más delgado; sobremordida (los incisivos superiores bajan .3 cm del cierre labial y tapan a los inferiores); encía continua del vestíbulo al paladar o al piso de la boca; mucosa interna de cada labio que sale hacia atrás y sube (o baja) al vestíbulo; lengua en reposo detrás de los incisivos inferiores, con surco medio; y un cuenco oscuro abierto hacia delante como fondo. Materiales: `Boca`, `Dientes`, `Dientes inferiores`, `Encía`, `Lengua` (más `Labio` y `Bermellón` en la mucosa). Todo queda detrás de la superficie (margen medido al generar). La piel del rostro conserva toda su resolución en todos los niveles, pero su presupuesto de triángulos se descuenta como antes.
- **Párpados** con borde de 1,5 mm de grosor apoyado en el globo, surco y pliegue orbitario arriba, párpado inferior plano y unión tangente con la piel de la cara (sin canto). Pestañas de largo real (.5 a .85 cm arriba, .3 a .4 abajo), con su propia semilla. Al parpadear, la placa tarsal baja rígida, el pliegue se despliega y las pestañas giran hacia abajo.
- **Globos oculares** esféricos, ajustados a la superficie del ojo y centrados en el hueso: giran sobre sí mismos ±12° de guiñada y ±10° de cabeceo sin acercarse a los párpados, con iris y pupila redondos. La esclerótica llega hasta el borde de la abertura más un margen que queda bajo el párpado. Sus materiales pesan 1 al hueso del ojo según el signo de x.
- **Pestañas** con material propio (`Pestañas`), separado del cabello: solo ellas giran al parpadear y las cejas no se mueven.
- **Pesos de mandíbula** calculados en coordenadas de origen, por lo que siguen a todos los controles del rostro. Un campo suave vale 0,5 en la comisura y baja hacia el ángulo mandibular; en el centro de la boca los labios se separan del todo (arriba 0, abajo .86 a 1: el labio inferior baja algo menos que los incisivos). La separación sigue `split(t) = (1-(|t|/.8)⁴)^.75` (esquinas redondeadas), de modo que las comisuras quedan unidas y se estiran. La piel bajo la mandíbula se reparte con una caída larga, sin pliegues en la mejilla. Dientes superiores 0; dientes inferiores y lengua 1.
- **31 morfos** (shape keys / morph targets glTF, nombres ARKit): parpadeo, ojos muy abiertos y entornados, mejillas, nariz, cejas, sonrisa, tristeza, labio superior e inferior, estiramiento, labios apretados, beso, embudo, mentón y labio inferior hacia dentro. Lista, magnitudes y recetas en [skills/face/references/expresiones.md](../skills/face/references/expresiones.md). Se aplican a piel, cejas, pestañas, labios y barba, nunca a los globos oculares; los de boca tampoco al interior.

`report['face']` del `-control.json` lista huesos y morfos. `verify.py` acepta 53 huesos o 56 con los tres nombres bajo `Head` y los 31 morfos en la piel del rostro.

## Expresiones

`presets/face_expressions.json` contiene 47 expresiones (catálogo en la skill [character-face](../skills/face/SKILL.md)). Cada una asigna valores a los morfos (0..1) y a `jaw_open` (grados, 0..25), `eye_yaw` (±12, positivo hacia la izquierda del personaje) y `eye_pitch` (±10, positivo hacia arriba).

`face.resolve(spec, presets)` acepta un nombre o un objeto `{"base": "smile", "jaw_open": 6, "strength": 0.5}`. Devuelve valores limitados a su rango y redondeados, y una lista de avisos (clave desconocida, valor fuera de rango, ciclo de bases). Las bases se encadenan. `strength` (0..1) multiplica el resultado.

Para personalizar sin tocar el repositorio, crear un JSON con sus propios presets y pasarlo: `python scripts/face.py mio --presets mios.json` (los nombres repetidos reemplazan a los incluidos). En Blender, `face.apply_pose(None, valores)` pone los shape keys y gira `Jaw` y los ojos del personaje abierto.

## Habla

`scripts/lipsync.py` convierte palabras con tiempos (`[{"text", "start", "end"}]`, como las entregan los servicios de voz) en una pista por cuadro: visemas del español con coarticulación, un guion de actuación que cambia la expresión en palabras concretas y gestos automáticos de cejas, mirada, cabeza y parpadeo. `tools/face_talk.sh` genera el personaje, la pista, los cuadros y el MP4 con el audio. Ejemplo en `examples/Habla/` y guía en [skills/face/references/habla.md](../skills/face/references/habla.md).

El video de habla usa 48 fps por defecto. La mirada se adelanta al giro de la cabeza, el parpadeo abre más lento de lo que cierra y la mandíbula amortigua los cambios entre sonidos. Se calcula cada pose en su instante del audio. Para una prueba rápida usa `FPS=24` antes de `bash`. Se admiten 24, 25, 30, 48, 50 y 60 fps. A 48 fps se renderiza el doble de cuadros que a 24. Las pistas manuales de `lipsync.py` siguen usando 24 fps salvo que indiques `--fps`.

```bash
bash tools/face_talk.sh salida/habla examples/Habla/voz_sombria.mp3 examples/Habla/palabras.json mateo worried 64 720 10 examples/Habla/actuacion.json
```

## Reproducir el habla en Godot

El comando `python scripts/face_clip.py modelo.glb pista.json modelo-habla.glb` crea otro archivo con un clip `Hablar`. Usar un GLB del generador con `--face-rig basic` y una pista completa de `lipsync.py` o `face_talk.sh`. No sobrescribe archivos existentes. Conserva la malla, los materiales y las animaciones previas. El clip mueve los ojos, el cuello, la cabeza, la mandíbula y los morfos de cada malla facial. Para combinarlo con otra acción que mueva la cabeza, elegir qué pista controla esos huesos al mezclar las animaciones.

Configurar en Godot la frecuencia de importación de la animación según el campo `fps` de la pista (48 por defecto en los videos de habla). Usar `--speech` en el verificador de Godot para exigir el clip y comprobar las pistas de mandíbula y morfos. Iniciar el audio original y `Hablar` al mismo tiempo. El GLB no incluye audio.

## Personalizar más allá de los presets

Los campos de desplazamiento viven en `scripts/face.py` (`field`, `_blink`, `_smile`...) y se evalúan en coordenadas de origen del rostro; agregar un morfo es añadir su nombre a `MORPHS` y un caso en `field`. Los pesos de mandíbula están en `jaw_weights`. Un cambio de control (`mouth`, `eye_size`...) se refleja solo, porque el desplazamiento pasa por la misma cadena de deformaciones que la malla.

## Revisión visual

```bash
bash tools/face_review.sh salida/rostro 64 720   # muestras, lado del video en px
```

Genera a Ana y a Mateo con `basic`, una lámina de todas las expresiones de frente y a 30° (`lamina_expresiones.jpg`) y un video por personaje que recorre `examples/Rostro/expresiones.json` con transiciones suaves (`expresiones_<personaje>.mp4`, 24 fps). `tools/face_render.py` usa la GPU si Blender la encuentra y si no la CPU (`tools/render_device.py`). `tests/check_face.py` lanza rayos contra cada expresión con un ojo cerrado y falla si el globo asoma desde alguna de nueve direcciones.

Por debajo de 80.000 triángulos, el generador conserva seis filas por párpado alrededor de la abertura del ojo. Esta geometría se descuenta del presupuesto total. Probar los guiños, el parpadeo y el bostezo desde varios ángulos con `tests/check_face.py`.

## Límites conocidos

- Es un rig básico: no hay correctivos entre morfos y mandíbula (por ejemplo, sonrisa con boca abierta), y la lengua no se mueve (los labios solo se meten con `mouthRollLower`).
- Con 30.000 triángulos los labios quedan facetados y en la comisura puede verse una muesca pequeña con la boca muy abierta.
- Con la boca muy abierta (25°) la barbilla puede acercarse al cuello, que sigue a `Head`.
- Los morfos no incluyen `jawOpen` ni la mirada: son huesos.
- El cabello no sigue las cejas.
