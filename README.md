# Character-generator-

Generador de hombres y mujeres animables para Blender y Godot. Parte de una receta JSON y conserva una misma familia visual y una jerarquía de **53 huesos base** (56 con animación facial) entre variantes. Permite cambiar un rasgo por vez y generar varios niveles de detalle en una sola ejecución.

![Mateo en reposo, en movimiento y de espaldas](examples/Mateo/vistas.jpg)

## Smartphones

### Animar el uso del teléfono

Con teléfono, la izquierda conserva la forma de agarre y el recorrido del pulgar. Los siete ajustes de forma de la mano se aplican a las manos libres. Para añadir gestos de la derecha, usar `right` y omitir `left` o dejarlo en `rest`. El gesto y el uso del teléfono quedan en clips separados. Si se necesita una pose de ambas manos, generar una variante con `--no-phone`.

```sh
python -B scripts/create.py --preset tomas --smartphone pro --phone-action browse --poses examples/Manos/showcase.json --triangles 105000 18000 --out manos-celular
```

![Comparación de la postura anterior y el nuevo agarre en el fotograma 71](examples/Smartphones/Agarre.jpg)

```sh
python -B scripts/create.py --preset tomas --smartphone pro --phone-action browse --out navegacion
python -B scripts/create.py --preset ana --bag --smartphone compact --phone-action read --out lectura
```

| Acción | Clip en Blender y Godot | Movimiento |
|---|---|---|
| `browse` | `Usar_telefono` | Levanta el teléfono, mira la pantalla, desliza el pulgar izquierdo en arco, lo separa del vidrio, toca y vuelve al reposo. |
| `read` | `Leer_telefono` | Lee con una mano. La derecha conserva su posición para llevar una bolsa. |
| `hold` | Sin clip de uso | Mantiene el agarre inicial. Con `--demo` incluye solo la prueba del esqueleto. |

Al pedir `browse` o `read` se incluye también `Prueba_movimiento` como diagnóstico independiente. La acción se guarda en la receta. Con teléfono y `--demo` se elige `browse` salvo que haya una bolsa en la derecha. En ese caso se usa `read`. Para deslizar mientras se lleva una bolsa, indica `--bag --phone-action browse`. La mano derecha permanece libre durante el gesto. `--no-phone` quita el dispositivo y la acción de una receta.

El teléfono descansa en diagonal sobre la palma izquierda. El índice apoya el dorso del equipo, el medio y el anular sujetan el borde y el meñique sostiene la base. Solo el pulgar pasa sobre la pantalla. Tras simplificar la malla, el generador calcula el ángulo de contacto a partir de la superficie de la yema. Para actualizar un personaje existente, vuelve a generarlo desde su receta. La pose de reposo de las falanges cambió.

Cada gesto dura seis segundos a 24 fps, con el fotograma 145 igual al primero para cerrar el ciclo. Las rotaciones se graban en el esqueleto base de 53 huesos. La pantalla es una imagen fija de una conversación. El deslizamiento ocurre entre los fotogramas 65 y 78 y el toque entre el 96 y el 98. El personaje inclina la cabeza y el cuello, sin seguimiento ocular independiente.

Para validar el gesto, conservar la receta junto al archivo y ejecutar `blender -b navegacion/Tomas-80000.blend -t 4 --python-exit-code 1 -P tests/check_phone_action.py`. La prueba revisa las dos manos y el equipo en cada fotograma, el cierre del ciclo, la orientación de la pantalla, la flexión de la muñeca, el espacio visible de lectura y la distancia de la yema al vidrio. Revisar aparte ropas holgadas, accesorios y cuerpos extremos.

### Elegir el equipo

Usa `--smartphone compact`, `standard` o `pro` para seleccionar un equipo de una, dos o tres cámaras. Cada modelo activa el agarre izquierdo. Con `--phone` se elige el estándar. Elige una funda con `--case-color 547369`. Usa `--no-phone` para volver a la mano libre al cambiar una receta.

```sh
python -B scripts/create.py --preset ana --smartphone pro --case-color 90442d --triangles 105000 45000 15000 --out telefonos
```

