"""
lighting.py — Lighting & world/atmosphere system.

Provides:
  - HDRI loader (falls back to a procedural sky/gradient if no EXR is present)
  - Sun / key light setup with colour-temperature control
  - Volumetric world fog (god-rays) with per-scene density
  - Factory area / strip lights
  - Bloom note: in Cycles & EEVEE-Next bloom is done in the compositor (see
    compositor.py). `enable_eevee_bloom()` handles legacy EEVEE (<=4.1).

Usage:
    import lighting
    lighting.setup_world_hdri("kloppenheim_06_4k.exr", strength=1.0)
    lighting.add_sun("KeySun", elevation=8, azimuth=120, energy=4, kelvin=4500)
    lighting.add_volumetric_fog(density=0.02)
"""

import bpy
import os
import math
from mathutils import Vector

from config import PATHS


# --------------------------------------------------------------------------- #
#  Colour temperature -> linear RGB (approx, normalised)
# --------------------------------------------------------------------------- #
def kelvin_to_rgb(kelvin):
    """Approximate blackbody colour. Good enough for light tinting."""
    t = kelvin / 100.0
    if t <= 66:
        r = 255
        g = 99.47 * math.log(t) - 161.12 if t > 0 else 0
        b = 0 if t <= 19 else 138.52 * math.log(t - 10) - 305.04
    else:
        r = 329.7 * ((t - 60) ** -0.1332)
        g = 288.12 * ((t - 60) ** -0.0755)
        b = 255
    clamp = lambda v: max(0.0, min(255.0, v)) / 255.0
    # convert sRGB-ish to linear
    srgb = [clamp(r), clamp(g), clamp(b)]
    return tuple((c / 12.92) if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
                 for c in srgb)


# --------------------------------------------------------------------------- #
#  World / HDRI
# --------------------------------------------------------------------------- #
def _get_world():
    scene = bpy.context.scene
    if scene.world is None:
        scene.world = bpy.data.worlds.new("BESS_World")
    scene.world.use_nodes = True
    return scene.world


def setup_world_hdri(hdri_filename=None, strength=1.0, rotation_deg=0.0,
                     fallback_zenith=(0.04, 0.06, 0.12),
                     fallback_horizon=(0.5, 0.45, 0.4)):
    """Load an HDRI from assets/hdris. If missing, build a procedural sky."""
    world = _get_world()
    nt = world.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = strength
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    hdri_path = os.path.join(PATHS.hdris, hdri_filename) if hdri_filename else None
    if hdri_path and os.path.isfile(hdri_path):
        env = nt.nodes.new("ShaderNodeTexEnvironment")
        env.image = bpy.data.images.load(hdri_path, check_existing=True)
        mapping = nt.nodes.new("ShaderNodeMapping")
        mapping.inputs["Rotation"].default_value[2] = math.radians(rotation_deg)
        texco = nt.nodes.new("ShaderNodeTexCoord")
        nt.links.new(texco.outputs["Generated"], mapping.inputs["Vector"])
        nt.links.new(mapping.outputs["Vector"], env.inputs["Vector"])
        nt.links.new(env.outputs["Color"], bg.inputs["Color"])
        print(f"[lighting] HDRI loaded: {hdri_filename}")
    else:
        # Procedural sky gradient (sky texture + gradient mix).
        sky = nt.nodes.new("ShaderNodeTexSky")
        try:
            sky.sky_type = "NISHITA"
            sky.sun_elevation = math.radians(7)
            sky.sun_rotation = math.radians(rotation_deg)
            sky.altitude = 200
            sky.air_density = 1.6
            sky.dust_density = 4.0
            nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
        except Exception:
            grad = nt.nodes.new("ShaderNodeValToRGB")
            grad.color_ramp.elements[0].color = (*fallback_horizon, 1)
            grad.color_ramp.elements[1].color = (*fallback_zenith, 1)
            texco = nt.nodes.new("ShaderNodeTexCoord")
            sep = nt.nodes.new("ShaderNodeSeparateXYZ")
            nt.links.new(texco.outputs["Generated"], sep.inputs["Vector"])
            nt.links.new(sep.outputs["Z"], grad.inputs["Fac"])
            nt.links.new(grad.outputs["Color"], bg.inputs["Color"])
        print("[lighting] No HDRI found — using procedural sky.")
    return world


