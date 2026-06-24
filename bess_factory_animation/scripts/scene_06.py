"""
scene_06.py — CONTAINER INTEGRATION (60-78 s)

A 20-ft BESS container being integrated: overhead crane lowers a battery rack into
place, a forklift crosses frame, busbars and HVAC units mount on the walls. Crane
camera orbiting the container.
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
SCENE = scene_by_index(6)


def _container(coll, name, location, length=6.06, width=2.44, height=2.59):
    """A 20-ft ISO container shell with corrugated long walls (open top for crane)."""
    floor = utils.add_box(f"{name}_floor", dims=(length, width, 0.1),
                          location=(location[0], location[1], location[2] + 0.05),
                          coll=coll)
    utils.apply_material(floor, LIB.steel)
    mat = LIB.painted("container", (0.1, 0.35, 0.45))
    walls = []
    # long walls (corrugated via array of panels)
    for sy in (-1, 1):
        panel = utils.add_box(f"{name}_corr", dims=(0.2, 0.04, height),
                              location=(location[0] - length / 2 + 0.1,
                                        location[1] + sy * width / 2,
                                        location[2] + height / 2), coll=coll)
        utils.apply_material(panel, mat)
        utils.add_array(panel, int(length / 0.2), offset=(0.2, 0, 0))
        walls.append(panel)
    # end wall (doors)
    door = utils.add_box(f"{name}_door", dims=(0.06, width, height),
                         location=(location[0] - length / 2,
                                   location[1], location[2] + height / 2),
                         coll=coll)
    utils.apply_material(door, mat)
    # HVAC unit on the side
    hvac = utils.add_box(f"{name}_hvac", dims=(1.2, 0.4, 0.8),
                         location=(location[0] + 1, location[1] + width / 2 + 0.2,
                                   location[2] + 1.5), coll=coll)
    utils.apply_material(hvac, LIB.painted("hvac", (0.8, 0.82, 0.85)))
    return floor, walls


def _battery_rack_assembly(coll, name, location):
    rack = utils.add_box(f"{name}", dims=(1.0, 1.8, 2.0),
                         location=(location[0], location[1], location[2] + 1.0),
                         coll=coll)
    utils.apply_material(rack, LIB.painted("rack_dark", (0.08, 0.09, 0.12)))
    # shelves of packs
    for lv in range(4):
        shelf = utils.add_box(f"{name}_pk{lv}", dims=(0.9, 1.6, 0.3),
                              location=(location[0], location[1],
                                        location[2] + 0.4 + lv * 0.5), coll=coll)
        utils.apply_material(shelf, LIB.painted("pack", (0.12, 0.13, 0.16)))
        led = utils.add_box(f"{name}_led{lv}", dims=(0.9, 0.02, 0.03),
                            location=(location[0], location[1] - 0.81,
                                      location[2] + 0.4 + lv * 0.5), coll=coll)
        utils.apply_material(led, LIB.led(f"{name}_l{lv}", (0.0, 0.9, 0.4), 8))
    return rack


def _forklift(coll, name, location):
    body = utils.add_box(f"{name}_body", dims=(1.2, 2.2, 1.4),
                         location=(location[0], location[1], location[2] + 0.8),
                         coll=coll)
    utils.apply_material(body, LIB.painted("forklift", (0.95, 0.65, 0.0)))
    mast = utils.add_box(f"{name}_mast", dims=(0.1, 0.1, 2.6),
                         location=(location[0], location[1] + 1.2,
                                   location[2] + 1.3), coll=coll)
    utils.apply_material(mast, LIB.steel)
    utils.parent_to(mast, body, keep_transform=True)
    wheels = []
    for wx, wy in [(-0.5, 0.7), (0.5, 0.7), (-0.5, -0.7), (0.5, -0.7)]:
        w = utils.add_cylinder(f"{name}_w", radius=0.35, depth=0.25,
                               location=(location[0] + wx, location[1] + wy, 0.35),
                               rotation=(0, math.radians(90), 0), coll=coll)
        utils.apply_material(w, LIB.rubber)
        utils.parent_to(w, body, keep_transform=True)
        wheels.append(w)
    return body, wheels


def build():
    coll = sc.begin_scene(SCENE)
    sc.floor(coll, size=80, material=LIB.concrete)
    sc.enclosure(coll, width=48, depth=30, height=14)

    cfloor, walls = _container(coll, "BESS_Container", (0, 0, 0))

    # --- Overhead crane (gantry) lowering a battery rack ---
    bridge = utils.add_box("Crane_Bridge", dims=(50, 0.6, 0.6),
                           location=(0, 0, 12), coll=coll)
    utils.apply_material(bridge, LIB.painted("crane", (0.9, 0.75, 0.0)))
    trolley = utils.add_box("Crane_Trolley", dims=(1.2, 1.2, 0.5),
                            location=(0, 0, 11.5), coll=coll)
    utils.apply_material(trolley, LIB.steel)
    rack = _battery_rack_assembly(coll, "DropRack", (1.5, 0, 6))
    # hoist cable
    cable = utils.add_cylinder("Hoist", radius=0.03, depth=6,
                               location=(1.5, 0, 9), coll=coll)
    utils.apply_material(cable, LIB.steel)
    utils.parent_to(cable, rack, keep_transform=True)
    # lower the rack into the container
    utils.key_location(rack, SCENE.frame_start, (1.5, 0, 6))
    utils.key_location(rack, SCENE.frame_start + 200, (1.5, 0, 0.1))
    utils.set_easing(rack, "location", "EASE_IN_OUT")

    # --- Forklift crossing frame ---
    fork, fwheels = _forklift(coll, "Forklift", (-14, -8, 0))
    utils.key_location(fork, SCENE.frame_start, (-14, -8, 0))
    utils.key_location(fork, SCENE.frame_end, (14, -8, 0))
    utils.set_easing(fork, "location", "LINEAR")
    for w in fwheels:
        animation.wheel_roll_driver(w, fork, radius=0.35, axis="X")

    # --- Lighting ---
    lighting.setup_world_hdri(CFG.HDRI_INTERIOR, strength=0.5)
    lighting.factory_ceiling_grid(coll, area_min=(-20, -12), area_max=(20, 12),
                                  spacing=10, height=13.5, energy=700, kelvin=5400)
    lighting.add_volumetric_fog(density=0.005, color=(0.7, 0.75, 0.85))

    build_rig_for_scene(SCENE, coll, look_at=(0, 0, 1.3),
                        cam_location=(14, -14, 6), fstop=3.2)
    print(f"[scene_06] built {SCENE}")
    return coll


if __name__ == "__main__":
    build()
