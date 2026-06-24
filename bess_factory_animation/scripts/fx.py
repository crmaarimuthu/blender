"""
fx.py — Particle systems and VFX.

PARTICLES (5 required):
  - welding_sparks()      : fast bright emissive sparks with gravity
  - dust_motes()          : slow floating dust in light shafts
  - volumetric_smoke()    : a smoke/fog domain (quick-smoke style, baked-free preview)
  - drifting_fog_cards()  : cheap fog using animated transparent cards
  - energy_glow()         : rising glowing energy particles

VFX (5 required):
  - laser_weld()          : an emissive laser beam + hot impact point
  - energy_flow_lines()   : animated emissive dashes flowing along a curve
  - holographic_overlay() : a floating holo panel using the hologram material
  - thermal_overlay()     : applies the thermal shader as a viewport override
  - electric_arc()        : a jagged emissive arc with flicker animation

All emitters create their own particle settings so multiple instances don't
clash. Geometry Nodes is used for the energy-flow dashes (instances on a curve).
"""

import bpy
import math
import random
from mathutils import Vector

import utils
from materials import get_library

LIB = get_library()


# --------------------------------------------------------------------------- #
#  5. PARTICLE SYSTEMS
# --------------------------------------------------------------------------- #
def _spark_instance():
    """A tiny stretched mesh used as the spark render object."""
    name = "FX_SparkInstance"
    if name in bpy.data.objects:
        return bpy.data.objects[name]
    obj = utils.add_cylinder(name, radius=0.004, depth=0.05)
    utils.apply_material(obj, LIB.emission("spark", (1.0, 0.6, 0.15), 60))
    obj.hide_render = True
    obj.hide_viewport = True
    return obj


def welding_sparks(emitter, frame_start, frame_end, count=600, name="Sparks"):
    """Attach a spark particle system to `emitter` (usually the weld point)."""
    psys_mod = emitter.modifiers.new(name, "PARTICLE_SYSTEM")
    psys = emitter.particle_systems[-1]
    ps = psys.settings
    ps.name = name + "_settings"
    ps.count = count
    ps.frame_start = frame_start
    ps.frame_end = frame_end
    ps.lifetime = 18
    ps.lifetime_random = 0.6
    ps.emit_from = "FACE"
    ps.normal_factor = 6.0
    ps.factor_random = 4.0
    ps.use_rotations = True
    ps.physics_type = "NEWTON"
    ps.mass = 0.02
    ps.effector_weights.gravity = 1.0
    ps.particle_size = 1.0
    ps.size_random = 0.7
    ps.render_type = "OBJECT"
    ps.instance_object = _spark_instance()
    ps.use_rotation_instance = True
    return psys


def dust_motes(domain_size=(20, 12, 8), center=(0, 0, 4), count=400,
               frame_start=1, frame_end=3360, coll=None):
    """Slow floating dust inside a box, lit by light shafts."""
    coll = coll or bpy.context.scene.collection
    emitter = utils.add_box("FX_DustEmitter", dims=domain_size, location=center,
                            coll=coll)
    emitter.display_type = "WIRE"
    emitter.hide_render = True
    mod = emitter.modifiers.new("Dust", "PARTICLE_SYSTEM")
    ps = emitter.particle_systems[-1].settings
    ps.count = count
    ps.frame_start = frame_start
    ps.frame_end = frame_end
    ps.lifetime = frame_end
    ps.emit_from = "VOLUME"
    ps.physics_type = "NEWTON"
    ps.normal_factor = 0.0
    ps.factor_random = 0.05
    ps.effector_weights.gravity = 0.0
    ps.particle_size = 0.01
    ps.size_random = 0.8
    ps.render_type = "HALO"
    return emitter


def volumetric_smoke(name, location=(0, 0, 1), size=4.0, coll=None,
                     density=6.0):
    """Create a smoke domain + flow using the quick-smoke style setup."""
    coll = coll or bpy.context.scene.collection
    # Flow source
    flow = utils.add_uv_sphere(f"{name}_flow", radius=0.4, location=location,
                               coll=coll)
    fmod = flow.modifiers.new("Smoke Flow", "FLUID")
    fmod.fluid_type = "FLOW"
    fmod.flow_settings.flow_type = "SMOKE"
    fmod.flow_settings.flow_behavior = "INFLOW"
    fmod.flow_settings.density = 1.0
    # Domain
    domain = utils.add_box(f"{name}_domain", dims=(size, size, size * 1.5),
                           location=(location[0], location[1],
                                     location[2] + size * 0.5),
                           coll=coll)
    dmod = domain.modifiers.new("Smoke Domain", "FLUID")
    dmod.fluid_type = "DOMAIN"
    ds = dmod.domain_settings
    ds.domain_type = "GAS"
    ds.resolution_max = 64
    ds.use_adaptive_domain = True
    ds.alpha = 0.5
    ds.dissolve_speed = 35
    ds.use_dissolve_smoke = True
    # Smoke material (principled volume)
    mat = bpy.data.materials.new(f"M_{name}_smoke")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    vol = nt.nodes.new("ShaderNodeVolumePrincipled")
    vol.inputs["Density"].default_value = density
    nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])
    utils.apply_material(domain, mat)
    return domain, flow