La pantalla representa una conversación ficticia. En detalle alto el cuerpo, los lentes y la interfaz tienen geometría propia. Los niveles medio y bajo usan dos caras distintas de una misma textura y un borde con espesor, con 12 triángulos en total por equipo.

## Caída opcional con NeDO

Para calcular la forma de la tela antes de simplificar y asignar pesos, configura `NEDO_ROOT` según la [guía de NeDO](references/nedo.md). Prueba una falda en dos niveles de detalle.

```sh
python -B scripts/create.py --preset ana --outfit knit --nedo skirt --fabric cotton --triangles 45000 15000 --demo --out con-tela
```

Admite falda, polera, abrigo y chaleco importado. Calcula una prenda en reposo por receta y reutiliza su deformación en todos los niveles. El juego anima con el esqueleto sin ejecutar el simulador. El informe separa los cruces de las superficies de simulación de los contactos de la malla final en las poses de prueba. El modo predeterminado sigue funcionando sin NeDO.

Para comprobar la integración desde el repositorio, ejecuta `python -B tests/check_nedo.py` con Blender y NeDO disponibles.

## Diez conjuntos y 96 combinaciones de prendas

![Diez ejemplos de vestuario](examples/Vestuario/Vestuario.jpg)

Cada corte cambia la geometría de la ropa. Las [recetas de la galería](examples/Vestuario/) se pueden modificar y volver a exportar. Ejecutar desde la raíz del proyecto.

```bash
python scripts/create.py --out salida-otono --preset ana --outfit city --demo
python scripts/create.py --out salida-verano --base salida-otono/Ana-receta.json --outfit summer
python scripts/create.py --out salida-mixta --preset dario --top tee --outer bomber --bottom jeans
```

Elegir un conjunto con `--outfit` o combinar prendas. Funciona en todas las plantillas. Para ver los diez conjuntos con sus colores ejecutar `python scripts/create.py --list-outfits`.

| Estilo | `--outfit` | Prendas |
|---|---|---|
| Diario | `casual` | Polera de manga corta y jeans rectos |
| Verano | `summer` | Polera y shorts con dobladillo |
| Oficina | `office` | Camisa abotonada, cinturón y pantalón chino |
| Universitario | `college` | Camisa y falda plisada sobre la rodilla |
| Tejido | `knit` | Suéter de cuello alto y falda midi |
| Urbano | `street` | Polerón con capucha, bolsillo canguro y pantalón cargo |
| Deportivo | `sport` | Chaqueta bomber, polera y cargo |
| Invierno | `winter` | Abrigo de solapas, suéter y jeans |
| Ciudad | `city` | Abrigo, camisa y falda midi |
| Original | `classic` | Sobrecamisa abierta, polera y chinos |

| Capa | Elección de corte | Color RGB |
|---|---|---|
| Superior | `--top tee`, `shirt`, `turtleneck`, `hoodie` | `--tee` |
| Inferior | `--bottom chinos`, `jeans`, `cargo`, `shorts`, `skirt` (midi), `pleated` (plisada) | `--pants` |
| Exterior | `--outer none`, `overshirt`, `bomber`, `coat` | `--shirt` |

- Para vestir a la misma persona, partir de `--base`. Cambiar solo el corte solicitado. Por ejemplo, `--base Ana-receta.json --name AnaInvierno --outer coat --shirt 243954` conserva el resto de su ropa. Para quitar la capa exterior usar `--outer none`.
- Para una camisa blanca sin chaqueta, usar `--top shirt --tee f5f1e8 --outer none`. Para una polera, falda plisada y bomber, usar `--top tee --bottom pleated --outer bomber`.
- El orden de aplicación es plantilla o receta, conjunto, ajustes individuales. El conjunto sustituye las tres prendas y sus colores. La receta guarda los valores finales. Las recetas antiguas conservan sobrecamisa, polera y chinos. Al crear desde plantilla sin conjunto, indicar `--top` deja la prenda a la vista salvo que se indique una capa exterior.
- Las prendas se modelan en 3D en todos los niveles. La capa exterior determina las mangas visibles. La sobrecamisa lleva las mangas remangadas. Para ver la capucha y el bolsillo completos elegir `--outer none`. Usar `--demo` para inspeccionar codos, cintura y rodillas desde frente y espalda. Revisar abrigos, faldas y correas con la animación de destino. La tela sigue el esqueleto y puede atravesar otras piezas en poses amplias o al sentarse.

