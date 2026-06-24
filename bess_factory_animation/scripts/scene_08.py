"""
scene_08.py — DIGITAL MONITORING / SCADA (96-108 s)

A control room dominated by a curved video wall of SCADA / EMS dashboards. Each
panel is an emissive screen with animated 3D widgets in front of it:

  - Battery SOC        : vertical fill bar + % readout
  - PCS power          : bidirectional power bar (charge/discharge)
  - Grid frequency     : needle gauge around 50 Hz
  - Solar power        : rising/falling bar following a day curve
  - Wind power         : noisy fluctuating bar
  - EMS dispatch       : flowing energy line widget
  - Alarms             : blinking red/green status tiles
  - Forecasting graph  : scrolling line plot

Slow dolly past the wall.
"""

import math
import random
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
SCENE = scene_by_index(8)

F0, F1 = SCENE.frame_start, SCENE.frame_end


def _panel(coll, name, location, w=1.6, h=1.0, rgb=(0.02, 0.08, 0.18)):
    """A dark glass dashboard panel (screen background)."""
    p = utils.add_box(f"{name}_bg", dims=(w, 0.03, h), location=location, coll=coll)
    utils.apply_material(p, LIB.screen(name, rgb, 1.2))
    bezel = utils.add_box(f"{name}_bez", dims=(w + 0.06, 0.02, h + 0.06),
                          location=(location[0], location[1] + 0.02, location[2]),
                          coll=coll)
    utils.apply_material(bezel, LIB.painted("bez", (0.01, 0.01, 0.01)))
    return p


def _fill_bar(coll, name, location, values, color, w=0.12, max_h=0.7):
    """A vertical bar whose Z scale follows a list of 0..1 values over time."""
    bar = utils.add_box(f"{name}", dims=(w, 0.02, max_h),
                        location=(location[0], location[1] - 0.04,
                                  location[2] - max_h / 2), coll=coll)
    utils.apply_material(bar, LIB.emission(name, color, 8))
    bar.delta_location = (0, 0, 0)
    n = len(values)
    for i, v in enumerate(values):
        f = int(utils.lerp(F0, F1, i / max(n - 1, 1)))
        bar.scale = (1, 1, max(v, 0.001))
        bar.keyframe_insert("scale", index=2, frame=f)
        # keep base anchored: shift up by half the removed height
        bar.location = (location[0], location[1] - 0.04,
                        location[2] - max_h / 2 + (1 - max(v, 0.001)) * 0 )
    return bar


def _gauge(coll, name, location, values, color=(0.2, 0.9, 1.0)):
    """A needle gauge: a thin needle rotating about Y, value 0..1 -> -120..120°."""
    dial = utils.add_cylinder(f"{name}_dial", radius=0.35, depth=0.02,
                              location=location, rotation=(math.radians(90), 0, 0),
                              coll=coll)
    utils.apply_material(dial, LIB.screen(f"{name}_d", (0.02, 0.05, 0.1), 1.5))
    pivot = utils.add_empty(f"{name}_pivot", "PLAIN_AXES", location=location,
                            size=0.1, coll=coll)
    needle = utils.add_box(f"{name}_needle", dims=(0.02, 0.02, 0.3),
                           location=(location[0], location[1] - 0.02,
                                     location[2] + 0.15), coll=coll)
    utils.apply_material(needle, LIB.emission(f"{name}_n", color, 12))
    utils.parent_to(needle, pivot, keep_transform=True)
    n = len(values)
    for i, v in enumerate(values):
        f = int(utils.lerp(F0, F1, i / max(n - 1, 1)))
        ang = utils.remap(v, 0, 1, -120, 120)
        utils.key_rotation(pivot, f, (0, ang, 0), interp="BEZIER")
    return pivot


