---
name: crear-personajes-3d
description: Crear humanos 3D animables de una misma familia visual, NPC para simuladores, variantes del personaje Mateo, personajes con rig y pesos, niveles de detalle o presupuestos de triángulos. Usar para generar y verificar archivos Blender y GLB compatibles con Godot, conservar identidad visual y variar parámetros sin rediseñar el cuerpo.
---

# Crear personajes 3D animables

Usar el generador incluido. Resolver pedidos sencillos sin escribir código 3D. El generador ya incorpora las mallas, proporciones, materiales, esqueleto, reparto de pesos, estudio y verificación. Trabajar en una carpeta nueva fuera de esta skill.

## Camino rápido

1. Identificar la carpeta que contiene este SKILL.md. Asignar su ruta absoluta a `SKILL`. Comprobar `python3 -c "import numpy,scipy"` y `blender -v`. Usar Python 3.10+ y Blender 4.3 de preferencia. Buscar los ejecutables locales si faltan en PATH.
2. Elegir la primera fila que corresponda. Sustituir nombres y límites por los pedidos. Usar un directorio de salida propio por encargo. Conservar los ajustes restantes.

| Pedido | Argumentos para el generador |
|---|---|
| Mismo personaje con un cambio | `--base /ruta/Mateo-receta.json --name Bruno --shirt 784434` |
| Mateo con esqueleto y muestra de movimiento | `--preset mateo --name Mateo --demo` |
| Variante sin barba y pelo corto | `--preset leo --name Leo` |
| Variante alta de camisa azul | `--preset tomas --name Tomas` |
| Un personaje con tres LOD | `--preset mateo --triangles 120000 45000 15000` |

3. Ejecutar una vez por identidad. Si no hay instrucciones adicionales, este comando produce un personaje animable con un máximo de 80.000 triángulos.

```bash
python3 -B "$SKILL/scripts/create.py" --out "$PWD/salida" --preset mateo --triangles 80000
```

4. Usar `--demo` si se solicita una animación, una prueba de funcionamiento o un ejemplo inicial con rig. Genera un clip de dos segundos que vuelve al reposo. Sin ese argumento también se genera el esqueleto completo y los pesos, sin clips. Para otra acción animar el rig en una copia y comprobar la nueva acción.
5. Leer el resultado de la consola y el archivo `*-control.json`. Abrir las imágenes de frente, espalda y prueba si existe. Revisar silueta, ojos, pelo, continuidad de hombros y ropa, manos, rodillas y contacto de los pies. Comparar variantes a igual encuadre. Corregir los defectos visibles y repetir la verificación antes de entregar. Para Godot, presupuestos ajustados, cambios de anatomía o errores consultar [references/controles.md](references/controles.md).
6. Guardar y entregar los archivos solicitados. Por defecto incluir GLB, Blender, vista y receta reutilizable. En lotes grandes agrupar por identidad. Informar el número real de triángulos de cada GLB, si hay un clip y las limitaciones pertinentes. No incluir archivos temporales ni carpetas del motor.

## Cambios que admite el comando

| Parámetro | Ejemplo y efecto |
|---|---|
| `--name` | `Mateo-Rig`, sin espacios. Es el prefijo del archivo |
| `--base` o `--preset` | Reutilizar una receta guardada o elegir mateo, leo o tomas. Elegir una opción |
| `--height` | Altura aproximada de pie en cm, entero de 145 a 210 |
| `--build`, `--face`, `--jaw`, `--nose` | Multiplicadores de ancho corporal, rostro, mandíbula y proyección nasal. Usar 1 como referencia y cambios de 0.03 a 0.08 para parientes |
| `--cut` | `swept` peinado lateral, `short` corto o `bald` calvo |
| `--beard`, `--no-beard`, `--watch`, `--no-watch` | Activar o quitar barba con bigote o reloj |
| `--skin`, `--hair`, `--eyes`, `--shirt`, `--tee`, `--pants` | Color hexadecimal RGB de seis dígitos sin numeral. Se calculan tonos complementarios para costuras, labios, uñas y mechones |
| `--seed` | Semilla entera para las variaciones finas del pelo y vello. Preservarla para la misma persona |
| `--triangles` | Uno o varios máximos enteros por personaje completo, sin separadores. Cada máximo genera un archivo independiente |
| `--samples` | Muestras del render. Usar 4 para inspección rápida y 24 o más para presentación |

## Reglas de continuidad

- Tomar como base la última receta aprobada en pedidos de continuidad. Si solo se pidió cambiar la camisa, mantener cara, cuerpo, pelo, semilla y accesorios. Si falta la receta, buscarla con los archivos del personaje. Para un modelo externo conservar la fuente y trabajar sobre una copia.
- Distinguir personajes de variaciones de vestuario. Para una persona nueva de la misma serie variar dos o tres rasgos del rostro, un rasgo de la silueta y un color. Conservar estilo semirrealista, escala, acabado, proporciones anatómicas, jerarquía y luces salvo pedido explícito.
- Mantener la identidad al cambiar de LOD. Cambiar solo el límite. Compartir jerarquía y reposo, evitando prometer índices de vértices idénticos.
- La plantilla directa representa un adulto masculino con sobrecamisa, polera, pantalón y zapatillas en pose A relajada, con manos libres. El rig es corporal FK con dedos. No incluye controles faciales, IK, física textil ni una mochila en la mano. Para otra anatomía, vestuario o accesorios seguir el procedimiento de extensión de la referencia y verificar el resultado. No presentar un cambio de color como una nueva prenda.
