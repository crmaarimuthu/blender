"""
scene_02.py — CELL RECEIVING (12-24 s)

Automated warehouse: AGVs ferry pallets of lithium cells, a 6-axis robot lifts a
tray onto a moving conveyor, racks tower overhead under cool warehouse lighting.
"""

import math
import utils
import lighting
import animation
import fx
from config import scene_by_index, CFG
from materials import get_library
from camera_rigs import build_rig_for_scene
import scene_common as sc

LIB = get_library()
SCENE = scene_by_index(2)


def _pallet(coll, name, location):
    pallet = utils.add_box(f"{name}_pallet", dims=(1.2, 1.0, 0.14),
                           location=location, coll=coll)
    utils.apply_material(pallet, LIB.painted("wood", (0.45, 0.3, 0.15)))
    box = utils.add_box(f"{name}_box", dims=(1.1, 0.9, 0.7),
                        location=(location[0], location[1], location[2] + 0.42),
                        coll=coll)
    utils.apply_material(box, LIB.painted("carton", (0.6, 0.5, 0.35)))
    utils.parent_to(box, pallet, keep_transform=True)
    return pallet


def build():
    coll = sc.begin_scene(SCENE)
    sc.floor(coll, size=80, material=LIB.concrete)
    sc.enclosure(coll, width=44, depth=28, height=11)

    # Storage racks along the back wall
    for i, x in enumerate((-12, 0, 12)):
        parts = sc.steel_rack(coll, f"Rack{i}", (x, 11, 0), bays=4, levels=3)
        for lv in range(3):
            for b in range(3):
                sc._pallet = None  # avoid confusion; use local pallet
        for lv in range(3):
            for b in range(-1, 2):
                _pallet(coll, f"P{i}_{lv}_{b}",
                        (x + b * 2.0, 10.6, 0.2 + lv * 2.0))

    # --- AGVs following floor routes ---
    p1 = _pallet(coll, "AGV1_load", (-16, -8, 0.5))
    agv1, w1 = animation.build_agv("AGV1", (-16, -8, 0), LIB.painted("agv", (0.95, 0.55, 0.0)),
                                   payload=p1, coll=coll)
    animation.agv_route(agv1, w1,
                        [(-16, -8, 0), (-16, 4, 0), (-4, 6, 0), (4, 4, 0)],
                        SCENE.frame_start, SCENE.frame_end, coll=coll)

    p2 = _pallet(coll, "AGV2_load", (14, -10, 0.5))
    agv2, w2 = animation.build_agv("AGV2", (14, -10, 0), LIB.painted("agv2", (0.0, 0.5, 0.7)),
                                   payload=p2, coll=coll)
    animation.agv_route(agv2, w2,
                        [(14, -10, 0), (8, 0, 0), (0, 2, 0), (-8, -4, 0)],
                        SCENE.frame_start, SCENE.frame_end, coll=coll)

    # --- 6-axis robot lifting a tray onto a conveyor ---
    robot = animation.RobotArm("RecvRobot", base_location=(6, -4, 0),
                               material=LIB.painted("robot", (0.95, 0.7, 0.0)),
                               coll=coll)
    robot.animate_cycle(SCENE.frame_start, SCENE.frame_end, poses=[
        [10, -30, 60, 0, -20, 0],
        [40, -50, 80, 0, -10, 30],
        [70, -20, 50, 0, -30, -10],
        [20, -40, 70, 0, -15, 0],
    ])

    # --- Conveyor carrying trays ---
    belt, belt_mat, rollers = animation.conveyor_belt(
        "RecvConveyor", length=10, width=1.4, location=(10, 0, 0.6),
        material=None, coll=coll)
    animation.scroll_belt_uv(belt_mat, SCENE.frame_start, SCENE.frame_end, speed=6)
    animation.parts_on_belt(
        lambda i: sc.battery_module(coll, f"RecvTray{i}", (10, 0, 0.75))[0],
        count=5, length=10, frame_start=SCENE.frame_start,
        frame_end=SCENE.frame_end, location=(10, 0, 0.75), coll=coll)

    # --- Lighting: cool warehouse + soft fog beams ---
    lighting.setup_world_hdri(CFG.HDRI_INTERIOR, strength=0.4)
    lighting.factory_ceiling_grid(coll, area_min=(-18, -10), area_max=(18, 10),
                                  spacing=9, height=10.5, energy=500, kelvin=5600)
    lighting.add_volumetric_fog(density=0.004, color=(0.7, 0.75, 0.85))
    fx.dust_motes(domain_size=(40, 24, 9), center=(0, 0, 5), count=300,
                  frame_start=SCENE.frame_start, frame_end=SCENE.frame_end,
                  coll=coll)

    build_rig_for_scene(SCENE, coll, look_at=(4, 0, 1.5),
                        cam_location=(-14, -14, 4), fstop=2.0)
    print(f"[scene_02] built {SCENE}")
    return coll


if __name__ == "__main__":
    build()
