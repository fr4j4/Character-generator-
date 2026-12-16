# Poses de mano

Las manos se posan por código con anatomía real: cada articulación tiene un rango, algunas van acopladas y el generador recorta lo imposible y lo avisa. Las poses no tocan la receta. Viven en un archivo aparte y se hornean como clips del GLB.

## Uso rápido

```bash
python3 -B "$ROOT/scripts/create.py" --list-poses
python3 -B "$ROOT/scripts/hand.py" fist
python3 -B "$ROOT/scripts/hand.py" '{"preset":"fist","index":{"curl":0}}' --strict
python3 -B "$ROOT/scripts/create.py" --out "$PWD/salida" --preset ana --triangles 150000 --poses "$ROOT/examples/Manos/poses.json"
```

`hand.py` resuelve una pose a grados sin Blender y acepta `--laxity`, `--presets archivo.json` y `--strict`. `--poses` hornea cada clip en el GLB y el `.blend` con el nombre `pose_<clip>`. Con `--strict`, los dos fallan en vez de recortar.

## Gestos por intención

Todas estas poses resuelven sin avisos y respetan los topes de contacto. Usarlas tal cual o como punto de partida.

| Gesto | Pose |
|---|---|
| Mano en descanso | `relaxed` |
| Explicar, ofrecer | `{"preset": "open", "spread": 0.3, "wrist": {"flex": -10}}` |
| Mostrar la palma, cinco | `open` |
| Alto, pedir calma | `{"preset": "flat", "wrist": {"flex": -40}}` |
| Saludar | Alternar `{"preset": "open", "wrist": {"flex": -20, "dev": 25}}` y `{"preset": "open", "wrist": {"flex": -20, "dev": -15}}` cada 8 a 10 cuadros |
| Señalar, uno | `point` |
| Llamar con el dedo | Alternar `point` y `{"preset": "point", "index": {"curl": 0.6}}` |
| Dos, victoria | `peace` |
| Tres | `{"preset": "peace", "ring": {"curl": 0.05}}` |
| Cuatro | `{"preset": "open", "thumb": {"curl": 0.9, "opposition": 0.9}}` |
| Aprobar | `thumbs_up` u `ok` |
| Fuerza, rabia | `fist` |
| Tomar un vaso | `{"grip": 0.5, "thumb": {"curl": 0.3, "opposition": 0.5}}` |
| Tomar algo pequeño, precisar | `pinch` |
| Garra, amenaza | `{"preset": "claw", "wrist": {"flex": -20}}` |
| Cuernos | `{"preset": "fist", "index": {"curl": 0.02, "spread": 0.1}, "little": {"curl": 0.02, "spread": 0.6}}` |

## Escribir una pose

Una pose es un nombre de preset o un objeto. Todas las claves son opcionales y una pose parcial parte de `relaxed`.

```json
{
  "preset": "open",
  "grip": 0.3,
  "spread": 0.5,
  "thumb": {"curl": 0.2, "opposition": 0.5},
  "index": {"curl": 0.05, "spread": 0.8},
  "wrist": {"flex": -15, "dev": -5},
  "overrides": {"middle_pip_flex": 40}
}
```

El ejemplo parte de `open`, cierra un poco toda la mano, separa los dedos, extiende y aparta el índice, extiende la muñeca y fija un ángulo del dedo medio. En la práctica alcanza con el preset y una o dos claves.

| Capa | Claves | Valores |
|---|---|---|
| Sinergias | `grip`, `spread` | `grip` 0–1 cierra toda la mano; `spread` −1–1 abre o junta los dedos |
| Dedo | `index`, `middle`, `ring`, `little`: `curl`, `spread`. `thumb`: `curl`, `opposition` | 0–1; `spread` −1–1 |
| Muñeca | `wrist`: `flex`, `dev` | Grados. `flex` positivo dobla hacia la palma y negativo extiende hacia el dorso. `dev` positivo desvía hacia el meñique |
| Articulación | `overrides`: cualquier clave de la tabla de rangos | Grados |

Orden de resolución: `relaxed`, la cadena de presets desde el más profundo y la pose. Dentro de cada fuente se aplican primero las sinergias, después los dedos y al final las articulaciones. Lo último y lo más fino gana: un `curl` posterior reemplaza los ángulos de flexión de ese dedo que dejó una fuente anterior.

Un preset es un punto de partida, no un límite. Una instancia puede cambiar cualquier valor. Lo único que no puede es salir de la anatomía.

Consejos:

- `curl` 0 deja el dedo recto y 1 lo cierra contra la palma. Un dedo extendido se ve más natural con `curl` 0,02 a 0,05 que con 0.
- `opposition` lleva el pulgar frente a la palma: 0 lo deja al costado (pulgar arriba), 0,7 lo enfrenta al índice (pinza).
- La sinergia `spread` es para la mano abierta. Con dedos cerrados la abducción no existe y la pose genera avisos `POSE_COUPLING`: separar solo los dedos extendidos con su `spread` propio, como hace `peace`.
- Un valor fuera de su escala (por ejemplo `curl` 1,2) o una clave desconocida detiene el programa con un mensaje que dice qué se esperaba. Un ángulo fuera de la anatomía se recorta con aviso.

## Rangos (grados, adulto, escalados por `joint_laxity`)

Flexión positiva hacia la palma. Abducción positiva hacia el pulgar. Desviación de muñeca positiva hacia el meñique. Los ángulos son anatómicos: 0 es el dedo recto, no la pose de reposo del modelo, que ya viene algo flexionada. El informe guarda cuánto mide ese reposo.

