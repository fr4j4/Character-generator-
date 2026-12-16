# Verificación en primeros planos

Revisar cada expresión entregada con `tools/face_render.py closeup` de ojos y de boca, de frente (0°) y a 35°, con al menos 32 muestras y 512 px. Comparar siempre con `neutral` con la misma luz y ángulo.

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

- Se entiende la emoción sin el nombre: probarlo con la lámina de `face_sheet.py`.
- Los dos lados son simétricos salvo en las expresiones de un lado (`wink_*`, `smirk_*`, `contempt_*`, `doubt`).
- La barba y el bigote siguen a la boca sin dejar mechones flotando sobre la abertura.

`tests/test_face.py` comprueba lo medible: pesos de comisura iguales arriba y abajo, campos que no tocan otras regiones, párpados que cubren el globo al parpadear y el interior visible con la boca abierta. `tests/check_face.py` lanza rayos desde nueve direcciones contra cada expresión con `eyeBlink` ≥ 0,9 y falla si alguno llega al globo.
