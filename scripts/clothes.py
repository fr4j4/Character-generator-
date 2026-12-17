"""Garment patterns in the same centimetre space as human.py and rig.py."""
import numpy as np
from numpy import sin, cos, pi, linspace as L
from anatomy import legs, leg_gain, WRIST, ELBOW
from geometry import (part, tube, grid, ball, path, loft, xyz, polar, g,
                      smooth, powr, PC, line, rot)

from options import SKIRTS, tucked, compact_pleats

def closed(p):
    return np.concatenate([p,p[:1]])

def bare_leg(r, side, end):
    """A calf and a thigh, sharing the trouser landmarks and growth controls."""
    hip, knee, ankle = legs(r,side)[:3]
    z = np.array([6,10,14,19,26,33,38,44,48,51,55,61,70,79,85])
    x = np.interp(z,[10,50,93],[ankle[0],knee[0],hip[0]])
    y = [0,0,0,-.36,-.68,-.88,-.41,.75,1.72,1.94,1.48,1.08,.66,-.23,-.7]
    w = [3.15,3.35,3.23,3.45,4.48,5.49,5.3,4.8,4.95,5.18,5.6,6.52,7.6,8.19,8.48]
    d = [3.84,3.83,3.71,4.19,5.5,6.67,6.32,5.56,5.94,6.19,6.6,7.44,8.8,9.62,10.07]
    gain = leg_gain(z,r)*(1+.55*(r['build']-1))
    profile = PC(z,np.column_stack([x,y,w*gain,d*gain]))
    t = polar(68)[None,:]
    h = L(6,end,94)[:,None]
    x,y,w,d = np.moveaxis(profile(h),-1,0)
    patella = .63*g((h-50)/2.6)*np.maximum(0,cos(t))**6
    calf = .52*g((h-35)/6)*sin(2*t)*side
    grid('Piel',xyz(x+(w+calf)*sin(t),y+(d+calf+patella)*cos(t),h),True,True,True)

def belt():
    """High waist with leather belt, keepers and a rectangular buckle."""
    t = polar(112)[None,:]
    def band(a,z,d=0):
        return xyz((17.2+d)*powr(sin(a),.91),.1+(12.47+d)*powr(cos(a),.91),z)
    grid('Cuero',band(t,L(98.8,102.7,11)[:,None]),True,False,True)
    for h in (98.84,102.68):
        tube('Cuero vivo',closed(band(t[0],h)),.14,n=7)
    for a in [-2.42,-1.34,-.51,.51,1.34,2.42]:
        tube('Chino',band(a,L(98.5,102.99,7),.15),.73,.32,ref=[sin(a),cos(a),0],q=.5)
    corners = [[-2.6,13,99],[2.6,13,99],[2.6,13,102.45],[-2.6,13,102.45]]
    tube('Latón',closed(np.array(corners)),.27,n=8)
    tube('Latón',[[0,13,100.66],[2.7,13,100.66]],.17,n=8)

def skirt(r, limit):
    part('07 Falda')
    pleats = r['bottom']=='pleated'
    hem = 57 if pleats else 34
    compact = compact_pleats(r,limit)
    # Concentrate folds below the yoke and keep the waist flat.
    def surface(t,z,ease=0):
        a = smooth((92-z)/(92-hem))
        seat = g((z-83)/10)
        drop = smooth((101-z)/18)
        wave = (.98*cos(16*t)+.29*cos(32*t) if pleats else
                .61*cos(8*t+.022*z)+.32*sin(5*t-.018*z))
        if compact:
            # A slightly deeper valley preserves the fold under smooth shading.
            wave = 1.36*cos(16*t)+.22*cos(32*t)
        fold = wave*smooth((93-z)/14)+ease
        width = 16.55+3.8*drop+1.11*seat+(7.6 if pleats else 10)*a+fold
        depth = 11.38+2.4*drop+.68*seat+(4.8 if pleats else 6.5)*a+fold
        return xyz(width*powr(sin(t),.9),-.74*seat+depth*powr(cos(t),.9),
                   z+.42*sin(3*t)*a)
    if compact:
        # Four samples per period. One shared hem ring prevents the seam
        # from separating when the two thighs rotate in different directions.
        t = polar(64)[None,:]
        h = np.array([hem,64,71,77,82,87,92,98,102])[:,None]
        grid('Chino',surface(t,h),flip=True,resample=False)
    else:
        t = polar(240 if pleats else 144)[None,:]
        h = L(hem,102,86)[:,None]
        p = surface(t,h)
        grid('Chino',p,True,False,True)
        tube('Chino',closed(p[0]),.21)
        tube('Pespunte',closed(surface(t[0],hem+1.24,.06)),.075,n=7)
    if tucked(r):
        belt()
    else:
        grid('Dobladillo',surface(t,L(98,102,9)[:,None],.3),True,False,True)
    for s in [-1,1]:
        tube('Sombra',surface(s*pi/2,h[:,0],.05),.077,n=6)

