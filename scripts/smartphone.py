"""Original devices. The camera faces +Y and the earpiece points to -Z in the grip."""
import numpy as np

# Body half-height, finish, lens positions in the local grip, camera island.
MODELS = {
    'compact': (7.06,'739d92',[(1.92,-5.69)],(1.65,-5.54,1.24,1.11)),
    'standard': (7.56,'38455e',[(2.13,-6.21),(2.13,-4.88)],(1.94,-5.55,1.05,1.58)),
    'pro': (7.99,'bb8761',[(2.19,-6.52),(2.19,-5.04),(.84,-5.78)],(1.56,-5.79,1.57,1.63)),
}
WIDTH = 3.64
SCREEN = -.58


def build(recipe):
    import geometry as geo
    from grip import phone_pose
    origin,basis = phone_pose(recipe)
    h,finish,lenses,island = MODELS[recipe.get('smartphone','standard')]
    metal = geo.mat('Móvil · aluminio','687384',.27,.65)
    case = geo.mat('Móvil · funda',recipe.get('case_color') or finish,.46,.14)
    black = geo.mat('Móvil · bisel','080e19',.28,.25)
    glass = geo.mat('Móvil · cristal','102438',.29,.12)
    light = geo.mat('Móvil · luz','f5edcd',.3)
    blue = geo.mat('Móvil · azul','339bff',.31)
    mint = geo.mat('Móvil · menta','58e0bd',.31)
    slate = geo.mat('Móvil · panel','305172',.36)

    def panel(material,x,y,z,w,d,r,corner=.18,n=4):
        # Extruded rounded rectangles with a small bevel. Flat centres keep
        # the UI and lens stack planar even after mesh simplification.
        a = np.concatenate([np.linspace(i*np.pi/2,(i+1)*np.pi/2,n) for i in range(4)])
        signx = np.repeat([1,-1,-1,1],n)
        signz = np.repeat([1,1,-1,-1],n)
        corner = min(corner,w*.99,r*.99)
        bevel = min(corner*.34,d*.56)
        rings = []
        for dy,inset in [(-d,bevel),(-d+bevel,0),(d-bevel,0),(d,bevel)]:
            ring = np.column_stack((x+(w-corner)*signx+(corner-inset)*np.cos(a),
                                    np.full_like(a,y+dy),
                                    z+(r-corner)*signz+(corner-inset)*np.sin(a)))
            rings.append(ring@basis.T+origin)
        geo.grid(material,np.array(rings),True,True,True)

    panel(metal,0,0,0,WIDTH,.43,h,.64,6)
    panel(case,0,.43,0,3.58,.08,h-.065,.60,5)
    panel(black,0,-.445,0,3.58,.064,h-.065,.60,5)
    panel(glass,0,-.515,0,3.39,.018,h-.27,.43,5)
    x,z,w,r = island
    panel(metal,x,.545,z,w,.12,r,.54)
    for x,z in lenses:
        for k,dy,rad in [(metal,.70,.63),(black,.76,.54),(glass,.82,.35)]:
            panel(k,x,dy,z,rad,.041,rad,rad,5)
        panel(blue,x-.09,.865,z-.09,.083,.009,.083,.081,3)
    panel(light,island[0]-island[2]+.38,.685,island[1]-.82,.19,.04,.19,.18)
    for z in (-2.65,-1.19):
        panel(metal,3.63,0,z,.055,.15,.58,.045,2)
    # Chat layout with a camera cutout, status bar and gesture indicator.
    def ui(k,x,z,w,r,corner=.12):
        panel(k,x,SCREEN+.018,z,w,.018,r,corner,3)
    ui(black,0,.64-h,.54,.15,.15)
    ui(light,2.59,.72-h,.35,.075)
    ui(mint,-2.55,1.63-h,.42,.42,.42)
    ui(light,-.62,1.54-h,1.1,.094)
    ui(slate,.13,1.89-h,1.86,.046)
    for j,(x,z,w) in enumerate([(-.8,-3.52,2.12),(.9,-1.82,1.96),
                                (-1.23,-.11,1.65),(.62,1.59,2.25)]):
        ui(blue if j%2 else slate,x,z,w,.7,.28)
        for dz,width in [(-.18,w*.68),(.18,w*.41)]:
            panel(light,x-w*.68+width,SCREEN-.016,z+dz,width,.009,.066,.05,2)
    ui(slate,-.57,h-1.73,2.36,.39,.37)
    ui(mint,2.51,h-1.73,.42,.42,.41)
    ui(light,0,h-.62,.99,.062)


def atlas_patch(parts,mats,recipe,resolution):
    """One atlas tile, separate front/back UVs and a narrow opaque edge strip."""
    from PIL import Image
    from atlas import project
    from grip import phone_pose
    centre,basis = phone_pose(recipe)
    local = [(k,(np.asarray(v)-centre)@basis,f) for k,v,f in parts]
    image = Image.new('RGBA',(resolution,resolution),(62,71,82,255))
    verts,faces,uv = [],[],[]
    h = MODELS[recipe.get('smartphone','standard')][0]
    corners = [(-WIDTH,-h),(WIDTH,-h),(WIDTH,h),(-WIDTH,h)]
    half = resolution//2
    for i,side in enumerate((-1,1)):
        tile,_,_,_ = project(local,mats,side,resolution)
        image.paste(tile.resize((half-10,resolution)),(i*half+5,0))
        start = len(verts)
        for x,z in corners:
            verts.append([x,side*.52,z])
            uv.append([(i*half+(5 if x<0 else half-6))/resolution,float(z>0)])
        order = [start+j for j in range(4)]
        faces.append(order if side==-1 else order[::-1])
    for j in range(4):
        k = (j+1)%4
        start = len(verts)
        verts.extend([verts[q] for q in (j,j+4,k+4,k)])
        uv.extend([[.5,.25],[.5,.75],[.5,.75],[.5,.25]])
        faces.append(list(range(start,start+4)))
    return image,(np.asarray(verts)@basis.T+centre).tolist(),faces,np.asarray(uv)
