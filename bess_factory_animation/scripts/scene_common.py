"""
scene_common.py — shared scaffolding for the 10 scene builders.

Every scene_XX.py calls `begin_scene()` to get a dedicated collection and have the
timeline frame range set, then uses the small environment helpers (floor, walls,
racks) so the individual scene files stay focused on what makes them unique.
"""

import bpy
import math

import utils
from materials import get_library

LIB = get_library()


def begin_scene(scene_def, set_frame_range=True):
    """Create/clear the scene collection and set the active frame range."""
    coll = utils.get_collection(scene_def.collection_name)
    # Clear anything already inside (idempotent rebuilds).
    for obj in list(coll.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    if set_frame_range:
        scn = bpy.context.scene
        scn.frame_start = scene_def.frame_start
        scn.frame_end = scene_def.frame_end
        scn.frame_current = scene_def.frame_start
    return coll


def floor(coll, size=80, material=None, location=(0, 0, 0)):
    f = utils.add_plane("Floor", size=size, location=location, coll=coll)
    utils.apply_material(f, material or LIB.concrete)
    return f


def wall(coll, name, dims, location, material=None):
    w = utils.add_box(name, dims=dims, location=location, coll=coll)
    utils.apply_material(w, material or LIB.painted("wall", (0.7, 0.72, 0.74)))
    return w


def enclosure(coll, width=40, depth=24, height=10, material=None):
    """Four walls + ceiling forming an interior hall (open floor)."""
    mat = material or LIB.painted("hall", (0.8, 0.82, 0.85))
    hw, hd = width / 2, depth / 2
    walls = [
        wall(coll, "Wall_N", (width, 0.3, height), (0, hd, height / 2), mat),
        wall(coll, "Wall_S", (width, 0.3, height), (0, -hd, height / 2), mat),
        wall(coll, "Wall_E", (0.3, depth, height), (hw, 0, height / 2), mat),
        wall(coll, "Wall_W", (0.3, depth, height), (-hw, 0, height / 2), mat),
    ]
    ceiling = utils.add_box("Ceiling", dims=(width, depth, 0.3),
                            location=(0, 0, height), coll=coll)
    utils.apply_material(ceiling, LIB.painted("ceil", (0.3, 0.31, 0.33)))
    return walls, ceiling


def steel_rack(coll, name, location, bays=4, levels=3, bay_w=2.0, depth=1.2,
               level_h=2.0):
    """A warehouse storage rack of uprights + horizontal beams."""
    parts = []
    total_w = bays * bay_w
    for b in range(bays + 1):
        x = location[0] + b * bay_w - total_w / 2
        for dy in (-depth / 2, depth / 2):
            up = utils.add_box(f"{name}_up", dims=(0.08, 0.08, levels * level_h),
                               location=(x, location[1] + dy,
                                         location[2] + levels * level_h / 2),
                               coll=coll)
            utils.apply_material(up, LIB.painted("rack", (0.85, 0.5, 0.1)))
            parts.append(up)
    for lv in range(1, levels + 1):
        beam = utils.add_box(f"{name}_beam", dims=(total_w, 0.06, 0.1),
                             location=(location[0], location[1] + depth / 2,
                                       location[2] + lv * level_h),
                             coll=coll)
        utils.apply_material(beam, LIB.painted("rack", (0.85, 0.5, 0.1)))
        parts.append(beam)
    return parts


def battery_module(coll, name, location, material=None):
    """A battery module: a metal tray packed with cells (instanced via array)."""
    tray = utils.add_box(f"{name}_tray", dims=(0.6, 0.4, 0.12),
                         location=location, coll=coll)
    utils.apply_material(tray, material or LIB.aluminum)
    utils.add_bevel(tray, 0.005, 2)
    # one cell, arrayed into a grid on top of the tray
    cell = utils.add_cylinder(f"{name}_cell", radius=0.0105, depth=0.07,
                              location=(location[0] - 0.25, location[1] - 0.15,
                                        location[2] + 0.09), coll=coll)
    utils.apply_material(cell, LIB.battery_cell)
    ax = utils.add_array(cell, 24, offset=(0.022, 0, 0))
    ay = utils.add_array(cell, 16, offset=(0, 0.022, 0))
    return tray, cell


def battery_pack(coll, name, location, modules_x=3, modules_y=2):
    """A pack = enclosure holding several modules."""
    case = utils.add_box(f"{name}_case", dims=(2.2, 1.6, 0.5), location=location,
                         coll=coll)
    utils.apply_material(case, LIB.painted("pack", (0.12, 0.13, 0.16)))
    utils.add_bevel(case, 0.01, 2)
    mods = []
    for ix in range(modules_x):
        for iy in range(modules_y):
            mx = location[0] - 0.7 + ix * 0.7
            my = location[1] - 0.4 + iy * 0.8
            t, c = battery_module(coll, f"{name}_m{ix}{iy}",
                                  (mx, my, location[2] + 0.32))
            mods.append(t)
    return case, mods


def hmi_screen(coll, name, location, rotation_deg=(90, 0, 0),
               rgb=(0.05, 0.4, 0.9)):
    """A wall/desk HMI monitor with an emissive screen + dark bezel."""
    bezel = utils.add_box(f"{name}_bezel", dims=(0.9, 0.06, 0.55),
                          location=location, coll=coll)
    bezel.rotation_euler = tuple(math.radians(a) for a in rotation_deg)
    utils.apply_material(bezel, LIB.painted("bezel", (0.02, 0.02, 0.02)))
    screen = utils.add_box(f"{name}_screen", dims=(0.82, 0.01, 0.48),
                           location=(location[0], location[1] - 0.04, location[2]),
                           coll=coll)
    screen.rotation_euler = tuple(math.radians(a) for a in rotation_deg)
    utils.apply_material(screen, LIB.screen(name, rgb, 5.0))
    return bezel, screen


def worker(coll, name, location, shirt=(0.1, 0.3, 0.6)):
    """A very low-poly stand-in figure (capsule body + sphere head)."""
    body = utils.add_cylinder(f"{name}_body", radius=0.22, depth=1.1,
                              location=(location[0], location[1],
                                        location[2] + 0.85), coll=coll)
    utils.apply_material(body, LIB.painted(f"{name}_shirt", shirt))
    head = utils.add_uv_sphere(f"{name}_head", radius=0.13,
                               location=(location[0], location[1],
                                         location[2] + 1.55), coll=coll)
    utils.apply_material(head, LIB.painted("skin", (0.8, 0.6, 0.5)))
    helmet = utils.add_uv_sphere(f"{name}_ppe", radius=0.15,
                                 location=(location[0], location[1],
                                           location[2] + 1.6), coll=coll)
    helmet.scale = (1, 1, 0.6)
    utils.apply_material(helmet, LIB.painted("helmet", (0.95, 0.8, 0.0)))
    utils.parent_to(head, body, keep_transform=True)
    utils.parent_to(helmet, body, keep_transform=True)
    return body
