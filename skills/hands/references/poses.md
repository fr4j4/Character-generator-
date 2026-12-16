# Poses de mano

Las manos se posan por código con anatomía real: cada articulación tiene un rango, algunas van acopladas y el generador recorta lo imposible y lo avisa. Las poses no tocan la receta. Viven en un archivo aparte y se hornean como clips del GLB.

## Uso rápido

```bash
python3 -B "$ROOT/scripts/create.py" --list-poses
python3 -B "$ROOT/scripts/hand.py" fist
python3 -B "$ROOT/scripts/hand.py" '{"preset":"fist","index":{"curl":0}}'
python3 -B "$ROOT/scripts/create.py" --out salida --preset ana --poses "$ROOT/examples/Manos/poses.json"
```

`hand.py` resuelve una pose a grados sin Blender. `--poses` hornea cada clip en el GLB y el `.blend` con el nombre `pose_<clip>`. Agregar `--strict` para fallar en vez de recortar.

## Escribir una pose

Una pose es un nombre de preset o un objeto. Todas las claves son opcionales y una pose parcial parte de `relaxed`.

```json
{
  "preset": "fist",
  "grip": 0.8,
  "spread": 0.2,
  "thumb": {"curl": 0.4, "opposition": 0.6},
  "index": {"curl": 0.0, "spread": 0.1},
  "wrist": {"flex": 20, "dev": -5},
  "overrides": {"middle_pip_flex": 70}
}
```

| Capa | Claves | Valores |
|---|---|---|
| Sinergias | `grip`, `spread` | `grip` 0–1 cierra toda la mano; `spread` −1–1 abre o junta los dedos |
| Dedo | `index`, `middle`, `ring`, `little`: `curl`, `spread`. `thumb`: `curl`, `opposition` | 0–1; `spread` −1–1 |
| Muñeca | `wrist`: `flex`, `dev` | Grados |
| Articulación | `overrides`: cualquier clave de la tabla de rangos | Grados |

Orden de resolución: `relaxed`, la cadena de presets desde el más profundo y la pose. Dentro de cada fuente se aplican primero las sinergias, después los dedos y al final las articulaciones. Lo último y lo más fino gana: un `curl` posterior reemplaza los ángulos de flexión de ese dedo que dejó una fuente anterior.

Un preset es un punto de partida, no un límite. Una instancia puede cambiar cualquier valor. Lo único que no puede es salir de la anatomía.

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

## Acoplamientos

1. La articulación distal sigue a la media: `dip ≈ 0,67 × pip`, con ±15°.
2. El anular no se aleja más de 45° del promedio de medio y meñique en la MCP.
3. Con los nudillos doblados no hay abducción: el rango lateral se reduce hasta un 10% a 90°, y los dedos convergen hacia la muñeca como en un puño real.
4. El pulgar cruza la palma solo si sale de su plano: `thumb_cmc_flex ≤ thumb_cmc_abd + 15`.

Cada recorte queda en `hands.warnings` del informe con `POSE_LIMIT` o `POSE_COUPLING`, el valor pedido y el aplicado.

## Presets

`relaxed`, `open`, `flat`, `fist`, `point`, `pinch`, `ok`, `thumbs_up`, `peace`, `claw`, en `presets/hand_poses.json`. Para presets propios, crear un JSON con el mismo formato y pasarlo con `--pose-presets`. Un preset con el mismo nombre reemplaza al del generador. Un preset puede partir de otro con `"preset"`.

## Archivo de clips

```json
{
  "presets": {"half": {"grip": 0.5}},
  "clips": {
    "grab": {"fps": 24, "keys": [
      {"frame": 1, "right": "open"},
      {"frame": 12, "right": "half", "left": "rest"}
    ]},
    "fists": {"keys": [{"frame": 1, "both": "fist"}]}
  }
}
```

`both` pone la misma pose en las dos manos. Un lado que falta queda en reposo. `rest` es la pose de enlace. Los nombres van en minúsculas, números y `_`.

## Informe

`*-control.json` agrega `hands` por nivel:

- `axes`: por hueso de mano, el eje de flexión (`flex_axis`) y el lateral (`abd_axis`) en el espacio del esqueleto de Blender (metros, Z arriba), y los ángulos del reposo (`rest_flex`, `rest_abd`). Girar un hueso `θ − rest` grados en torno a su eje da la pose anatómica `θ`, en cualquier motor. Primero flexión y luego abducción, ambas sobre los ejes del reposo.
- `contacts`: por clip y fotograma, cuánto se metió una piel en otra respecto del reposo, en mm. Cada falange se mide como cápsula. Topes de las pruebas: 3 mm entre dedos, 6 mm del pulgar contra un dedo (en el puño la yema del pulgar presiona los dedos) y 4 mm contra la palma, que es lo que cede la piel.
- `warnings`: recortes de cada clip.

Los huesos y su orientación no cambian: un personaje sin poses produce el mismo GLB de antes.

## Límites conocidos

- Sin hueso de giro del antebrazo. La pronación y supinación quedan para una etapa siguiente.
- La palma no se ahueca: faltan los metacarpianos de anular y meñique.
- El agarre de objetos, señalar un punto y tocar con la yema (IK) se escriben hoy como poses. Los solucionadores son otra etapa.
