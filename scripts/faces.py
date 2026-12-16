"""Continuous head deformations shared by skin, facial features, hair and headwear."""
from typing import NamedTuple
import numpy as np


class Profile(NamedTuple):
    # Regional width adjustments, then offsets in design cm and feature scales.
    temple: float
    cheek: float
    jaw: float
    chin: float
    fullness: float
    eye_shift: float
    eye_tilt: float
    brow_lift: float
    nose_width: float
    lip_width: float
    lip_height: float


PROFILES = {
    'oval':    Profile(0,     0,     0,     0,     0,    0,    0,    0,    1,    1,    1),
    'round':   Profile(.026,  .052,  .006, -.04,   .39,  .12, -.04,  .11,  1.08, .96,  1.15),
    'square':  Profile(.016,  .005,  .095,  .115, -.09, -.12, -.08, -.28,  1.12, 1.11, .85),
    'heart':   Profile(.048,  .012, -.052, -.085,  .17,  .15,  .10,  .23,  .91,  1.06, 1.17),
    'diamond': Profile(-.037, .025, -.018, -.061,  .04,  .06,  .14,  .08,  1.04, 1.08, .93),
    'long':    Profile(-.03, -.036, -.028,  .014, -.21, -.08, -.03, -.09,  .92,  .91,  .90),
}


def sculpt(points, recipe):
    """Use one smooth field for all layers. Z extrema and eye sockets stay aligned."""
    p = PROFILES[recipe.get('face_shape', 'oval')]
    female = recipe['sex'] == 'female'
    q = points.copy()
    x, y, z = points.T
    u = np.abs(x+1)
    side = np.clip((u-3.25)/3, 0, 1)
    side = side*side*(3-2*side)
    front = np.clip((y-5)/4, 0, 1)
    def band(center, spread):
        return np.exp(-((z-center)/spread)**2)

    # Broaden the lower cheek and soften the jaw without stretching the eyes.
    width = (p.temple*band(169.7, 4.3) + p.cheek*band(164.1, 3.15)
             + p.jaw*band(159.6, 2.8) + p.chin*band(156.4, 1.9))
    if female:
        width += .056*band(162.2, 3.55) + .041*band(158.6, 2.85)
    width += (recipe.get('cheeks', 1.)-1)*band(162.6, 3.3)
    q[:, 0] += (x+1)*width*side
    volume = p.fullness + (.32 if female else 0) + 3*(recipe.get('cheeks', 1.)-1)
    q[:, 1] += volume*band(162.8, 2.5)*np.exp(-((u-4.5)/1.95)**2)*front

    # Shift the eyelids, irises and brows together, fading into the temples.
    eye = np.exp(-((u-3.1)/2.45)**4)*front
    shift = p.eye_shift + 3.1*(recipe.get('eye_spacing', 1.)-1)
    q[:, 0] += np.sign(x+1)*shift*eye*band(167.5, 2.3)
    q[:, 2] += eye*(p.eye_tilt*(u-3.1)*band(167, 1.03) + p.brow_lift*band(168.95, .83))
    nasal = np.exp(-(u/2.05)**4)*band(163.6, 1.45)*front
    lips = np.exp(-(u/3.15)**4)*band(160.3, 1.32)*front
    q[:, 0] += (x+1)*((p.nose_width-1)*nasal + (p.lip_width*recipe.get('mouth', 1.)-1)*lips)
    q[:, 2] += (z-160.3)*(p.lip_height-1)*lips
    if recipe.get('face_shape') == 'round':
        # Carry the volume higher, taper the jaw and soften the mandibular angle.
        q[:, 0] -= (x+1)*.036*side*band(158.4, 1.6)
        q[:, 2] += .19*eye*band(167, 1.05)*(z-167) + .22*lips
    return q
