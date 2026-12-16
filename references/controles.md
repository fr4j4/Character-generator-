# Control de calidad y extensión

## Cambios anatómicos

Consultar [parámetros y rangos](parametros.md). Los campos se registran en `scripts/controls.py`. Las correcciones locales de la cara se aplican antes de los perfiles generales, en `features.py` y `human.py`. Los puntos del cuerpo y las articulaciones se comparten en `anatomy.py`. Verificar que las capas se muevan juntas en flexión, especialmente las mangas y el reloj. Si el personaje lleva mochila, inspeccionar ambos tirantes. Con gorra y aros, revisar también ambos perfiles y el movimiento de cabeza. Una prenda amplia puede ocultar parte de un cambio corporal.

## Presupuesto por personaje

- Para un humano lejano partir con 15.000 a 30.000, para distancia media 45.000 a 90.000 y para primeros planos 150.000 a 400.000. En una solicitud de detalle máximo usar 3.000.000 como techo inicial. Respetar siempre el objetivo explícito y distinguir máximo por personaje de máximo del lote. Si se da un total de escena repartirlo primero.
- El mínimo automático es 10.000. Por debajo de ese valor crear una copia de trabajo de la malla, simplificar mechones, costuras, dedos lejanos, interior y accesorios, preservar los bucles de flexión y volver a medir. Conservar ojos, manos y silueta legibles a la distancia de uso. Reducir materiales y llamadas de dibujo por separado si el destino es una multitud.
- Interpretar una cifra sin indicación de exactitud como techo. Si se pide una cantidad exacta medir el déficit sobre el GLB final y ajustar detalle visible localizado. Declarar cualquier diferencia. Evitar vértices duplicados, caras invisibles y subdivisión sin efecto.
- Para `--build` admitir 0.85–1.17, para `--face` 0.90–1.10, para `--jaw` 0.87–1.12 y para `--nose` 0.80–1.20. Revisar la unión de mandíbula y cuello en los extremos. La semilla va de 0 a 4294967295.

## Proporciones en reposo

Las doce plantillas comparten puntos de referencia en `scripts/anatomy.py`. Cambiar los centros de articulación allí para que el esqueleto, las mangas, las manos y los accesorios conserven sus anclajes. La contextura modifica el volumen del cuerpo y la separación de los hombros y las caderas. Usar `--face` para el ancho de cara y `--height` para la estatura.

La escala neutra de mano se ajustó en torno a la muñeca. Respecto a la versión anterior, el largo y el ancho bajan un 5 % en la base femenina y un 3 % en la masculina. El grosor de los dedos baja un 6 % total en ambas. El parámetro `--hand-size` sigue siendo relativo a la base, entre 0.92 y 1.08. Al regenerar recetas antiguas se aplican las nuevas proporciones. Los archivos ya exportados se conservan. Comparar los puntos de la muñeca y la punta de `MiddleDistal` en reposo con el mismo encuadre.

Leer `anatomy_cm` de cada nivel. El informe mide desde las matrices de enlace del GLB. Compara hombro a codo con codo a muñeca, cadera a rodilla con rodilla a tobillo, y registra la altura de la pelvis y las muñecas en pose A. Las distancias son entre articulaciones internas. Los márgenes de control corresponden a estas bases adultas y esta pose. Revisarlos si se cambia de estilo o postura.

Con `--phone`, los dedos izquierdos rodean el teléfono en la pose de enlace y la mano derecha queda libre para la prueba de movimiento. La jerarquía se conserva. Para aplicar una animación externa, conservar la pose de agarre de los dedos izquierdos o adaptar su rotación. Revisar el contacto del teléfono en los extremos del movimiento. Para una mano abierta regenerar la misma receta con `--no-phone`. La correa del reloj en baja y media se proyecta sobre una banda UV cerrada adaptada a la muñeca.

Comparar el frente y el perfil con cámara ortográfica, escala común, suelo visible y sin accesorios. Comprobar la caída de las mangas, el espacio entre manos y muslos, la transición de la cadera a las piernas y el apoyo de las suelas. Repetir con accesorios y en flexión. Al importar animaciones anteriores, revisar la pose de enlace y adaptar el alcance de las manos a los nuevos largos.

## Comprobar la cara

Usar `--portrait` con el mismo encuadre en todos los niveles. Revisar ambos ojos y el contacto de las cejas, el volumen bajo los pómulos, la transición de mandíbula a cuello y la posición de los mechones. Repetir con el pelo corto y sin barba si el contorno queda tapado. Para una modificación localizada, ajustar primero `--cheeks`, `--eye-spacing` o `--mouth`. Conservar la altura de la cabeza.

