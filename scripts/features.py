"""Local facial editing. Coordinates before face/jaw scaling, in centimetres."""
import numpy as np


def ear_points(points, r):
    """Mirror both ears in a shared frame at tragus height."""
    side = np.sign(points[:, 0]+1.)
    centre = np.column_stack((-1+side*7.23, side*0+2.75, side*0+166))
    x, y, z = ((points-centre)*r['ear_size']).T
    lobe = np.clip((-z-.85)/1.45, 0., 1.)
    x = x*(1+2*lobe*(r['lobe_width']-1))
    z = z*(1+1.5*lobe*(r['lobe_length']-1))
    # Rotate in profile and open the free edge away from the temple.
    a = 1.7*(r['ear_rotation']-1)
    c, s = np.cos(a), np.sin(a)
    x = x+side*(r['ear_flare']-1)*(2.4-1.5*y)
    return centre+np.column_stack((x, c*y-s*z, s*y+c*z+5*(r['ear_height']-1)))


def ear_offset(side, r):
    anchor = np.array([[-1+side*7.53, 3.72, 163.91]])
    diff = (ear_points(anchor,r)-anchor)[0]
    diff[0] *= r['face']
    return diff


def deform(points, r):
    """Accumulate smooth masks from the undeformed surface for every layer.

    The same field is evaluated on skin, beard and detail meshes. Using source
    coordinates keeps the result independent of the order of JSON properties.
    """
    def d(key):
        return 10*(r[key]-1.)
    def bell(x):
        return np.exp(-x*x)
    def ramp(x):
        t = np.clip(x, 0., 1.)
        return t*t*(3-2*t)

    x,y,z = points.T
    x = x+1
    z = z-167
    u = np.abs(x)
    sign = np.sign(x)
    front = ramp((y-4)/5)
    side = ramp((u-2.5)/3.7)
    def band(h,w):
        return bell((z-h)/w)
    def patch(cx,cz,rx,rz):
        return front*bell((u-cx)/rx)*band(cz,rz)

    # Wide zones: facial plane, forehead, temples and cheek pad.
    dx = np.zeros_like(x)
    dy = .51*d('profile')*front*band(-3,5)
    dz = .065*d('face_height')*z*ramp((8-z)/5)*ramp((y+3)/10)
    dz += .63*d('forehead_height')*front*band(5.75,2.25)
    dy -= .54*d('forehead_slope')*front*band(6.4,3.1)
    dx -= .34*d('temple_depth')*sign*side*band(1.8,2.25)*ramp((y-1)/5)
    cheek = patch(4.35,-4.65,2.35,2.35)
    dz += .46*d('cheek_height')*cheek
    dy -= .37*d('cheek_hollow')*cheek
    malar = bell((u-5.37)/2.48)*band(-2.1,1.75)*ramp((y-.2)/6)
    dx += .48*d('malar_width')*sign*malar
    dz += .48*d('malar_height')*malar
    dy += .44*d('malar_depth')*malar

    # Eye sockets share their displacement with the lids, iris and lashes.
    local = u-3.12
    eye = front*bell((local/2.21)**2)*band(0,1.34)
    dx += .105*d('eye_size')*sign*local*eye
    dy += .32*d('eye_depth')*eye
    dz += eye*(.34*d('eye_height')+.11*d('eye_tilt')*local+.13*d('eye_size')*z)
    dz += .15*(d('eye_inner')*patch(1.65,-.16,.68,.72)
               +d('eye_outer')*patch(4.6,.07,.7,.72))
    dz += .105*(d('upper_lid')*patch(3.1,.56,1.14,.38)
                -d('lower_lid')*patch(3.1,-.43,1.14,.34))
    dy += .29*d('brow_ridge')*patch(3.3,1.9,2.6,1.05)

    # Bridge, root, tip and alae use distinct gradients along the nasal axis.
    nasal = patch(0,-2.5,2.09,2.59)
    dx += x*.14*d('nose_width')*nasal
    dz += .39*d('nose_height')*nasal
    dz += .33*d('nose_pitch')*nasal*ramp((y-12)/2)
    root = patch(0,.12,1.04,1.18)
    bridge = patch(0,-1.85,1.11,1.28)
    tip = patch(0,-3.39,1.01,.78)
    ala = patch(1.05,-4.04,.82,.67)
    dx += x*(.24*d('root_width')*root+.25*d('bridge_width')*bridge
             +.23*d('tip_width')*tip+.16*d('nostril_width')*ala)
    dy += .27*d('root_depth')*root+.35*d('bridge_curve')*bridge+.34*d('tip_depth')*tip
    dz += .29*d('bridge_height')*bridge+.21*d('tip_pitch')*tip+.15*d('nostril_height')*ala

    # Both lips meet at the same seam, including for independent thickness edits.
    lip = front*bell((u/3.23)**2)*band(-6.64,1.43)
    seam = z+6.72-.25*(x/2.57)**2+.079*bell(x/.488)-.06*bell((u-1.156)/.334)-.08*x/2.57
    corner = patch(2.49,-6.47,.87,.75)
    dz += lip*(.32*d('mouth_height')+.072*d('mouth_tilt')*x)
    dy += .34*d('mouth_depth')*lip
    upper = patch(1.,-6.24,1.72,.58)
    lower = patch(.65,-7.16,1.78,.65)
    dz += .25*(d('upper_lip')*np.maximum(seam,0)*upper
               +d('lower_lip')*np.minimum(seam,0)*lower)
    dy += .16*(d('upper_depth')*upper+d('lower_depth')*lower)
    dz += .12*d('cupid_bow')*(patch(.62,-6.13,.33,.43)-patch(0,-6.13,.33,.43))
    dy -= .11*d('philtrum_depth')*patch(0,-5.36,.36,.55)
    dz += .27*d('corner_height')*corner
    dy += .19*d('corner_depth')*corner

    # The jaw angle follows the side contour, separate from the chin tip.
    jaw = side*band(-8.2,2.42)*ramp((y+3)/7)
    dz += .54*d('jaw_height')*jaw
    dy += .49*d('jaw_depth')*band(-8.6,2.8)*ramp((y+2)/8)
    dx += sign*.42*d('jaw_angle')*jaw*np.tanh((-z-7.3)/1.15)
    chin = front*band(-10.42,1.93)
    dx += x*.114*d('chin_width')*chin
    dz += .49*d('chin_height')*chin
    dy += .45*d('chin_depth')*chin
    dy -= .17*d('chin_cleft')*patch(0,-10.03,.45,.64)
    dz += .29*d('chin_roundness')*chin*bell((u-3.25)/1.23)
    dy -= .18*d('chin_fold')*patch(0,-8.49,2.05,.57)
    # Bound correlated edits, leaving isolated controls linear near neutral.
    delta = np.column_stack((dx,dy,dz))
    return points+1.6*np.tanh(delta/1.6)
