---
name: crear-personajes-3d
description: Crear hombres y mujeres 3D animables de una misma familia visual con 108 controles de anatomía y movilidad, doce plantillas, seis formas de rostro, vestuario combinable con camisas, poleras, faldas, abrigos y pantalones, gorras, mochilas, carteras, bolsas, smartphones con animación de lectura y uso, relojes y joyería, simulación opcional de caída de tela con NeDO, importación de ropa y contenido personalizado de Los Sims 4 (.package, .simgeom), OBJ, FBX, GLB y Blender, NPC para simuladores, variantes del personaje Mateo, personajes con rig y pesos, niveles de detalle o presupuestos de triángulos. Usar para generar y verificar archivos Blender y GLB compatibles con Godot, conservar identidad visual y variar parámetros sin rediseñar el cuerpo.
---

# Crear personajes 3D animables

Usar el generador incluido. Resolver pedidos sencillos sin escribir código 3D. El generador ya incorpora las mallas, proporciones, materiales, esqueleto, reparto de pesos, estudio y verificación. Trabajar en una carpeta nueva fuera de esta skill.

Si el usuario aporta ropa, pelo o accesorios externos, sigue [importación de recursos](references/importacion.md) antes de generar. Identifica la categoría, conserva la procedencia, usa `--assets` y revisa contactos en movimiento.

Si se pide NeDO, caída física de la ropa o asentar una prenda, sigue [la guía de simulación](references/nedo.md). Selecciona una prenda con `--nedo` y usa `--demo`. Comprueba los contactos y compara con la misma receta y `--nedo off`. En los demás casos conserva el flujo habitual.

## Acabado y retratos

Para retratos elegir `--finish natural --face-rig basic --portrait --samples 32` y, salvo otro presupuesto, `--triangles 150000`. Se generan hebras y cejas con transparencias, pestañas, ojos húmedos y mapas de piel. Revisar el nacimiento del pelo, la barba, los párpados y la unión del cuello en las dos vistas. Usar `--finish classic` si se pide el aspecto anterior o se deben evitar los mapas adicionales. Indicar el acabado al reutilizar una receta antigua. Para juegos comprobar el GLB con sus colores de vértice, mapas de normales, rugosidad y transparencias. La iluminación y la cámara de retrato de 78 mm son del estudio de Blender.

## Camino rápido

1. Identificar la carpeta que contiene este SKILL.md. Asignar su ruta absoluta a `SKILL`. Comprobar `python3 -c "import numpy,scipy,PIL"` y `blender -v`. Usar Python 3.10+ y Blender 4.3 de preferencia. Instalar NumPy, SciPy y Pillow 9.1+ en Python externo si faltan. Buscar los ejecutables locales si faltan en PATH.
2. Elegir la primera fila que corresponda. Sustituir nombres y límites por los pedidos. Usar un directorio de salida propio por encargo. Conservar los ajustes restantes.

| Pedido | Argumentos para el generador |
|---|---|
| Mismo personaje con un cambio | `--base /ruta/Mateo-receta.json --name Bruno --shirt 784434` |
| Mujer de cara redonda con retratos | `--preset ines --portrait` |
| Hombre de cara alargada con pómulos más llenos | `--preset leo --cheeks 1.04 --portrait` |
| Usa el celular, desliza y toca la pantalla | `--smartphone pro --phone-action browse` |
| Lee el celular mientras lleva una bolsa | `--preset ana --bag --smartphone compact --phone-action read` |
| Mujer con cartera, teléfono y joyas | `--preset ana --accessories purse phone jewelry` |
| Hombre con gorra, mochila y reloj | `--preset tomas --accessories cap backpack watch` |
| Mujer de pelo corto con bolsa | `--preset sofia --accessories bag` |
| La misma persona con mochila, sin gorra | `--base /ruta/receta.json --backpack --no-cap` |
| Mateo con esqueleto y muestra de movimiento | `--preset mateo --name Mateo --demo` |
| Variante sin barba y pelo corto | `--preset leo --name Leo` |
| Variante alta de camisa azul | `--preset tomas --outfit office --tee 5684ac` |
| Un personaje con tres LOD | `--preset mateo --triangles 120000 45000 15000` |
| Manos en puño, señalando o en pinza | `--preset ana --poses /ruta/poses.json` |

