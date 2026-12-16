# Morfos y expresiones

Todos los morfos se definen como campos de desplazamiento en `scripts/face.py` (coordenadas de origen del rostro, en cm a valor 1) y siguen a cualquier control del rostro. Izquierda es +x del personaje.

## Morfos

| Morfo | Qué hace |
|---|---|
| `eyeBlinkLeft/Right` | Cierra el párpado: la placa tarsal baja rígida hasta el 12 % de la apertura, la piel sobre el pliegue se despliega, el inferior sube poco y las pestañas giran hacia abajo. |
| `eyeWideLeft/Right` | Sube solo el pretarsal .28 cm y lo esconde bajo el pliegue; el inferior baja .04. |
| `eyeSquintLeft/Right` | AU7. Tensa el párpado inferior: sube .14 cm y va .05 hacia medial; el superior baja .05. |
| `cheekSquintLeft/Right` | AU6. Mejilla .35 arriba y .22 adelante, surco párpado-mejilla .15 arriba, patas de gallo. |
| `browInnerUp` | Cabeza de las cejas .8 cm arriba y algo juntas. |
| `browDownLeft/Right` | Corrugador: baja la ceja (más en su extremo medial) y la lleva .35 hacia la línea media. |
| `browOuterUpLeft/Right` | Cola de la ceja .75 cm arriba. |
| `noseSneerLeft/Right` | AU9. Ala de la nariz .32 arriba, flanco del dorso, cabeza de la ceja abajo, labio superior de ese lado .2 arriba. |
| `mouthSmileLeft/Right` | AU12. Comisura .75 afuera, .65 arriba y .5 hacia atrás; la mejilla se abulta. |
| `mouthFrownLeft/Right` | AU15. Comisura .8 abajo. |
| `mouthUpperUpLeft/Right` | AU10. Labio superior .45 arriba, máximo a 1,2 cm de la línea media. |
| `mouthLowerDownLeft/Right` | AU16. Labio inferior .5 abajo y algo evertido, máximo a 1,1 cm de la línea media. |
| `mouthStretchLeft/Right` | AU20. Comisura .55 afuera y .3 atrás (miedo, llanto). |
| `mouthPressLeft/Right` | AU24. Labios apretados: el bermellón visible pierde un 40 %. |
| `mouthPucker` | AU18. Labios .8 adelante y hacia el centro (beso, /u/). |
| `mouthFunnel` | AU22. Labios adelante y abiertos en embudo (/o/, /ch/). |
| `mouthShrugLower` | AU17. El mentón sube y empuja el labio inferior (puchero, tristeza). |
| `mouthRollLower` | El labio inferior se mete bajo los incisivos (/f/, concentración). |

Huesos: `jaw_open` abre la boca con la mandíbula (los labios se separan en forma de lente y las comisuras se estiran sin rajarse); `eye_yaw` y `eye_pitch` mueven la mirada.

## Recetas por emoción

- Alegría verdadera: `mouthSmile` + `cheekSquint` + `eyeSquint`. Sin la mejilla la sonrisa parece forzada.
- Tristeza: `browInnerUp` + `mouthFrown` moderado + `mouthShrugLower` + mirada algo baja. Un `mouthFrown` fuerte solo parece una caricatura.
- Enojo: `browDown` + `eyeSquint` + `mouthPress` + algo de `noseSneer`. `eyeWide` leve da la mirada fija.
- Sorpresa: cejas arriba + `eyeWide` + mandíbula caída con labios relajados (`mouthFunnel` leve). Sin tensión en la boca.
- Miedo: `browInnerUp` con `browDown` leve (cejas arriba y juntas) + `eyeWide` + `mouthStretch`.
- Asco: `noseSneer` + `mouthUpperUp` + `mouthShrugLower`.
- Desdén: un solo lado: `mouthSmile` + `mouthPress` + `mouthUpperUp` leve.

## Catálogo incluido

- **Básicas**: `neutral`, `smile`, `sad`, `angry`, `surprised`, `blink`, `wink_left`, `wink_right`, `pucker`, `talk_a`, `talk_o`.
- **Alegría**: `smile_soft`, `smile_open`, `laugh`, `smirk_left`, `smirk_right`, `flirty`, `shy`, `kiss`.
- **Rechazo y enojo**: `contempt_right`, `disgust`, `anger_contained`, `shout_angry`, `suspicious`, `eye_roll`.
- **Miedo, dolor y tristeza**: `fear`, `scream_terror`, `crying`, `pout`, `pain`, `worried`, `tired`, `yawn`.
- **Pensar**: `doubt`, `thinking`, `confused`, `concentration`.
- **Visemas (español)**: `viseme_a`, `viseme_e`, `viseme_i`, `viseme_o`, `viseme_u`, `viseme_mbp`, `viseme_f`, `viseme_tdnl`, `viseme_s`, `viseme_ch`.

Los visemas cubren el español: `viseme_a`, `viseme_e`, `viseme_i`, `viseme_o`, `viseme_u`, `viseme_mbp` (m, b, p, v), `viseme_f`, `viseme_tdnl` (t, d, n, l, r), `viseme_s` (s, z, c suave) y `viseme_ch` (ch, y, ll). `lipsync.py` lleva k, g, j y qu a `viseme_tdnl`, y ñ a `viseme_ch`.
