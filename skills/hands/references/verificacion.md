# Verificar las manos

Los números del informe dicen si una pose es posible y si la piel se atraviesa. La forma de la piel solo se juzga mirando. Revisar siempre con primeros planos y no con el plano completo del personaje, donde una mano ocupa pocos píxeles.

## Informe

Después de generar con `--poses`, leer `hands` del informe. Guardar este programa como `revisar_manos.py`: lista los avisos y los contactos que pasan los topes.

```python
"""python3 revisar_manos.py salida/Ana-control.json"""
import json, sys
h = json.load(open(sys.argv[1]))[0]['hands']
print('avisos:', h['warnings'])
tope = lambda par: 4 if par.endswith('palm') else 6 if par.startswith('thumb') else 3
for clave, lados in h['contacts'].items():
    for lado, pares in lados.items():
        mal = {par: mm for par, mm in pares.items() if mm > tope(par)}
        print(clave, lado, mal or 'bien')
```

- `avisos` debe ser una lista vacía. Cada aviso trae el clip, el cuadro, el lado, la articulación, el valor pedido y el aplicado.
- Cada línea es una llave (`<clip>@<cuadro>`) y un lado. Si lista un par, la piel de esos dos dedos, o de un dedo y la palma, se atraviesa en esa pose: bajar el `curl` de ese dedo o separarlo.
- Los contactos se miden en las llaves, no entre ellas. Si una transición cruza dedos, agregar una llave intermedia.

## Primeros planos

```bash
bash "$ROOT/tools/hand_closeups.sh" "$PWD/salida/Ana-150000.blend" "$PWD/revision" rest,2,3,4 gallery
```

- Argumentos: el `.blend`, la carpeta de salida, la lista de cuadros y el nombre del clip sin `pose_` (por defecto, el primero del archivo).
- Filas: cuadros. `rest` es la pose de enlace; los números son cuadros del clip. Un personaje generado sin `--poses` solo tiene `rest`.
- Columnas: `web_dorsal` y `web_palmar` miran las membranas entre índice y medio desde el dorso y desde la palma. `tips_dorsal`, `tips_palmar` y `tips_side` miran las yemas y las uñas.
- Deja `lamina.png` y una imagen por toma en la carpeta de salida. Con GPU tarda segundos; en una CPU de 4 núcleos, unos 8 s por cuadro (cinco vistas).
- Las vistas son muy cercanas. Para ver la mano entera en una pose, renderizar un cuadro suelto del catálogo ([videos.md](videos.md), «Cuadros sueltos»).

Revisar al menos el reposo, una pose con los dedos juntos (`flat`), una con los dedos separados (`open`) y una cerrada (`fist`). Con `examples/Manos/poses.json` son los cuadros 3, 2 y 4 del clip `gallery`, que tiene una pose por cuadro en este orden: `relaxed`, `open`, `flat`, `fist`, `point`, `pinch`, `ok`, `thumbs_up`, `peace`, `claw`. Para poses propias, escribir un clip igual con `"fps": 1`.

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

## El gesto

- La pose dice lo que se pidió sin leer su nombre.
- Los dedos extendidos no quedan rígidos como tablas ni los cerrados perfectamente alineados.
- La muñeca no queda en un ángulo extremo sin motivo.
- En una animación, ningún dedo atraviesa a otro en los cuadros intermedios y la mano no salta al empezar ni al terminar.

## Dónde se corrige cada cosa

- Pose imposible o piel que se atraviesa: en la pose (`curl`, `spread`, `overrides`), nunca en los rangos.
- Forma de dedos, yemas, uñas y membranas: geometría de reposo en `scripts/human.py` (función `finger` y la deriva lateral de cada dedo). La piel de la mano se rehace en una sola malla, y dos superficies a menos de unos 2 mm se unen: los dedos deben quedar algo separados en reposo.
- Cómo se dobla la piel en nudillos y membranas: pesos en `scripts/rig.py`.
- Un cambio de geometría o pesos se verifica con la lámina antes y después, y con `python3 -m pytest -q tests/`. Las pruebas de manos hornean todos los presets y comprueban los topes de contacto.