Ver la [prueba de movimiento](examples/Vestuario/Movimiento.jpg). Los archivos JSON guardan prendas, accesorios y presupuestos. Para repetir el clip de los ejemplos, añadir `--demo` al regenerarlos.

```bash
python scripts/create.py --out salida-elena --base examples/Vestuario/Elena-receta.json --demo
blender -b salida-elena/Elena-70000.blend -t 4 --python-exit-code 1 -P tests/check_skirt.py
python -B tests/test_clothes.py
```

La prueba de Blender detecta cruces entre la falda y las piernas en cada fotograma del clip. La auditoría de Python compara las coordenadas de las prendas en reposo para las 96 combinaciones de Ana y Mateo y revisa sus índices de malla. Los colores se excluyen de la comparación. La auditoría en reposo no evalúa colisiones.

## 108 controles de anatomía y movilidad

El [catálogo](references/parametros.md) reúne 24 controles corporales, 36 faciales, 40 de detalle y 8 de manos. Cada clave se puede ajustar desde la línea de comandos o en la receta JSON. Las doce plantillas y las seis formas de cara son puntos de partida adicionales. Las recetas anteriores heredan valores neutros en las claves nuevas.

![Rostros de Ana y Bruno en la base y dos variaciones](examples/Controles/Rostros-100.jpg)

En cada fila se mantienen el peinado, los colores, la estatura y la ropa. A refuerza la musculatura, los hombros y la mandíbula. B añade volumen en el abdomen y modifica las mejillas, los ojos y los labios. Los cambios se aplican antes de simplificar cada malla. El GLB lleva la forma final y el esqueleto corporal de 53 huesos. La edición de rasgos se realiza al generar el modelo.

![Siluetas de los mismos personajes](examples/Controles/Cuerpos-100.jpg)

### Usar los controles

Ejecutar desde la raíz del proyecto tras instalar las dependencias indicadas más abajo.

```bash
python scripts/create.py --list-controls
python scripts/create.py --preset ana --name Ada --muscle 1.06 --shoulders 1.04 --iris-size 1.05 --chin-width 1.04 --portrait --demo --triangles 100000 15000 --out salida-ada
python scripts/create.py --base examples/Controles/BrunoV-receta.json --name Luis --upper-lip 1.03 --portrait --out salida-luis
```

En JSON se escribe `upper_lip` y en el comando `--upper-lip`. El valor 1 es neutro salvo para la estatura, expresada en centímetros. Los valores son intensidades de deformación. Conservar la receta para generar todos los niveles de una misma identidad. Ver [seis recetas de ejemplo](examples/Controles/).

### Medir los resultados

La [tabla de mediciones](examples/Controles/Controles-100.csv) compara el mínimo y el máximo de cada control en Ana y Mateo. Las últimas columnas miden en milímetros el mayor desplazamiento de un vértice, incluyendo el cambio de escala por estatura. Se usa la superficie de diseño con presupuesto de 80.000 antes de reducir polígonos. Este dato no equivale a un cambio de perímetro ni garantiza que un detalle sea perceptible en todos los niveles.

```bash
python -m unittest discover -s tests
python tests/audit_controls.py ana > ana.csv
python tests/audit_controls.py mateo > mateo.csv
```

La auditoría recorre los dos extremos de los 107 controles que modifican la malla, detecta geometría no finita, falta de efecto y desplazamientos idénticos. Para probar un teléfono con la animación de diagnóstico, ejecutar `blender -b modelo.blend -t 4 --python-exit-code 1 -P tests/check_phone.py`. El generador calcula la separación respecto de la mano ya simplificada. Las poses propias pueden requerir ajustar el agarre. En combinaciones extremas revisar la ropa y los accesorios en movimiento.