def cargo_pocket(pant,s,btn):
    u = L(0,1,26)[None,:]
    v = L(0,1,27)[:,None]
    angle = s*(.69+1.48*u)
    # Expandable pleat through the middle of each patch, with a separate flap.
    p = pant(angle,59+15*v+.76*abs(2*u-1),
             .18+sin(pi*u)*sin(pi*v)*(1.92-.95*g((u-.5)/.085)))
    grid('Chino',p,False,False,s>0)
    for edge in [p[:,0],p[:,-1],p[0]]:
        tube('Pespunte',edge,.104,n=6)
    flap = pant(angle,69.6+1.4*abs(2*u-1)+v*5,.2+1.48*sin(pi*u)*(1-v))
    grid('Dobladillo',flap,False,False,s>0)
    tube('Sombra',flap[0],.13)
    btn(pant(s*1.43,71.24,1.61),.57,rot(0,0,-s*82))

def top(r,body,btn):
    style = r['top']
    if style=='tee':
        return
    part('05 '+{'shirt':'Camisa','turtleneck':'Suéter','hoodie':'Polerón'}[style])
    shirt = style=='shirt'
    hood = style=='hoodie'
    width = .46 if shirt else (1.48 if hood else .76)
    layers = r['outer']!='none'
    def fabric(t,z,out=0):
        room = width+.34*sin(7*t+.08*z)*g((z-109)/14)
        if not shirt:
            room += .73*g((z-102)/4)-.48*smooth((102-z)/4)
        if layers:
            room *= .54
        return body(t,z,room+out)
    t = polar(128)[None,:]
    f = L(0,1,97)[:,None]
    low = 91+3.9*sin(t)**2 if shirt else 96
    if tucked(r):
        low = 97
    h = low*(1-f)+(151.5-2.66*np.maximum(cos(t),0)**2)*f
    p = fabric(t,h)
    grid('Algodón',p,True,False,True)
    tube('Algodón',closed(p[0]),.24)
    u = L(0,1,28)[None,:]
    v = L(0,1,21)[:,None]
    if shirt:
        h = L(97 if tucked(r) else 91,148,76)[:,None]
        placket = fabric((u-.5)*.155,h,.24)
        grid('Algodón',placket,False,False,True)
        for j in [0,-1]:
            tube('Ribete',placket[:,j],.07,n=6)
        for z in np.arange(104.25 if tucked(r) else 96,148,8.25):
            btn(fabric(0,z,.45),.51)
        if not layers:
            pocket = fabric(.25+.61*u,121+1.8*abs(2*u-1)+v*(12-1.8*abs(2*u-1)),.35)
            grid('Algodón',pocket,False,False,True)
            for edge in [pocket[-1],pocket[0],pocket[:,0],pocket[:,-1]]:
                tube('Ribete',edge,.092,n=6)
        for s in [-1,1]:
            a = path([[s*.66,10.9,147.5],[s*5.1,7.52,151.8],[s*7.52,0,153.46],[0,-7.9,153.68]],28)
            b = path([[s*6.1,13.31,139.62],[s*10.6,8.96,147],[s*11,0,150.19],[0,-9.31,149.8]],28)
            lap = a*(1-v[...,None])+b*v[...,None]+xyz(0,.62*sin(pi*v),.42*sin(pi*v))
            grid('Algodón',lap,False,False,s<0)
            for edge in [lap[:,0],lap[-1],lap[0]]:
                tube('Ribete',edge,.073 if r.get('finish')=='natural' else .165)
            if r.get('finish')=='natural':
                tube('Ribete',lap[-2]+xyz(0,.04*cos(pi*u[0]),.032),.022,n=5)
        return
    if not tucked(r):
        grid('Ribete',fabric(t,96+v*4.4,.21),True,False,True)
    if not hood:
        # Match the neckline exactly instead of intersecting it with a cylinder.
        neck = xyz(7.1*sin(t),.48+7.09*cos(t),154.94)
        rib = p[-1]*(1-v[...,None])+neck*v[...,None]+xyz(.4*sin(t),.4*cos(t),0)*sin(2*pi*v[...,None])
        grid('Algodón',rib,True,False,True)
        tube('Ribete',closed(rib[-1]),.27)
        tube('Algodón',closed(rib[12]),.19)
        return
    # Hood rests behind the neck. The double rim runs forward to the drawcords.
    loft('Algodón',[(132,0,-12,2,1),(136,0,-13,9,3.2),(143,0,-12,12.4,5.1),
         (149,0,-9,13.3,6.65),(153,0,-7,10,5),(154,0,-7,7,2.6)],80,52)
    for s in [-1,1]:
        line('Algodón',[[s*.6,12,145],[s*7,8,149],[s*10,0,151],
             [s*9,-9,152],[0,-13,152]], [1.2,2.8,3.5,3.1,2.3],n=24,h=44)
        eye = np.array([s*3.8,12.66,146.58])
        ball('Latón',eye,[.63,.32,.63])
        tip = [s*4.38,16.27,131+1.4*s]
        line('Lona cruda',[eye,[s*4,14.78,144],[s*4.3,16.45,138],tip],.212)
        tube('Latón',[tip,np.array(tip)-[0,0,1.26]],.25)
    if not layers:
        p = fabric((2*u-1)*(.92-.44*smooth((v-.18)/.75)),100+14*v,
                   .28+.85*sin(pi*v)*sin(pi*u))
        grid('Algodón',p,False,False,True)
        for edge in [p[:,0],p[:,-1]]:
            tube('Ribete',edge,.34)
        tube('Ribete',p[-1],.13)

