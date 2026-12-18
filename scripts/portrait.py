"""Rest-space complexion and hair detail. No per-frame noise or extra geometry."""
import numpy as np

HAIR = {'Cabello', 'Mechones', 'Castaño', 'Puntas', 'Barba', 'Vello fino'}
LIPS = {'Labio', 'Bermellón'}
EYES = {'Avellana', 'Limbo', 'Miel', 'Esclerótica'}


def points(mesh):
    xyz = np.empty(len(mesh.vertices)*3, np.float32)
    mesh.vertices.foreach_get('co', xyz)
    return xyz.reshape(-1, 3)


def pigment(material, co, base, eye, mouth, seed):
    """Local coordinates in units of half the interocular distance. +Z up, -Y forward."""
    x, y, z = ((co-eye)/eye[0]).T
    x = x+1
    a = np.abs(x)
    mz = (mouth-eye[2])/eye[0]
    rgb = np.broadcast_to(np.array(base[:3], float), co.shape).copy()

    def tint(mask, delta):
        rgb[:] *= 1 + mask[:, None]*np.array(delta)

    def spot(cx, cz, width, height):
        return np.exp(-((a-cx)/width)**2-((z-cz)/height)**2)*np.clip(1.5-y, 0, 1)

    # Low amplitude, repeatable variation attached to vertices. No frame-based seed.
    grain = np.random.default_rng(seed).standard_normal(len(x))
    if material == 'Piel':
        tint(spot(1.27, -.76, .65, .54), (.13, -.22, -.14))
        tint(spot(.07, -.98, .49, .45), (.055, -.15, -.12))
        tint(spot(1., -.24, .58, .18), (-.14, -.19, -.09))
        tint(spot(1., .15, .63, .31), (-.16, -.26, -.2))
        tint(spot(.76, mz, .22, .18), (-.12, -.21, -.16))
        tint(spot(.0, 1., .8, .64), (.055, .07, .035))
        tint(spot(2.35, -.45, .44, .86), (.12, -.22, -.12))
        tint(grain, (.024, .033, .033))
    elif material in LIPS:
        tint(np.clip(a/.86, 0, 1)**3, (-.23, -.16, -.12))
        tint(np.exp(-((z-mz)/.079)**2), (-.18, -.26, -.19))
        tint(grain, (.043, .038, .035))
    elif material == 'Esclerótica':
        tint(np.clip((np.abs(a-1)-.18)*3.6, 0, 1), (-.13, -.35, -.31))
        tint(np.clip(z*5+.38, 0, 1), (-.32, -.32, -.26))
    elif material in EYES:
        theta = np.arctan2(z, a-1)
        tint(np.sin(theta*29+seed)+.5*np.sin(theta*53), (.17, .19, .14))
        tint(np.clip(-z*5, -1, 1), (.25, .29, .26))
        if material == 'Miel':
            rgb *= .58
    elif material in HAIR:
        tint(grain, (.16, .16, .15))
        tint(np.clip((z-.2)*.36, -.4, 1), (.24, .22, .18))
    return np.clip(rgb, 0, 1)