## Manos con anatomía real

![Diez presets de mano, de la palma y del dorso](examples/Manos/Poses.jpg)

De izquierda a derecha: `relaxed`, `open`, `flat`, `fist`, `point`, `pinch`, `ok`, `thumbs_up`, `peace` y `claw`. Las poses se escriben en un archivo aparte y se hornean en el GLB como clips `pose_<nombre>`. Cada articulación tiene su rango anatómico y algunas van acopladas: la falange distal sigue a la media, el anular depende de sus vecinos, los dedos doblados no se separan y el pulgar solo cruza la palma si sale de su plano. Lo imposible se recorta y queda anotado en el informe.

```bash
python scripts/create.py --list-poses
python scripts/hand.py '{"preset":"fist","index":{"curl":0}}'
python scripts/create.py --out salida-manos --preset ana --poses examples/Manos/poses.json
```

Un preset es un punto de partida: cualquier instancia puede cambiar un dedo o un ángulo, y los presets propios se suman con `--pose-presets`. Ocho controles de identidad ajustan la mano en la receta, del ancho de la palma a la proporción entre índice y anular, y `joint_laxity` escala los rangos articulares de todo el cuerpo de esa persona. El informe agrega los ejes anatómicos de cada hueso, el ángulo del reposo y cuánto se tocan los dedos en cada pose. Ver [la skill de manos](skills/hands/SKILL.md), [la guía de poses de mano](skills/hands/references/poses.md) y el [archivo de ejemplo](examples/Manos/poses.json).

## Límites articulares

Cada GLB trae, hueso por hueso, cuánto puede girar la articulación de un adulto (`joint_laxity` los escala), para que un IK, un retarget o una animación procedural no deje un brazo detrás de la espalda ni una muñeca al revés. [Contrato](docs/joint_limits.md), [skill de articulaciones](skills/joints/SKILL.md), resolvedor en `scripts/joint_limits.py` y `tools/joint_limits.mjs`. `tools/joint_limits_sheet.sh` renderiza ocho poses extremas pedidas y recortadas, lado a lado ([poses](examples/Limites/poses_extremas.json)):

```bash
bash tools/joint_limits_sheet.sh salida/ "$PWD/limites"                           # prueba rápida, CPU
bash tools/joint_limits_sheet.sh salida/ "$PWD/limites_hq" --size 800 --samples 128   # calidad alta, GPU si hay
```

## Acabado del pelo y la barba

El acabado predeterminado `--finish natural` combina una base de volumen con tiras curvas que muestran hebras, cejas y barba con transparencia. Las pestañas superiores e inferiores tienen geometría propia. Las cejas siguen las expresiones y la barba acompaña la mandíbula. El color se toma de `--hair` y la distribución se repite con la misma semilla.

Se reserva parte del presupuesto de triángulos para las tiras y las pestañas. El GLB y el archivo de Blender incluyen un mapa RGBA compartido, independiente de los accesorios. Mide 512 px por lado por debajo de 24.000 triángulos, 1.024 px desde 24.000 y 2.048 px desde 80.000. Conservar la transparencia y ambas caras al sustituir el material en el motor. El resultado puede variar según el orden en que el motor dibuje las transparencias.

Usar `--finish classic` para conservar la geometría anterior y evitar el mapa adicional. Al abrir una receta antigua sin `finish`, se aplica el acabado natural.

## Retrato y materiales de piel

```bash
python scripts/create.py --out retrato --preset ana --finish natural --face-rig basic --triangles 150000 --portrait --samples 32
```

El acabado natural añade dos mapas compartidos por el rostro y los labios. El mapa de normales reproduce poros, líneas suaves en frente y contorno de ojos y estrías labiales. El segundo regula la rugosidad de la zona T, mejillas y labios. Blender usa además el canal rojo para variar la dispersión de la luz bajo la piel en orejas, nariz y labios. Las dimensiones por lado son 384, 768 y 1.536 px para los mismos intervalos de triángulos que el pelo. Las líneas de expresión están en el material y se deforman con la superficie.