3. Ejecutar una vez por identidad. Si no hay instrucciones adicionales, este comando produce un personaje animable con un máximo de 80.000 triángulos.

```bash
python3 -B "$SKILL/scripts/create.py" --out "$PWD/salida" --preset mateo --triangles 80000
```

4. Usar `--demo` si se solicita una animación, una prueba de funcionamiento o un ejemplo inicial con rig. Genera un diagnóstico de dos segundos que vuelve al reposo. Si el pedido incluye usar el celular, elegir la acción de la tabla. `read` y `browse` activan la animación por sí mismas y añaden un clip de seis segundos. Sin acciones ni `--demo` se conserva el esqueleto completo con pesos. Para otra acción animar el rig en una copia y comprobar la nueva acción.
5. Leer el resultado de la consola y el archivo `*-control.json`. Comprobar que `anatomy_cm` coincida en todos los niveles de cada personaje. Abrir las imágenes de frente, espalda y prueba si existe. Revisar silueta, ojos, pelo, continuidad de hombros y ropa, manos, rodillas y contacto de los pies. Comparar variantes a igual encuadre. Corregir los defectos visibles y repetir la verificación antes de entregar. Para Godot, presupuestos ajustados, cambios de anatomía o errores consultar [references/controles.md](references/controles.md).
6. Guardar y entregar los archivos solicitados. Por defecto incluir GLB, Blender, vista y receta reutilizable. En lotes grandes agrupar por identidad. Informar el número real de triángulos de cada GLB, si hay un clip y las limitaciones pertinentes. No incluir archivos temporales ni carpetas del motor.

## Vestuario

Elegir un conjunto con `--outfit` o combinar prendas. Funciona en todas las plantillas. Para ver los diez conjuntos con sus colores ejecutar `python3 -B "$SKILL/scripts/create.py" --list-outfits`.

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

## Ajustar anatomía sin escribir código

Usar el [catálogo de 108 controles](references/parametros.md) o ejecutar `python3 -B "$SKILL/scripts/create.py" --list-controls`. Hay 24 de cuerpo, 36 de rostro, 40 de detalle y 8 de manos. Empezar por una plantilla o una receta anterior. Aplicar solo los cambios pedidos, con un directorio de salida distinto. Las claves JSON como `head_scale` se escriben `--head-scale` en el comando. El valor central general es 1 salvo la estatura en centímetros. Revisar los valores de la plantilla antes de cambiar un control.

| Objetivo | Argumentos sugeridos |
|---|---|
| Hombros más amplios y brazos definidos | `--shoulders 1.06 --muscle 1.06 --upper-arm 1.04` |
| Mayor volumen de cintura y abdomen | `--adiposity 1.06 --waist 1.04 --abdomen 1.04` |
| Cambiar la silueta conservando el rostro | `--hips 1.05 --thighs 1.04 --calves 1.02` |
| Mejillas más llenas y pómulos altos | `--cheeks 1.04 --malar-height 1.04 --portrait` |
| Afinar punta nasal y labios | `--tip-width 0.96 --upper-lip 0.98 --lower-lip 0.97 --portrait` |

En una variante nueva, mover pocos controles a la vez y conservar la semilla. Para cambios pequeños usar pasos de 0.02 a 0.04. Guardar la receta resuelta con todos sus valores. Para detalles de ojos, cejas, nariz, boca u orejas, revisar retratos de frente y tres cuartos, preferiblemente con 100.000 triángulos o más. En baja se pierden detalles pequeños. La edición define la geometría en reposo. El rig corporal anima el resultado.

## Manos

Con teléfono, la izquierda conserva la forma de agarre y el recorrido del pulgar. Los siete ajustes de forma de la mano se aplican a las manos libres. Para añadir gestos de la derecha, usar `right` y omitir `left` o dejarlo en `rest`. El gesto y el uso del teléfono quedan en clips separados. Si se necesita una pose de ambas manos, generar una variante con `--no-phone`.