def paint(parts, seed, natural=False):
    """Use COLOR_0 as the base color in both glTF and Cycles. Leave other body parts alone."""
    if natural:
        import dermis
        images = dermis.load()
    face = {k: ob for ob, s, k in parts if s == '01 Rostro'}
    iris = points(face['Avellana'].data)
    right = iris[iris[:, 0] > 0]
    eye = .5*(right.min(0)+right.max(0))
    mouth = np.median(points(face['Labio'].data)[:, 2])
    for ob, section, key in parts:
        if section[:2] not in ('01', '02', '03') or key not in HAIR | LIPS | EYES | {'Piel'}:
            continue
        mesh = ob.data
        mat = mesh.materials[0].copy()
        mat.name = ob.name
        mesh.materials[0] = mat
        tree = mat.node_tree
        bs = tree.nodes.get('Principled BSDF')
        base = bs.inputs['Base Color']
        rgb = pigment(key, points(mesh), base.default_value, eye, mouth, seed)
        if natural and key in EYES:
            z = (points(mesh)[:, 2]-eye[2])/eye[0]
            # Upper eyelid occlusion and a lighter crescent at the foot of the iris.
            shade = np.clip((z+.027)/.185, 0, 1)
            rgb *= (1-.52*shade)[:,None]
        attr = mesh.color_attributes.new(name='Tono', type='FLOAT_COLOR', domain='POINT')
        rgba = np.ones((len(rgb), 4), np.float32)
        rgba[:, :3] = rgb
        attr.data.foreach_set('color', rgba.ravel())
        color = tree.nodes.new('ShaderNodeVertexColor')
        color.layer_name = attr.name
        color.location = (-500, 410)
        tree.links.new(color.outputs['Color'], base)
        if key == 'Piel':
            bs.inputs['Roughness'].default_value = .47
            bs.inputs['Specular IOR Level'].default_value = .31
            bs.inputs['Subsurface Weight'].default_value = .18
            bs.inputs['Subsurface Scale'].default_value = .0015
        elif key in HAIR:
            bs.inputs['Roughness'].default_value = .59
            bs.inputs['Specular IOR Level'].default_value = .24
        elif key in LIPS:
            bs.inputs['Roughness'].default_value = .39
        elif key in EYES:
            bs.inputs['Roughness'].default_value = .21
        if natural and key in LIPS | {'Piel'}:
            dermis.apply(mesh, tree, bs, points(mesh), eye, images, key in LIPS)
        if natural and key in EYES:
            bs.inputs['Coat Weight'].default_value = .44
            bs.inputs['Coat Roughness'].default_value = .078
            bs.inputs['Coat IOR'].default_value = 1.38


def fibers(parts):
    """Fine grooves in the editable Blender material. Generated space follows the rest mesh."""
    for ob, section, key in parts:
        if section[:2] not in ('02', '03') or key not in HAIR:
            continue
        tree = ob.data.materials[0].node_tree
        bs = tree.nodes.get('Principled BSDF')
        uv = tree.nodes.new('ShaderNodeTexCoord')
        uv.location = (-1260, 800)
        stretch = tree.nodes.new('ShaderNodeVectorMath')
        stretch.operation = 'MULTIPLY'
        stretch.inputs[1].default_value = (95, 78, 9) if section[:2] == '03' else (70, 60, 16)
        stretch.location = (-1030, 800)
        noise = tree.nodes.new('ShaderNodeTexNoise')
        noise.location = (-800, 800)
        noise.inputs['Scale'].default_value = 2.4
        noise.inputs['Detail'].default_value = 2
        tree.links.new(uv.outputs['Generated'], stretch.inputs[0])
        tree.links.new(stretch.outputs[0], noise.inputs['Vector'])
        mix = tree.nodes.new('ShaderNodeMixRGB')
        mix.location = (-240, 530)
        mix.blend_type = 'MULTIPLY'
        mix.inputs[0].default_value = .86
        tree.links.new(bs.inputs['Base Color'].links[0].from_socket, mix.inputs[1])
        tree.links.new(noise.outputs['Fac'], mix.inputs[2])
        tree.links.new(mix.outputs[0], bs.inputs['Base Color'])
        bump = tree.nodes.get('Bump')
        if bump:
            bump.inputs['Strength'].default_value = .35
            tree.links.new(noise.outputs['Fac'], bump.inputs['Height'])


def place_camera(camera, target, angle, span, front):
    """Frame the face at eye depth, leaving enough depth of field for both eyes."""
    import math
    from mathutils import Vector
    lens = camera.data
    lens.type = 'PERSP'
    lens.lens = 78
    lens.sensor_width = 36
    lens.dof.use_dof = True
    lens.dof.aperture_fstop = 7.1
    lens.dof.aperture_blades = 9
    distance = span*lens.lens/lens.sensor_width
    a = math.radians(angle)
    axis = Vector((math.sin(a), -math.cos(a), .055)).normalized()
    camera.location = target+axis*(distance+front*math.cos(a))
    camera.rotation_euler = (-axis).to_track_quat('-Z', 'Y').to_euler()
    lens.dof.focus_distance = distance
