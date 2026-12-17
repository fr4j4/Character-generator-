# Expresiones: elegir, escribir y componer

## Elegir por emoción

Partir siempre de un preset de esta tabla y matizarlo. La columna de la derecha indica cómo usarlo cuando el personaje habla.

| Lo que siente o hace | Presets | Al hablar |
|---|---|---|
| Calma, escucha | `neutral`, `smile_soft` | `smile_soft` con `strength` 0,5 da un rostro amable sin sonreír del todo |
| Alegría | `smile`, `smile_open`, `laugh` | `smile` entre 0,6 y 0,8. `laugh` solo en una pausa: abre la boca |
| Complicidad, ironía, coqueteo | `smirk_left`, `smirk_right`, `wink_left`, `wink_right`, `flirty` | Gesto puntual de una palabra, con `blend` corto |
| Timidez, vergüenza | `shy` | Baja y aparta la mirada: sostenerlo poco y volver |
| Cariño | `kiss`, `pucker` | Solo en silencio: ocupan los labios |
| Tristeza, pena | `sad`, `pout`, `crying` | `sad` entre 0,6 y 0,9. `crying` en el punto más alto |
| Cansancio, sueño | `tired`, `yawn` | `tired` como fondo. `yawn` solo en silencio |
| Preocupación, inquietud | `worried` | Buen fondo para una voz tensa o en voz baja |
| Miedo, terror | `fear`, `scream_terror` | `fear` entre 0,55 y 0,8. `scream_terror` solo para un grito |
| Sorpresa | `surprised` | Entrada rápida (`blend` de 0,2 a 0,3 s) y con `"jaw_open": 0` si sigue hablando |
| Enojo | `angry`, `anger_contained`, `shout_angry` | `anger_contained` para la rabia que se aguanta. `shout_angry` para gritar |
| Rechazo, asco, desprecio | `disgust`, `contempt_right`, `eye_roll` | `eye_roll` dura medio segundo y vuelve |
| Desconfianza, duda | `suspicious`, `doubt` | `suspicious` entre 0,5 y 0,7: entorna y mira de lado |
| Pensar, no entender | `thinking`, `confused`, `concentration` | `thinking` en una pausa: mira arriba y a un lado |
| Dolor | `pain` | Pico breve, luego `worried` o `sad` |
| Parpadeo y guiño | `blink`, `wink_left`, `wink_right` | Los parpadeos del habla salen solos |
| Pelea, esfuerzo | `focus_guard`, `effort_clenched`, `battle_cry`, `hit_reaction`, `exhale_effort` | `focus_guard` en guardia. `effort_clenched` (dientes apretados, mandíbula cerrada) al cortar o empujar. `battle_cry` para el grito de ataque, breve. `hit_reaction` al recibir un golpe. `exhale_effort` al soltar aire tras el esfuerzo |

Las expresiones con la boca abierta o los labios ocupados (`laugh`, `yawn`, `surprised`, `scream_terror`, `shout_angry`, `kiss`, `pucker`) compiten con el habla: mientras articula, los visemas mandan en la boca, y en cada silencio la boca vuelve a la forma de la expresión. Usarlas en silencios a propósito o agregar `"jaw_open": 0` a la pose.

## Formato de una expresión

Una expresión es un nombre de preset o un objeto:

```json
{"base": "sad", "browInnerUp": 1, "eye_pitch": -6, "strength": 0.8}
```

- `base` es el nombre de un preset. Las bases se encadenan dentro de un archivo de presets: un preset puede partir de otro.
- Las demás claves son morfos (0 a 1) o ángulos: `jaw_open` (0 a 25°), `eye_yaw` (±12°, positivo hacia la izquierda del personaje) y `eye_pitch` (±10°, positivo hacia arriba). Una clave escrita reemplaza el valor de la base.
- `strength` (0 a 1) multiplica todo el objeto: la base, los retoques y los ángulos. En el ejemplo, `browInnerUp` queda en 0,8 y `eye_pitch` en −4,8. Para que un retoque llegue entero, dividirlo por `strength` o definir la versión suave como preset propio y partir de ella.
- `Left` y `Right` son los lados del personaje. Su izquierda se ve a la derecha de la imagen cuando mira a la cámara.
- Lo que sale del rango se recorta y genera un aviso. Una clave desconocida se ignora con aviso.
- Al mirar abajo se suma algo de `eyeBlink` y al mirar arriba algo de `eyeWide`, para que el párpado siga al iris.