def add_volumetric_fog(density=0.02, color=(0.55, 0.6, 0.7), anisotropy=0.3):
    """Add a Principled Volume to the world for global god-ray fog."""
    world = _get_world()
    nt = world.node_tree
    out = next((n for n in nt.nodes if n.type == "OUTPUT_WORLD"), None)
    if out is None:
        out = nt.nodes.new("ShaderNodeOutputWorld")
    vol = nt.nodes.new("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = (*color, 1)
    vol.inputs["Density"].default_value = density
    if "Anisotropy" in vol.inputs:
        vol.inputs["Anisotropy"].default_value = anisotropy
    nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])
    return vol


# --------------------------------------------------------------------------- #
#  Sun & lamps
# --------------------------------------------------------------------------- #
def add_sun(name="KeySun", elevation=10.0, azimuth=120.0, energy=4.0,
            kelvin=5200, angle_deg=1.5, coll=None):
    """Add a sun lamp positioned by elevation/azimuth angles."""
    light_data = bpy.data.lights.new(name, type="SUN")
    light_data.energy = energy
    light_data.angle = math.radians(angle_deg)     # soft shadows
    light_data.color = kelvin_to_rgb(kelvin)
    obj = bpy.data.objects.new(name, light_data)
    (coll or bpy.context.scene.collection).objects.link(obj)
    # Aim the sun: rotate so -Z points along the sun direction.
    el = math.radians(elevation)
    az = math.radians(azimuth)
    obj.rotation_euler = (math.radians(90) - el, 0, az)
    return obj


def add_area_light(name, location, size=4.0, energy=300.0, kelvin=5000,
                   rotation_deg=(0, 0, 0), shape="RECTANGLE",
                   size_y=None, coll=None):
    light_data = bpy.data.lights.new(name, type="AREA")
    light_data.shape = shape
    light_data.size = size
    if size_y is not None and shape in ("RECTANGLE", "ELLIPSE"):
        light_data.size_y = size_y
    light_data.energy = energy
    light_data.color = kelvin_to_rgb(kelvin)
    obj = bpy.data.objects.new(name, light_data)
    obj.location = location
    obj.rotation_euler = tuple(math.radians(a) for a in rotation_deg)
    (coll or bpy.context.scene.collection).objects.link(obj)
    return obj


def add_spot(name, location, target=(0, 0, 0), energy=2000, kelvin=5600,
             spot_size_deg=45, blend=0.2, coll=None):
    light_data = bpy.data.lights.new(name, type="SPOT")
    light_data.energy = energy
    light_data.color = kelvin_to_rgb(kelvin)
    light_data.spot_size = math.radians(spot_size_deg)
    light_data.spot_blend = blend
    obj = bpy.data.objects.new(name, light_data)
    obj.location = location
    (coll or bpy.context.scene.collection).objects.link(obj)
    _aim(obj, target)
    return obj


def factory_ceiling_grid(coll, area_min=(-20, -12), area_max=(20, 12),
                         spacing=8.0, height=9.0, energy=400, kelvin=5000):
    """Lay out a regular grid of ceiling area lights for a warehouse/factory."""
    lights = []
    x = area_min[0]
    i = 0
    while x <= area_max[0]:
        y = area_min[1]
        while y <= area_max[1]:
            lights.append(add_area_light(
                f"Ceil_{i}", (x, y, height), size=3.0, size_y=1.0,
                energy=energy, kelvin=kelvin, rotation_deg=(0, 0, 0),
                coll=coll))
            i += 1
            y += spacing
        x += spacing
    return lights


# --------------------------------------------------------------------------- #
#  Bloom (legacy EEVEE only — otherwise compositor glare handles it)
# --------------------------------------------------------------------------- #
def enable_eevee_bloom(intensity=0.05, threshold=1.0, radius=6.5):
    scene = bpy.context.scene
    eevee = getattr(scene, "eevee", None)
    if eevee and hasattr(eevee, "use_bloom"):
        eevee.use_bloom = True
        eevee.bloom_intensity = intensity
        eevee.bloom_threshold = threshold
        eevee.bloom_radius = radius
        return True
    # EEVEE-Next / Cycles: bloom is a compositor pass.
    print("[lighting] Bloom handled by compositor (no legacy EEVEE bloom).")
    return False


# --------------------------------------------------------------------------- #
#  helpers
# --------------------------------------------------------------------------- #
def _aim(obj, target):
    direction = Vector(target) - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