El ojo tiene mayor curvatura sobre el iris, una capa especular y una línea de humedad en el párpado inferior. El sombreado del iris aproxima la sombra del párpado superior. La semilla controla una asimetría leve en los labios. También cambian el relieve del cuello, el ribete de la polera y el borde de los cuellos de camisa y sobrecamisa.

Los retratos de Blender usan una cámara de 78 mm a f/7,1, enfocada a la altura de los ojos, con luz lateral y de contra. El estudio conserva las vistas ortográficas de cuerpo completo y las inspecciones de ojos y boca. El GLB contiene la geometría, los colores y los mapas. La cámara de retrato, la iluminación, las fibras procedurales y la dispersión bajo la piel dependen de Blender. En Godot conviene revisar los materiales bajo la luz de la escena de destino.

## Piel, ojos y cabello

Los personajes nuevos llevan variaciones de color en mejillas, párpados, iris, labios y pelo. Siguen al personaje al animarlo. El GLB guarda el color por vértice en `COLOR_0` y conserva los mapas del acabado elegido. Si reemplazas el material en Godot, activa «Vertex Color → Use As Albedo». En Blender, el material del pelo también simula fibras con relieve. Los archivos que ya exportaste conservan su aspecto hasta que los regeneres con su receta.

Para comprobar los colores en Godot, agrega `--portrait` después de la ruta del GLB en el comando de verificación. Los GLB antiguos se siguen validando sin esa opción.

## Rig facial opcional

`--face-rig basic` añade mandíbula y ojos (56 huesos), una boca con interior anatómico (dientes, encías, lengua), párpados con grosor y pliegue, y 31 morfos ARKit (parpadeo, ojos, mejillas, nariz, cejas, labios) con 47 expresiones listas en `presets/face_expressions.json`, incluidos visemas del español. `scripts/lipsync.py` y `tools/face_talk.sh` lo hacen hablar con una voz, con labios sincronizados, expresión por palabra y gestos de cejas, mirada y cabeza. Por defecto es `none` y el resultado es idéntico al anterior. Ver [references/cara.md](references/cara.md).

```bash
python scripts/create.py --out salida --preset ana --face-rig basic
python scripts/face.py smile
```

El GLB incluye los huesos y los morfos faciales para animarlos en Godot. La sincronización de voz genera una pista JSON y un video en Blender. Para reproducir esa misma actuación en Godot, añadir el clip opcional `Hablar` a una copia del GLB. Se conservan los clips existentes y el audio se reproduce por separado.

```bash
python scripts/lipsync.py examples/Habla/palabras.json pista.json --acting examples/Habla/actuacion.json --fps 48
python scripts/face_clip.py salida/Ana-80000.glb pista.json Ana-habla.glb
```

Si ya generaste un video con `tools/face_talk.sh`, usa directamente su `pista.json`. Las [instrucciones de reproducción](references/cara.md) explican cómo mantener los tiempos al importar.

## Doce personajes y seis formas de rostro

![Retratos de los doce personajes](examples/Rostros/Rostros.jpg)

Elegir una plantilla de la tabla para empezar. Cada fila ofrece una forma de cara en ambas bases adultas. La forma modifica el contorno, el volumen de las mejillas, la inclinación de los ojos, las cejas, la nariz y los labios. Para cambiar de forma sin cambiar el vestuario ni el cuerpo, usar `--face-shape` con la receta actual.

| Forma | `--face-shape` | Mujer | Hombre |
|---|---|---|---|
| Ovalada | `oval` | `ana` | `mateo` |
| Redonda | `round` | `ines` | `bruno` |
| Cuadrada | `square` | `elena` | `tomas` |
| Corazón | `heart` | `vera` | `nico` |
| Diamante | `diamond` | `sofia` | `dario` |
| Alargada | `long` | `clara` | `leo` |

