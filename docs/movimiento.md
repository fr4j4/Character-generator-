# Locomoción con captura de movimiento (`character-motion-clip`, versión 1)

`tools/motion_bake.py` toma capturas reales (CMU en ASF/AMC, o BVH como 100STYLE), las lleva al esqueleto de un GLB del generador y entrega clips limpios: ciclos sin costura a la velocidad pedida, arranques, frenadas y giros. No usa Blender.

```bash
python tools/motion_bake.py --glb salida/Dario-30000.glb \
    --spec examples/Movimiento/locomocion.json --mocap ~/mocap/cmu --out salida/movimiento
```

Las tomas no van en el repositorio. Se bajan de la fuente con el nombre de archivo que usa el spec (CMU: `http://mocap.cs.cmu.edu/subjects/<sujeto>/<archivo>`, junto con `<sujeto>.asf`).

## Qué hace, en orden

1. **Lectura** (`scripts/mocap.py`). Ejes del GLB: Y arriba, frente +Z, izquierda +X, metros. Cada segmento queda con su rotación de mundo (identidad en la pose de reposo de la captura) y la posición de su articulación.
2. **Retarget** (`scripts/retarget.py`). Columna, cabeza, clavículas y pies: rotación de mundo transferida con alineación de reposo (`W = G · A · W_reposo`; en pies y dedos `A` ignora la inclinación, porque en ambos reposos el pie está plano). Brazos y piernas: dirección de cada hueso desde las articulaciones de la captura, y codo y rodilla como **bisagra** sobre el eje `flex` de sus límites (no hay hiperextensión ni abducción de codo). El giro de la muñeca pasa al antebrazo. La cadera se escala por el largo de pierna.
3. **Tiempo y rumbo**. Remuestreo a 60 fps. Para llegar a la velocidad pedida se cambia la cadencia (`rate`). Si hace falta más de ×0,8–1,25, el informe pide otra toma. Luego se gira todo para avanzar hacia +Z.
4. **Fallas de captura**. Un salto más rápido que el tope del hueso que vuelve en menos de 0,2 s (pie dado vuelta, marcador cambiado) se rehace con slerp. Después se suaviza ~16 ms.
5. **Contactos**. El tobillo y la bola del pie están plantados cuando van lentos y cerca de su altura mínima. El suelo se ajusta para que el pie plantado quede en y = 0, como en el reposo.
6. **Bucle**. Corte entre dos apoyos del mismo pie con la pose más parecida. El error de la costura se reparte en todo el ciclo. `avance_m` es lo que avanza la cadera por ciclo.
7. **Pies fijos**. Con apoyo de tobillo, el tobillo va a un ancla fija (tomada al 80 % del apoyo, donde la pierna está más estirada). Con apoyo solo de la bola, el pie pivota sobre la bola y el tobillo toma el punto del círculo más cercano al de la captura. Si la pierna no alcanza, la cadera baja lo justo. El IK de dos huesos respeta la bisagra de la rodilla. Los dedos del pie se aplanan contra el suelo mientras la bola apoya.
8. **Límites**. Se alternan límites articulares (los `joint_limit` del GLB) e IK, y se termina con IK para que el pie no se mueva. El exceso que queda es menor a 1°.
9. **Manos**. Curvatura fija de los dedos por los ejes de sus límites: `relaxed` o `loose_fist`.
10. **Validación** con las métricas del corto: salto por cuadro y picos aislados, velocidad angular por grupo (1500 °/s manos y antebrazos, 900 °/s brazos y piernas, 500 °/s columna y cabeza), patinaje de más de 5 mm con el pie plantado, exceso de límites de más de 1°, cuaterniones unitarios y salto vertical de cadera.

## Salida

| Archivo | Contenido |
|---|---|
| `<id>.json` | Clip con avance (la cadera se traslada) |
| `<id>_sitio.json` | Solo ciclos: el mismo clip en el sitio (sin avance) |
| `<personaje>-movimiento.glb` | Copia del GLB con cada clip como animación glTF (rotaciones y traslación de `Hips`), para verlo en cualquier visor |
| `informe.json` | Por clip: velocidad, `rate`, cuadros reparados, error de costura, grados recortados, patinaje y avisos |

### Formato del clip