| Clave | Rango |
|---|---|
| `wrist_flex` | −70 a 80 |
| `wrist_dev` | −20 a 30 |
| `thumb_cmc_flex` | −15 a 50 (cruza la palma) |
| `thumb_cmc_abd` | 0 a 60 (sale del plano de la palma) |
| `thumb_mcp_flex` | 0 a 60 |
| `thumb_ip_flex` | −10 a 80 |
| `<dedo>_mcp_flex` | −20 a 90; meñique hasta 95 |
| `<dedo>_mcp_abd` | índice ±20, medio ±10, anular ±15, meñique ±25 |
| `<dedo>_pip_flex` | 0 a 105 |
| `<dedo>_dip_flex` | −5 a 80 |

`<dedo>` es `index`, `middle`, `ring` o `little`. `joint_laxity` va de 0,85 (persona rígida) a 1,15 (persona laxa) y se fija al generar con `--joint-laxity`.

## Acoplamientos

1. La articulación distal sigue a la media: `dip ≈ 0,67 × pip`, con ±15°.
2. El anular no se aleja más de 45° del promedio de medio y meñique en la MCP.
3. Con los nudillos doblados no hay abducción: el rango lateral se reduce hasta un 10% a 90°, y los dedos convergen hacia la muñeca como en un puño real.
4. El pulgar cruza la palma solo si sale de su plano: `thumb_cmc_flex ≤ thumb_cmc_abd + 15`.

Cada recorte queda en `hands.warnings` del informe con `POSE_LIMIT` o `POSE_COUPLING`, el valor pedido y el aplicado.

## Presets

`relaxed`, `open`, `flat`, `fist`, `point`, `pinch`, `ok`, `thumbs_up`, `peace`, `claw`, en `presets/hand_poses.json`. Para presets propios, escribirlos en `"presets"` del archivo de clips o crear un JSON con el mismo formato y pasarlo con `--pose-presets`. Un preset con el mismo nombre reemplaza al del generador. Un preset puede partir de otro con `"preset"`.

## Archivo de clips

```json
{
  "presets": {"half": {"grip": 0.5}},
  "clips": {
    "grab": {"fps": 24, "keys": [
      {"frame": 1, "right": "open"},
      {"frame": 12, "right": "half", "left": "rest"},
      {"frame": 24, "right": "fist"}
    ]},
    "fists": {"keys": [{"frame": 1, "both": "fist"}]}
  }
}
```

- Cada llave lleva `frame` (enteros crecientes desde 1) y una pose en `right`, `left` o `both`. `both` pone la misma pose en las dos manos y no se combina con `left` o `right`.
- Un lado que falta en una llave queda en `rest`, la pose de enlace del modelo. Para que una mano no salte, repetir su pose en todas las llaves.
- `fps` es opcional (24 por defecto, de 1 a 120). Los nombres de clips y presets van en minúsculas, números y `_`, hasta 40 caracteres.
- Entre dos llaves el motor interpola. Dos llaves seguidas con la misma pose la sostienen.
- Un clip con una sola llave es una pose fija. Un clip con `"fps": 1` y una pose por cuadro sirve de galería para revisar, como `gallery` en `examples/Manos/poses.json`.

Tiempos para que una animación se vea humana (a 24 fps):

- De 8 a 12 cuadros para un gesto rápido (señalar, cerrar el puño) y de 16 a 24 para uno amplio o lento.
- Sostener cada gesto al menos 12 cuadros. Para contar con los dedos, un número cada 12 a 18 cuadros.
- Si dos poses cierran dedos distintos, pasar por `relaxed` en el medio para que los dedos no se crucen. Los contactos se miden solo en las llaves: una llave intermedia también los mide ahí.
- Empezar y terminar en `relaxed`.

## Informe

`*-control.json` es una lista con un objeto por nivel de triángulos. Cada uno agrega `hands`:

- `axes`: por hueso de mano, el eje de flexión (`flex_axis`) y el lateral (`abd_axis`) en el espacio del esqueleto de Blender (metros, Z arriba), y los ángulos del reposo (`rest_flex`, `rest_abd`). Girar un hueso `θ − rest` grados en torno a su eje da la pose anatómica `θ`, en cualquier motor. Primero flexión y luego abducción, ambas sobre los ejes del reposo.
- `contacts`: por llave, con la clave `<clip>@<frame>`, y por lado (`left`, `right`), cuánto se metió una piel en otra respecto del reposo, en mm, para cada par (`index-middle`, `thumb-index`, `ring-palm`...). Cada falange se mide como cápsula. Topes de las pruebas: 3 mm entre dedos, 6 mm del pulgar contra un dedo (en el puño la yema del pulgar presiona los dedos) y 4 mm contra la palma, que es lo que cede la piel.
- `warnings`: recortes de cada clip, con clip, cuadro y lado.

Los huesos y su orientación no cambian: un personaje sin poses produce el mismo GLB de antes.

## Límites conocidos

- Sin hueso de giro del antebrazo. La pronación y supinación quedan para una etapa siguiente.
- La palma no se ahueca: faltan los metacarpianos de anular y meñique.
- El agarre de objetos, señalar un punto y tocar con la yema (IK) se escriben hoy como poses. Los solucionadores son otra etapa.
- Los clips solo llevan la muñeca y los dedos. El brazo no se anima.
