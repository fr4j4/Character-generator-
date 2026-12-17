"""Rest-pose cloth simulation in Blender. Only the displacement survives export."""
import json
from pathlib import Path
import sys
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree
from asset_fit import coords


def targets(parts, slot):
    external = [o for o,s,k in parts if o.name.startswith('EXT/'+slot+'/')]
    if external:
        return external,external
    section,material = {'skirt':('07 Falda','Chino'), 'top':('05 Polera','Algodón'),
                        'coat':('06 Abrigo','Sarga verde petróleo')}[slot]
    return ([o for o,s,k in parts if s==section and k==material],
            [o for o,s,k in parts if s==section])


def surface(objects):
    vertices,polys = [],[]
    for ob in objects:
        mesh = ob.data
        n = len(vertices)
        vertices.extend(coords(mesh).tolist())
        polys.extend([n+i for i in p.vertices] for p in mesh.polygons)
    return BVHTree.FromPolygons(vertices,polys) if polys else None


def triangles(rows, columns, closed):
    # Angular order starts at the front (-Y) and goes towards +X.
    for row in range(rows-1):
        for j in range(columns if closed else columns-1):
            a = row*columns+j
            b = row*columns+(j+1)%columns
            yield (a,b,b+columns)
            yield (a,b+columns,a+columns)


def radius(tree, x, y, z, outside=False):
    if tree is None:
        return 0.
    if outside:
        hit = tree.ray_cast((.65*x,.65*y,z),(-x,-y,0),.65)[0]
    else:
        hit = tree.ray_cast((0,0,z),(x,y,0),.65)[0]
    return float(np.hypot(hit.x,hit.y)) if hit is not None else 0.


def panels(parts, main, slot, unit):
    """Sample the actual garment below its supports, keeping coat fronts open."""
    cloth = surface(main)
    lower = surface([o for o,s,k in parts if s.startswith('07') and
                     (slot!='skirt' or s.startswith('07 Pierna'))])
    torso = surface([o for o,s,k in parts if s.startswith('05') and o not in main])
    bottom = min(coords(ob.data)[:,2].min() for ob in main)
    start = max(bottom/unit+2.0, {'top':95,'vest':96,'skirt':29,'coat':61}[slot])
    end = {'top':136,'vest':136,'skirt':97,'coat':134}[slot]
    if end-start < 10:
        raise ValueError('NeDO requiere una prenda completa con un faldón de al menos 10 cm')
    closed = slot!='coat'
    columns = 48
    rows = int(np.ceil((end-start)/3))+1
    zs = np.linspace(start,end,rows)*unit
    grid = np.zeros((rows,columns,3))
    body = np.zeros_like(grid)
    for i,z in enumerate(zs):
        angles = np.arange(columns)*2*np.pi/columns
        if not closed:
            # Measure the opening on both sides instead of sewing the lapels together.
            edges = []
            for sign in (1,-1):
                for angle in np.linspace(.015,1.45,85):
                    if radius(cloth,sign*np.sin(angle),-np.cos(angle),z):
                        edges.append(angle+.015)
                        break
            if len(edges)!=2:
                raise ValueError('No se encontró el borde del abrigo')
            angles = np.linspace(edges[0],2*np.pi-edges[1],columns)
        direction = np.column_stack([np.sin(angles),-np.cos(angles)])
        radii = np.array([radius(cloth,x,y,z) for x,y in direction])
        valid = radii>0
        if valid.sum()<columns*.8:
            raise ValueError(f'NeDO necesita una superficie continua a {z*100:.1f} cm')
        if not valid.all():
            radii = np.interp(angles,angles[valid],radii[valid],period=2*np.pi)
        grid[i,:,:2] = direction*radii[:,None]
        grid[i,:,2] = z
        # Use the underlying garments and legs. The procedural torso has no
        # separate skin beneath a tee, so leave ease inside this section.
        for j,angle in enumerate(np.arange(columns)*2*np.pi/columns):
            x,y = np.sin(angle),-np.cos(angle)
            dist = max(radius(lower,x,y,z,True), radius(torso,x,y,z,True))
            ease = np.interp(angle,angles,radii,period=2*np.pi)
            if slot=='top' or not dist:
                dist = max(dist,ease*(.90 if z>80*unit else .56))
            body[i,j] = (x*dist,y*dist,z)
    # Extend the collider beyond the free edge. Close its end caps.
    body = np.concatenate([body[:1],body,body[-1:]])
    body[0,:,2] -= .10
    body[-1,:,2] += .04
    body_faces = list(triangles(rows+2,columns,True))
    for j in range(1,columns-1):
        last = (rows+1)*columns
        body_faces.extend([(0,j+1,j),(last,last+j,last+j+1)])
    return (grid.reshape(-1,3),list(triangles(rows,columns,closed)),columns,
            body.reshape(-1,3),body_faces)