- Para conservar la identidad, reutilizar el JSON con `--base`. En recetas antiguas sin `face_shape` se usa `oval`. Se aplican los ajustes de mejillas y cuello de la base femenina.
- Para crear parientes, conservar la forma y cambiar uno o dos controles. `--cheeks` y `--eye-spacing` admiten 0.94 a 1.06. `--mouth` admite 0.90 a 1.10. El valor neutro es 1. En JSON usar `cheeks`, `eye_spacing` y `mouth`.
- Para un grupo de pasajeros, alternar filas y registrar cada receta. La semilla controla detalles como los mechones. Elegir otra forma para cambiar la estructura facial.
- Para revisar un rostro, añadir `--portrait`. Abrir las vistas `-rostro.png` y `-tres-cuartos.png` de cada nivel. Comparar con luz y ángulo iguales. Comprobar ojos, mandíbula, pelo, barba y aros.


Las [recetas de los retratos](examples/Rostros/) se generaron sin accesorios y con un máximo de 80.000 triángulos. Para reproducir la identidad de Inés en dos niveles y obtener vistas de su cara, ejecutar

```bash
python scripts/create.py --base examples/Rostros/ines-receta.json --out salida-ines --triangles 80000 15000 --portrait --demo
```

Para cambiar solo el rostro, conservar la receta de Inés y elegir otra forma y dos ajustes locales.

```bash
python scripts/create.py --base examples/Rostros/ines-receta.json --out salida-variante --name Iris --face-shape heart --eye-spacing 1.03 --mouth 0.97 --portrait
```

[Comparar a Ana y Sofía antes y después](examples/Rostros/Comparacion-Rostros.jpg). La base femenina tiene más volumen bajo los pómulos, una transición más suave hacia la mandíbula y el cuello ligeramente más estrecho. Los rasgos se generan en la malla en reposo y se mantienen al cambiar el presupuesto de triángulos.

## Proporciones y pose de reposo

![Comparación de Mateo y Ana antes y después de la corrección anatómica](examples/Anatomia.jpg)

Las vistas se generaron sin accesorios, con el mismo encuadre ortográfico y un máximo de 80.000 triángulos por modelo. Esta comparación documenta el ajuste corporal previo a la actualización facial. Las doce plantillas comparten una pose A centrada. El ancho corporal se ajusta por región para conservar el largo de los brazos y el tamaño de la cabeza, las manos y el calzado.

| Medida entre articulaciones del modelo | Mateo anterior | Mateo actual | Ana anterior | Ana actual |
|---|---:|---:|---:|---:|
| Hombro a codo | 24,2 cm | 32,2 cm | 22,2 cm | 29,2 cm |
| Codo a muñeca | 28,4 cm | 26,4 cm | 26,2 cm | 24,0 cm |
| Muñeca sobre el suelo en pose A | 97,9 cm | 91,3 cm | 90,7 cm | 85,4 cm |

El informe `*-control.json` contiene las medidas del esqueleto en `anatomy_cm`. El control usa las matrices de enlace del GLB y verifica simetría, longitudes, apoyo y coherencia entre niveles. Para actualizar un personaje, regenerar todos sus niveles desde la misma receta. Se conservan nombres y jerarquía de los huesos. Revisar contactos con objetos al reutilizar animaciones hechas para la postura anterior.

## Personajes y accesorios

![Lucía con cartera y teléfono, Pablo con mochila y Ana en tres niveles de detalle](examples/Accesorios/variantes.jpg)

Usar `--sex male` o `--sex female` para elegir la base anatómica. Ambas comparten el esqueleto, con ajustes en la mandíbula, el rostro, el cuello, los hombros, el torso y la cadera. Todos los accesorios y cortes de pelo se pueden combinar con cualquiera de las bases.

```bash
python scripts/create.py --out salida-lucia --preset ana --name Lucia --accessories purse phone jewelry watch --triangles 100000 --demo
python scripts/create.py --out salida-pablo --preset tomas --name Pablo --accessories cap backpack bag watch --triangles 115000 --demo
python scripts/create.py --out salida-ana --base examples/Accesorios/Ana-receta.json --demo
```

`--accessories` reemplaza la selección. Para conservar una receta y cambiar solo un elemento, usar una bandera como `--bag` o `--no-cap`. Para quitar todos usar `--accessories none`.

