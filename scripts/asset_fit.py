"""Fit clean copies of mesh data in Blender. Source skeletons are never exported."""
import json
from pathlib import Path
import bpy
import numpy as np
from mathutils import Euler
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree


def coords(mesh):
    a = np.empty(len(mesh.vertices)*3, np.float32)
    mesh.vertices.foreach_get('co',a)
    return a.reshape(-1,3)


def meshes(job):
    if 'geometry' in job:
        for name in job['geometry']:
            with np.load(name,allow_pickle=False) as data:
                mesh = bpy.data.meshes.new(job['slot'])
                mesh.from_pydata(data['v'].tolist(),[],data['f'].tolist())
                uv = data['uv']
                if len(uv):
                    indices = np.empty(len(mesh.loops),np.int32)
                    mesh.loops.foreach_get('vertex_index',indices)
                    mesh.uv_layers.new().data.foreach_set('uv',uv[indices].ravel())
                mesh.update()
                yield mesh
        return
    path = job['file']
    ext = Path(path).suffix.lower()
    before = set(bpy.data.objects)
    actions = set(bpy.data.actions)
    scene = bpy.context.scene
    timing = (scene.frame_start,scene.frame_end,scene.render.fps,scene.frame_current)
    try:
        if ext == '.blend':
            with bpy.data.libraries.load(path,link=False) as (src,dst):
                dst.objects = [n for n in src.objects if 'mesh' not in job or n==job['mesh']]
            for ob in dst.objects:
                if ob:
                    scene.collection.objects.link(ob)
        elif ext == '.glb':
            bpy.ops.import_scene.gltf(filepath=path,import_pack_images=True)
        elif ext == '.fbx':
            bpy.ops.import_scene.fbx(filepath=path,use_anim=False,use_image_search=False)
        elif ext == '.obj':
            bpy.ops.wm.obj_import(filepath=path)
        bpy.context.view_layer.update()
        for ob in sorted(set(bpy.data.objects)-before,key=lambda o:o.name):
            if ob.type!='MESH' or ('mesh' in job and ob.name!=job['mesh']):
                continue
            mesh = ob.data.copy()
            mesh.animation_data_clear()
            if ob.vertex_groups:
                # Mesh copies can retain deform indices even without group names.
                import bmesh
                bm = bmesh.new()
                bm.from_mesh(mesh)
                layer = bm.verts.layers.deform.active
                if layer is not None:
                    bm.verts.layers.deform.remove(layer)
                bm.to_mesh(mesh)
                bm.free()
            mesh.transform(ob.matrix_world)
            if ob.matrix_world.determinant()<0:
                mesh.flip_normals()
            yield mesh
    finally:
        for ob in set(bpy.data.objects)-before:
            bpy.data.objects.remove(ob,do_unlink=True)
        for action in set(bpy.data.actions)-actions:
            bpy.data.actions.remove(action,do_unlink=True)
        scene.frame_start,scene.frame_end,scene.render.fps,frame = timing
        scene.frame_set(frame)


def material(job, make):
    mat = make('EXT '+job['slot'],job.get('color','777777'),.65,0,0)
    if 'map' in job:
        nodes = mat.node_tree.nodes
        tex = nodes.new('ShaderNodeTexImage')
        tex.image = bpy.data.images.load(str(Path(job['map']).absolute()))
        tex.image.pack()
        tex.location=(-370,0)
        for target,output in [('Base Color','Color'),('Alpha','Alpha')]:
            if output=='Color' or job['alpha']:
                mat.node_tree.links.new(tex.outputs[output],nodes['Principled BSDF'].inputs[target])
    return mat