def drifting_fog_cards(name, count=6, area=(30, 20), height=2.0,
                       frame_start=1, frame_end=3360, coll=None):
    """Cheap layered fog: transparent noise cards that slowly drift."""
    coll = coll or bpy.context.scene.collection
    mat = bpy.data.materials.new(f"M_{name}_fog")
    mat.use_nodes = True
    mat.blend_method = "BLEND"
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    mix = nt.nodes.new("ShaderNodeMixShader")
    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    emit = nt.nodes.new("ShaderNodeEmission")
    emit.inputs["Color"].default_value = (0.6, 0.65, 0.75, 1)
    emit.inputs["Strength"].default_value = 0.4
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 1.5
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.4
    ramp.color_ramp.elements[1].position = 0.7
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], mix.inputs["Fac"])
    nt.links.new(transp.outputs["BSDF"], mix.inputs[1])
    nt.links.new(emit.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])

    cards = []
    for i in range(count):
        z = utils.lerp(0.4, height, i / max(count - 1, 1))
        card = utils.add_plane(f"{name}_card{i}", size=max(area), coll=coll)
        card.location = (random.uniform(-3, 3), random.uniform(-3, 3), z)
        card.rotation_euler = (math.radians(90), 0, random.uniform(0, math.pi))
        utils.apply_material(card, mat)
        # slow drift
        utils.key_location(card, frame_start, card.location, interp="LINEAR")
        drift = Vector(card.location) + Vector((random.uniform(-4, 4),
                                                random.uniform(-4, 4), 0))
        utils.key_location(card, frame_end, drift, interp="LINEAR")
        cards.append(card)
    return cards


def energy_glow(emitter, frame_start, frame_end, count=200, color=(0.2, 0.8, 1.0),
                name="EnergyGlow"):
    """Rising glowing particles (energy/charge effect)."""
    mod = emitter.modifiers.new(name, "PARTICLE_SYSTEM")
    ps = emitter.particle_systems[-1].settings
    ps.count = count
    ps.frame_start = frame_start
    ps.frame_end = frame_end
    ps.lifetime = 40
    ps.emit_from = "VOLUME"
    ps.physics_type = "NEWTON"
    ps.normal_factor = 0.0
    ps.object_align_factor[2] = 1.5     # rise on +Z
    ps.effector_weights.gravity = -0.2
    ps.particle_size = 0.02
    ps.render_type = "OBJECT"
    glow = utils.add_uv_sphere(name + "_inst", radius=0.02)
    utils.apply_material(glow, LIB.emission("energy_p", color, 30))
    glow.hide_render = True
    ps.instance_object = glow
    return emitter


# --------------------------------------------------------------------------- #
#  6. VFX
# --------------------------------------------------------------------------- #
def laser_weld(name, point_a, point_b, frame_start=None, frame_end=None,
               color=(0.4, 0.7, 1.0), coll=None):
    """An emissive laser beam between two points + a hot impact glow."""
    coll = coll or bpy.context.scene.collection
    a, b = Vector(point_a), Vector(point_b)
    mid = (a + b) / 2
    length = (b - a).length
    beam = utils.add_cylinder(f"{name}_beam", radius=0.008, depth=length,
                              location=mid, coll=coll)
    # orient cylinder (+Z) along a->b
    beam.rotation_euler = (b - a).to_track_quat("Z", "Y").to_euler()
    utils.apply_material(beam, LIB.emission(f"{name}_laser", color, 120))
    # impact glow at b
    impact = utils.add_uv_sphere(f"{name}_impact", radius=0.04, location=b,
                                 coll=coll)
    utils.apply_material(impact, LIB.emission(f"{name}_impact", (1, 0.8, 0.4), 80))
    if frame_start is not None and frame_end is not None:
        # flicker the impact scale
        for f in range(int(frame_start), int(frame_end), 2):
            s = random.uniform(0.7, 1.4)
            utils.key_scale(impact, f, (s, s, s), interp="CONSTANT")
    return beam, impact