Para poses, gestos, animación o videos de manos, usar la skill [skills/hands/SKILL.md](skills/hands/SKILL.md). En resumen: escribir un archivo de clips y pasarlo con `--poses`, partir de un preset (`--list-poses`) y cambiar solo lo pedido, probar la pose sin Blender con `python3 -B "$SKILL/scripts/hand.py" '<pose>'` y revisar `hands.warnings` y `hands.contacts` del informe. Un recorte significa que se pidió algo imposible; un contacto sobre 3 mm entre dedos, 6 mm del pulgar o 4 mm contra la palma significa que la pose atraviesa la piel. Corregir la pose, no los límites. `joint_laxity` en la receta escala los rangos articulares de todo el cuerpo, no solo los de la mano. Las skills específicas están listadas en [skills/README.md](skills/README.md).

## Movimiento del cuerpo y límites articulares

Todo personaje trae en el GLB los límites anatómicos de cada articulación (contrato en [docs/joint_limits.md](docs/joint_limits.md)). Para animar con IK, retarget, mocap, movimiento procedural o cuadros clave, usar la skill [skills/joints/SKILL.md](skills/joints/SKILL.md): recortar cada hueso con `clampBone` de `tools/joint_limits.mjs` después de cada iteración, validar y corregir GLB animados con `python3 -B "$SKILL/scripts/joint_limits.py" check|fix`, y mostrar el antes y después con `bash "$SKILL/tools/joint_limits_sheet.sh"`.

## Rostros

Para expresiones, gestos, parpadeo, mirada y visemas de habla, usar la skill [character-face](skills/face/SKILL.md). Requiere `--face-rig basic`.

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

## Cambios que admite el comando

| Parámetro | Ejemplo y efecto |
|---|---|
| `--name` | `Mateo-Rig`, sin espacios. Es el prefijo del archivo |
| `--base` o `--preset` | Reutilizar una receta guardada o elegir una plantilla de la tabla de rostros. Elegir una opción |
| `--sex` | `male` para hombre o `female` para mujer. El corte, barba y accesorios pueden cambiar por separado |
| `--accessories` | Lista completa separada por espacios. Usar `none` para quitar todos. Para modificar un solo accesorio activar o quitar la bandera individual |
| `--detail` | `auto` por defecto, o elegir `high`, `medium`, `low`. Solo controla la representación de accesorios |
| `--height` | Altura aproximada de pie en cm, entero de 145 a 210 |
| `--build`, `--face`, `--jaw`, `--nose` | Contextura, ancho del rostro, mandíbula y proyección nasal. La contextura conserva la longitud de los brazos y el tamaño de la cabeza y el calzado. Usar 1 como referencia y cambios de 0.03 a 0.08 para parientes |
| `--cut` | `swept` peinado lateral, `short` corto, `ponytail` coleta o `bald` calvo |
| `--beard`, `--no-beard`, `--watch`, `--no-watch` | Activar o quitar barba con bigote o reloj |
| `--skin`, `--hair`, `--eyes`, `--shirt`, `--tee`, `--pants` | Color hexadecimal RGB de seis dígitos sin numeral. Se calculan tonos complementarios para costuras, labios, uñas y mechones |
| `--seed` | Semilla entera para las variaciones finas del pelo y vello. Preservarla para la misma persona |
| `--triangles` | Uno o varios máximos enteros por personaje completo, sin separadores. Cada máximo genera un archivo independiente |
| `--samples` | Muestras del render. Usar 4 para inspección rápida y 24 o más para presentación |

## Rig facial opcional

`--face-rig basic` (receta `face_rig`) añade los huesos `Jaw`, `LeftEye` y `RightEye` (56 en total), una boca con interior anatómico (dientes, encías, lengua), párpados con grosor y pliegue, y 31 morfos ARKit con 47 expresiones (emociones, gestos y visemas del español). Para usarlos, y para hacer hablar al personaje con una voz y actuar la línea, ver [skills/face](skills/face/SKILL.md). Revisión visual: `bash tools/face_review.sh <salida>`. Las expresiones se resuelven con `python scripts/face.py <preset>` desde `presets/face_expressions.json`, que se puede ampliar con `--presets`. Sin la opción, la salida no cambia (53 huesos). El GLB guarda huesos y morfos. Para animar el habla en Godot, usar `python scripts/face_clip.py modelo.glb pista.json modelo-habla.glb` y reproducir el clip `Hablar` junto con el audio original. Detalles en `references/cara.md`.