Las formas se definen en `scripts/faces.py` y se aplican en `scripts/shape.py` sobre la piel, los rasgos y los objetos sujetos a la cabeza. Mantener la misma deformación en todas las capas antes de generar las texturas. Para incorporar una forma, añadir su perfil, las dos plantillas y las pruebas de simetría, continuidad y límites.

## Comprobar el rig

El generador calcula 53 huesos, incluidos Root, Hips, columna, cuello, cabeza, clavículas, brazos, manos, tres segmentos por dedo, piernas, pies y puntas. Mantener la escala en metros, el origen en el suelo y la orientación glTF estándar. El lado Left corresponde a la izquierda del personaje.

El control lee los accesores del GLB final y comprueba presupuesto, triángulos indexados, normales y coordenadas finitas, jerarquía, matrices de enlace invertibles, hasta cuatro influencias, pesos normalizados y cobertura de huesos salvo Root. Con demo también comprueba curvas variables. Los controles numéricos no detectan todas las intersecciones.

Para validar en Godot 4, fijar MODEL y SKILL a rutas absolutas. Utilizar un proyecto temporal limpio. Omitir el último argumento si no hay demo.

```bash
CHECK=$(mktemp -d)
printf 'config_version=5\n' > "$CHECK/project.godot"
godot --headless --path "$CHECK" --script "$SKILL/scripts/check_godot.gd" -- "$MODEL" --demo
```

Comprobar que el motor devuelve OK. El script abre el GLB, recuenta triángulos y comprueba el vínculo con Skeleton3D. Si hay un clip de diagnóstico, lo adelanta y comprueba el giro del antebrazo. Para una acción distinta modificar esa comprobación en una copia según el hueso que deba moverse. Verificar en el destino antes de prometer compatibilidad con un sistema de retargeting concreto.

## Ajuste de prendas

Comprobar `clothes` en el informe y `top`, `outer` y `bottom` en la receta. La ropa se elige al generar el personaje. Se omiten las piezas cubiertas, como las mangas interiores. Para quitar una chaqueta, regenerar con `--base` y `--outer none` en una carpeta nueva.

En `scripts/options.py` se declaran los cortes y los conjuntos. En `scripts/clothes.py` se modelan prendas, piel expuesta y detalles sobre los perfiles de `human.py`. Las mangas se construyen en los marcos del hombro y del codo. Conservar los nombres de sección al añadir variantes. En `rig.py` se mezclan los pesos de ambas piernas en el centro de las faldas y los faldones del abrigo. Para un personaje sentado probar la postura completa en el asiento. Ajustar la tela o crear una forma correctiva si aparecen cruces.

## Recuperación y variantes fuera de plantilla

- Si la salida existe, usar una carpeta nueva y conservar la versión aprobada. Si el proceso falla, revisar el mensaje final. No marcar completo un GLB sin pesos, sin validar o por encima del máximo.
- Si cambia la silueta al simplificar, reservar más caras para la zona afectada y compensar en adornos dentro del mismo máximo. Si el cráneo atraviesa el pelo, corregir la separación local del casquete y su prioridad. Si al doblar una extremidad se separa la ropa, ajustar los pesos de ambas superficies y volver a probar.
- Trabajar sobre una copia del generador para un proyecto específico. En geometry.py se definen los perfiles interpolados, tubos, anillos, materiales y escala. human.py construye cada sección en centímetros, con Z vertical y el frente en +Y antes de la conversión a Blender. Conservar los identificadores de sección al reemplazar geometría. Modelar volumen y contorno antes de costuras, uñas, pelo y vello. Usar fotos y cotas del pedido cuando existan.
- Para cambiar la anatomía, mover conjuntamente articulaciones, mallas y ropa. Ajustar la silueta desde frente y perfil, la posición de ojos y manos, anchura de hombros y pelvis, flexión de rodillas y apoyo de ambos pies. Crear prendas nuevas sobre el cuerpo en reposo, con holgura en codo, axila e ingle. Para un objeto en la mano, crear una pieza rígida ligada a Hand y animar el agarre desde reposo. No congelar la pose en el esqueleto de enlace.
- En shape.py ajustar la silueta junto con las articulaciones. En wardrobe.py separar los objetos por grupo de proyección y hueso. Para las texturas de media y baja conservar los mismos grupos en atlas.py y revisar la cobertura UV. En rig.py mantener nombres y padres estables. Actualizar puntos de anclaje y zonas de mezcla. Para dedos conservar cada cadena en la falange correspondiente. En export.py medir después de modificadores y antes de exportar. En verify.py verificar el GLB terminado. Reabrir la escena, revisar reposo, máxima flexión y vuelta a reposo. Usar el render de la geometría final en toda comparación.
