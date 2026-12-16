"""Shared transformations for clothing, body landmarks and rig coordinates."""
import numpy as np
from anatomy import arms
from faces import sculpt

# Wrist in the coordinate system of the bag handle and phone case.
PROP_WRIST=np.array([-46.63,5.2,97.75])

def morph(section, points, recipe):
    female=recipe['sex']=='female'
    build=recipe['build']-1
    q=points.copy()
    x,y,z=points.T
    group=section[:2]
    gauss=lambda center, radius: np.exp(-((z-center)/radius)**2)
    if section.startswith(('ACC/bag/', 'ACC/phone/')):
        mirror=np.array([-1 if 'LeftHand' in section else 1,1,1])
        return points+(arms(recipe)[2]-PROP_WRIST)*mirror
    if group in ('01','02','03') or '/Head/' in section:
        if female:
            q=face(points,gauss)
        q=sculpt(q,recipe)
        q[:,0]=(q[:,0]+1)*(1.065 if female else 1.04)
        q[:,1]-=1.15
    elif group=='04':
        q[:,0]=(x+np.clip((z-147)/13,0,1))*(.83 if female else 1)*(1+.34*build)
        q[:,1]=(y-1.15*np.clip((z-147)/13,0,1))*(.91 if female else 1)
    elif group in ('05','06') or section=='07 Pantalón' or group=='AC':
        if female and group!='AC':
            q[:,0]*=1+.105*gauss(92,12)-.087*gauss(110,10)-.1*gauss(141,14)
            q[:,1]*=1+.06*gauss(91,12)-.05*gauss(110,10)
            chest=2.25*gauss(131.6,7.7)*np.exp(-((np.abs(x)-6.2)/8.7)**2)
            q[:,1]+=chest*np.clip((y-3)/6,0,1)
        q[:,0]*=1+build*(.63+.37*gauss(109,23))
        q[:,1]*=1+.48*build
    return q

def face(points,gauss):
    q=points.copy()
    x,y,z=points.T
    q[:,0]=-1+(x+1)*(1-.124*gauss(158,4.8))
    q[:,1]-=.42*gauss(157,2.8)*np.clip((y-7)/3,0,1)
    q[:,1]-=.23*gauss(168.5,1.2)*np.clip((y-7)/3,0,1)
    eye=np.exp(-((np.abs(x+1)-3.1)/2.45)**4)*gauss(167,1.48)*np.clip((y-8)/2,0,1)
    q[:,2]+=.21*(z-167)*eye
    q[:,2]+=.62*gauss(155,3)
    q[:,1]+=.31*gauss(160.3,1.02)*np.exp(-((x+1)/2.51)**2)*np.clip((y-8)/2,0,1)
    return q