def outer(r,body,btn):
    coat = r['outer']=='coat'
    part('06 Abrigo' if coat else '06 Bomber')
    cloth = 'Sarga verde petróleo'
    hem = 61 if coat else 96
    over_skirt = r['bottom'] in SKIRTS
    def fabric(t,z,out=0):
        h = np.clip(z,88,151.5)
        drop = smooth((99-z)/38)
        room = (2.24+.32*cos(9*t+.1*z)+.35*g((z-88)/8) if coat else
                2.94+1.18*g((z-105)/6)-1.36*smooth((104-z)/5))
        room += .49*(r['top']=='hoodie')
        return (body(t,h,room+out)+xyz((11 if over_skirt else 6)*drop*sin(t),
                    (7.4 if over_skirt else 3.61)*drop*cos(t),z-h))
    opening = PC([60,93,111,130,143,149,152],
                 [.46,.29,.19,.245,.37,.71,1.09] if coat else [.28,.26,.2,.22,.29,.58,1.1])
    for s in [-1,1]:
        u = L(0,1,90)[None,:]
        z = L(hem,151.5,126)[:,None]
        t = s*(opening(z)+(pi-opening(z))*u)
        p = fabric(t,z)
        grid(cloth,p,False,False,s>0)
        tube(cloth,p[0],.31)
        tube(cloth,p[:,0],.29)
        tube('Costura de sarga',fabric(s*(opening(z[:,0])+.055),z[:,0],.13),.091)
        u = L(0,1,24)[None,:]
        v = L(0,1,30)[:,None]
        # Welt pockets follow the front panel, even when the coat is flared.
        a = s*(.46+.65*u)
        welt = fabric(a,(91 if coat else 104)+(5 if coat else 8)*u+2.7*v,.54)
        grid('Puños',welt,False,False,s>0)
        tube('Vista',welt[-1],.22)
        if coat:
            if s<0:
                for h in [81,94,107,120]:
                    btn(fabric(s*(opening(h)+.15),h,.39),1.02,rot(0,0,19))
            h = L(116,149,58)[:,None]
            spread = PC([116,134,140,141,143,146,149],[.01,.38,.63,.42,.68,.63,.24])
            lap = fabric(s*(opening(h)+u*spread(h)),h,.33+1.1*u+.41*sin(pi*u))
            grid('Puños',lap,False,False,s>0)
            for edge in [lap[:,-1],lap[0],lap[-1]]:
                tube('Puños',edge,.25)
            line(cloth,[[s*9.8,8.4,146],[s*10,2,151],[s*8,-6,152],
                         [0,-9.16,152]],2.34,1.39,n=16,h=40)
        else:
            h = hem+5.2*v
            band = fabric(s*(opening(h)+(pi-opening(h))*u),h,.32)
            grid('Vista',band,False,False,s>0)
            tube('Acero',p[:,0]+[0,.28,0],.126,n=7)
            line('Vista',[[s*5,12,144],[s*9,6,150],[s*9,0,152],
                         [s*7,-7,152],[0,-9,152]],1.64,1.14,n=14,h=36)

