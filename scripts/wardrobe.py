"""Accessory meshes in cm. Separate projection groups keep straps and hardware aligned."""
import numpy as np
import geometry as geo
from geometry import ball, tube, line, rot, mat, xyz, grid, polar, path
from numpy import sin,cos,pi,linspace as L, array as A

def circle(k,center,u,v,r):
    t=L(0,2*pi,36)[:,None]
    tube(k,A(center)+A(u)*cos(t)+A(v)*sin(t),r,n=8)

def make(recipe):
    female=recipe['sex']=='female'
    shift=1.86 if female else 0.
    def group(item,bone,area):
        geo.part('ACC/'+item+'/'+bone+'/'+area)
    navy=mat('Lona índigo','243c54',.7,0,.27)
    trim=mat('Cinta azul','47657c',.71,0,.2)
    ink=mat('Tinta','152131',.55)
    ecru=mat('Marfil','f8dfae',.68)
    saddle=mat('Suela','ac6234',.52,0,.18)
    wine=mat('Burdeos','762f38',.45,0,.13)
    piping=mat('Ribete granate','a34c45',.5)
    brass=mat('Oro pulido','efb557',.24,.74)
    stud=mat('Perla','f9e7ce',.26,.12)
    mint=mat('Salvia','508276',.84,0,.23)
    steel=mat('Aluminio','81909b',.31,.62)
    glass=mat('Cristal','172539',.17,.38)
    def box(k,c,r,q=.32,m=geo.I):
        ball(k,c,r,m,n=32,h=21,q=q)
    if recipe['cap']:
        group('cap','Head','crown')
        # Six panels with a raised seam, top button and curved bill.
        rx=8.99*recipe['face']; ry=11.3
        def crown(t,a,off=0):
            z=171.18+10.36*sin(a)+.48*cos(t)
            r=cos(a)**.74
            return xyz(-1+(rx+off)*r*sin(t),2.75+(ry+off)*r*cos(t),z)
        grid(navy,crown(polar(64)[None,:],L(0,1.569,25)[:,None]),True,True,True)
        for t in polar(6):
            tube(trim,crown(t,L(0,1.54,24),.045),.082,n=6)
        tube(ink,crown(L(0,2*pi,69),0),.22,n=8)
        ball(trim,[-1,2.75,181.53],[.81,.81,.48])
        u=L(-1,1,39)[None,:];v=L(0,1,9)[:,None]
        visor=xyz(-1+u*8.12,7.4+5*(1-u*u)+v*(2.1+5.6*(1-u*u)**.59),171.91-1.48*u*u-1.3*v)
        for dz,k,flip in [(0,navy,False),(-.39,ink,True)]:
            grid(k,visor+[0,0,dz],False,False,flip)
        tube(trim,visor[-1]-[0,0,.18],.23,n=9)
        for side in [0,-1]:tube(trim,visor[:,side]-[0,0,.18],.22,n=8)
        ball(ecru,[-1,13.52,175.2],[2.21,.31,1.98],rot(-16,0,0))
        line(navy,[[-2.45,13.97,174.7],[-1.23,13.88,175.99],[-.51,13.9,175.25],[.33,13.96,174.76]],.2)
    if recipe['backpack']:
        group('backpack','UpperChest','pack')
        box(navy,[-1,-20,121],[15.45,6.7,21.5],.46)
        box(ink,[-1,-20.18,104.3],[15.36,6.76,5.3],.42)
        box(trim,[-1,-26.46,116.5],[12.87,2.98,10.51],.39)
        box(saddle,[-1,-29.25,121.2],[12.73,.58,2.63],.34)
        box(ink,[-1,-29.87,120.02],[11.51,.13,.18])
        box(brass,[-9,-30.06,118.9],[.46,.13,1.06])
        box(saddle,[-1,-26.63,132.16],[2.54,.32,2.23],.38)
        for s in [-1,1]:
            line(ecru,[[-1+1.63*s,-27,131.58],[-1,-27,133.36],[-1-1.63*s,-27,131.58]],.15)
        line(ink,[[-5,-16,141],[-4,-16,145],[2,-16,145],[3,-16,141]],1.15,.46,ref=[0,1,0])
        for s in [-1,1]:
            group('backpack','UpperChest','strap'+str(s))
            x=s*(.91 if female else 1)
            guide=[[10*x,-17,138],[13*x,-10,147.6],[13.56*x,-2,150.8+s*.5],[13.41*x,6,149.28+s*.54],
                   [13.24*x,12.71,142.1],[13.6*x,14.15+female*1.7,133.62],[15.2*x,12.36,125.6],
                   [18.73*x,6.64,118.55],[19*x,-5.2,113.64],[13*x,-17,107]]
            for area,curve in [('strap',guide[2:]),('yoke',guide[:3])]:
                group('backpack','UpperChest',area+str(s))
                line(navy,curve,[2.67,2.81,2.52,1.87,1.63] if area=='strap' else 2.71,.72,n=16,h=53 if area=='strap' else 16,ref=[1,0,0],q=.46)
            group('backpack','UpperChest','strap'+str(s))
            for d in [-1,1]:
                pts=path(guide[2:],63)+xyz(d*L(2.27,1.47,63),0,.11)
                tube(trim,pts,.146,n=6)
            box(saddle,[14.03*x,14.49+.92*female,130.3],[2.52,.68,2.33],.36,rot(0,-s*10,0))
            box(brass,[14.04*x,15.18+.92*female,130.2],[2.55,.22,.53])
    if recipe['purse']:
        group('purse','Hips','case')
        box(wine,[19.73,9.87,89.2],[11.28,4.54,8.56],.44)
        box(piping,[19.73,14.03,92.03],[11.01,.95,5.14],.48)
        box(wine,[19.73,14.69,92.36],[10.61,.57,4.99],.45)
        box(brass,[19.73,15.46,89.16],[2.08,.33,1.36])
        box(wine,[19.73,15.81,89.16],[1.17,.2,.44])
        for x in [10.15,29.2]:circle(brass,[x,10.5,97.42],[.98,0,0],[0,0,1.14],.25)
        group('purse','Chest','sling')
        guide=[[-12,2,151.7],[-11,10,148.1],[-6.5,14.1,140],[1,16.32+female*1.24,130],[7.5,14.72,118],[12.43,13,106],[10.3,10.6,97.69]]
        line(wine,guide,1.17,.36,n=12,h=66,q=.45,ref=[1,0,0])
        line(piping,A(guide)+[.64,.27,0],.09,n=6,h=60)
        group('purse','Chest','return')
        line(wine,[[-12,1,150],[-11,-9,144],[-4,-15,133],[6,-15,122],[19,-9,111],[27,1,104],[29,10.5,97.6]],1.06,.34,h=48,ref=[1,0,0],q=.46)
    if recipe['bag']:
        group('bag','RightHand','tote')
        x=-49+shift
        box(mint,[x,6.39,58],[12.42,4.36,14],.29)
        box(ecru,[x,6.39,70.48],[12.57,4.4,1.62],.3)
        for s in [-1,1]:
            line(saddle,[[x-7.21,6.4+s*4.23,68.11],[x-6,6.4+s*3.51,78.66],[x-2,6.4+s*.41,84.4],
                         [x+2,6.4+s*.41,84.4],[x+6,6.4+s*3.51,78.66],[x+7.21,6.4+s*4.23,68.11]],.58,.32,ref=[1,0,0],h=48)
            ball(ecru,[x,6.4+s*4.31,57.6],[5.84,.26,5.84])
            for d in [-1,1]:
                ball(mint,[x+1.65*d,6.4+s*4.6,57.67],[1.23,.15,3.24],rot(0,d*29,0))
    if recipe['phone']:
        group('phone','LeftHand','mobile')
        origin=A([46.94-shift,7.5,80.63])
        m=rot(-5,-22,32)
        def pt(x,y,z):return origin+m@A([x,y,z])
        box(steel,origin,[3.64,.51,7.56],.21,m)
        box(glass,pt(0,.46,0),[3.54,.13,7.44],.22,m)
        box(trim,pt(0,-.46,0),[3.52,.14,7.37],.26,m)
        box(ink,pt(-1.64,.62,5.53),[1.51,.19,1.47],.36,m)
        for x,z in [(-2.25,6.1),(-1.03,4.9),(-2.25,4.9)]:
            ball(steel,pt(x,.81,z),[.52,.14,.52],m,n=16,h=10)
            ball(ink,pt(x,.94,z),[.37,.12,.37],m,n=16,h=10)
        ball(ecru,pt(-1.03,.81,6.1),[.26,.16,.26],m)
        box(ecru,pt(0,-.65,-6.91),[1,.043,.1],.5,m)
    if recipe['jewelry']:
        for s in [-1,1]:
            group('jewelry','Head','ear'+str(s))
            x=-1+s*7.53*recipe['face']
            ball(brass,[x,3.72,163.91],[.45,.45,.53])
            circle(brass,[x,3.64,162.48],[1.06,0,0],[0,0,1.32],.154)
            ball(stud,[x,3.76,161.07],[.51,.48,.61])
        group('jewelry','UpperChest','chain')
        y=13.31+female*1.82
        line(brass,[[-5.26,6.4,150.17],[-4.2,9.54,146.13],[-2.62,12.41+.7*female,142.94],[0,y,139.54],[2.62,12.41+.7*female,142.94],[4.2,9.54,146.13],[5.26,6.4,150.17]],.136,n=8,h=58)
        ball(brass,[0,y+.42,138.41],[1.19,.39,1.36])
        ball(stud,[0,y+.76,138.41],[.75,.17,.86])
    geo.part('00')
