"""
scene_05.py — PCS ASSEMBLY (48-60 s)

Power Conversion System line: IGBT power-module assembly, copper busbar
installation, ESD-coated technicians, and a macro PCB closeup with a rack focus.
Dolly with a focus pull.
"""

import utils
import lighting
import animation
import fx
from config import scene_by_index, CFG
from materials import get_library
from camera_rigs import DollyRig, build_rig_for_scene
import scene_common as sc

LIB = get_library()
SCENE = scene_by_index(5)


def _pcs_cabinet(coll, name, location):
    cab = utils.add_box(f"{name}_cab", dims=(1.2, 0.8, 2.0),
                        location=(location[0], location[1], location[2] + 1.0),
                        coll=coll)
    utils.apply_material(cab, LIB.painted("pcs", (0.2, 0.22, 0.26)))
    utils.add_bevel(cab, 0.01, 2)
    # vent louvres (emissive cool blue status)
    led = utils.add_box(f"{name}_status", dims=(0.6, 0.02, 0.05),
                        location=(location[0], location[1] - 0.41,
                                  location[2] + 1.7), coll=coll)
    utils.apply_material(led, LIB.led(f"{name}_st", (0.1, 0.6, 1.0), 8))
    return cab


def _igbt_module(coll, name, location):
    base = utils.add_box(f"{name}", dims=(0.18, 0.12, 0.03), location=location,
                         coll=coll)
    utils.apply_material(base, LIB.painted("igbt", (0.05, 0.05, 0.06)))
    # copper terminals
    for dx in (-0.06, 0.06):
        t = utils.add_box(f"{name}_term", dims=(0.03, 0.04, 0.02),
                          location=(location[0] + dx, location[1],
                                    location[2] + 0.025), coll=coll)
        utils.apply_material(t, LIB.copper)
    return base


def _pcb(coll, name, location):
    board = utils.add_box(f"{name}", dims=(0.6, 0.4, 0.02), location=location,
                          coll=coll)
    utils.apply_material(board, LIB.pcb_green)
    # populate with chips/components
    chip = utils.add_box(f"{name}_chip", dims=(0.05, 0.05, 0.02),
                         location=(location[0] - 0.2, location[1] - 0.1,
                                   location[2] + 0.02), coll=coll)
    utils.apply_material(chip, LIB.painted("chip", (0.02, 0.02, 0.02)))
    utils.add_array(chip, 6, offset=(0.07, 0, 0))
    utils.add_array(chip, 4, offset=(0, 0.07, 0))
    # tiny LEDs
    led = utils.add_uv_sphere(f"{name}_led", radius=0.008,
                              location=(location[0] + 0.22, location[1] + 0.15,
                                        location[2] + 0.02), coll=coll)
    utils.apply_material(led, LIB.led(f"{name}_led", (0.0, 1.0, 0.3), 20))
    utils.add_array(led, 5, offset=(0, -0.06, 0))
    return board


def build():
    coll = sc.begin_scene(SCENE)
    sc.floor(coll, size=60, material=LIB.concrete)
    sc.enclosure(coll, width=34, depth=20, height=9)

    # --- PCS cabinets being assembled ---
    for i, x in enumerate((-8, -4, 0, 4, 8)):
        _pcs_cabinet(coll, f"PCS{i}", (x, 4, 0))

    # --- Work bench with IGBT modules + busbars ---
    bench = utils.add_box("Bench", dims=(8, 1.5, 0.1), location=(0, -2, 0.95),
                          coll=coll)
    utils.apply_material(bench, LIB.steel)
    for i in range(6):
        _igbt_module(coll, f"IGBT{i}", (-3 + i * 1.2, -2, 1.02))
    # busbar installed by an arm
    bus = utils.add_box("PCS_Busbar", dims=(5, 0.08, 0.03), location=(0, -2.4, 1.4),
                        coll=coll)
    utils.apply_material(bus, LIB.copper)
    utils.key_location(bus, SCENE.frame_start, (0, -2.4, 2.2))
    utils.key_location(bus, SCENE.frame_start + 80, (0, -2.4, 1.06))
    utils.set_easing(bus, "location", "EASE_OUT")

    # --- Hero PCB for the macro focus pull ---
    hero_pcb = _pcb(coll, "HeroPCB", (-2.5, -2, 1.06))

    # --- Technicians ---
    for i, x in enumerate((-6, 6)):
        sc.worker(coll, f"Tech{i}", (x, -5, 0), shirt=(0.85, 0.85, 0.9))

    # --- Lighting: clean bright clean-room feel ---
    lighting.setup_world_hdri(CFG.HDRI_INTERIOR, strength=0.6)
    lighting.factory_ceiling_grid(coll, area_min=(-14, -7), area_max=(14, 7),
                                  spacing=6, height=8.5, energy=400, kelvin=6000)

    # --- Dolly macro push-in with rack focus 1.0 m -> 0.4 m ---
    rig = build_rig_for_scene(SCENE, coll, look_at=(-2.5, -2, 1.1),
                              cam_location=(-2.5, -5.5, 1.4), fstop=1.4)
    if hasattr(rig, "focus_pull"):
        rig.focus_pull(SCENE.frame_start, 3.5, SCENE.frame_end, 1.1)
    print(f"[scene_05] built {SCENE}")
    return coll


if __name__ == "__main__":
    build()