```json
{
  "schema": "character-motion-clip", "version": 1,
  "fps": 60, "loop": true, "en_sitio": false, "avance_m": 1.31, "duracion_s": 1.15,
  "huesos": ["Hips", "Spine", "..."],
  "meta": {"fuente": "...", "licencia": "...", "atribucion": "...", "toma": "16_47.amc", "velocidad_mps": 1.3},
  "frames": [{"hips": [x, y, z], "q": {"LeftUpperLeg": [x, y, z, w]}, "contactos": {"L": 1, "R": 0}, "fase": 0.25}]
}
```

- `q` es la rotación **local** del nodo del GLB, la misma que `bone.quaternion` en three.js, como `[x, y, z, w]`. Los huesos que no aparecen quedan en reposo.
- `hips` es la traslación del nodo `Hips` en metros (`Root` está en el origen).
- En un ciclo, el cuadro que sigue al último es el primero con la cadera adelantada en `avance_m`.
- `contactos` marca el pie plantado (tobillo o bola) en cada cuadro.
- `fase` va de 0 a 1 por zancada: 0 cuando apoya el pie izquierdo, cerca de 0,5 cuando apoya el derecho. Sirve para encadenar clips en el mismo punto del paso (por ejemplo, pasar de trotar a correr saltando al cuadro de `correr` con la misma fase y mezclar desde ahí). En los clips sueltos se extrapola con la zancada mediana antes del primer apoyo y después del último.
- En `informe.json`, `seam_sum_deg` es la suma del error de costura de todos los huesos antes de repartirlo y `seam_max_deg` el peor hueso. Una suma alta con un máximo bajo es normal.

## Fuentes y licencias

Cada clip lleva su fuente, licencia y atribución en `meta`. Las tomas se guardan en una biblioteca con una carpeta por fuente, su licencia y su manifiesto: ver [mocap_biblioteca.md](mocap_biblioteca.md). El registro completo de fuentes (también ACCAD, HDM05 y Quaternius) está en `presets/mocap_sources.json`.

| Fuente | Licencia | Uso |
|---|---|---|
| CMU Graphics Lab Motion Capture Database | Uso libre: se puede copiar, modificar y redistribuir, también dentro de productos comerciales. No se puede revender la base tal cual | Por defecto (sujetos 16, 35 y 104) |
| 100STYLE (Ian Mason) | CC BY 4.0, con atribución "The 100STYLE Dataset - Ian Mason" | Estilos, tomas largas, transiciones (perfil `100style`) |
| Mixamo | Uso en videos permitido, archivos no redistribuibles | Solo dentro de un proyecto propio, nunca en el repo |
| AMASS, LaFAN1, Bandai Namco, SFU | No comerciales o solo investigación | No usar |

## Añadir clips o fuentes

- Un clip más es una entrada en el spec: `source`, `file`, `speed` (solo ciclos), `loop`, `trim_s`, `heading` (`all`, `start` o `end`: de dónde se toma la dirección de avance; `facing`: el pecho mira a +Z al inicio, para lo que no avanza hacia delante, como retroceder, caer o patear), `hands` y `cycles`.
- Para tomas sueltas también sirven `rate` (más de 1 la acelera), `reverse` (la toma al revés: levantarse del suelo leído hacia atrás es una caída), `mirror` (izquierda por derecha: un lanzamiento diestro pasa a zurdo) y `quiet_arm` (`{"side": "R", "keep": 0.35}`: el brazo que lleva algo bracea solo esa fracción).
- `examples/Movimiento/combate.json` trae clips de combate sacados de CMU: carrera con arma baja, guardia, retroceder, caer de rodillas, caer de espaldas, rodilla al suelo, esquivar agachándose, patadas, salto con patada, lanzar con la izquierda, estocada y paso lateral. CMU no tiene combate con arma: piernas, cadera y torso salen de la captura y los brazos que sostienen el arma se ponen encima en la escena.
- Una fuente BVH nueva necesita un perfil en `retarget.PROFILES` (hueso del generador → articulación de la captura, más `_legs` y `_limbs`).

## Reproducir en el motor: `tools/motion_runtime.mjs`