def _alarm_tiles(coll, name, location, count=6):
    tiles = []
    for i in range(count):
        x = location[0] - 0.5 + (i % 3) * 0.5
        z = location[2] - (i // 3) * 0.3
        ok = random.random() > 0.3
        col = (0.0, 1.0, 0.3) if ok else (1.0, 0.1, 0.0)
        t = utils.add_box(f"{name}_{i}", dims=(0.4, 0.02, 0.22),
                          location=(x, location[1] - 0.04, z), coll=coll)
        mat = LIB.led(f"{name}_{i}", col, 6)
        utils.apply_material(t, mat)
        if not ok:
            # blink the alarm
            bsdf = mat.node_tree.nodes.get("Principled BSDF")
            inp = bsdf.inputs["Emission Strength"]
            for f in range(F0, F1 + 1, 8):
                inp.default_value = 1
                inp.keyframe_insert("default_value", frame=f)
                inp.default_value = 12
                inp.keyframe_insert("default_value", frame=f + 4)
        tiles.append(t)
    return tiles


def _line_plot(coll, name, location, points=24, color=(1.0, 0.7, 0.0)):
    """A scrolling forecast curve built from a poly curve, animated by offset."""
    pts = []
    for i in range(points):
        x = -0.7 + i / (points - 1) * 1.4
        z = math.sin(i * 0.6) * 0.2 + random.uniform(-0.05, 0.05)
        pts.append((location[0] + x, location[1] - 0.05, location[2] + z))
    crv = utils.add_bezier(f"{name}", pts, coll=coll)
    crv.data.bevel_depth = 0.008
    utils.apply_material(crv, LIB.emission(name, color, 10))
    # scroll horizontally to imply a live feed
    utils.key_location(crv, F0, crv.location, interp="LINEAR")
    utils.key_location(crv, F1, (crv.location[0] - 0.6, crv.location[1],
                                 crv.location[2]), interp="LINEAR")
    return crv


def _curve(values_fn, n=20):
    return [values_fn(i / (n - 1)) for i in range(n)]


def build():
    coll = sc.begin_scene(SCENE)
    sc.floor(coll, size=40, material=LIB.painted("crfloor", (0.06, 0.06, 0.08)))
    sc.enclosure(coll, width=26, depth=16, height=6,
                 material=LIB.painted("crwall", (0.08, 0.09, 0.11)))

    # --- Curved video wall: 8 dashboards across two rows ---
    titles = ["SOC", "PCS_POWER", "GRID_FREQ", "SOLAR",
              "WIND", "EMS_DISPATCH", "ALARMS", "FORECAST"]
    wall_y = 7.7
    positions = {}
    for i, t in enumerate(titles):
        col = i % 4
        row = i // 4
        x = -5.4 + col * 3.6
        z = 3.6 - row * 1.6
        # slight curve: panels further from centre pull forward in Y
        y = wall_y - abs(col - 1.5) * 0.15
        _panel(coll, t, (x, y, z), w=1.6, h=1.0)
        positions[t] = (x, y - 0.03, z)

    # --- Battery SOC: charging ramp 35% -> 88% ---
    _fill_bar(coll, "SOC", positions["SOC"],
              _curve(lambda t: 0.35 + 0.53 * t), (0.1, 0.9, 0.4))

    # --- PCS power: discharge then charge (centered bar) ---
    _fill_bar(coll, "PCS_POWER", positions["PCS_POWER"],
              _curve(lambda t: 0.5 + 0.4 * math.sin(t * math.pi * 2)),
              (0.2, 0.6, 1.0))

    # --- Grid frequency: needle hovering ~50 Hz (0.5 mid) ---
    _gauge(coll, "GRID_FREQ", positions["GRID_FREQ"],
           _curve(lambda t: 0.5 + 0.06 * math.sin(t * math.pi * 6)),
           (0.9, 0.9, 0.2))

    # --- Solar: day curve ---
    _fill_bar(coll, "SOLAR", positions["SOLAR"],
              _curve(lambda t: max(0.02, math.sin(t * math.pi))),
              (1.0, 0.8, 0.1))

    # --- Wind: noisy ---
    _fill_bar(coll, "WIND", positions["WIND"],
              _curve(lambda t: 0.4 + 0.3 * random.random()),
              (0.3, 0.9, 0.9))

    # --- EMS dispatch: flowing energy line widget ---
    p = positions["EMS_DISPATCH"]
    fx.energy_flow_lines("EMSFlow",
                         [(p[0] - 0.7, p[1], p[2] - 0.2),
                          (p[0], p[1], p[2] + 0.2),
                          (p[0] + 0.7, p[1], p[2] - 0.1)],
                         F0, F1, color=(0.2, 1.0, 0.8), dash_count=10, coll=coll)

    # --- Alarms ---
    _alarm_tiles(coll, "ALARMS", positions["ALARMS"], count=6)

    # --- Forecast graph ---
    _line_plot(coll, "FORECAST", positions["FORECAST"], points=24)

    # --- Operators at desks ---
    desk = utils.add_box("Desk", dims=(8, 1.2, 0.1), location=(0, 2, 1.0),
                         coll=coll)
    utils.apply_material(desk, LIB.painted("desk", (0.1, 0.11, 0.13)))
    for i, x in enumerate((-3, 0, 3)):
        sc.worker(coll, f"Op{i}", (x, 3, 0), shirt=(0.15, 0.18, 0.22))
        sc.hmi_screen(coll, f"OpScr{i}", (x, 1.6, 1.4), rgb=(0.05, 0.5, 0.9))

    # --- Lighting: dim room, screen glow dominates ---
    lighting.setup_world_hdri(None, strength=0.04)
    lighting.add_area_light("CR_Fill", (0, -2, 5), size=6, energy=80,
                            kelvin=6500, rotation_deg=(40, 0, 0), coll=coll)
    lighting.add_volumetric_fog(density=0.006, color=(0.2, 0.4, 0.7))

    build_rig_for_scene(SCENE, coll, look_at=(0, 7, 2.8),
                        cam_location=(0, -2, 2.5), fstop=2.8)
    print(f"[scene_08] built {SCENE}")
    return coll


if __name__ == "__main__":
    build()
