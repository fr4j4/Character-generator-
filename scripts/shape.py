"""Shared transformations for clothing, body landmarks and rig coordinates."""
import numpy as np

def morph(section, points, recipe):
    if recipe['sex']!='female':
        return points
    q=points.copy()
    x,y,z=points.T
    group=section[:2]
    gauss=lambda center, radius: np.exp(-((z-center)/radius)**2)
    if group in ('01','02','03'):
        q[:,0]=-1+(x+1)*(1-.124*gauss(158,4.8))
        q[:,1]-=.42*gauss(157,2.8)*np.clip((y-7)/3,0,1)
        q[:,1]-=.23*gauss(168.5,1.2)*np.clip((y-7)/3,0,1)
        eye=np.exp(-((np.abs(x+1)-3.1)/2.45)**4)*gauss(167,1.48)*np.clip((y-8)/2,0,1)
        q[:,2]+=.21*(z-167)*eye
        q[:,2]+=.62*gauss(155,3)
        q[:,1]+=.31*gauss(160.3,1.02)*np.exp(-((x+1)/2.51)**2)*np.clip((y-8)/2,0,1)
    elif group=='04':
        q[:,0]*=.87
        q[:,1]*=.91
    elif group in ('05','06','07'):
        # Use a continuous waist/hip deformation for every layer and seam.
        q[:,0]*=1+.125*gauss(92,12)-.105*gauss(110,10)-.103*gauss(141,14)
        q[:,1]*=1+.06*gauss(91,12)-.063*gauss(110,10)
        chest=2.55*gauss(131.6,7.7)*np.exp(-((np.abs(x)-6.2)/8.7)**2)
        q[:,1]+=chest*np.clip((y-3)/6,0,1)
    elif group in ('09','10','11'):
        q[:,0]-=np.sign(x)*1.86
    return q
