#!/bin/bash
# Lámina de poses extremas: cada pose se ve dos veces, "pedido" (sin límites) y "con límites".
# Uso: bash tools/joint_limits_sheet.sh <carpeta_del_personaje> <carpeta_de_salida> [opciones]
#   carpeta_del_personaje: salida de scripts/create.py (con <nombre>-<triangulos>.blend y .glb);
#                          se usa el .blend de menos triángulos, o el que dé --blend
#   opciones: --poses ARCHIVO  (por omisión examples/Limites/poses_extremas.json)
#             --size N         ancho de cada celda en px (360; el alto es 1,25 veces el ancho)
#             --samples N      muestras de Cycles (12)
#             --only a,b       solo esas poses
#             --blend ARCHIVO  un .blend concreto de la carpeta
# Escribe <salida>/lamina_limites.png, un PNG por celda (<pose>_pedido.png, <pose>_limites.png)
# y informe.json. Requiere Blender 4.3 en PATH y python3 con pillow.
set -e
R=$(cd "$(dirname "$0")/.." && pwd)
[ -d "$1" ] && [ -n "$2" ] || { sed -n 2,13p "$0"; exit 2; }
D=$(cd "$1" && pwd); W=$(mkdir -p "$2" && cd "$2" && pwd); shift 2
B=""; ARGS=()
while [ $# -gt 0 ]; do
  case "$1" in
    --blend) B=$2; shift 2;;
    *) ARGS+=("$1"); shift;;
  esac
done
if [ -z "$B" ]; then
  B=$(ls "$D"/*-[0-9]*.blend 2>/dev/null | sed -E 's/^(.*)-([0-9]+)\.blend$/\2 \1-\2.blend/' | sort -n | head -1 | cut -d' ' -f2-)
fi
[ -f "$B" ] || { echo "No hay .blend en $D" >&2; exit 1; }
blender -b "$B" -P "$R/tools/joint_limits_sheet.py" -- "$W" "${ARGS[@]}" > "$W/blender.log" 2>&1 || { tail -20 "$W/blender.log"; exit 1; }
grep -E "Render device" "$W/blender.log" || true
python3 -B "$R/tools/joint_limits_sheet.py" --compose "$W"
