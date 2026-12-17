"""Left-hand phone grip. Define the hand and device in one wrist frame."""
import numpy as np
from anatomy import WRIST, arms, fit_arm, hand_scale


def unit(v):
    return v/np.linalg.norm(v)


def palm_axes():
    distal=unit(np.array([-.043,.117,-1.]))
    back=unit(np.cross([.6,.8,0],distal))
    return np.stack([np.cross(distal,back),back,distal],axis=1)


# Device coordinates are in cm. +X goes right on the display, +Y into
# the back of the case and +Z down. The heel lies below the left bezel.
def heel(recipe):
    small=max(0.,.976-hand_scale(recipe))
    return np.array([-9.22+11*small,3.05,6.90-6*small])


def phone_pose(recipe):
    mirror=np.array([-1.,1.,1.])
    wrist=arms(recipe)[2]*mirror
    _,back,distal=(fit_arm(WRIST+palm_axes().T*8,recipe)*mirror-wrist)/8
    across=unit(distal)
    down=unit(np.cross(across,back))
    normal=np.cross(down,across)
    # Lay the phone diagonally across the palm and cup it toward the fingers.
    a=.52
    basis=np.column_stack((across*np.cos(a)+down*np.sin(a),normal,
                           down*np.cos(a)-across*np.sin(a)))
    a=.188 + 1.47*(hand_scale(recipe)-.96)
    basis=basis@np.array([[np.cos(a),np.sin(a),0],[-np.sin(a),np.cos(a),0],[0,0,1]])
    return wrist-basis@heel(recipe),basis


def palm_map(recipe):
    o,b=phone_pose(recipe)
    hand=fit_arm(WRIST+palm_axes().T*8,recipe)*[-1,1,1]
    return ((hand-o)@b-heel(recipe))/8


def finger_path(x,z,index,recipe):
    from smartphone import MODELS
    height=MODELS[recipe.get('smartphone','standard')][0]
    transform=palm_map(recipe)
    base=np.array([[x*.92,.02,z-1.15],[x,.06,z+.36]])
    # Keep the first three fingers behind the glass. Place the little
    # finger underneath, accounting for both case height and pad thickness.
    thickness=recipe.get("hand_size",1.)-1.
    h=height+.73+.58*thickness
    rear=.63*thickness
    routes=[
        [[-.97,2.82,-.91],[.18,1.99,-1.69],[1.66,1.42+rear,-2.04],[3.25,1.41+rear,-2.23],[4.38,.84,-2.42]],
        [[.64,2.73,1.17],[2.11,1.62,.62],[3.5,1.74,.27],[4.58,.77,.05],[4.16,-1.14,-.02]],
        [[.96,2.71,3.33],[2.38,1.61,2.91],[3.66,1.69,2.66],[4.59,.65,2.5],[4.04,-1.19,2.48]],
        [[.57,3.15,h-2.46],[1.43,2.13,h-1.54],[1.97,1.52,h-.32],[2.04,.74,h],[2.01,-1.30+.58*(height-7.56),h-.02]]]
    path=(np.array(routes[index])-heel(recipe))@np.linalg.inv(transform)
    return np.vstack((base,path))


def thumb_path(recipe):
    transform=palm_map(recipe)
    d=hand_scale(recipe)-.97
    route=[[-6.17+2*d,.52,3.61],[-5.53+2*d,-.71,3.23],[-4.72+2*d,-1.69,2.88],
           [-3.29+1.5*d,-2.02,2.4],[-1.88+3*d,-1.93,2.05],[-.30+10*d,-1.56,1.91]]
    return np.vstack(([2.94,-1.37+2*d,4.52],(np.array(route)-heel(recipe))@np.linalg.inv(transform)))