def place(slot, xyz, get, unit):
    # Work in metres. Derive the envelope from this specific body's rest mesh.
    head = get('01','Piel')
    trunk = get('05')
    lo,hi = trunk.min(0),trunk.max(0)
    h0,h1 = head.min(0),head.max(0)
    hw,hd,hh = h1-h0
    mid = (h1+h0)*.5
    if slot in ('hair','hat','glasses'):
        if slot=='glasses':
            center = mid + [0,-hd*.29,hh*.01]
            size = [hw*.91,hd*.49,hh*.197]
        else:
            hair = slot=='hair'
            width = hw*(1.09 if hair else 1.12)
            height = np.clip(np.ptp(xyz[:,2])/max(np.ptp(xyz[:,0]),1e-7),.3,2.6)*width
            center = mid+[0,hd*(.05 if hair else -.035),hh*.56-height/2]
            size = [width,hd*(1.04 if hair else 1.13),height]
        return np.array(center),np.array(size)
    if slot=='backpack':
        w,d,h = hi-lo
        return np.array([0,hi[1]+.09*h,lo[2]+.55*h]), np.array([.8*w,.33*h,.73*h])
    if slot=='vest':
        lo[2] += .09*(hi[2]-lo[2])
        lo[:2] -= 1.1*unit
        hi += np.array([1.1,1.1,.65])*unit
    elif slot=='coat':
        ref = np.concatenate([get('06'),get('09')])
        lo,hi = ref.min(0),ref.max(0)
    elif slot in ('top','dress'):
        sleeve = get('09','Algodón')
        lo[:2] = np.minimum(lo,sleeve.min(0))[:2]
        hi[:2] = np.maximum(hi,sleeve.max(0))[:2]
        if slot=='dress':
            skirt = get('07 Falda')
            lo,hi = np.minimum(lo,skirt.min(0)),np.maximum(hi,skirt.max(0))

    else:
        ref = get({'pants':'07','skirt':'07 Falda','shoes':'08'}[slot])
        lo,hi = ref.min(0),ref.max(0)
        lo[:2] -= .5*unit
        hi[:2] += .5*unit
    return (lo+hi)*.5,hi-lo


def conform(points, shell, unit):
    """Push a vest outside the underlying tee along horizontal rays."""
    bvh = BVHTree.FromPolygons(*shell)
    for p in points:
        r = np.linalg.norm(p[:2])
        if r < unit:
            continue
        direction = p[:2]/r
        origin = (*(.6*direction),p[2])
        hit = bvh.ray_cast(origin,(*(-direction),0),.6)[0]
        if hit is not None:
            p[:2] = direction*max(r,np.hypot(hit.x,hit.y)+1.05*unit)


def attach(parts, root, scale, make):
    jobs = json.loads(Path('jobs.json').read_text())
    reports = {}
    native = list(parts)
    def get(section, key=None):
        return np.concatenate([coords(o.data) for o,s,k in native
                               if s.startswith(section) and (key is None or k==key)])
    remove = set()
    for job in jobs:
        slot = job['slot']
        group = list(meshes(job))
        if not group or any(not m.polygons for m in group):
            raise ValueError('Sin geometría para '+slot+'. Revisar mesh.')
        if sum(len(m.vertices) for m in group)>600000 or len(group)>128:
            raise ValueError('Seleccionar menos mallas para '+slot)
        rot = np.array(Euler(np.deg2rad(job.get('rotate',[0,0,0])),'XYZ').to_matrix())
        xyz = np.concatenate([coords(m) for m in group])@rot.T
        extent = np.ptp(xyz,axis=0)
        if not np.isfinite(xyz).all() or (extent>1e-7).sum()<2:
            raise ValueError('Dimensiones inválidas en '+slot)
        center,size = place(slot,xyz,get,scale[2])
        points = (xyz-xyz.min(0)-extent/2)/np.maximum(extent,1e-7)*size+center
        if slot=='vest':
            mesh = next(o.data for o,s,k in native if s.startswith('05') and k=='Algodón')
            conform(points,(coords(mesh),[p.vertices[:] for p in mesh.polygons]),scale[2])
        points = center+(points-center)*job.get('scale',[1]*3)+np.array(job.get('offset_cm',[0]*3))*.01
        if slot in ('top','dress','coat'):
            prefix = '06' if slot=='coat' else '05'
            remove.update(o for o,s,k in native if s.startswith(prefix) or
                          (s.startswith('09') and k!='Piel'))
        if slot in ('skirt','dress','shoes','pants'):
            section = {'skirt':'07 Falda','dress':'07 Falda','pants':'07','shoes':'08'}[slot]
            remove.update(o for o,s,k in native if s.startswith(section))
        bind = {'hair':'03','hat':'03','glasses':'01','backpack':'ACC/external/UpperChest/body',
                'vest':'05','top':'05','skirt':'07 Falda','dress':'06 Abrigo','coat':'06 Abrigo',
                'shoes':'08','pants':'07 Pierna'}[slot]
        mat = material(job,make)
        start = 0
        for i,m in enumerate(group):
            stop = start+len(m.vertices)
            m.vertices.foreach_set('co',points[start:stop].astype(np.float32).ravel())
            start = stop
            m.update()
            ob = bpy.data.objects.new(f'EXT/{slot}/{i}',m)
            root.objects.link(ob)
            if m.shape_keys:
                ob.shape_key_clear()
            if 'map' in job and not m.uv_layers:
                raise ValueError('La textura requiere UV en '+slot)
            if 'map' in job or 'color' in job or not m.materials:
                m.materials.clear()
                m.materials.append(mat)
            else:
                for j,orig in enumerate(m.materials):
                    if not orig:
                        m.materials[j]=mat
                    elif orig.use_nodes:
                        for node in orig.node_tree.nodes:
                            if node.type=='TEX_IMAGE' and node.image and not node.image.packed_file:
                                node.image.pack()
            parts.append((ob,bind,'Imported'))
        reports[slot] = {k:v for k,v in job.items() if k not in ('map','geometry','file','texture')}
        reports[slot]['filename']=Path(job['file']).name
    refs = []
    if reports.keys() & {'top','coat','dress'}:
        refs = [(s,coords(o.data)/scale) for o,s,k in native
                if s[:2] in ('05','06','09','10') and k in ('Piel','Algodón','Sarga verde petróleo')]
    parts[:] = [(o,s,k) for o,s,k in parts if o not in remove]
    for ob in remove:
        bpy.data.objects.remove(ob,do_unlink=True)
    return reports,refs