| Nombre | Accesorio | Anclaje |
|---|---|---|
| `cap` | Gorra con visera | Cabeza |
| `backpack` | Mochila y tirantes | Torso superior |
| `purse` | Cartera cruzada | Cadera y correa ponderada al torso |
| `bag` | Bolsa de compras | Mano derecha |
| `phone` | Teléfono | Mano izquierda |
| `watch` | Reloj | Antebrazo derecho |
| `jewelry` | Aros y collar | Cabeza y torso superior |

### Comparar la misma receta

[Receta de Ana con los siete accesorios](examples/Accesorios/Ana-receta.json) · [Informe del GLB](examples/Accesorios/Ana-control.json)

| Nivel automático | Máximo solicitado | Representación | Ejemplo animable |
|---|---|---|---|
| Alta | Desde 100.000 | Geometría 3D por pieza | [Ana 120k](examples/Accesorios/Ana-120000.glb) |
| Media | 30.000 a 99.999 | Texturas, 512 px por celda | [Ana 45k](examples/Accesorios/Ana-45000.glb) |
| Baja | 10.000 a 29.999 | Texturas, 256 px por celda | [Ana 15k](examples/Accesorios/Ana-15000.glb) |

`--detail auto` selecciona la representación por cada límite de triángulos. Usar `--detail high`, `--detail medium` o `--detail low` para imponer una en todos los niveles. En media y baja el generador proyecta los accesorios en un atlas RGBA compartido e integrado en el GLB y el archivo de Blender. Los recortes UV se mueven con los huesos y sus triángulos cuentan en el total. En perfil exacto algunos elementos planos, como la bolsa, pueden desaparecer. Para primeros planos laterales elegir alta. La mano izquierda adopta una pose de agarre específica con `--phone`. El teléfono sigue la palma y los dedos de la mano libre se mueven en la prueba. Al reutilizar clips externos, conserva las rotaciones de agarre de las falanges izquierdas o adapta la animación. Para volver a la pose abierta, regenera el personaje con `--no-phone`. No hay simulación dinámica de agarre.

## Probar el personaje

Abrir la [escena editable en Blender](examples/Mateo/Mateo-Rig-120000.blend) o importar uno de los GLB en Godot 4. Ambos incluyen el clip de diagnóstico `Prueba_movimiento` de dos segundos.

| Modelo | Límite de triángulos | Triángulos exportados |
|---|---:|---:|
| [Mateo detallado](examples/Mateo/Mateo-Rig-120000.glb) | 120.000 | 118.734 |
| [Mateo ligero](examples/Mateo/Mateo-Rig-30000.glb) | 30.000 | 29.773 |

[Ver el movimiento](examples/Mateo/Mateo-Movimiento.mp4) · [Receta de Mateo](examples/Mateo/Mateo-Rig-receta.json) · [Informe de verificación](examples/Mateo/Mateo-Rig-control.json)

## Generar un personaje

Usar Python 3.10 o posterior y Blender 4.3 con el ejecutable `blender` en el PATH. Godot es opcional para la comprobación en el motor. Las dependencias de Python se instalan en el entorno desde el que se lanza el generador.

Desde la raíz del proyecto, con un entorno virtual activo, ejecutar

```bash
python -m pip install -r requirements.txt
blender -v
python scripts/create.py --out salida --base examples/Mateo/Mateo-Rig-receta.json --demo
```

El reloj de Mateo se genera en 3D en alta y con textura en media. Para mantener la geometría en el nivel de 30.000, añadir `--detail high`.

El generador guarda en `salida/` una receta, un informe de control y, por cada límite, un GLB, un archivo de Blender y vistas PNG. Con `--demo` agrega el clip y una vista del movimiento. Sin ese argumento conserva el esqueleto y los pesos. Para repetir la generación elegir otra carpeta o un nombre distinto.

## Crear variantes

Para cambiar solo la sobrecamisa de Mateo y mantener el resto de su identidad, reutilizar su receta.

```bash
python scripts/create.py --out salida-azul --base examples/Mateo/Mateo-Rig-receta.json --name MateoAzul --shirt 233955 --demo
```

Para crear otro pasajero con dos niveles de detalle, elegir una plantilla y especificar los máximos de triángulos.

