"""Bake orthographic cutouts from the exact accessory parts into one RGBA atlas."""
from collections import defaultdict
import numpy as np
from PIL import Image, ImageDraw

def project(parts, mats, back, resolution):
    # Supersample the projected faces. Depth sorting preserves details such as buckles.
    faces=[]; colors=[]
    for key,vertices,indices in parts:
        v=np.asarray(vertices)
        tris=np.array([(p[0],p[i],p[i+1]) for p in indices for i in range(1,len(p)-1)])
        faces.append(v[tris])
        colors.extend([tuple(bytes.fromhex(mats[key][0]))]*len(tris))
    points=np.concatenate(faces)
    normal=np.cross(points[:,1]-points[:,0],points[:,2]-points[:,0])
    normal/=np.maximum(np.linalg.norm(normal,axis=1,keepdims=True),1e-10)
    normal[normal[:,1]*back<0]*=-1
    shade=.75+.38*np.maximum(0,normal@np.array([-.33,.72*back,.61]))
    rgb=np.clip(np.array(colors)*shade[:,None],0,255).astype('uint8')
    pixels=points[:,:,[0,2]]
    lo=pixels.min(axis=(0,1));hi=pixels.max(axis=(0,1))
    image=Image.new('RGBA',(resolution,resolution))
    draw=ImageDraw.Draw(image)
    xy=(pixels-lo)/(hi-lo)
    xy[:,:,1]=1-xy[:,:,1]
    xy=(xy*(resolution-1)).round().astype('int32').reshape(-1,6)
    for i in np.argsort(points[:,:,1].mean(axis=1)*back):
        draw.polygon(xy[i].tolist(),fill=tuple(rgb[i]))
    return image,lo,hi,points.reshape(-1,3)

