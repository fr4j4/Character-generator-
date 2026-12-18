"""Pick the render device and the denoiser that runs on it."""


def setup(sc):
    """GPU when Blender finds one, else CPU. OptiX denoises on an OptiX device;
    elsewhere OIDN with the fast prefilter, since the accurate one runs on the CPU
    and can take longer than the render itself."""
    import bpy
    kind_used = None
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        for kind in ('OPTIX', 'CUDA', 'HIP', 'METAL', 'ONEAPI'):
            try:
                prefs.compute_device_type = kind
            except TypeError:
                continue
            prefs.get_devices()
            if any(d.type == kind for d in prefs.devices):
                for d in prefs.devices:
                    d.use = d.type == kind
                sc.cycles.device = 'GPU'
                kind_used = kind
                break
    except Exception:
        kind_used = None
    sc.cycles.use_denoising = True
    try:
        if kind_used == 'OPTIX':
            sc.cycles.denoiser = 'OPTIX'
        else:
            sc.cycles.denoiser = 'OPENIMAGEDENOISE'
            sc.cycles.denoising_prefilter = 'FAST'
    except TypeError:
        # Some CPU-only Blender builds have no compiled denoiser.
        sc.cycles.use_denoising = False
    return kind_used or 'CPU'