def temporary(name, xyz, faces):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(xyz.tolist(),[],faces)
    mesh.update()
    obj = bpy.data.objects.new(name,mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def settle(path, settings, panel):
    sys.path.insert(0,path)
    import nedo_sim
    from nedo_sim.bridge import get_session
    xyz,faces,n,body,body_faces = panel
    scene = bpy.context.scene
    collider = BVHTree.FromPolygons(body,body_faces,all_triangles=True)
    def crossings(points):
        return len(collider.overlap(BVHTree.FromPolygons(points,faces,all_triangles=True)))
    start = crossings(xyz)
    if start:
        raise ValueError(f'NeDO detectó {start} cruces iniciales en la superficie de simulación. Ajusta la prenda primero.')
    nedo_sim.register()
    session = get_session()
    objects = []
    try:
        cloth = temporary('NeDO_panel',xyz,faces)
        objects.append(cloth)
        support = temporary('NeDO_body',body,body_faces)
        objects.append(support)
        support.nedo_obj.role = 'COLLIDER'
        cloth.nedo_obj.role = 'CLOTH'
        cloth.nedo_obj.cloth_preset = settings['fabric'].upper()
        pins = cloth.vertex_groups.new(name='Support')
        pins.add(list(range(len(xyz)-n,len(xyz))),1.,'REPLACE')
        cloth.nedo_obj.pin_group = pins.name
        cloth.nedo_obj.pin_mode = 'HARD'
        opts = scene.nedo_scene
        opts.quality_preset = 'LIVE'
        opts.damping_rate = 8
        opts.enable_self_collision = True
        opts.enable_dat = True
        opts.enable_joint_body_dat = True
        bpy.context.view_layer.update()
        for _ in range(settings['frames']):
            session.step_frame(bpy.context)
        final = coords(cloth.data).astype(float)
        delta = final-xyz
        norms = np.linalg.norm(delta,axis=1)
        if (session.total_steps!=settings['frames'] or not np.isfinite(final).all()
                or norms[-n:].max()>.0001 or not 1e-6<norms.max()<.25):
            raise ValueError('Simulación NeDO inestable, sin movimiento o con anclajes desplazados')
        end = crossings(final)
        if end:
            raise ValueError(f'NeDO dejó {end} cruces en la superficie de simulación')
        return delta,dict(**settings,version='.'.join(map(str,nedo_sim.bl_info['version'])),
                          backend=session.last_backend,panel_vertices=len(xyz),pinned=n,
                          start_crossings=start,end_crossings=end,
                          max_panel_mm=round(float(norms.max()*1000),3))
    finally:
        session.reset(scene,restore_meshes=False)
        for ob in objects:
            mesh = ob.data
            bpy.data.objects.remove(ob,do_unlink=True)
            bpy.data.meshes.remove(mesh)
        nedo_sim.unregister()
        sys.path.remove(path)


def apply_field(objects, xyz, faces, delta):
    """Continuous barycentric transfer keeps trims and UV splits together."""
    tree = BVHTree.FromPolygons(xyz,faces,all_triangles=True)
    peak = 0.
    for obj in objects:
        points = coords(obj.data)
        ids = np.flatnonzero(points[:,2]<xyz[:,2].max())
        if not len(ids):
            continue
        hits = [tree.find_nearest(p) for p in points[ids]]
        indices = np.asarray(faces)[[h[2] for h in hits]]
        a,b,c = xyz[indices].transpose(1,0,2)
        u,v,w = b-a,c-a,np.array([h[0][:] for h in hits])-a
        normal = np.cross(u,v)
        denom = np.sum(normal**2,axis=1)
        s = np.sum(np.cross(w,v)*normal,axis=1)/denom
        t = np.sum(np.cross(u,w)*normal,axis=1)/denom
        shift = np.einsum('ij,ijk->ik',np.column_stack((1-s-t,s,t)),delta[indices])
        # Keep detached details, e.g. long external sleeves, away from the hem field.
        distance = np.array([h[3] for h in hits])
        shift *= np.clip((.065-distance)/.035,0,1)[:,None]
        if not np.isfinite(shift).all():
            raise ValueError('Desplazamiento de tela inválido')
        points[ids] += shift
        peak = max(peak,float(np.linalg.norm(shift,axis=1).max()))
        obj.data.vertices.foreach_set('co',points.ravel())
        obj.data.update()
    if peak<1e-6:
        raise ValueError('No se pudo transferir la caída al modelo')
    return round(1000*peak,3)


def run(parts, unit, settings, path):
    slot = settings['slot']
    main,objects = targets(parts,slot)
    if not main:
        raise ValueError('No se encontró una superficie para '+slot)
    cache = Path('drape.npz')
    reused = cache.exists()
    if reused:
        with np.load(cache,allow_pickle=False) as data:
            xyz,faces,delta = data['xyz'],data['faces'],data['delta']
            report = json.loads(str(data['report']))
    else:
        panel = panels(parts,main,slot,unit)
        xyz,faces = panel[:2]
        delta,report = settle(path,settings,panel)
        np.savez(cache,xyz=xyz,faces=faces,delta=delta,report=json.dumps(report))
    report.update(reused=reused,max_mesh_mm=apply_field(objects,xyz,faces,delta))
    return report


def audit(parts, report, demo, unit):
    """Check the actual skinned mesh after reduction, not just simulation cages."""
    scene = bpy.context.scene
    primary,garment = targets(parts,report['slot'])
    nearby = [(o,s) for o,s,k in parts if o not in garment and
              (s.startswith(('05','06','07','09','10')) or k=='Imported')]
    contacts = {}
    try:
        for frame in ([1,13,25,37,49] if demo else [1]):
            scene.frame_set(frame)
            graph = bpy.context.evaluated_depsgraph_get()
            panels = [BVHTree.FromObject(o,graph) for o in primary]
            hits = contacts[str(frame)] = {}
            for ob,section in nearby:
                tree = BVHTree.FromObject(ob,graph)
                if any(panel.overlap(tree) for panel in panels):
                    name = ob.name.split('/')[1] if ob.name.startswith('EXT/') else section
                    hits[name] = hits.get(name,0)+1
    finally:
        scene.frame_set(1)
    if report['slot']=='coat':
        # The collar and sleeves meet by design. Count actual crossing face
        # pairs separately for the free panel throughout the exported clip.
        lower = [o for o,s,k in parts if s.startswith(('05','07')) and o not in garment]
        per_frame = {}
        try:
            for frame in range(1,50 if demo else 2):
                scene.frame_set(frame)
                graph = bpy.context.evaluated_depsgraph_get()
                layers = [BVHTree.FromObject(o,graph) for o in lower]
                pairs = 0
                for obj in primary:
                    tree = BVHTree.FromObject(obj,graph)
                    polygons = obj.evaluated_get(graph).data.polygons
                    for layer in layers:
                        pairs += sum(polygons[f].center.z < 134*unit for f,_ in tree.overlap(layer))
                per_frame[str(frame)] = int(pairs)
        finally:
            scene.frame_set(1)
        report['coat_motion_crossings'] = per_frame
    report['posed_contacts'] = contacts
    Path('drape.json').write_text(json.dumps(report))


def clear_layers(parts, unit, report):
    """Restore local clearance lost to simplification in the free coat panel."""
    if report['slot']!='coat':
        return
    from mathutils.kdtree import KDTree
    main,garment = targets(parts,'coat')
    inner = surface([o for o,s,k in parts if s.startswith(('05','07')) and o not in garment])
    if inner is None:
        return
    step = .40*unit
    upper = 134*unit
    history = []
    for iteration in range(7):
        locations = []
        count = 0
        for ob in main:
            mesh = ob.data
            hits = surface([ob]).overlap(inner)
            indices = set()
            for f,_ in hits:
                if mesh.polygons[f].center.z < upper:
                    indices.update(mesh.polygons[f].vertices)
                    count += 1
            locations.extend(mesh.vertices[j].co.copy() for j in sorted(indices))
        history.append(count)
        if not locations or iteration==6:
            break
        tree = KDTree(len(locations))
        for i,p in enumerate(locations):
            tree.insert(p,i)
        tree.balance()
        # Share the correction with nearby piping, buttons and pocket seams.
        for ob in garment:
            points = coords(ob.data)
            ids = np.flatnonzero(points[:,2]<upper)
            dist = np.array([tree.find(p)[2] for p in points[ids]])
            weight = np.clip(1-(dist/(6*unit))**2,0,1)**2
            weight *= np.clip((upper-points[ids,2])/(3*unit),0,1)
            xy = points[ids,:2]
            radius = np.maximum(np.linalg.norm(xy,axis=1),1e-6)
            points[ids,:2] += xy*(step*weight/radius)[:,None]
            ob.data.vertices.foreach_set('co',points.ravel())
            ob.data.update()
    report['coat_crossings_before'] = history[0]
    report['coat_crossings_after'] = history[-1]
    report['clearance_passes'] = len(history)-1
