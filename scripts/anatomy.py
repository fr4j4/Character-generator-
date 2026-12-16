"""Shared rest landmarks, in design centimetres (+Y forward, +Z up)."""
import numpy as np

# Local construction frame of the detailed right sleeve, forearm and fingers.
SHOULDER = np.array([-19., 0., 141.])
ELBOW = np.array([-25.04, -1.32, 117.68])
WRIST = np.array([-25.76, 5.2, 90.12])
PALM = np.array([-26., 6.2, 81.7])
TOE_OUT = 9.


def arms(recipe):
    """Right arm in a relaxed A pose, independent of torso girth."""
    female = recipe['sex'] == 'female'
    width = (16.7 if female else 18.35) * (1 + .55 * (recipe['build'] - 1))
    sh = np.array([-width, 0., 143.5 if female else 144.])
    el = sh + np.array([-12.4, -1.15, -28.9 if female else -29.6])
    wr = el + np.array([-10.8, 6., -22.65 if female else -23.25])
    return sh, el, wr


def frame(axis):
    down = axis / np.linalg.norm(axis)
    across = np.cross(down, [0., 1., 0.])
    across /= np.linalg.norm(across)
    return np.stack((across, np.cross(down, across), down))


def fit_arm(points, recipe, sleeve=False):
    """Fit separate limb segments, preserving the shoulder cap and palm length."""
    sh, el, wr = arms(recipe)
    a, b, start, end = (SHOULDER, ELBOW, sh, el) if sleeve else (ELBOW, WRIST, el, wr)
    local = (np.asarray(points) - a) @ frame(b - a).T
    length = np.linalg.norm(b - a)
    t = np.clip(local[..., 2] / length, 0., 1.)
    female = recipe['sex'] == 'female'
    girth = (.85 if female else .92) * (1 + .6 * (recipe['build'] - 1))
    hand = .915 if female else .97
    radius = girth if sleeve else girth + (hand - girth) * np.clip((t - .48) * 2, 0, 1)
    local[..., :2] *= np.asarray(radius)[..., None]
    # Stretch the fabric between the joints, never the fingers or rolled cuff.
    blend = t*t*(3-2*t) if sleeve else t
    local[..., 2] += blend * (np.linalg.norm(end - start) - length)
    return start + local @ frame(end - start)


def fit_sleeve(points, recipe):
    """Shape only the fabric above the shoulder, leaving joint transforms exact."""
    sh = arms(recipe)[0]
    fitted = fit_arm(points, recipe, sleeve=True)
    cap = np.clip((fitted[..., 2] - (sh[2] - 4)) / 11, 0, 1)
    fitted[..., 2] -= (2.05 + .16 * (-fitted[..., 0] + sh[0])) * cap**2
    return fitted


def legs(recipe, side):
    spread = 1 + .48 * (recipe['build'] - 1)
    hip = (9.6 if recipe['sex'] == 'female' else 9.) * spread
    x = side * 12.4 * spread
    step = np.array([side * np.sin(np.radians(TOE_OUT)), np.cos(np.radians(TOE_OUT)), 0])
    return np.array([[side * hip, 0., 93.], [side * 10.6 * spread, 1.9, 50.],
                     [x, 0., 10.], [x, 0., 4.] + 12*step, [x, 0., 3.] + 19*step])
