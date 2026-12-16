# Character-generator-

Generador de personajes humanos animables para Blender y Godot. Parte de una receta JSON y conserva una misma familia visual y una jerarquía de **53 huesos** entre variantes. Permite cambiar un rasgo por vez y generar varios niveles de detalle en una sola ejecución.

![Mateo en reposo, en movimiento y de espaldas](examples/Mateo/vistas.jpg)

## Probar el personaje

Abrir la [escena editable en Blender](examples/Mateo/Mateo-Rig-120000.blend) o importar uno de los GLB en Godot 4. Ambos incluyen el clip de diagnóstico `Prueba_movimiento` de dos segundos.

| Modelo | Límite de triángulos | Triángulos exportados |
|---|---:|---:|
| [Mateo detallado](examples/Mateo/Mateo-Rig-120000.glb) | 120.000 | 118.737 |
| [Mateo ligero](examples/Mateo/Mateo-Rig-30000.glb) | 30.000 | 29.726 |

[Ver el movimiento](examples/Mateo/Mateo-Movimiento.mp4) · [Receta de Mateo](examples/Mateo/Mateo-Rig-receta.json) · [Informe de verificación](examples/Mateo/Mateo-Rig-control.json)

## Generar un personaje

Usar Python 3.10 o posterior y Blender 4.3 con el ejecutable `blender` en el PATH. Godot es opcional para la comprobación en el motor. Las dependencias de Python se instalan en el entorno desde el que se lanza el generador.

Desde la raíz del proyecto, con un entorno virtual activo, ejecutar

```bash
python -m pip install -r requirements.txt
blender -v
python scripts/create.py --out salida --base examples/Mateo/Mateo-Rig-receta.json --demo
```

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

Las plantillas son `mateo`, `leo` y `tomas`. El mínimo automático es de 10.000 triángulos por personaje. Cada nivel se entrega como archivo independiente. La jerarquía de huesos se mantiene, aunque la topología cambia. Para multitudes, evaluar también la cantidad de materiales y llamadas de dibujo en el motor.

Consultar `python scripts/create.py --help`, la [guía de parámetros y generación asistida](SKILL.md) y los [criterios de control](references/controles.md).

## Verificar en Godot

El generador verifica la geometría, los índices, los pesos normalizados, las matrices de enlace, la jerarquía y el presupuesto sobre el GLB exportado. Para comprobar también la importación y la reproducción del ejemplo en Godot 4, ejecutar desde Bash

```bash
CHECK=$(mktemp -d)
printf 'config_version=5\n' > "$CHECK/project.godot"
godot --headless --path "$CHECK" --script "$PWD/scripts/check_godot.gd" -- "$PWD/examples/Mateo/Mateo-Rig-30000.glb" --demo
```

El resultado esperado incluye `OK`, 29.726 triángulos y 53 huesos. Para un personaje sin clip, omitir `--demo`. Revisar visualmente los contactos de la ropa, manos, hombros y pies al añadir nuevas poses.

## Alcance

La base es un adulto masculino en pose A relajada con ropa casual y las manos libres. Incluye un esqueleto corporal de cinemática directa (FK) con los diez dedos articulados. Los controles faciales, la cinemática inversa y la simulación de tela quedan fuera de esta versión.

[Licencia MIT](LICENSE)