def sleeve(r,frame):
    """Build the right arm in two local frames. human.py fits and mirrors it."""
    part('09 Mangas')
    short = r['outer']=='none' and r['top']=='tee'
    k = 'Algodón' if r['outer']=='none' else 'Sarga verde petróleo'
    trim = 'Ribete' if r['outer']=='none' else 'Puños'
    if short:
        loft('Piel',[(113,-25,-1.24,2,2),(116,-25.1,-1.36,4.37,4.2),
             (119,-24.9,-1.15,4.65,4.7),(126,-23.81,-.64,5.43,5.72),
             (133,-22.46,-.28,5.1,5.34)],64,42)
        start = [(126,-23.91,-.45,6.76,6.95),(130,-23.21,-.33,6.68,7.18)]
    else:
        start = [(112,-25.24,-1.1,5.76,5.72),(117,-25,-1,6.61,6.84),
                 (121,-24.56,-.91,6.42,6.82),(129,-23.24,-.43,6.75,7.12)]
    puff = .72 if r['outer']=='bomber' or r['top']=='hoodie' else (.52 if r['outer']=='coat' else 0)
    def folds(p,t,z):
        off = puff+.17*sin(7*t+.32*z)+.12*cos(9*t-.29*z)
        off += .5*cos(2*z+1.6*sin(t))*g((z-121)/5)
        return p+xyz(sin(t),cos(t),0)*(off*smooth((147.5-z)/4))[...,None]
    loft(k,start+[(137,-21.93,-.4,7.16,7.62),(140,-21,-.45,7.21,7.82),
            (143,-20,-.48,6.49,7.22),(146,-18.76,-.7,4.85,5.52),
            (147.53,-17.56,-.7,.23,.24)],80,82,deform=folds)
    t = polar(72)
    if short:
        for z in [126.15,127.13]:
            tube(k if z<127 else trim,closed(xyz(-23.91+6.87*sin(t),-.45+7.12*cos(t),z)),.14)
        return
    axis = WRIST-ELBOW
    part('09 Puño',ELBOW,frame(axis,[.44,.89,.04]))
    end = np.linalg.norm(axis)-(5.92 if r['watch'] else 1.06)
    def wrinkle(p,t,z):
        off = puff+.14*sin(5*t+.34*z)+.42*cos(z*1.84+sin(t)*2)*g((z-6)/6)
        return p+xyz(sin(t),cos(t),0)*(off*smooth((end-1-z)/5))[...,None]
    loft(k,[(-3,0,0,5.9,5.9),(1,0,0,6.45,6.58),(8,.32,.14,6.49,6.32),
         (15,.27,.14,5.82,5.62),(end-4,0,0,5.45,5.18),(end-3,0,0,4.32,4.18),
         (end,0,0,4.04,3.75)],72,72,deform=wrinkle)
    loft(trim,[(end-3.91,0,0,5.58,5.44),(end-3.31,0,0,5.36,5.2),
               (end-.12,0,0,4.53,4.27),(end,0,0,4.18,4.02)],64,16)
    tube(k,closed(xyz(4.57*sin(t),4.34*cos(t),end-.49)),.125,n=7)


def tailor(p,t,z,offset,side):
    """Blend tubular legs into two half-ovals spanning the belt line."""
    a = smooth((z-76)/14)
    taper = smooth((z-85)/15)
    # Keep an overlap across the fly so low LODs can reduce the two sides independently.
    u = side*sin(t)
    fraction = .44+.61*u
    w = 18.36-1.7*taper+offset
    d = 11.94-.06*taper+offset
    inside = smooth((u+1)/.15)
    front = np.sign(cos(t))*inside*(1-np.minimum(abs(fraction),1)**2.3)**(1/2.3)
    h = xyz(side*w*fraction,-.56+.65*taper+front*d,z)
    return p*(1-a[...,None])+h*a[...,None]
