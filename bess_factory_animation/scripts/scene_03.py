"""
scene_03.py — MODULE ASSEMBLY (24-36 s)

Robotic assembly line building battery modules: synchronised robot arms place
cells into trays travelling on a conveyor, engineers watch HMI screens, LED status
strips pulse green/amber.
"""

import utils
import lighting
import animation
import fx
from config import scene_by_index, CFG
from materials import get_library
from camera_rigs import build_rig_for_scene
import scene_common as sc

LIB = get_library()
SCENE = scene_by_index(3)


def _led_strip(coll, name, location, length=4.0, rgb=(0.0, 1.0, 0.2)):
    strip = utils.add_box(name, dims=(length, 0.06, 0.04), location=location,
                          coll=coll)
    mat = LIB.led(name, rgb, strength=12)
    utils.apply_material(strip, mat)
    # pulse the emission strength
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf and "Emission Strength" in bsdf.inputs:
        inp = bsdf.inputs["Emission Strength"]
        for f in range(SCENE.frame_start, SCENE.frame_end + 1, 12):
            inp.default_value = 4
            inp.keyframe_insert("default_value", frame=f)
            inp.default_value = 16
            inp.keyframe_insert("default_value", frame=f + 6)
    return strip


def build():
    coll = sc.begin_scene(SCENE)
    sc.floor(coll, size=70, material=LIB.concrete)
    sc.enclosure(coll, width=40, depth=22, height=10)

    # --- Central conveyor line ---
    belt, belt_mat, rollers = animation.conveyor_belt(
        "ModLine", length=18, width=1.2, location=(0, 0, 0.7), coll=coll)
    animation.scroll_belt_uv(belt_mat, SCENE.frame_start, SCENE.frame_end, speed=7)
    animation.parts_on_belt(
        lambda i: sc.battery_module(coll, f"Mod{i}", (0, 0, 0.85))[0],
        count=7, length=18, frame_start=SCENE.frame_start,
        frame_end=SCENE.frame_end, location=(0, 0, 0.85), coll=coll)

    # --- Two rows of synchronised robot arms straddling the belt ---
    for side, y in (("L", 2.4), ("R", -2.4)):
        for i, x in enumerate((-6, -2, 2, 6)):
            r = animation.RobotArm(f"Arm_{side}{i}", base_location=(x, y, 0),
                                   material=LIB.painted("arm", (0.9, 0.9, 0.92)),
                                   coll=coll)
            phase = (i % 2) * 6
            r.animate_cycle(SCENE.frame_start + phase, SCENE.frame_end, poses=[
                [20, -40, 70, 0, -20, 0],
                [50, -60, 90, 0, -10, 20],
                [30, -30, 55, 0, -25, -10],
                [20, -45, 75, 0, -15, 0],
            ])

    # --- LED status strips on the line ---
    _led_strip(coll, "LED_ok", (-4, 3.2, 1.4), 8, (0.0, 1.0, 0.25))
    _led_strip(coll, "LED_warn", (4, 3.2, 1.4), 6, (1.0, 0.7, 0.0))

    # --- Engineers + HMI screens ---
    for i, x in enumerate((-8, -4, 8)):
        sc.worker(coll, f"Eng{i}", (x, 6, 0), shirt=(0.1, 0.25, 0.4))
        sc.hmi_screen(coll, f"HMI{i}", (x, 8.5, 1.6), rotation_deg=(90, 0, 0),
                      rgb=(0.05, 0.5, 0.9))

    # --- Lighting ---
    lighting.setup_world_hdri(CFG.HDRI_INTERIOR, strength=0.5)
    lighting.factory_ceiling_grid(coll, area_min=(-16, -8), area_max=(16, 8),
                                  spacing=8, height=9.5, energy=450, kelvin=5200)
    lighting.add_volumetric_fog(density=0.003, color=(0.7, 0.75, 0.85))

    build_rig_for_scene(SCENE, coll, look_at=(0, 0, 1.2),
                        cam_location=(-12, -10, 6), fstop=2.8)
    print(f"[scene_03] built {SCENE}")
    return coll


if __name__ == "__main__":
    build()
