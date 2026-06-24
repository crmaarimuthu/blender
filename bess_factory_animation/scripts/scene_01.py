"""
scene_01.py — EXTERIOR (0-12 s)

Modern Scandinavian BESS factory at sunrise: solar-clad roof, trucks rolling
through the gate, volumetric god-rays and fog, drone descent with a speed ramp.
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
SCENE = scene_by_index(1)


def _factory_building(coll):
    # Main hall
    body = utils.add_box("Factory_Body", dims=(40, 24, 10), location=(0, 0, 5),
                         coll=coll)
    utils.apply_material(body, LIB.painted("facade", (0.78, 0.79, 0.82)))
    utils.add_bevel(body, 0.05, 2)
    # Office annex (glass)
    annex = utils.add_box("Factory_Annex", dims=(14, 10, 7),
                          location=(-20, 14, 3.5), coll=coll)
    utils.apply_material(annex, LIB.glass)
    # Roof slab
    roof = utils.add_box("Roof", dims=(40.5, 24.5, 0.4), location=(0, 0, 10.2),
                         coll=coll)
    utils.apply_material(roof, LIB.painted("roof", (0.2, 0.21, 0.23)))
    return body, roof


def _solar_rooftop(coll, roof_z=10.5):
    """Array of tilted solar panels covering the roof."""
    panel = utils.add_box("Solar_Panel", dims=(1.9, 1.0, 0.04),
                          location=(-18, -10, roof_z), coll=coll)
    panel.rotation_euler = (math.radians(15), 0, 0)
    utils.apply_material(panel, LIB.solar_panel)
    animation.spin  # noqa (panels are static)
    ax = utils.add_array(panel, 18, offset=(2.0, 0, 0))
    ay = utils.add_array(panel, 20, offset=(0, 1.15, 0))
    return panel


def _ground_and_gate(coll):
    sc.floor(coll, size=200, material=LIB.asphalt)
    # gate posts
    for x in (-6, 6):
        post = utils.add_box("Gate_Post", dims=(0.6, 0.6, 5),
                             location=(x, -22, 2.5), coll=coll)
        utils.apply_material(post, LIB.steel)
    # painted road markings (thin emissive-less strips)
    road = utils.add_box("Road", dims=(10, 60, 0.02), location=(0, -45, 0.02),
                         coll=coll)
    utils.apply_material(road, LIB.painted("road", (0.04, 0.04, 0.045)))


def _truck(coll, name, location, color=(0.7, 0.1, 0.1)):
    cab = utils.add_box(f"{name}_cab", dims=(2.5, 3.0, 2.8),
                        location=(location[0], location[1], 1.6), coll=coll)
    utils.apply_material(cab, LIB.painted(f"{name}_cab", color))
    trailer = utils.add_box(f"{name}_trailer", dims=(2.6, 8.0, 3.0),
                            location=(location[0], location[1] - 5.8, 1.9),
                            coll=coll)
    utils.apply_material(trailer, LIB.painted(f"{name}_tr", (0.85, 0.85, 0.87)))
    wheels = []
    for wy in (1.0, -2.0, -4.0, -6.0, -8.0):
        for wx in (-1.2, 1.2):
            w = utils.add_cylinder(f"{name}_wheel", radius=0.5, depth=0.4,
                                   location=(location[0] + wx,
                                             location[1] + wy, 0.5),
                                   rotation=(0, math.radians(90), 0), coll=coll)
            utils.apply_material(w, LIB.rubber)
            utils.parent_to(w, cab, keep_transform=True)
            wheels.append(w)
    utils.parent_to(trailer, cab, keep_transform=True)
    return cab, wheels


def build():
    coll = sc.begin_scene(SCENE)

    _ground_and_gate(coll)
    _factory_building(coll)
    _solar_rooftop(coll)

    # --- Trucks entering the gate ---
    truck1, w1 = _truck(coll, "Truck1", (-3, -55, 0), (0.7, 0.12, 0.12))
    truck2, w2 = _truck(coll, "Truck2", (3, -75, 0), (0.12, 0.2, 0.5))
    utils.key_location(truck1, SCENE.frame_start, (-3, -55, 0))
    utils.key_location(truck1, SCENE.frame_end, (-3, -22, 0))
    utils.key_location(truck2, SCENE.frame_start, (3, -80, 0))
    utils.key_location(truck2, SCENE.frame_end, (3, -38, 0))
    utils.set_easing(truck1, "location", "EASE_OUT")
    for w in w1:
        animation.wheel_roll_driver(w, truck1, radius=0.5, axis="X")
    for w in w2:
        animation.wheel_roll_driver(w, truck2, radius=0.5, axis="X")

    # --- Lighting: sunrise HDRI + low warm sun + fog god-rays ---
    lighting.setup_world_hdri(CFG.HDRI_SUNRISE, strength=1.0, rotation_deg=200)
    lighting.add_sun("Sunrise", elevation=6, azimuth=110, energy=5.0,
                     kelvin=3400, angle_deg=2.0, coll=coll)
    lighting.add_volumetric_fog(density=0.012, color=(0.8, 0.7, 0.6),
                                anisotropy=0.6)
    fx.drifting_fog_cards("ExtFog", count=8, area=(120, 80), height=6,
                          frame_start=SCENE.frame_start,
                          frame_end=SCENE.frame_end, coll=coll)

    # --- Drone camera: descending bezier over the roof with speed ramp ---
    path = [(-60, -70, 55), (-20, -45, 32), (5, -10, 18), (24, 20, 10)]
    build_rig_for_scene(SCENE, coll, look_at=(0, 0, 8),
                        path_points=path, fstop=2.8)

    print(f"[scene_01] built {SCENE}")
    return coll


if __name__ == "__main__":
    build()
