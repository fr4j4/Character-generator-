# Caída de ropa con NeDO

Calcula la caída en reposo al generar el personaje. El GLB mantiene el rig, los UV y los materiales. Al reproducir la animación, la tela sigue los pesos del esqueleto. No necesita instalar NeDO en Godot. Una falda o un abrigo suelto suelen dar un cambio más visible que una polera ajustada.

## Preparación

Usa Blender 4.3.2 o una versión compatible con el generador. NeDO es un complemento opcional de terceros con licencia GPL-3.0-or-later. Se carga código de la ruta indicada dentro de Blender. Usa una copia de confianza. La receta solo guarda opciones de simulación.

Si ya existe una copia local de [NeDO](https://github.com/Ni-zav/nedo-blender) que contiene la carpeta `nedo_sim`, apunta `NEDO_ROOT` a ella o pasa `--nedo-root /ruta/al/repositorio`. Para conseguir la revisión 1.6.2 probada, usa una carpeta nueva fuera del generador.

```sh
git clone https://github.com/Ni-zav/nedo-blender.git nedo-blender
git -C nedo-blender checkout --detach c24a35f677ae1a35b70028880b849aa58d99d4d0
export NEDO_ROOT="$PWD/nedo-blender"
```

En PowerShell, usa `$env:NEDO_ROOT = (Resolve-Path .\nedo-blender).Path` en lugar de la línea export. Basta el código con sus pesos .npz para usar NumPy. El acelerador nativo es opcional. Para compilarlo en el repositorio de NeDO, usa un compilador C, Python 3.11+ con encabezados de desarrollo y setuptools, y ejecuta `python setup.py build_ext --inplace` desde esa carpeta. Comprueba el valor de `backend` en el informe.

## Elegir la prenda

Simula una prenda por ejecución. Elige primero la prenda en el conjunto o en `--assets`. Si hay una pieza externa con la categoría indicada, tiene prioridad.

| Opción | Elección mínima | Tejido predeterminado |
|---|---|---|
| `--nedo skirt` | `--outfit knit`, `--outfit college` o falda externa | algodón |
| `--nedo top` | `--outfit casual` o superior externo cerrado | algodón |
| `--nedo coat` | `--outfit winter`, `--outfit city` o abrigo externo abierto | lona |
| `--nedo vest` | chaleco externo de categoría `vest` | mezclilla |

Desde el directorio que contiene `scripts`, con una carpeta de salida nueva, ejecuta por ejemplo lo siguiente.

```sh
python -B scripts/create.py --preset ana --outfit knit --nedo skirt --fabric cotton --settle 16 --triangles 45000 15000 --demo --out con-tela
python -B scripts/create.py --base con-tela/Ana-receta.json --nedo off --demo --out sin-tela
```

Para el chaleco del [importador](importacion.md), añade `--nedo vest` al comando con `--assets`. Para un abrigo prueba `--preset tomas --outfit winter --nedo coat`. Puedes elegir `--fabric cotton|denim|silk|canvas|chiffon|leather`. Los 16 fotogramas predeterminados de asentamiento se ajustan con `--settle` entre 2 y 120. Son pasos de preparación y no alargan el clip. Si reutilizas una receta con otro conjunto, selecciona la nueva categoría o usa `--nedo off`.

## Comprobación y límites

1. Abre el informe `*-control.json` y revisa `nedo`. Verifica el motor, la versión, el material, la prenda y los desplazamientos máximos en milímetros. El nivel de mayor presupuesto se calcula primero. Los demás reutilizan el mismo campo de desplazamientos con `reused=true`. El coste de los objetos temporales queda fuera del GLB.
2. El generador toma secciones de la prenda por debajo del pecho o de la cintura y crea una sola superficie de simulación. Mantiene abierto el frente del abrigo y fija el borde superior. Usa las capas interiores y las piernas para aproximar el colisionador. Donde falta cuerpo debajo de la tela, estima una superficie interior. Tras aplicar gravedad, autocolisión y DAT, transfiere el desplazamiento al tejido y a sus detalles antes de reducir triángulos y asignar pesos. Las mangas y los hombros se mantienen principalmente bajo control del rig.
3. `start_crossings` y `end_crossings` cuentan pares de caras que se cruzan entre las superficies auxiliares al comienzo y al final. Si se detecta algún cruce se interrumpe la generación. Revisa que la prenda sea continua, esté bien orientada y quede por fuera de la capa interior. Ajusta `scale` u `offset_cm` en los archivos externos. Si faltan secciones, corrige la malla original. Una abertura grande o una prenda muy asimétrica puede requerir ajuste manual.
4. `posed_contacts` cuenta objetos tocados por el tejido principal de la malla final en reposo y, con `--demo`, en los fotogramas 1, 13, 25, 37 y 49. Incluye uniones intencionales en puños, cintura y mangas. Revisa frente, espalda y postura, en especial la flexión de la pierna, el cinturón y la superposición de capas. No garantiza ausencia de cruces durante todos los movimientos. Para simular dinámicamente un clip concreto, consulta la [guía de prendas de NeDO](https://github.com/Ni-zav/nedo-blender/blob/main/docs/GARMENTS.md).

En abrigos, el generador comprueba la separación tras simplificar cada nivel. Si detecta cruces con prendas interiores por debajo del pecho, desplaza localmente el panel y sus adornos en un máximo de seis pasadas. Revisa `coat_crossings_before`, `coat_crossings_after` y `clearance_passes`. El registro `coat_motion_crossings` cuenta pares de caras que se cruzan en esa zona en cada uno de los 49 fotogramas del clip, o solo en reposo sin `--demo`. Si queda algún valor positivo, revisa esos fotogramas y ajusta el encaje. Esta medición excluye las mangas y el cuello.
