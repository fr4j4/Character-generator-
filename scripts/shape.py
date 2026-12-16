"""Shared transformations for clothing, body landmarks and rig coordinates."""
import numpy as np
from anatomy import arms, head_size, spine_offset, PALM, fit_arm, hand_baseline
from faces import sculpt
from options import tucked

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
        anchor=arms(recipe)[2]-PROP_WRIST
        # Handles were authored at unit hand scale. Move rigid props with the
        # palm centre without shrinking a phone or changing a bag's volume.
        original=dict(recipe,hand_size=1./hand_baseline(recipe))
        anchor+=fit_arm(PALM,recipe)-fit_arm(PALM,original)
        return points+anchor*mirror
    if group in ('01','02','03') or '/Head/' in section:
        if female:
            q=face(points,gauss)
        q=sculpt(q,recipe)
        q[:,0]=(q[:,0]+1)*(1.065 if female else 1.04)
        q[:,1]-=1.15
        q=head_size(q,recipe)
    elif group=='04':
        q[:,0]=(x+np.clip((z-147)/13,0,1))*(.83 if female else 1)*(1+.34*build)
        q[:,1]=(y-1.15*np.clip((z-147)/13,0,1))*(.91 if female else 1)
        q[:,0]*=recipe['neck_width']
        q[:,1]*=recipe['neck_depth']
        q[:,1]+=spine_offset(z,recipe)*np.clip((159-z)/11,0,1)
    elif group in ('05','06') or section in ('07 Pantalón','07 Falda') or group=='AC':
        if female and group!='AC':
            q[:,0]*=1+.105*gauss(92,12)-.087*gauss(110,10)-.1*gauss(141,14)
            q[:,1]*=1+.06*gauss(91,12)-.05*gauss(110,10)
            chest=2.25*gauss(131.6,7.7)*np.exp(-((np.abs(x)-6.2)/8.7)**2)
            q[:,1]+=chest*np.clip((y-3)/6,0,1)
        q[:,0]*=1+build*(.63+.37*gauss(109,23))
        q[:,1]*=1+.48*build
        q=torso(section,q,recipe)
    if group=='05':
        if tucked(recipe):
            # Pull the lower panels inside the waistband while retaining chest ease.
            q[:,:2]*=(1-.18*np.clip((106-z)/5,0,1))[:,None]
        elif recipe['outer']!='overshirt' or recipe['bottom']!='chinos':
            q[:,:2]*=(1+.084*gauss(93,6))[:,None]
    if group=='07' or section=='06 Abrigo':
        # The rear panel and both legs receive the same offset at the seat.
        rear=np.clip(-y/8,0,1)
        q[:,1]-=(recipe['seat']-1+.46*(recipe['adiposity']-1))*17*gauss(87,9)*rear
    if (section.startswith('07 Pierna') and recipe['bottom']=='chinos'
            and recipe['top']=='shirt'):
        a=np.clip((z-76)/14,0,1)[:,None]
        q+=(morph('07 Pantalón',points,recipe)-q)*a*a*(3-2*a)
    return q


def torso(section, points, r):
    """Apply the same local field to the shirt, pockets, seams and soft straps."""
    x,y,z=points.T
    fat,muscle=r['adiposity']-1,r['muscle']-1
    q=points.copy()
    if section.endswith('/pack'):
        q[:,1]+=spine_offset(125,r)-7*fat
        return q
    if section.endswith('/case'):
        q[:,0]+=15*(r['hips']-1)
        return q
    def band(center,radius):
        return np.exp(-((z-center)/radius)**2)
    front=np.clip(y/8,0,1)
    chest=band(132,10)
    waist=band(110,11)
    sh=band(143,12)
    # Ease extreme combined adjustments into the neighbouring profiles.
    width=((r['shoulders']-1)*sh+(r['waist']-1)*waist+(r['hips']-1)*band(92,10)
           +(r['chest_width']-1)*chest + fat*(.95*waist+.48*band(100,26))
           +muscle*(.7*chest-.36*waist))
    depth=(.6*(r['waist']-1)*waist+(r['abdomen']-1)*band(107,12)*front
           +chest*((r['chest_depth']-1)*front+.62*muscle)
           +fat*(.54*band(116,26)+1.32*band(107,15)*front))
    q[:,0]*=1+np.clip(width,-.26,.32)
    q[:,1]*=1+np.clip(depth,-.26,.36)
    q[:,1]+=spine_offset(z,r)
    q[:,2]+=22*(r['chest_height']-1)*front*chest
    q[:,2]-=16*(r['shoulder_slope']-1)*sh*np.clip((abs(x)-6)/11,0,1)
    if section.endswith('/return'):
        q[:,0]+=15*(r['hips']-1)*np.clip((110-z)/12,0,1)
    if section.endswith('/sling'):
        q[:,0]+=6*(r['hips']-1)*np.clip((110-z)/12,0,1)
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
