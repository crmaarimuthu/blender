"""
scene_07.py — HIGH-VOLTAGE TESTING (78-96 s)

Dark HV validation lab: oscilloscope traces glow, an arc flash snaps between
electrodes, a thermal-camera overlay sweeps across a pack, engineers in PPE.
Handheld camera roaming the bay.
"""

import math
import bpy

import utils
import lighting
import animation
import fx
from config import scene_by_index, CFG
from materials import get_library
from camera_rigs import build_rig_for_scene
import scene_common as sc

LIB = get_library()
SCENE = scene_by_index(7)


def _oscilloscope(coll, name, location):
    """A scope with an emissive screen carrying an animated sine-trace texture."""
    cab = utils.add_box(f"{name}_cab", dims=(0.6, 0.4, 0.45),
                        location=location, coll=coll)
    utils.apply_material(cab, LIB.painted("scope", (0.05, 0.05, 0.06)))
    screen = utils.add_box(f"{name}_scr", dims=(0.5, 0.01, 0.34),
                           location=(location[0], location[1] - 0.21, location[2]),
                           coll=coll)
    # build an animated wave emission material
    mat = bpy.data.materials.new(f"M_Scope_{name}")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emit = nt.nodes.new("ShaderNodeEmission")
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.inputs["Scale"].default_value = 6
    wave.inputs["Distortion"].default_value = 8
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0, 0.05, 0, 1)
    ramp.color_ramp.elements[1].color = (0.1, 1.0, 0.2, 1)
    mapping = nt.nodes.new("ShaderNodeMapping")
    texco = nt.nodes.new("ShaderNodeTexCoord")
    nt.links.new(texco.outputs["Generated"], mapping.inputs["Vector"])
    nt.links.new(mapping.outputs["Vector"], wave.inputs["Vector"])
    nt.links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], emit.inputs["Color"])
    emit.inputs["Strength"].default_value = 6
    nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    # scroll the trace
    loc = mapping.inputs["Location"]
    loc.default_value[0] = 0
    loc.keyframe_insert("default_value", index=0, frame=SCENE.frame_start)
    loc.default_value[0] = 12
    loc.keyframe_insert("default_value", index=0, frame=SCENE.frame_end)
    utils.apply_material(screen, mat)
    return cab


def build():
    coll = sc.begin_scene(SCENE)
    sc.floor(coll, size=50, material=LIB.painted("darkfloor", (0.05, 0.05, 0.06)))
    sc.enclosure(coll, width=30, depth=18, height=8,
                 material=LIB.painted("labwall", (0.1, 0.11, 0.13)))

    # --- Device under test: a pack on a test stand ---
    stand = utils.add_box("TestStand", dims=(3, 2, 0.8), location=(0, 0, 0.4),
                          coll=coll)
    utils.apply_material(stand, LIB.steel)
    pack_case, pack_mods = sc.battery_pack(coll, "DUT", (0, 0, 1.1))

    # --- Thermal-camera overlay: duplicate the pack with the thermal shader ---
    thermal_pack = utils.add_box("ThermalView", dims=(2.25, 1.65, 0.55),
                                 location=(0, 0, 1.12), coll=coll)
    fx.thermal_overlay([thermal_pack])
    # reveal it by scaling up midway (the "thermal sweep")
    utils.key_scale(thermal_pack, SCENE.frame_start, (0, 0, 0), interp="CONSTANT")
    utils.key_scale(thermal_pack, SCENE.frame_start + 120, (1, 1, 1))
    utils.key_scale(thermal_pack, SCENE.frame_end - 60, (1, 1, 1))
    utils.key_scale(thermal_pack, SCENE.frame_end, (0, 0, 0))

    # --- Arc-flash between two electrodes ---
    for ex in (-1.0, 1.0):
        el = utils.add_cylinder(f"Electrode_{ex}", radius=0.04, depth=0.8,
                                location=(ex, 1.2, 1.6), coll=coll)
        utils.apply_material(el, LIB.copper)
    fx.electric_arc("ArcFlash", (-1.0, 1.2, 1.3), (1.0, 1.2, 1.3),
                    SCENE.frame_start + 60, SCENE.frame_start + 110,
                    segments=12, color=(0.7, 0.85, 1.0), coll=coll)

    # --- Oscilloscopes + instrument rack ---
    for i, x in enumerate((-8, -8, -8)):
        _oscilloscope(coll, f"Scope{i}", (x, -6, 1.2 + i * 0.5))

    # --- PPE engineers ---
    for i, (x, y) in enumerate([(6, -4), (8, 2)]):
        sc.worker(coll, f"PPE{i}", (x, y, 0), shirt=(0.9, 0.5, 0.0))

    # --- Lighting: very dark, blue practicals + arc-driven glow ---
    lighting.setup_world_hdri(None, strength=0.05)
    lighting.add_area_light("LabFill", (0, -8, 6), size=4, energy=120,
                            kelvin=7000, rotation_deg=(50, 0, 0), coll=coll)
    lighting.add_spot("ArcGlow", (0, 1.2, 3), target=(0, 1.2, 1.3),
                      energy=400, kelvin=8500, spot_size_deg=50, coll=coll)
    lighting.add_volumetric_fog(density=0.03, color=(0.4, 0.5, 0.75),
                                anisotropy=0.5)

    build_rig_for_scene(SCENE, coll, look_at=(0, 0.6, 1.3),
                        cam_location=(5, -6, 2.0), fstop=2.0)
    print(f"[scene_07] built {SCENE}")
    return coll


if __name__ == "__main__":
    build()