Presets propios, sin tocar el repositorio:

```json
{
 "pena_contenida": {"base": "sad", "strength": 0.6},
 "pena_con_rabia": {"base": "pena_contenida", "browDownLeft": 0.5, "browDownRight": 0.5, "mouthPressLeft": 0.5, "mouthPressRight": 0.5}
}
```

```bash
python3 -B "$ROOT/scripts/face.py" pena_con_rabia --presets "$PWD/mias.json"
```

Un preset con el nombre de uno incluido lo reemplaza. `--presets` solo existe en `face.py`: en una secuencia de video, en un guion de actuación o en `--base` de `lipsync.py`, escribir la expresión completa como objeto a partir de un preset incluido.

## Morfos

Todos los morfos se definen como campos de desplazamiento en `scripts/face.py` (coordenadas de origen del rostro, en cm a valor 1) y siguen a cualquier control del rostro. Izquierda es +x del personaje.

| Morfo | Qué hace |
|---|---|
| `eyeBlinkLeft/Right` | Cierra el párpado: la placa tarsal baja rígida hasta el 12 % de la apertura, la piel sobre el pliegue se despliega, el inferior sube poco y las pestañas giran hacia abajo. |
| `eyeWideLeft/Right` | Sube solo el pretarsal .28 cm y lo esconde bajo el pliegue; el inferior baja .04. |
| `eyeSquintLeft/Right` | AU7. Tensa el párpado inferior: sube .14 cm y va .05 hacia medial; el superior baja .05. |
| `cheekSquintLeft/Right` | AU6. Mejilla .35 arriba y .22 adelante, surco párpado-mejilla .15 arriba, patas de gallo. |
| `browInnerUp` | Cabeza de las cejas .8 cm arriba y algo juntas. |
| `browDownLeft/Right` | Corrugador: baja la ceja .62 cm (más en su extremo medial) y la lleva .35 hacia la línea media. |
| `browOuterUpLeft/Right` | Cola de la ceja .75 cm arriba. |
| `noseSneerLeft/Right` | AU9. Ala de la nariz .32 arriba, flanco del dorso, cabeza de la ceja abajo, labio superior de ese lado .2 arriba. |
| `mouthSmileLeft/Right` | AU12. Comisura .75 afuera, .65 arriba y .5 hacia atrás; la mejilla se abulta. |
| `mouthFrownLeft/Right` | AU15. Comisura .8 abajo. |
| `mouthUpperUpLeft/Right` | AU10. Labio superior .45 arriba, máximo a 1,2 cm de la línea media. |
| `mouthLowerDownLeft/Right` | AU16. Labio inferior .5 abajo y algo evertido, máximo a 1,1 cm de la línea media. |
| `mouthStretchLeft/Right` | AU20. Comisura .55 afuera y .3 atrás (miedo, llanto). |
| `mouthPressLeft/Right` | AU24. Labios apretados: el bermellón visible pierde un 40 %. |
| `mouthPucker` | AU18. Labios .8 adelante y hacia el centro (beso, /u/). |
| `mouthFunnel` | AU22. Labios .55 adelante y abiertos en embudo (/o/, /ch/). |
| `mouthShrugLower` | AU17. El mentón sube y empuja el labio inferior (puchero, tristeza). |
| `mouthRollLower` | El labio inferior se mete bajo los incisivos (/f/, concentración). |

Huesos: `jaw_open` abre la boca con la mandíbula (los labios se separan en forma de lente y las comisuras se estiran sin rajarse); `eye_yaw` y `eye_pitch` mueven la mirada de los dos ojos a la vez.

## Recetas por emoción

- Alegría verdadera: `mouthSmile` + `cheekSquint` + `eyeSquint`. Sin la mejilla la sonrisa parece forzada.
- Tristeza: `browInnerUp` + `mouthFrown` moderado + `mouthShrugLower` + mirada algo baja. Un `mouthFrown` fuerte solo parece una caricatura.
- Enojo: `browDown` + `eyeSquint` + `mouthPress` + algo de `noseSneer`. `eyeWide` leve da la mirada fija.
- Sorpresa: cejas arriba + `eyeWide` + mandíbula caída con labios relajados (`mouthFunnel` leve). Sin tensión en la boca.
- Miedo: `browInnerUp` con `browDown` leve (cejas arriba y juntas) + `eyeWide` + `mouthStretch`.
- Asco: `noseSneer` + `mouthUpperUp` + `mouthShrugLower`.
- Desdén: un solo lado: `mouthSmile` + `mouthPress` + `mouthUpperUp` leve.

