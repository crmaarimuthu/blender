"""
scene_10.py — UTILITY INSTALLATION (120-140 s)

The hero closing shot: a grid-scale BESS site beside a wind farm and a solar farm,
with animated energy flowing down the transmission lines. Procedural rolling
terrain, turning turbines, a drone fly-over.
"""

import math
import random
import utils
import lighting
import animation
import fx
from config import scene_by_index, CFG
from materials import get_library
from camera_rigs import build_rig_for_scene
import scene_common as sc

LIB = get_library()
SCENE = scene_by_index(10)


def _terrain(coll, size=400, subd=120):
    """A large subdivided plane displaced by noise into rolling hills."""
    import bpy
    bpy.ops.mesh.primitive_plane_add(size=size, location=(0, 0, 0))
    terrain = bpy.context.active_object
    terrain.name = "Terrain"
    utils.link_to_collection(terrain, coll)
    sub = terrain.modifiers.new("Subd", "SUBSURF")
    sub.subdivision_type = "SIMPLE"
    sub.levels = 6
    sub.render_levels = 6
    # displacement
    tex = bpy.data.textures.new("TerrainNoise", "CLOUDS")
    tex.noise_scale = 0.5
    disp = terrain.modifiers.new("Disp", "DISPLACE")
    disp.texture = tex
    disp.strength = 12.0
    disp.mid_level = 0.5
    # grass-ish material
    mat = LIB.painted("ground", (0.12, 0.2, 0.08))
    utils.apply_material(terrain, mat)
    utils.shade_smooth(terrain)
    return terrain


def _wind_turbine(coll, name, location, height=18, blade=10):
    tower = utils.add_cylinder(f"{name}_tower", radius=0.6, depth=height,
                               location=(location[0], location[1],
                                         location[2] + height / 2), coll=coll)
    utils.apply_material(tower, LIB.painted("tower", (0.92, 0.93, 0.95)))
    nacelle = utils.add_box(f"{name}_nac", dims=(3, 1.2, 1.2),
                            location=(location[0], location[1],
                                      location[2] + height), coll=coll)
    utils.apply_material(nacelle, LIB.painted("nac", (0.9, 0.9, 0.92)))
    hub = utils.add_empty(f"{name}_hub", "PLAIN_AXES",
                          location=(location[0], location[1] - 0.8,
                                    location[2] + height), size=0.6, coll=coll)
    for b in range(3):
        blade_obj = utils.add_box(f"{name}_blade{b}", dims=(0.3, 0.1, blade),
                                  location=(location[0], location[1] - 1.0,
                                            location[2] + height + blade / 2),
                                  coll=coll)
        utils.apply_material(blade_obj, LIB.painted("blade", (0.95, 0.95, 0.97)))
        # rotate blade around hub
        blade_obj.rotation_euler = (0, math.radians(120 * b), 0)
        utils.parent_to(blade_obj, hub, keep_transform=True)
    # spin the hub forever via driver
    animation.spin_driver(hub, rpm=12, axis="Y")
    return tower, hub


def _solar_farm(coll, rows=8, cols=12, origin=(-80, -60)):
    panel = utils.add_box("UtilSolar", dims=(3.0, 1.6, 0.06),
                          location=(origin[0], origin[1], 1.2), coll=coll)
    panel.rotation_euler = (math.radians(25), 0, 0)
    utils.apply_material(panel, LIB.solar_panel)
    utils.add_array(panel, cols, offset=(3.4, 0, 0))
    utils.add_array(panel, rows, offset=(0, 4.0, 0))
    return panel


def _bess_yard(coll, rows=2, cols=6, origin=(40, -20)):
    from scene_06 import _container
    containers = []
    for r in range(rows):
        for c in range(cols):
            x = origin[0] + c * 8
            y = origin[1] + r * 6
            _container(coll, f"YardC_{r}_{c}", (x, y, 0))
            containers.append((x, y))
    return containers


def _power_lines(coll, points, frame_start, frame_end):
    """Transmission pylons + animated energy-flow conductor."""
    for i, (x, y) in enumerate(points):
        pylon = utils.add_box(f"Pylon{i}", dims=(2, 2, 20),
                              location=(x, y, 10), coll=coll)
        utils.apply_material(pylon, LIB.steel)
    line_pts = [(x, y, 18) for (x, y) in points]
    fx.energy_flow_lines("GridFlow", line_pts, frame_start, frame_end,
                         color=(0.2, 0.9, 1.0), dash_count=20, coll=coll)


def build():
    coll = sc.begin_scene(SCENE)
    _terrain(coll, size=500, subd=120)

    # Wind farm
    for i in range(5):
        _wind_turbine(coll, f"Turbine{i}", (-60 + i * 30, 80, 0),
                      height=20, blade=12)

    # Solar farm
    _solar_farm(coll, rows=8, cols=12, origin=(-90, -70))

    # BESS container yard (the hero subject)
    _bess_yard(coll, rows=2, cols=6, origin=(20, -10))

    # Transmission lines carrying animated energy
    _power_lines(coll, [(60, 40), (90, 20), (120, 0)],
                 SCENE.frame_start, SCENE.frame_end)

    # --- Lighting: golden hour HDRI + warm sun, light haze ---
    lighting.setup_world_hdri(CFG.HDRI_SUNRISE, strength=1.1, rotation_deg=20)
    lighting.add_sun("UtilSun", elevation=12, azimuth=250, energy=4.0,
                     kelvin=4200, angle_deg=1.0, coll=coll)
    lighting.add_volumetric_fog(density=0.003, color=(0.8, 0.75, 0.65),
                                anisotropy=0.5)

    # --- Drone fly-over of the whole park ---
    path = [(-120, -140, 70), (-40, -90, 50), (40, -40, 35), (110, 20, 28)]
    build_rig_for_scene(SCENE, coll, look_at=(40, -10, 4),
                        path_points=path, fstop=5.6)
    print(f"[scene_10] built {SCENE}")
    return coll


if __name__ == "__main__":
    build()
