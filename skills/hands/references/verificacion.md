# Verificar las manos

Los números del informe dicen si una pose es posible y si la piel se atraviesa. La forma de la piel solo se juzga mirando. Revisar siempre con primeros planos y no con el plano completo del personaje, donde una mano ocupa pocos píxeles.

## Primeros planos

```bash
bash "$ROOT/tools/hand_closeups.sh" salida/Personaje-80000.blend revision rest,1,35 nombre_del_clip
```

- Filas: fotogramas. `rest` es la pose de enlace; los números son fotogramas del clip `pose_<nombre_del_clip>`.
- Columnas: `web_dorsal` y `web_palmar` miran las membranas entre índice y medio desde el dorso y desde la palma. `tips_dorsal`, `tips_palmar` y `tips_side` miran las yemas y las uñas.
- Deja `lamina.png` y una imagen por toma en la carpeta de salida. Con GPU tarda segundos; en CPU, unos 15 s por fotograma.

Revisar al menos el reposo, una pose con los dedos juntos (`flat`), una con los dedos separados (`open`) y una cerrada (`fist`).

## Lista de defectos

| Zona | Correcto | Defecto que corregir |
|---|---|---|
| Membrana entre dedos | Una curva lisa, baja, entre los nudillos | Hoyos, pliegues o una lámina de piel que sube por la primera falange |
| Nudillos al doblar | Un quiebre suave con piel que se estira sobre el dorso | Un corte marcado, piel rasgada o picos |
| Falanges | Tramos rectos que se quiebran en las articulaciones | Dedo que se curva como un tubo |
| Yemas | Se afinan hacia la punta con una almohadilla en la palma | Punta redonda como bulbo o cilindro con tapa |
| Uñas | Lámina fina y lisa sobre un lecho de piel, con cutícula curva | Uña gruesa, rugosa, hundida o con piel que la atraviesa |
| Pulgar | Se afina antes de la punta | Punta ancha y pesada |
| Puño | Dedos juntos, yemas contra la palma, pulgar por fuera sobre índice y medio | Dedos abiertos en abanico o pulgar metido dentro |

## Dónde se corrige cada cosa

- Pose imposible o piel que se atraviesa: en la pose (`curl`, `spread`, `overrides`), nunca en los rangos.
- Forma de dedos, yemas, uñas y membranas: geometría de reposo en `scripts/human.py` (función `finger` y la deriva lateral de cada dedo). La piel de la mano se rehace en una sola malla, y dos superficies a menos de unos 2 mm se unen: los dedos deben quedar algo separados en reposo.
- Cómo se dobla la piel en nudillos y membranas: pesos en `scripts/rig.py`.
- Un cambio de geometría o pesos se verifica con la lámina antes y después, y con `python3 -m unittest discover -s tests`. Las pruebas de manos hornean todos los presets y comprueban los topes de contacto.