def sheet(area,lo,hi,cloud,back,medium,recipe):
    # Each patch is an open UV surface, without sides, hardware or interior.
    # Fit bands around the support to avoid floating transparent rectangles.
    nx,ny=1,1
    if area=='crown':nx,ny=(5,4) if medium else (5,3)
    if area in ('sling','return','chain') or area.startswith(('strap','yoke')):ny=7 if medium else 4
    # Warp low-detail supports by the same displacement as the corresponding
    # high-detail accessory at that height. The projection already handles X/Z.
    from anatomy import spine_offset
    from features import ear_offset
    size=recipe['head_scale']
    y_min,y_max=cloud[:,1].min(),cloud[:,1].max()
    uv=[];vertices=[];faces=[]
    for j in range(ny+1):
        v=np.sin(np.pi*j/(2*ny)) if area=="crown" else j/ny
        z=lo[1]+(hi[1]-lo[1])*v
        for i in range(nx+1):
            u=(1-np.cos(np.pi*i/nx))/2 if area=="crown" else i/nx
            x=lo[0]+(hi[0]-lo[0])*u
            depth=(y_min+y_max)/2
            if area=='crown':
                # Meet the opposite side at the silhouette without exposing hair.
                radius=np.sqrt(max(0,1-(2*u-1)**2))
                depth=1.5+.1*size+back*13.12*size*radius*np.sqrt(max(.0,1-v**4))
                if v==1:depth=1.5+.1*size
                x=(lo[0]+hi[0])/2+(x-(lo[0]+hi[0])/2)*1.08*np.sqrt(max(.005,1-v**4))
            elif area=='pack':depth=-20.6+spine_offset(125,recipe)-7*(recipe['adiposity']-1)
            elif area=='case':depth=13.45
            elif area.startswith('ear'):
                anchor=ear_offset(int(area[3:]),recipe)
                depth=1.5+size*(2.63+anchor[1])
            elif ny>1:
                row=cloud[np.argsort(abs(cloud[:,2]-z))[:max(12,len(cloud)//26)]]
                depth=(row[:,1]*back).max()*back+.12*back
                if area.startswith('strap'):
                    depth=np.interp(z,[104,116,130,143,148,152],[0,8.5,17,14.17,10.1,2])
                if area.startswith('yoke'):depth=np.interp(z,[138,146,150,152],[-17,-12,-8,1])
                if area=='sling':depth=np.interp(z,[95,109,131,141,148,152],[13.5,15.9,18,16.13,12.02,4])
                if area=='return':depth=np.interp(z,[95,107,125,141,149,152],[12.4,0,-16,-14,-8,4])
                if area.startswith(('strap','yoke','sling','return')):
                    depth+=spine_offset(z,recipe)
                    if depth>0:
                        depth+=12*(recipe['chest_depth']-1)*np.exp(-((z-132)/10)**2)
                        depth+=12*(recipe['abdomen']-1)*np.exp(-((z-107)/12)**2)
                        depth+=16*(recipe['adiposity']-1)*np.exp(-((z-112)/25)**2)
            vertices.append([x,depth,z]);uv.append([u,v])
            if i and j:
                t=j*(nx+1)+i
                f=[t-nx-2,t-nx-1,t,t-1]
                faces.append(f[::-1] if back>0 else f)
    return vertices,faces,np.array(uv)

def watch_patch(parts, mats, recipe, medium, resolution):
    """Unroll the strap and bake the real dial into the same texture tile."""
    from anatomy import WRIST, ELBOW, fit_arm
    axis = WRIST-ELBOW
    axis /= np.linalg.norm(axis)
    y = np.cross(axis,[.44,.89,.04])
    y /= np.linalg.norm(y)
    x = np.cross(y,axis)
    basis = np.stack([x,y,axis])
    centre = WRIST-4.33*axis
    # Express the metal case in the wrist frame, facing the viewer.
    fitted = fit_arm(centre,recipe)
    transform = fit_arm(centre+basis,recipe)-fitted
    inverse = np.linalg.inv(transform)
    face = [(k,((np.asarray(v)-fitted)@inverse)*[1,-1,1],f)
            for k,v,f in parts if k not in ('Cuero','Pespunte')]
    dial,lo,hi,_ = project(face,mats,1,resolution)
    image = Image.new('RGBA',(resolution,resolution))
    draw = ImageDraw.Draw(image)
    colour = lambda key: tuple(bytes.fromhex(mats[key][0]))
    draw.rectangle((0,resolution//4,resolution-1,3*resolution//4),fill=colour('Cuero'))
    for row in (.29,.71):
        draw.line((0,row*resolution,resolution,row*resolution),
                  fill=colour('Pespunte'),width=max(1,resolution//55))
    # A full turn represents approximately 23 cm along the leather.
    w,h = np.rint((hi-lo)*resolution/[23,5.5]).astype(int)
    left,top = np.rint((.5+np.array([lo[0]/23,-hi[1]/5.5]))*resolution).astype(int)
    image.alpha_composite(dial.resize((w,h),Image.Resampling.LANCZOS),(int(left),int(top)))
    n = 24 if medium else 16
    u = np.linspace(0.,1.,n+1)
    t = 2*np.pi*(u-.5)
    # Slightly taper the band toward the hand. Use the same fit as the skin.
    verts,uv,faces = [],[],[]
    for v in (0.,1.):
        ring = np.stack([(4.19-.48*v)*np.sin(t),-(3.64-.57*v)*np.cos(t),
                         np.full_like(t,5.5*(v-.5))],axis=-1)
        verts.extend(fit_arm(centre+ring@basis,recipe).tolist())
        uv.extend((a,v) for a in u)
    for i in range(n):
        faces.append([i,i+1,i+n+2,i+n+1])
    return image,verts,faces,np.asarray(uv)


def make_atlas(data,mats,mode,destination,recipe):
    groups=defaultdict(list)
    result=[];mapping={}
    for entry in data:
        section=entry[0]
        if section.startswith('ACC/'):groups[section].append(entry[1:])
        else:result.append(entry)
    medium=mode=='medium'
    tile=512 if medium else 256
    columns=4 if len(groups)>3 else 2
    atlas=Image.new('RGBA',(tile*columns,)*2)
    for section,parts in groups.items():
        area=section.split('/')[-1]
        views=[1,-1] if area=='crown' else [-1] if area in ('pack','return') or area.startswith('yoke') else [1]
        for back in views:
            slot=len(mapping)
            if slot>=columns**2:raise ValueError('Atlas lleno')
            x0=slot%columns*tile+5;y0=slot//columns*tile+5
            if area=='mobile':
                # Bake the camera side in local coordinates, then return the
                # cutout to the grip plane instead of projecting onto world XZ.
                from grip import phone_pose
                centre,basis=phone_pose(recipe)
                local=[(k,(np.asarray(v)-centre)@basis,f) for k,v,f in parts]
                image,lo,hi,cloud=project(local,mats,back,2*tile)
                verts,faces,uv=sheet(area,lo,hi,cloud,back,medium,recipe)
                verts=(np.asarray(verts)@basis.T+centre).tolist()
            elif area=='dial':
                image,verts,faces,uv=watch_patch(parts,mats,recipe,medium,2*tile)
            else:
                image,lo,hi,cloud=project(parts,mats,back,2*tile)
                verts,faces,uv=sheet(area,lo,hi,cloud,back,medium,recipe)
            if area=='crown':
                # Wrap the opaque crown over a curved UV strip. Transparent space
                # outside the projected outline must not open a seam at the temples.
                pixels=np.asarray(image).copy()
                for row in pixels:
                    good=np.flatnonzero(row[:,3]>127)
                    if len(good):
                        row[:good[0]]=row[good[0]]
                        row[good[-1]+1:]=row[good[-1]]
                image=Image.fromarray(pixels)
            dim=tile-10
            atlas.paste(image.resize((dim,dim),Image.Resampling.LANCZOS),(x0,y0))
            key=section+('_back' if back<0 else '_front')
            coords=(uv*(dim-1)+[x0+.5,atlas.height-y0-dim+.5])/atlas.width
            mapping[key]=coords.tolist()
            result.append([key,'Atlas',verts,faces])
    atlas.save(destination)
    return result,mapping
