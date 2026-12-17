"""Opt-in offline draping. Recipes describe fabric, never a path to executable code."""
import os
from pathlib import Path

SLOTS = ('skirt', 'top', 'coat', 'vest')
MATERIALS = ('cotton', 'denim', 'silk', 'canvas', 'chiffon', 'leather')
DEFAULTS = {'skirt':'cotton', 'top':'cotton', 'coat':'canvas', 'vest':'denim'}


def configure(config, args):
    requested = getattr(args, 'nedo', None)
    material = getattr(args, 'fabric', None)
    frames = getattr(args, 'settle', None)
    old = config.pop('nedo', {})
    if not isinstance(old, dict) or set(old)-{'slot','fabric','frames'}:
        raise ValueError('Configuración NeDO inválida')
    slot = requested or old.get('slot')
    if slot in (None,'off'):
        if material is not None or frames is not None or (old and requested!='off'):
            raise ValueError('Indica la prenda con --nedo')
        return
    if slot not in SLOTS:
        raise ValueError('Prenda NeDO inválida')
    if slot != old.get('slot'):
        old = {}
    material = material or old.get('fabric',DEFAULTS[slot])
    frames = old.get('frames',16) if frames is None else frames
    if material not in MATERIALS or type(frames) is not int or not 2 <= frames <= 120:
        raise ValueError('Revisar tejido y duración NeDO (2 a 120 fotogramas)')
    external = {a['slot'] for a in config.get('assets',[])}
    built_in = {'skirt':config['bottom'] in ('skirt','pleated') and 'dress' not in external,
                'coat':config['outer']=='coat', 'top':config['top']=='tee' and 'dress' not in external}
    if slot not in external and not built_in.get(slot):
        raise ValueError(f'Falta la prenda {slot}. Revisa --outfit, --assets o usa --nedo off')
    config['nedo'] = dict(slot=slot, fabric=material, frames=frames)


def addon_root(path):
    path = path or os.environ.get('NEDO_ROOT')
    if path:
        root = Path(path).expanduser().resolve()
        if root.name=='nedo_sim':
            root = root.parent
        module = root/'nedo_sim'
        if (module/'__init__.py').is_file() and (module/'bridge/session.py').is_file():
            return str(root)
    raise ValueError('NeDO requiere --nedo-root o NEDO_ROOT con la ruta al repositorio de confianza que contiene nedo_sim')