def transfer(parts, scale, bones, refs):
    """Reuse the generator's weight functions on each side and sleeve."""
    import rig
    result = {}
    for obj,section,key in parts:
        if key!='Imported':
            continue
        slot = obj.name.split('/')[1]
        if slot not in ('pants','top','coat','dress'):
            continue
        pts = coords(obj.data)/scale
        regions = np.full(len(pts),section,dtype='U32')
        if slot=='pants':
            regions[pts[:,0]>0]='07 Pierna L'
            regions[pts[:,0]<=0]='07 Pierna R'
        else:
            tree = KDTree(sum(len(v) for _,v in refs))
            for i,(_,cloud) in enumerate(refs):
                for v in cloud:
                    tree.insert(v,i)
            tree.balance()
            for i,p in enumerate(pts):
                s = refs[tree.find(p)[1]][0]
                if s.startswith(('09','10')) and abs(p[0])>16 and p[2]>86:
                    regions[i]=s if s.startswith('09') else '09 Mangas '+s[-1]
        groups = {}
        for s in np.unique(regions):
            mask = regions==s
            for bone,w in rig.weights(s,pts[mask],bones).items():
                groups.setdefault(bone,np.zeros(len(pts)))[mask]=w
        result[obj]=groups
    return result


def inspect_fit(parts,reports,demo):
    """Flag intersecting surfaces, including expected contacts. No cloth simulation."""
    scene = bpy.context.scene
    for frame in ([1,13,25,37,49] if demo else [1]):
        scene.frame_set(frame)
        graph = bpy.context.evaluated_depsgraph_get()
        trees = {}
        def tree(o):
            if o not in trees:
                trees[o]=BVHTree.FromObject(o,graph)
            return trees[o]
        for ob,_,key in parts:
            if key!='Imported':
                continue
            slot = ob.name.split('/')[1]
            hits = reports[slot].setdefault('contacts',{}).setdefault(str(frame),{})
            for other,s,k in parts:
                if other==ob or other.name.startswith('EXT/'+slot+'/'):
                    continue
                if tree(ob).overlap(tree(other)):
                    name = other.name.split('/')[1] if k=='Imported' else s
                    hits[name]=hits.get(name,0)+1
    scene.frame_set(1)
    Path('fit.json').write_text(json.dumps(reports))
