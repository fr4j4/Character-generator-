# Verificación en primeros planos

Los números dicen si una expresión es válida. Si se ve humana solo se sabe mirando: abrir cada imagen renderizada antes de entregar.

## Qué renderizar

```bash
# Ojos y boca de las expresiones entregadas, de frente y a 35°, siempre con neutral al lado.
blender -b X.blend -t 0 -P "$ROOT/tools/face_render.py" -- "$PWD/revision" closeup 32 512 eyes neutral,blink,smile 0,35
blender -b X.blend -t 0 -P "$ROOT/tools/face_render.py" -- "$PWD/revision" closeup 32 512 mouth neutral,smile,viseme_a,viseme_mbp 0,35
```

- Regiones: `eyes` (los dos ojos y las cejas), `eye` (el ojo izquierdo del personaje, muy de cerca) y `mouth`.
- Deja `<región>_<expresión>_<ángulo>.png` en la carpeta. Cada imagen tarda uno o dos segundos en CPU.
- `closeup` y `sheet` solo aceptan nombres de presets incluidos. Una expresión propia se revisa a cara completa con el modo `video` y un solo paso (`"blend": 1, "hold": 0`), con 720 px o más, o comparando el preset del que parte.
- Usar un personaje de 150.000 triángulos: con menos, los labios se ven facetados y el defecto no es de la expresión.
- Comparar siempre con `neutral` con la misma luz y el mismo ángulo.

## Ojos

- El párpado superior es un borde con grosor (unos 1,5 mm) que apoya en el globo. No debe verse como una franja de piel pegada encima ni con un canto donde termina.
- Hay un surco suave sobre la placa tarsal y, encima, el pliegue orbitario. El párpado inferior es plano y se funde con la mejilla.
- Con `eyeBlink` en 1 el párpado cerrado sigue la curvatura del globo y de la córnea. No se ve esclerótica en ningún canto, tampoco a 35°. Las pestañas (material propio `Pestañas`) apuntan hacia abajo y afuera, no hacia arriba sobre el párpado, y la ceja no se mueve.
- La pupila y el iris son círculos sobre la esfera del globo, sin cortes contra el párpado. En ninguna expresión asoma esclerótica por debajo del párpado inferior ni a través de la piel.
- Con `eyeWide` el pretarsal se esconde bajo el pliegue y se ve esclerótica sobre el iris, no debajo.
- Al mirar abajo el párpado superior acompaña al iris.

## Boca

- Con la mandíbula abierta la abertura es una lente: las comisuras quedan unidas y no se ve una caja ni una grieta.
- Se ven los incisivos superiores bajo el labio y, según la apertura, el borde de los inferiores y la lengua. Los dientes son piezas separadas y no grises por exceso de sombra.
- El labio inferior no forma una muesca en la línea media ni una línea recta en las comisuras.
- Los incisivos inferiores siguen un arco parejo detrás de los superiores, y ni la cavidad ni el cuello los tapan.
- Ninguna arruga cruza la mejilla o la mandíbula al abrir la boca.
- Nada del interior (dientes, encías, lengua) atraviesa los labios con la boca cerrada.

## Expresión completa

- Se entiende la emoción sin el nombre: probarlo con la lámina de `face_sheet.py`, tapando los títulos.
- La emoción está en toda la cara: cejas, párpados y boca dicen lo mismo. Una boca que sonríe con ojos neutros se lee como falsa.
- Los dos lados son simétricos salvo en las expresiones asimétricas a propósito (`wink_*`, `smirk_*`, `contempt_right`, `doubt`, `confused`, `flirty`, `thinking`).
- La barba y el bigote siguen a la boca sin dejar mechones flotando sobre la abertura.

## Videos

- Mirar cuadros sueltos de la carpeta de cuadros, no solo el primero y el último. Una hoja de contacto muestra el arco: `ffmpeg -y -loglevel error -i video.mp4 -vf "fps=2,scale=240:-1,tile=8x3" -frames:v 1 hoja.jpg`.
- Revisar los cuadros centrales de cada transición: ahí aparecen los cruces entre morfos (por ejemplo, sonrisa amplia con la boca muy abierta).
- Comprobar que hay parpadeos y que ninguno queda a medio cerrar durante varios cuadros.
- Para habla, seguir la lista de [habla.md](habla.md).

## Pruebas automáticas

`tests/test_face.py` comprueba lo medible: pesos de comisura iguales arriba y abajo, campos que no tocan otras regiones, párpados que cubren el globo al parpadear y el interior visible con la boca abierta. `tests/check_face.py` lanza rayos desde nueve direcciones contra cada expresión con `eyeBlink` ≥ 0,9 y falla si alguno llega al globo. `tests/test_lipsync.py` comprueba los visemas, las indicaciones entre corchetes, el guion de actuación y los gestos. Después de tocar `scripts/` o `presets/`, correr `python3 -m pytest -q tests/`.
