# Vestuario externo

Admite recursos propios o autorizados. Usa solo archivos de confianza. Conserva juntos los archivos auxiliares de OBJ, FBX y Blender. Si es para distribución, comprueba los permisos de malla y textura, incluido el uso fuera del juego. Una descarga gratuita no prueba esos permisos. No publiques las fuentes de terceros junto con el código.

1. Para `.package` o `.simgeom`, ejecuta `python3 -B "$SKILL/scripts/ts4.py" /ruta/prenda.package`. Anota `mesh` y `swatch` desde cero. Si falta GEOM, busca la malla base autorizada. Si hay varios niveles, selecciona uno. Para partes separadas del mismo nivel usa por ejemplo `"mesh":[0,2]`.
2. Escribe un archivo JSON con una lista. Elige una categoría por pieza. Usa rutas relativas al JSON y la información que tengas sobre los derechos. Deja los datos desconocidos sin declarar. Este ejemplo usa la segunda textura de un chaleco.

```json
[
  {"file":"chaleco.package", "slot":"vest", "swatch":1},
  {"file":"lentes.obj", "slot":"glasses", "color":"312218"}
]
```

3. Ejecuta el generador. Si tienes solo el chaleco, omite la segunda entrada.

```sh
python3 -B "$SKILL/scripts/create.py" --preset ana --outfit casual --tee f5eee2 \
  --assets /ruta/prendas.json --out /ruta/nueva --triangles 45000 15000 --demo --samples 4
```

4. Comprueba en cada nivel `external` dentro de `*-control.json`. Revisa triángulos, `textured`, claves elegidas y `contacts`. Cada fotograma lista cuántos objetos de cada zona cruzan la superficie. Con `--demo` se muestrean 1, 13, 25, 37 y 49. En reposo solo se mide el 1. La unión de las mangas puede ser intencional. Mira frente, espalda, postura y, para la cabeza, `--portrait`. Corrige el ajuste si sobresale piel o tela. El muestreo omite objetos completamente contenidos y no simula tela.
5. Conserva los archivos originales junto a la receta respetando sus rutas relativas. Para otra variante usa `--base` y cambia solo el cuerpo o los límites. Una huella SHA-256 distinta impide reutilizar silenciosamente un archivo modificado. Para reemplazar la selección pasa de nuevo `--assets` con la lista completa.

## Elección de categoría

| slot | Geometría esperada |
|---|---|
| vest | Chaleco sin mangas sobre polera. Ajusta los anillos contra el torso. |
| top | Superior completo con mangas cortas. Sustituye la polera y las mangas. |
| coat, dress | Abrigo de manga larga o vestido de manga corta. El vestido sustituye la polera y la falda. |
| pants, skirt | Pantalón largo o falda que cubre la pelvis. Sustituye la prenda inferior. |
| shoes | Par completo con suela a la misma altura. Sustituye los dos zapatos. |
| hat, hair, glasses | Gorro, pelo en lugar del peinado base o lentes, sujetos a Head. |
| backpack | Mochila trasera sujeta a UpperChest. |

Una sola prenda superior y una sola inferior. El vestido ocupa ambas. El ajuste parte del volumen de referencia del personaje y reasigna los pesos al rig del generador. Para mangas y prendas largas prepara la malla en la postura de reposo del personaje con los brazos algo separados. Recorta partes de cuerpo incluidas en la prenda. Una pose en T, ropa asimétrica, pelo largo o una malla con extremidades adheridas suelen requerir edición previa en Blender. El generador no transfiere el rig del juego ni sus morphs.

## Opciones por entrada

- `file` y `slot` son obligatorios. Para GLB, FBX, OBJ o BLEND, `mesh` es el nombre de un objeto. Por defecto se usan todas las mallas del archivo. Aplica modificadores y exporta en reposo, con Z arriba y frente hacia −Y en Blender. Se conservan UV y materiales compatibles. Usa un archivo independiente de la escena para evitar incluir utilería.
- Para DBPF 2.1 sin compresión o zlib, se lee GEOM 12–15 con UV0. Si falta `mesh`, se elige la malla legible con más triángulos dentro del límite de inspección. Se toma la primera RLE2 DXT5 o DDS disponible. `swatch` elige un mapa por índice del inspector. El orden puede diferir de la interfaz CAS. Se omiten mapas RLES, relaciones CASP, scripts y dependencias de expansiones.
- `texture` reemplaza el mapa por PNG, JPG, DDS o un paquete de recolor compatible con el UV de la base. Ejemplo `{"file":"base.simgeom","slot":"vest","texture":"variante.package","swatch":0}`. Como alternativa, `color` admite seis dígitos RGB y reemplaza materiales.
- `rotate` en grados XYZ antes del ajuste, `scale` por eje después del ajuste y `offset_cm` en centímetros XYZ al final. Ejemplo `"scale":[1.02,1.04,1], "offset_cm":[0,-0.3,0.5]`. Para subir usa Z positivo. Para adelantar usa Y negativo.
- `author`, `source`, `license` son texto y `commercial` admite true, false o null. Son anotaciones de procedencia. Conserva por separado los permisos de los archivos auxiliares. La receta verifica únicamente el archivo principal y la textura explícita.
- Las piezas externas se simplifican dentro del límite global y conservan su propia malla. El atlas de accesorios internos sigue funcionando por separado. Para contener el coste de importación se admiten hasta 12 entradas, 256 MiB por archivo y 64 MiB por recurso DBPF.
