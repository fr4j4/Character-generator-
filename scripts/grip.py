"""Left-hand phone grip. Define the hand and device in one wrist frame."""
import numpy as np
from anatomy import WRIST, arms, fit_arm, hand_scale


def unit(v):
    return v/np.linalg.norm(v)


def palm_axes():
    distal=unit(np.array([-.043,.117,-1.]))
    back=unit(np.cross([.6,.8,0],distal))
    return np.stack([np.cross(distal,back),back,distal],axis=1)


def phone_pose(recipe):
    """Return a rigid transform, keeping the case dimensions independent of hand size."""
    axes=palm_axes()
    mirror=np.array([-1.,1.,1.])
    wrist=arms(recipe)[2]*mirror
    transverse,back,distal=(fit_arm(WRIST+axes.T*8,recipe)*mirror-wrist)/8
    across=unit(distal)
    top=unit(np.cross(across,back))
    normal=np.cross(top,across)
    # Slope the lower edge so the little finger has a shorter reach.
    tilt=.125
    across,top=(across*np.cos(tilt)+top*np.sin(tilt),
                top*np.cos(tilt)-across*np.sin(tilt))
    centre=wrist+8.73*distal-3.72*back-.5*transverse
    return centre,np.stack([across,normal,top],axis=1)


def finger_path(x,z,index,recipe):
    # Wrap around the distal edge, with shorter travel for the little finger.
    edge=8.73+.115*(x+.5)+3.67/hand_scale(recipe)
    reach=(.68,1.92,1.42,.09)[index]
    return [[x*.92,.02,z-1.15],[x,.06,z+.36],[x,-.42,z+1.76],
            [x,-1.39,edge+.46],[x,-2.91,edge+1.26],[x,-4.73,edge+1.16],
            [x,-5.51,edge+.38],[x*.96,-5.51,edge-reach]]


def thumb_path(recipe):
    edge=9.31-3.67/hand_scale(recipe)
    return [[2.85,-.78,4.05],[3.6,-1.55,4.22],[4.35,-2.84,edge-1.63],
            [4.61,-4.44,edge-1.48],[4.41,-5.78,edge-.47],
            [3.93,-5.88,edge+1.23],[3.31,-5.66,edge+2.65]]