```bash
python scripts/create.py --out salida-nico --preset leo --name Nico --no-beard --cut short --triangles 60000 15000
```

El mínimo automático es de 10.000 triángulos por personaje. Cada nivel se entrega como archivo independiente. La jerarquía de huesos se mantiene, aunque la topología cambia. Para multitudes, evaluar también la cantidad de materiales y llamadas de dibujo en el motor.

Consultar `python scripts/create.py --help`, la [guía de parámetros y generación asistida](SKILL.md) y los [criterios de control](references/controles.md).

## Verificar en Godot

El generador verifica la geometría, los índices, los pesos normalizados, las matrices de enlace, la jerarquía y el presupuesto sobre el GLB exportado. Para comprobar también la importación y la reproducción del ejemplo en Godot 4, ejecutar desde Bash

```bash
CHECK=$(mktemp -d)
printf 'config_version=5\n' > "$CHECK/project.godot"
godot --headless --path "$CHECK" --script "$PWD/scripts/check_godot.gd" -- "$PWD/examples/Mateo/Mateo-Rig-30000.glb" --demo
```

El resultado esperado incluye `OK`, 29.773 triángulos y 53 huesos. Con `--face-rig basic`, el verificador exige 56 huesos, los tres nuevos bajo `Head` y 31 morfos en la piel del rostro. Para un personaje sin clip, omitir `--demo`. Revisar visualmente los contactos de la ropa, manos, hombros y pies al añadir nuevas poses.

Ejecutar `python -m unittest discover -s tests` para verificar poses de mano, recetas, cambios individuales, umbrales, proporciones y formas de rostro de las doce plantillas y los GLB de Ana y Mateo.

## Alcance

Las bases son adultos en pose A relajada con ropa casual. Cada personaje incluye un esqueleto corporal de cinemática directa (FK) con los diez dedos articulados y poses de mano anatómicas. La cinemática inversa, el agarre automático y la simulación de tela quedan fuera de esta versión.

[Licencia MIT](LICENSE)

## Inspección de contenido personalizado

Con las dependencias de Python instaladas, genera una prenda de prueba original y revisa sus recursos.

```sh
python examples/demo_package.py chaleco.package
python scripts/ts4.py chaleco.package
```

El lector acepta DBPF 2.1 sin compresión o con zlib y archivos .simgeom. Enumera geometrías GEOM 12–15 con posición y UV0, y candidatos a textura RLE2 DXT5 o DDS. Los índices parten en cero y siguen el orden del paquete dentro de cada tipo, primero RLE2 y luego DDS. No interpreta las relaciones CASP, las dependencias del juego ni sus scripts. La muestra es una prueba del formato y carece de ficha CAS para instalarla en el juego. Usa archivos de confianza con autorización para el destino previsto.

Referencias de formato [DBPF](https://thesims4moddersreference.org/reference/dbpf-format/), [GEOM y recursos](https://github.com/blancodagoat/blender-sims4-geom) y [RLE2](https://modthesims.info/wiki.php?title=Sims_4%3A0x3453CF95).

## Vestir un personaje con un archivo externo

Después de crear el chaleco de prueba del apartado anterior, ejecuta lo siguiente en una carpeta de salida nueva.

```sh
echo '[{"file":"chaleco.package","slot":"vest","swatch":1}]' > prendas.json
python scripts/create.py --preset ana --outfit casual --tee f5eee2 --assets prendas.json --accessories watch --triangles 45000 15000 --demo --out escalas
```

La [guía de importación](references/importacion.md) explica las categorías, los recolores, el ajuste de mangas, los límites de los formatos y los datos de procedencia. Los GLB contienen los mapas integrados y usan los mismos 53 huesos que el generador. La receta conserva rutas relativas a las fuentes. `external` en el informe por nivel contiene las piezas, su coste y los contactos que requieren revisión visual.

Para reproducir la prueba de Blender ejecuta `python -B tests/check_import.py`. Verifica dos niveles animados con un atlas interno y compara los píxeles RGB del chaleco exportado con la segunda variante.