## Componer bien

- Cambiar pocas unidades por vez y mirar el resultado. Tres o cuatro morfos bien elegidos leen mejor que diez.
- Los ojos llevan la emoción: definir primero cejas, párpados y mirada, y después la boca.
- Una cara real no es simétrica. Una diferencia de 0,05 a 0,15 entre `Left` y `Right` en la sonrisa o en una ceja quita el aspecto de máscara.
- La mirada cuenta: abajo para pena o vergüenza (`eye_pitch` −4 a −8), arriba y a un lado para recordar o pensar, de lado para desconfiar. Pasados unos 8° conviene que la cabeza acompañe, y eso solo existe en las pistas de habla.
- Evitar pares que se anulan: `mouthSmile` con `mouthFrown`, `mouthPucker` con `mouthStretch`, `eyeWide` con `eyeBlink` alto.
- No hay correctivos entre morfos. `mouthSmile` sobre 0,8 con `jaw_open` sobre 15 necesita revisión en primer plano de boca.
- En una pelea la cara cambia rápido, pero no de golpe: una expresión nueva entra en 0,1 a 0,2 s y la mandíbula no se mueve más de unos 220°/s. `faceMix` y `FaceAnimator` de `tools/motion_runtime.mjs` hacen eso en el motor, y además apagan los morfos que cierran los labios (`mouthPress`, `mouthRollLower`, `mouthPucker`, `mouthFunnel`) cuando la mandíbula pasa de unos 8°.
- Los morfos del rostro están repartidos en varias mallas y cada una tiene su propia lista y su propio orden. En three.js hay que poner cada valor por nombre en el `morphTargetDictionary` de cada malla (`applyFace`), nunca por índice tomado de otra malla.
- Para mezclar una emoción con un visema a mano: `{"base": "viseme_a", "mouthSmileLeft": 0.3, "mouthSmileRight": 0.3, "cheekSquintLeft": 0.3, "cheekSquintRight": 0.3}`.

## Catálogo incluido

- **Básicas**: `neutral`, `smile`, `sad`, `angry`, `surprised`, `blink`, `wink_left`, `wink_right`, `pucker`, `talk_a`, `talk_o`.
- **Alegría**: `smile_soft`, `smile_open`, `laugh`, `smirk_left`, `smirk_right`, `flirty`, `shy`, `kiss`.
- **Rechazo y enojo**: `contempt_right`, `disgust`, `anger_contained`, `shout_angry`, `suspicious`, `eye_roll`.
- **Miedo, dolor y tristeza**: `fear`, `scream_terror`, `crying`, `pout`, `pain`, `worried`, `tired`, `yawn`.
- **Pensar**: `doubt`, `thinking`, `confused`, `concentration`.
- **Pelea**: `focus_guard`, `effort_clenched`, `battle_cry`, `hit_reaction`, `exhale_effort`.
- **Visemas (español)**: `viseme_a`, `viseme_e`, `viseme_i`, `viseme_o`, `viseme_u`, `viseme_mbp`, `viseme_f`, `viseme_tdnl`, `viseme_s`, `viseme_ch`.

Son asimétricas a propósito `wink_left`, `wink_right`, `smirk_left`, `smirk_right`, `contempt_right`, `doubt`, `confused`, `flirty` y `thinking`. Para el lado contrario de una que solo existe en un lado, copiar sus valores cambiando `Left` por `Right` y el signo de `eye_yaw`. Miran de lado `suspicious`, `shy`, `flirty`, `thinking`, `doubt` y `eye_roll`.

Los visemas cubren el español: `viseme_mbp` (m, b, p, v), `viseme_f`, `viseme_tdnl` (t, d, n, l, r), `viseme_s` (s, z, x, c suave) y `viseme_ch` (ch, ll, y consonante). `lipsync.py` lleva k, g, j, q y c dura a `viseme_tdnl`, ñ a `viseme_ch`, w a `viseme_u` y la y final a `viseme_i`. La h es muda.
