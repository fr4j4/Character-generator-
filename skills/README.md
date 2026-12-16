# Skills específicas

La raíz del repositorio es la skill general `crear-personajes-3d`: crea el cuerpo, la ropa, los accesorios y el rig. Esta carpeta guarda skills más estrechas que trabajan sobre un personaje ya generado. Cada una se usa cuando el pedido es solo de esa parte, sin leer la skill general completa.

| Skill | Carpeta | Para qué |
|---|---|---|
| `character-face` | [face/](face/SKILL.md) | Expresiones y emociones, mirada y parpadeo, habla con voz (labios sincronizados, guion de actuación por palabra y gestos automáticos de cejas, mirada y cabeza), transiciones sin voz y revisión en primeros planos. Requiere `--face-rig basic` |
| `character-hands` | [hands/](hands/SKILL.md) | Poses, gestos y animación de las manos; revisar su piel en primeros planos; videos de manos |
| `character-joints` | [joints/](joints/SKILL.md) | Límites articulares de todo el cuerpo al animar con IK, retarget, mocap o cuadros clave; validar y corregir GLB animados; lámina de poses extremas antes y después |

## Qué skill usar

| Pedido | Leer |
|---|---|
| Una emoción, un gesto de la cara, una mirada | [face/SKILL.md](face/SKILL.md) y [face/references/expresiones.md](face/references/expresiones.md) |
| Que el personaje diga un texto con una voz y lo actúe | [face/references/habla.md](face/references/habla.md) |
| Una reacción o una secuencia de expresiones sin voz | [face/references/animacion.md](face/references/animacion.md) |
| Una pose o un gesto de la mano, contar con los dedos, un video de manos | [hands/SKILL.md](hands/SKILL.md) y [hands/references/poses.md](hands/references/poses.md) |
| Animar el cuerpo con IK, retarget, mocap o cuadros clave sin brazos ni muñecas imposibles | [joints/SKILL.md](joints/SKILL.md) y [joints/references/motor.md](joints/references/motor.md) |
| Revisar o corregir un GLB animado, o mostrar el antes y después de los límites | [joints/references/validar.md](joints/references/validar.md) |
| Que hable y gesticule con la mano en el mismo plano | [face/references/cara-y-manos.md](face/references/cara-y-manos.md) |
| Crear el personaje, su ropa o sus accesorios | La skill general, en la raíz |

Las skills de cara y manos comparten el mismo personaje: un solo `create.py` con `--face-rig basic` y `--poses` deja la cara animable y los clips de mano en el mismo GLB y el mismo `.blend`.

## Convención

Cada skill vive en `skills/<id>/`, con `<id>` técnico en inglés, en minúsculas y sin espacios.

```
skills/<id>/
  SKILL.md          obligatorio: cuándo usarla, camino rápido, flujo, verificación y límites
  references/       opcional: un archivo por tema, enlazado desde SKILL.md
  examples/         opcional: solo datos que existen únicamente para esta skill
```

1. `SKILL.md` empieza con `name: character-<id>` y una `description` en español que dice cuándo usarla. Va en español, en frases completas, y se mantiene corto (menos de 150 líneas). El detalle va en `references/`.
2. El código no se copia. Los scripts siguen en `scripts/` y las herramientas en `tools/`, compartidos con la skill general. `SKILL.md` define `ROOT` como la carpeta dos niveles arriba de él y llama a todo con rutas absolutas desde ahí.
3. Los ejemplos que también usa la skill general o el README quedan en `examples/<Tema>/` y se enlazan. En `skills/<id>/examples/` va solo lo propio.
4. Todo es genérico: ningún personaje, serie, historia, equipo o máquina concreta. Las herramientas usan la GPU si existe y si no, la CPU.
5. La skill general enlaza cada skill en su sección del tema, y esta tabla lista todas.
6. Cada cambio de comportamiento que una skill documente lleva su prueba en `tests/`.
7. Cada comando, opción, nombre de preset y número que aparece en una skill se comprueba contra el código antes de escribirlo. Los tiempos de render se dan como orden de magnitud y dicen con cuántos núcleos de CPU se midieron.
