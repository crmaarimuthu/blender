"""
scene_04.py — PACK ASSEMBLY (36-48 s)

Battery packs assembled automatically with laser-weld stations: welding sparks,
laser beams, hard rim-lit metallic shaders, automation arms torquing fasteners.
Handheld camera for a gritty, in-the-action feel.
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
SCENE = scene_by_index(4)


def build():
    coll = sc.begin_scene(SCENE)
    sc.floor(coll, size=60, material=LIB.concrete)
    sc.enclosure(coll, width=34, depth=20, height=9)

    # --- Packs on welding stations ---
    weld_points = []
    for i, x in enumerate((-7, 0, 7)):
        case, mods = sc.battery_pack(coll, f"Pack{i}", (x, 0, 0.9))
        # busbars dropping into place
        for j in range(3):
            bus = utils.add_box(f"Bus{i}_{j}", dims=(2.0, 0.05, 0.02),
                                location=(x, -0.4 + j * 0.4, 1.2), coll=coll)
            utils.apply_material(bus, LIB.copper)
            utils.key_location(bus, SCENE.frame_start, (x, -0.4 + j * 0.4, 2.4))
            utils.key_location(bus, SCENE.frame_start + 60 + j * 10,
                               (x, -0.4 + j * 0.4, 1.2))
            utils.set_easing(bus, "location", "EASE_OUT")
        weld_points.append((x, 0.6, 1.25))

    # --- Laser weld stations + sparks ---
    for i, (wx, wy, wz) in enumerate(weld_points):
        # weld head above the pack
        head = utils.add_cylinder(f"WeldHead{i}", radius=0.06, depth=0.4,
                                  location=(wx, wy, wz + 0.9), coll=coll)
        utils.apply_material(head, LIB.steel)
        # laser beam from head down to weld point
        fx.laser_weld(f"Weld{i}", (wx, wy, wz + 0.7), (wx, wy, wz),
                      frame_start=SCENE.frame_start, frame_end=SCENE.frame_end,
                      color=(0.4, 0.7, 1.0), coll=coll)
        # spark emitter at the weld point
        spark_src = utils.add_plane(f"SparkSrc{i}", size=0.1,
                                    location=(wx, wy, wz), coll=coll)
        spark_src.hide_render = True
        fx.welding_sparks(spark_src, SCENE.frame_start, SCENE.frame_end,
                          count=500, name=f"Sparks{i}")

    # --- Automation arms torquing fasteners ---
    for i, x in enumerate((-7, 0, 7)):
        r = animation.RobotArm(f"WeldArm{i}", base_location=(x, 3.2, 0),
                               material=LIB.painted("warm", (0.85, 0.3, 0.1)),
                               coll=coll)
        r.animate_cycle(SCENE.frame_start, SCENE.frame_end, poses=[
            [-15, -50, 80, 0, -20, 0],
            [-15, -65, 95, 0, -10, 45],
            [-15, -40, 70, 0, -25, -20],
            [-15, -55, 85, 0, -15, 0],
        ])

    # --- Lighting: dark hall, hard cyan rim from lasers + warm key ---
    lighting.setup_world_hdri(None, strength=0.15)
    lighting.add_area_light("PackKey", (0, -8, 7), size=6, energy=600,
                            kelvin=5000, rotation_deg=(50, 0, 0), coll=coll)
    for i, x in enumerate((-7, 0, 7)):
        lighting.add_spot(f"WeldGlow{i}", (x, 0.6, 2.6), target=(x, 0.6, 1.2),
                          energy=300, kelvin=8000, spot_size_deg=40, coll=coll)
    lighting.add_volumetric_fog(density=0.02, color=(0.5, 0.6, 0.8),
                                anisotropy=0.4)

    build_rig_for_scene(SCENE, coll, look_at=(0, 0.6, 1.4),
                        cam_location=(-6, -7, 2.2), fstop=1.8)
    print(f"[scene_04] built {SCENE}")
    return coll


if __name__ == "__main__":
    build()