Módulo JavaScript sin dependencias (corre junto a three.js, en Node o en una prueba) para poner los clips en un personaje sin romperlo. Trabaja con poses `{hips, q}` como las de los clips: `q` es la rotación local de cada nodo del GLB y `hips` la traslación de Hips. `Rig.fromThree(skeleton)` (recién cargado, en reposo) o `Rig.fromGltfJson(json)` arma el esqueleto con su tabla de límites.

Orden recomendado en cada cuadro:

1. **Muestrear** con `sampleClip(clip, t)`. Interpola entre cuadros: en cámara lenta cada cuadro mostrado es un intermedio real, no el mismo cuadro repetido.
2. **Cambiar de clip** con `MotionPlayer.play(clip)`. Busca en el clip nuevo la pose más parecida (y la misma fase de zancada si hay `fase`), alinea la raíz y mezcla 0,3 s: la pose que sale sigue con su propia velocidad, frenando, mientras entra la nueva. No hay saltos aunque las tomas sean de actores distintos.
3. **Brazos que sostienen algo** con `GripSolver.solve(pose, arma)`, donde `arma = {pos, axis, edge}` es el punto de agarre de la mano principal, la dirección del mango hacia la hoja y hacia dónde mira el filo. La captura deja piernas, cadera y torso. Los brazos se resuelven por IK de dos huesos buscando el giro del codo que deja hombro, codo y muñeca dentro de sus límites y el antebrazo fuera del torso. El giro de la mano pasa al antebrazo (pronación y supinación), porque la muñeca no gira sobre su eje. La segunda mano toma el mango donde quedó de verdad. Para desenvainar, `drawWeapon(vaina, guardia, largoHoja, u)` da el recorrido del arma con `u` de 0 a 1: primero sale recta por la vaina mientras la otra mano la tira hacia atrás (`pullBack`, por defecto 55 % de la hoja, así el brazo no tiene que estirarse todo el largo) y después la punta gira alrededor del cuerpo por el lado de la vaina hasta la guardia, sin el giro corto que voltea la hoja sobre la mano. Se resuelve con `GripSolver.solve(pose, arma, {oneHand: true})`; la mano libre sigue `arma.mouth` (la boca de la vaina) y al final pasa al mango con `blendBones(pose, poseDosManos, huesos, w, rig)` en unos 0,25 s. En el generador conviene un desenvaine de 0,5 s o más. Recuerda el codo y el antebrazo del cuadro anterior y no deja que cambien más rápido que los topes del validador (en un corte rápido se pueden subir con `caps`). Si la pose pedida es imposible, la mano queda lo más cerca posible dentro de los límites y `report` dice cuánto faltó. Por eso **el arma se ancla a la mano** con `weaponFromHand`, no a la pose pedida, y nunca queda flotando.
4. **Pies plantados** con `plantFoot(rig, pose, lado, {ball, yaw?})`, cuando un pie se apoya donde no lo puso la captura (pasos de la coreografía, guardias). `ball` es el punto del suelo bajo la base de los dedos y `yaw` cuánto gira la punta respecto del reposo. La rodilla sigue al pie (un pie abierto 35° abre la rodilla, no tuerce el tobillo) y, si el tobillo tendría que doblarse hacia arriba más de lo que puede (guardia baja, estocada, pierna de atrás), el talón se levanta sobre la base de los dedos y los dedos quedan planos en el suelo. Un pie plano forzado en esas poses es lo que rompe el tobillo.
5. **Choques entre personajes**: `separateTimeline(cuadros)` revisa todo el tiempo de una vez con cápsulas por hueso y devuelve, por personaje y cuadro, un desplazamiento horizontal que los separa. El desplazamiento cambia a 0,6 m/s como máximo y empieza antes del choque, así que no se ve como un deslizamiento. Va sumado a las posiciones de la coreografía, antes de fijar los pies. Los contactos buscados (una patada que entra, hojas que se cruzan) se declaran en `exempt` y no se separan. `findContacts` revisa un cuadro suelto.
   Para un pie que queda plantado varios cuadros (guardia, aterrizaje, estocada) usa `FootPlanter`: recuerda la rodilla del cuadro anterior, mueve el talón a 360°/s como máximo y pasa la pierna por un `SpeedLimiter`. `plantFoot` cuadro a cuadro, sin memoria, busca rodilla y talón desde cero cada vez y la pierna tirita.