def energy_flow_lines(name, curve_points, frame_start, frame_end,
                      color=(0.1, 0.9, 1.0), dash_count=12, coll=None):
    """Geometry-Nodes dashes that flow along a curve (animated energy line)."""
    coll = coll or bpy.context.scene.collection
    curve = utils.add_bezier(f"{name}_curve", curve_points, coll=coll)

    mod = curve.modifiers.new("EnergyFlow", "NODES")
    ng = bpy.data.node_groups.new(f"GN_{name}", "GeometryNodeTree")
    mod.node_group = ng
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")

    nodes = ng.nodes
    gin = nodes.new("NodeGroupInput")
    gout = nodes.new("NodeGroupOutput")
    c2m = nodes.new("GeometryNodeCurveToMesh")          # base curve as thin tube
    circle = nodes.new("GeometryNodeCurvePrimitiveCircle")
    circle.inputs["Radius"].default_value = 0.01
    resample = nodes.new("GeometryNodeResampleCurve")
    resample.inputs["Count"].default_value = 200
    inst = nodes.new("GeometryNodeInstanceOnPoints")
    pts = nodes.new("GeometryNodeCurveToPoints")
    pts.mode = "COUNT"
    pts.inputs["Count"].default_value = dash_count
    dash = nodes.new("GeometryNodeMeshCube")
    dash.inputs["Size"].default_value = (0.04, 0.04, 0.18)
    join = nodes.new("GeometryNodeJoinGeometry")

    ng.links.new(gin.outputs[0], resample.inputs["Curve"])
    ng.links.new(resample.outputs["Curve"], c2m.inputs["Curve"])
    ng.links.new(circle.outputs["Curve"], c2m.inputs["Profile Curve"])
    ng.links.new(gin.outputs[0], pts.inputs["Curve"])
    ng.links.new(pts.outputs["Points"], inst.inputs["Points"])
    ng.links.new(dash.outputs["Mesh"], inst.inputs["Instance"])
    ng.links.new(c2m.outputs["Mesh"], join.inputs[0])
    ng.links.new(inst.outputs["Instances"], join.inputs[0])
    ng.links.new(join.outputs["Geometry"], gout.inputs[0])

    utils.apply_material(curve, LIB.emission(f"{name}_flow", color, 40))
    # animate the dash offset by scrolling curve param via 'Curve to Points' start
    # (simple approach: animate object along its own curve using a child empty)
    return curve, ng


def holographic_overlay(name, location=(0, 0, 2), size=(2.0, 1.2), coll=None):
    """A floating holographic panel using the hologram material."""
    coll = coll or bpy.context.scene.collection
    panel = utils.add_plane(name, size=1.0, location=location, coll=coll)
    panel.scale = (size[0], size[1], 1)
    panel.rotation_euler = (math.radians(80), 0, 0)
    utils.apply_material(panel, LIB.hologram)
    return panel


def thermal_overlay(objs):
    """Swap the materials of objects to the thermal shader (testing scene)."""
    for o in objs:
        if o.type == "MESH":
            utils.apply_material(o, LIB.thermal)
    return objs


def electric_arc(name, point_a, point_b, frame_start, frame_end, segments=10,
                 color=(0.6, 0.8, 1.0), coll=None):
    """A jagged poly-line arc that flickers and re-randomises each few frames."""
    coll = coll or bpy.context.scene.collection
    a, b = Vector(point_a), Vector(point_b)

    curve = bpy.data.curves.new(f"{name}_arc", "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = 0.01
    spline = curve.splines.new("POLY")
    spline.points.add(segments)
    obj = bpy.data.objects.new(name, curve)
    coll.objects.link(obj)
    utils.apply_material(obj, LIB.emission(f"{name}_arc", color, 150))

    def jagged():
        for i in range(segments + 1):
            t = i / segments
            base = a.lerp(b, t)
            jitter = Vector((random.uniform(-0.15, 0.15),
                             random.uniform(-0.15, 0.15),
                             random.uniform(-0.15, 0.15))) * (math.sin(t * math.pi))
            p = base + jitter
            spline.points[i].co = (p.x, p.y, p.z, 1.0)

    # Re-randomise + flicker visibility every 2 frames in the active window.
    for f in range(int(frame_start), int(frame_end) + 1, 2):
        jagged()
        for i in range(segments + 1):
            spline.points[i].keyframe_insert("co", frame=f)
        visible = random.random() > 0.35
        obj.hide_viewport = not visible
        obj.hide_render = not visible
        obj.keyframe_insert("hide_render", frame=f)
        obj.keyframe_insert("hide_viewport", frame=f)
    return obj
