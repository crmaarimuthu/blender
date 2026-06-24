"""
scene_09.py — SHIPPING (108-120 s)

Loading dock at blue hour: a gantry crane lifts a finished BESS container onto a
flatbed truck, then the truck pulls away. Crane + dolly combination camera.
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
from scene_06 import _container  # reuse the container builder

LIB = get_library()
SCENE = scene_by_index(9)


def _flatbed_truck(coll, name, location):
    cab = utils.add_box(f"{name}_cab", dims=(2.5, 3.0, 2.8),
                        location=(location[0], location[1] + 5, 1.6), coll=coll)
    utils.apply_material(cab, LIB.painted(f"{name}_cab", (0.1, 0.15, 0.4)))
    bed = utils.add_box(f"{name}_bed", dims=(2.6, 9.0, 0.4),
                        location=(location[0], location[1] - 2, 1.2), coll=coll)
    utils.apply_material(bed, LIB.steel)
    utils.parent_to(bed, cab, keep_transform=True)
    wheels = []
    for wy in (4.5, 0.0, -3.0, -5.0):
        for wx in (-1.2, 1.2):
            w = utils.add_cylinder(f"{name}_w", radius=0.5, depth=0.4,
                                   location=(location[0] + wx, location[1] + wy,
                                             0.5),
                                   rotation=(0, math.radians(90), 0), coll=coll)
            utils.apply_material(w, LIB.rubber)
            utils.parent_to(w, cab, keep_transform=True)
            wheels.append(w)
    return cab, wheels


def build():
    coll = sc.begin_scene(SCENE)
    sc.floor(coll, size=160, material=LIB.asphalt)

    # Dock building edge
    dock = utils.add_box("Dock", dims=(40, 8, 6), location=(0, 24, 3), coll=coll)
    utils.apply_material(dock, LIB.painted("dock", (0.3, 0.32, 0.36)))

    # --- Gantry crane straddling the loading lane ---
    for x in (-8, 8):
        leg = utils.add_box(f"GantryLeg_{x}", dims=(0.6, 0.6, 12),
                            location=(x, 0, 6), coll=coll)
        utils.apply_material(leg, LIB.painted("gantry", (0.9, 0.55, 0.0)))
    beam = utils.add_box("GantryBeam", dims=(18, 1.0, 0.8), location=(0, 0, 12),
                         coll=coll)
    utils.apply_material(beam, LIB.painted("gantry", (0.9, 0.55, 0.0)))

    # --- Container being lifted then lowered onto the flatbed ---
    cfloor, walls = _container(coll, "ShipContainer", (0, 0, 8))
    # group container parts under an empty so we can animate as one
    crane_hook = utils.add_empty("CraneHook", "PLAIN_AXES", location=(0, 0, 11),
                                 size=0.5, coll=coll)
    for o in list(coll.objects):
        if o.name.startswith("ShipContainer"):
            utils.parent_to(o, crane_hook, keep_transform=True)
    cable = utils.add_cylinder("ShipHoist", radius=0.04, depth=3,
                               location=(0, 0, 10), coll=coll)
    utils.parent_to(cable, crane_hook, keep_transform=True)

    # --- Flatbed truck waiting ---
    truck, twheels = _flatbed_truck(coll, "Flatbed", (0, -2, 0))

    # Animation: lift (f_start..+60), traverse to bed (..+150), lower (..+220)
    utils.key_location(crane_hook, SCENE.frame_start, (8, 0, 11))
    utils.key_location(crane_hook, SCENE.frame_start + 90, (0, -2, 11))
    utils.key_location(crane_hook, SCENE.frame_start + 180, (0, -2, 4.2))
    utils.set_easing(crane_hook, "location", "EASE_IN_OUT")

    # Truck pulls away near the end
    utils.key_location(truck, SCENE.frame_start, (0, -2, 0))
    utils.key_location(truck, SCENE.frame_end - 40, (0, -2, 0))
    utils.key_location(truck, SCENE.frame_end, (0, -40, 0))
    utils.set_easing(truck, "location", "EASE_IN")
    for w in twheels:
        animation.wheel_roll_driver(w, truck, radius=0.5, axis="X")

    # --- Lighting: blue hour + sodium dock lamps ---
    lighting.setup_world_hdri(CFG.HDRI_DUSK, strength=0.6, rotation_deg=40)
    lighting.add_sun("BlueHour", elevation=2, azimuth=300, energy=1.5,
                     kelvin=7500, coll=coll)
    for x in (-12, 0, 12):
        lighting.add_spot(f"DockLamp_{x}", (x, 6, 9), target=(x, -2, 0),
                          energy=2500, kelvin=2700, spot_size_deg=60, coll=coll)
    lighting.add_volumetric_fog(density=0.01, color=(0.4, 0.5, 0.7))

    build_rig_for_scene(SCENE, coll, look_at=(0, -2, 3),
                        cam_location=(20, -16, 6), fstop=4.0)
    print(f"[scene_09] built {SCENE}")
    return coll


if __name__ == "__main__":
    build()