6. **Red de seguridad**: `limitSpeed(previa, pose, dt)` frena el hueso que supere su tope (1500°/s antebrazo y mano, 900°/s brazo y pierna, 500°/s columna y cabeza). `SpeedLimiter(rig, huesos)` hace lo mismo con memoria y además limita cuánto acelera cada hueso (`ACCEL_CAPS`); `GripSolver` lo usa por dentro. Para un clip compuesto entero, `smoothTrack(rig, poses, huesos)` pasa hacia adelante y hacia atrás y promedia: cada movimiento rápido entra y sale suave, sin corrimiento en el tiempo. Después de suavizar, vuelve a poner la segunda mano en el mango (cada brazo se atrasa distinto).
7. **Antes de renderizar**: `assertTrack(rig, poses)` corta con un error si hay articulaciones fuera de rango (más de 1°), velocidades sobre el tope, picos (un hueso que va y vuelve en un cuadro), tirones (un paso grande entre cuadros quietos: una capa que no se interpola, muy visible en cámara lenta), cuaterniones inválidos o saltos de cadera (cambio brusco de velocidad o teletransporte; un salto real pasa). En cámara lenta, `rate(i)` dice cuántos segundos de historia avanza cada segundo mostrado, y las velocidades se miden en tiempo de historia. Así un render no sale con poses imposibles.

### Mezcla por capas

Una acción nueva se arma con piernas de una toma y brazos, dedos o cara de otra. Ejemplo completo: `examples/Movimiento/mezclas/desenvainar_corriendo.mjs` (corre, desenvaina sin dejar de correr, frena con una toma capturada y corta en diagonal).

- **Grupos de huesos**: `bonesOf(rig, 'legs', 'spine', 'head', 'armL', 'armR', 'arms', 'fingersL', 'fingersR', 'fingers', 'all')`.
- **Capas**: `stackLayers(rig, base, [{pose, bones, mode, weight, ref}])`. `replace` pone la rotación de la capa; `add` suma solo lo que la capa se aleja de su `ref` (un giro de hombros de un corte sobre el balanceo de la carrera). El resultado queda dentro de los límites (`clamp: false` lo evita). La traslación de la cadera siempre es de la base.
- **Pesos en el tiempo**: `envelope(t, a, b, entrada, salida)` sube y baja suave.
- **Eventos**: `footStrikes(clip)` da los apoyos de cada pie; `warpTime(t, pares)` estira la capa para que su evento caiga en el de la base (la mano toma el mango en un apoyo del pie izquierdo).
- **Arma respecto de un hueso**: `toBoneSpace`/`fromBoneSpace` guardan la vaina respecto de la cadera y la guardia o el corte respecto del pecho, así el arma sigue el cuerpo que da la captura. `weaponPath(llaves, t)` interpola llaves `{t, pos, axis, edge, ease}`; un golpe que pasa por una llave intermedia usa `ease: 'in'` al llegar y `'out'` al salir para no detenerse a mitad.
- **Dedos**: `fingerCurl(rig, lado, FINGER_POSES.grip)` cierra cada dedo como fracción de su rango de flexión.
- **Revisión del cuerpo**: `checkBody(rig, pose)` marca antebrazos cruzados y brazos dentro del torso. Una mano apoyada en la barriga o en la cadera no cuenta.

Cara: `faceMix(capas)` suma expresiones con topes (morfos de 0 a 1, mandíbula de 0 a 25° o el máximo que se pida, y apaga los morfos que cierran los labios cuando la mandíbula abre). `FaceAnimator` suaviza en el tiempo. `applyFace(raíz, valores)` pone cada morfo por nombre en cada malla del rostro y mueve Jaw y los ojos con los ejes de sus límites. Ojo: `jaw_open`, `eye_yaw` y `eye_pitch` van en **grados** y mueven huesos; no son morfos. Si `jaw_open` se trata como peso de morfo (recortado a 1), la mandíbula queda cerrada mientras los morfos de labios la abren: dientes apretados a la vista en un grito. Las expresiones de pelea (`focus_guard`, `effort_clenched`, `battle_cry`, `hit_reaction`, `exhale_effort`) están en `presets/face_expressions.json`.

Pruebas: `node --test tests/motion_runtime.test.mjs`. Con `MOTION_GLB=<GLB del generador>` también prueba el agarre a dos manos en guardias reales, los pies plantados con y sin memoria, y los brazos cruzados.