## Accesorios y resolución

| Accesorio | Activar | Quitar |
|---|---|---|
| Gorra con visera | `--cap` | `--no-cap` |
| Mochila con dos tirantes | `--backpack` | `--no-backpack` |
| Cartera cruzada | `--purse` | `--no-purse` |
| Bolsa en la derecha | `--bag` | `--no-bag` |
| Teléfono con agarre en la mano izquierda | `--phone` | `--no-phone` |
| Reloj en la muñeca derecha | `--watch` | `--no-watch` |
| Aros y collar | `--jewelry` | `--no-jewelry` |

Para elegir un smartphone de una, dos o tres cámaras usa `--smartphone compact`, `standard` o `pro`. El modelo activa el teléfono. Cambia solo la funda con `--case-color 537a83`. La pantalla y las cámaras tienen texturas distintas en detalle bajo y medio.

Si el personaje usa el teléfono, elegir `--phone-action browse` para levantarlo, inclinar la cabeza, deslizar el pulgar izquierdo y tocar. Si solo lee, usar `--phone-action read`. Para deslizar con una bolsa en la derecha elegir `--bag --phone-action browse`. Con teléfono y `--demo` se elige automáticamente según la bolsa. Para sostenerlo en reposo elegir `--phone-action hold` sin `--demo`. La acción se conserva en la receta. En Godot seleccionar `Usar_telefono` o `Leer_telefono`. Revisar los fotogramas 65 a 78 y 96 a 98 en Blender cuando se use el pulgar. Inspeccionar desde detrás del hombro y de perfil. El meñique debe quedar bajo la base del equipo, los demás dedos detrás o al borde y la muñeca alineada con el antebrazo. La zona superior de la pantalla debe quedar despejada. La conversación es fija. Regenerar modelos antiguos desde su receta para actualizar el agarre.

Con `--phone`, la mano izquierda tiene una pose de agarre específica. La prueba de movimiento mantiene ese agarre y mueve los dedos libres de la derecha. Al importar otro clip, revisar las rotaciones de las falanges. Para abrir la mano y quitar el teléfono usar `--no-phone`.

Para tres niveles, usar `--triangles 120000 45000 15000 --detail auto`. Desde 100.000 corresponde alta, con objetos 3D. De 30.000 a 99.999 corresponde media, con texturas de 512 píxeles por recorte. En baja, de 10.000 a 29.999, usar 256 píxeles por recorte. Se comparte un atlas RGBA integrado en el GLB y el Blender. Las superficies de soporte se incluyen en el presupuesto. En vista de perfil los recortes pueden perder volumen. Inspeccionar la silueta a la distancia de uso, especialmente en gorra y correas. Comprobar que `accessories` en el informe tenga todas las piezas y muestre `mesh` en alta o `texture` en las demás. Conservar todas las banderas al generar los niveles del mismo personaje.

## Reglas de continuidad

- Tomar como base la última receta aprobada en pedidos de continuidad. Si solo se pidió cambiar la camisa, mantener cara, cuerpo, pelo, semilla y accesorios. Si falta la receta, buscarla con los archivos del personaje. Para un modelo externo conservar la fuente y trabajar sobre una copia.
- Distinguir personajes de variaciones de vestuario. Para una persona nueva de la misma serie variar dos o tres rasgos del rostro, un rasgo de la silueta y un color. Conservar estilo semirrealista, escala, acabado, proporciones anatómicas, jerarquía y luces salvo pedido explícito.
- Mantener la identidad al cambiar de LOD. Cambiar solo el límite. Compartir jerarquía y reposo, evitando prometer índices de vértices idénticos.
- Las plantillas representan hombres y mujeres adultos con prendas combinables y zapatillas en pose A relajada. El rig es corporal FK con dedos y poses de mano anatómicas, más el rig facial opcional. No incluye IK, física textil ni agarre automático. Para otra anatomía, vestuario o accesorios seguir el procedimiento de extensión de la referencia y verificar el resultado. No presentar un cambio de color como una nueva prenda.
