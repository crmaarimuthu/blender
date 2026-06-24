"""
utils.py — Reusable Blender helpers shared by every module.

Scene / collection management, primitive creation, transform & keyframe helpers,
modifier helpers, and a couple of math conveniences. All functions are defensive
about the Blender 4.x API (socket renames, EEVEE-Next rename, etc.).
"""

import bpy
import math
import os
from mathutils import Vector, Euler


# --------------------------------------------------------------------------- #
#  Scene / collection management
# --------------------------------------------------------------------------- #
def clear_scene(keep_worlds=False):
    """Wipe all objects and orphan data so a build starts from a clean slate."""
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")

    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)

    # Purge orphan datablocks.
    for block in (bpy.data.meshes, bpy.data.curves, bpy.data.cameras,
                  bpy.data.lights, bpy.data.materials, bpy.data.images,
                  bpy.data.node_groups, bpy.data.particles, bpy.data.armatures):
        for db in list(block):
            if db.users == 0:
                block.remove(db)

    if not keep_worlds:
        for w in list(bpy.data.worlds):
            if w.users == 0:
                bpy.data.worlds.remove(w)


def get_collection(name, parent=None):
    """Get or create a collection, linked under `parent` (or the scene root)."""
    if name in bpy.data.collections:
        coll = bpy.data.collections[name]
    else:
        coll = bpy.data.collections.new(name)
    parent_coll = parent if parent else bpy.context.scene.collection
    if coll.name not in [c.name for c in parent_coll.children]:
        try:
            parent_coll.children.link(coll)
        except RuntimeError:
            pass
    return coll


def link_to_collection(obj, coll):
    """Move `obj` so it lives only in `coll`."""
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    coll.objects.link(obj)
    return obj


def move_tree_to_collection(objs, coll):
    for o in objs:
        link_to_collection(o, coll)


# --------------------------------------------------------------------------- #
#  Primitive creation (all return the created object)
# --------------------------------------------------------------------------- #
def add_cube(name, size=1.0, location=(0, 0, 0), scale=(1, 1, 1), coll=None):
    bpy.ops.mesh.primitive_cube_add(size=size, location=location)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    if coll:
        link_to_collection(obj, coll)
    return obj


def add_box(name, dims=(1, 1, 1), location=(0, 0, 0), coll=None):
    """Cube parameterised by full dimensions (metres)."""
    obj = add_cube(name, size=1.0, location=location,
                   scale=(dims[0] / 2, dims[1] / 2, dims[2] / 2), coll=coll)
    return obj


def add_cylinder(name, radius=0.5, depth=1.0, location=(0, 0, 0),
                 rotation=(0, 0, 0), verts=32, coll=None):
    bpy.ops.mesh.primitive_cylinder_add(radius=radius, depth=depth,
                                         location=location, rotation=rotation,
                                         vertices=verts)
    obj = bpy.context.active_object
    obj.name = name
    if coll:
        link_to_collection(obj, coll)
    return obj


def add_plane(name, size=1.0, location=(0, 0, 0), coll=None):
    bpy.ops.mesh.primitive_plane_add(size=size, location=location)
    obj = bpy.context.active_object
    obj.name = name
    if coll:
        link_to_collection(obj, coll)
    return obj


def add_uv_sphere(name, radius=0.5, location=(0, 0, 0), coll=None):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, location=location)
    obj = bpy.context.active_object
    obj.name = name
    if coll:
        link_to_collection(obj, coll)
    return obj


def add_empty(name, kind="PLAIN_AXES", location=(0, 0, 0), size=1.0, coll=None):
    bpy.ops.object.empty_add(type=kind, location=location, radius=size)
    obj = bpy.context.active_object
    obj.name = name
    if coll:
        link_to_collection(obj, coll)
    return obj


def add_bezier(name, points, location=(0, 0, 0), coll=None):
    """Create a bezier curve through a list of (x,y,z) control points."""
    curve = bpy.data.curves.new(name, type="CURVE")
    curve.dimensions = "3D"
    spline = curve.splines.new("BEZIER")
    spline.bezier_points.add(len(points) - 1)
    for i, co in enumerate(points):
        bp = spline.bezier_points[i]
        bp.co = co
        bp.handle_left_type = "AUTO"
        bp.handle_right_type = "AUTO"
    obj = bpy.data.objects.new(name, curve)
    obj.location = location
    (coll or bpy.context.scene.collection).objects.link(obj)
    return obj


# --------------------------------------------------------------------------- #
#  Transform / parenting
# --------------------------------------------------------------------------- #
def set_transform(obj, location=None, rotation_deg=None, scale=None):
    if location is not None:
        obj.location = location
    if rotation_deg is not None:
        obj.rotation_euler = Euler([math.radians(a) for a in rotation_deg], "XYZ")
    if scale is not None:
        obj.scale = scale
    return obj


def parent_to(child, parent, keep_transform=True):
    child.parent = parent
    if keep_transform:
        child.matrix_parent_inverse = parent.matrix_world.inverted()
    return child


def apply_material(obj, mat):
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    return obj


def shade_smooth(obj):
    for poly in obj.data.polygons:
        poly.use_smooth = True
    return obj


# --------------------------------------------------------------------------- #
#  Modifiers
# --------------------------------------------------------------------------- #
def add_bevel(obj, width=0.01, segments=2):
    m = obj.modifiers.new("Bevel", "BEVEL")
    m.width = width
    m.segments = segments
    m.harden_normals = True
    return m


def add_array(obj, count, offset=(1, 0, 0), use_relative=False):
    m = obj.modifiers.new("Array", "ARRAY")
    m.count = count
    if use_relative:
        m.use_relative_offset = True
        m.relative_offset_displace = offset
    else:
        m.use_relative_offset = False
        m.use_constant_offset = True
        m.constant_offset_displace = offset
    return m


def add_solidify(obj, thickness=0.02):
    m = obj.modifiers.new("Solidify", "SOLIDIFY")
    m.thickness = thickness
    return m


def add_subsurf(obj, levels=2, render_levels=3):
    m = obj.modifiers.new("Subsurf", "SUBSURF")
    m.levels = levels
    m.render_levels = render_levels
    return m


# --------------------------------------------------------------------------- #
#  Keyframe helpers
# --------------------------------------------------------------------------- #
def key_location(obj, frame, location, interp="BEZIER"):
    obj.location = location
    obj.keyframe_insert("location", frame=frame)
    _set_interp(obj, "location", frame, interp)


def key_rotation(obj, frame, rotation_deg, interp="BEZIER"):
    obj.rotation_euler = Euler([math.radians(a) for a in rotation_deg], "XYZ")
    obj.keyframe_insert("rotation_euler", frame=frame)
    _set_interp(obj, "rotation_euler", frame, interp)


def key_scale(obj, frame, scale, interp="BEZIER"):
    obj.scale = scale
    obj.keyframe_insert("scale", frame=frame)
    _set_interp(obj, "scale", frame, interp)


def key_value(data, data_path, frame, value, index=-1, interp="BEZIER"):
    """Keyframe an arbitrary property (e.g. a node input default_value)."""
    if index >= 0:
        data.path_resolve(data_path.rsplit(".", 1)[0])  # validate
    setattr_path(data, data_path, value, index)
    data.keyframe_insert(data_path, frame=frame, index=index)


def setattr_path(data, data_path, value, index=-1):
    if index >= 0:
        cur = list(getattr_path(data, data_path))
        cur[index] = value
        _assign_path(data, data_path, cur)
    else:
        _assign_path(data, data_path, value)


def getattr_path(data, data_path):
    return data.path_resolve(data_path)


def _assign_path(data, data_path, value):
    if "." in data_path:
        owner_path, attr = data_path.rsplit(".", 1)
        owner = data.path_resolve(owner_path)
    else:
        owner, attr = data, data_path
    setattr(owner, attr, value)


# --- Version-compatible F-curve access --------------------------------------
# Blender 4.4+ / 5.x replaced the flat `action.fcurves` collection with
# "Slotted Actions": F-curves now live under action.layers -> strips ->
# channelbags. `fcurves_for()` yields the F-curves of an animated datablock
# (object, curve data, node tree, camera data, ...) on every Blender version.
def fcurves_for(owner):
    """Return a list of F-curves for the active action of `owner`.

    `owner` is anything with `.animation_data` (Object, Curve, NodeTree, ...).
    Works on legacy (<=4.3) and slotted (4.4+/5.x) Actions.
    """
    ad = getattr(owner, "animation_data", None)
    if ad is None or ad.action is None:
        return []
    action = ad.action

    # Legacy flat collection (hasattr returns False on 5.x where it was removed).
    if hasattr(action, "fcurves"):
        try:
            return list(action.fcurves)
        except Exception:
            pass

    # Slotted actions: walk layers -> strips -> channelbags.
    out = []
    slot = getattr(ad, "action_slot", None)
    for layer in getattr(action, "layers", []):
        for strip in getattr(layer, "strips", []):
            cb = None
            if slot is not None and hasattr(strip, "channelbag"):
                try:
                    cb = strip.channelbag(slot)
                except Exception:
                    cb = None
            if cb is not None:
                out.extend(cb.fcurves)
            elif hasattr(strip, "channelbags"):
                for c in strip.channelbags:
                    out.extend(c.fcurves)
    return out


def find_fcurve(owner, data_path, index=-1):
    """Find a single F-curve by data_path (and optional array index)."""
    for fc in fcurves_for(owner):
        if fc.data_path == data_path and (index < 0 or fc.array_index == index):
            return fc
    return None


def _set_interp(obj, data_path, frame, interp):
    for fc in fcurves_for(obj):
        if fc.data_path == data_path:
            for kp in fc.keyframe_points:
                if abs(kp.co.x - frame) < 0.5:
                    kp.interpolation = interp


# F-curve interpolation vs. easing are two distinct enums. Callers sometimes
# pass an interpolation keyword (e.g. "LINEAR") in the easing slot, so we route
# the value to whichever enum it belongs to.
_INTERP_TYPES = {"CONSTANT", "LINEAR", "BEZIER", "SINE", "QUAD", "CUBIC",
                 "QUART", "QUINT", "EXPO", "CIRC", "BACK", "BOUNCE", "ELASTIC"}
_EASING_TYPES = {"AUTO", "EASE_IN", "EASE_OUT", "EASE_IN_OUT"}


def set_easing(obj, data_path, easing="EASE_IN_OUT", interp="BEZIER"):
    """Apply interpolation/easing to every keyframe of a property.

    `easing` may be an easing keyword (EASE_IN_OUT, ...) OR an interpolation
    keyword (LINEAR, CONSTANT, ...); we detect and apply it correctly.
    """
    for fc in fcurves_for(obj):
        if fc.data_path != data_path:
            continue
        for kp in fc.keyframe_points:
            if easing in _INTERP_TYPES:
                kp.interpolation = easing            # value was really an interp
            else:
                kp.interpolation = interp
                if easing in _EASING_TYPES:
                    try:
                        kp.easing = easing
                    except Exception:
                        pass


def add_noise_modifier(obj, data_path, index, strength=0.1, scale=20.0, phase=0.0):
    """Add an F-Curve noise modifier — the basis for handheld camera shake."""
    if not obj.animation_data:
        obj.animation_data_create()
    # Inserting a keyframe creates the action/slot/channelbag/fcurve for us
    # (manual action creation does not set up slots on 4.4+).
    obj.keyframe_insert(data_path, frame=bpy.context.scene.frame_start, index=index)
    fc = find_fcurve(obj, data_path, index)
    if fc is None:
        return None
    nm = fc.modifiers.new("NOISE")
    nm.strength = strength
    nm.scale = scale
    nm.phase = phase
    return nm


# --------------------------------------------------------------------------- #
#  Asset import (optional external models)
# --------------------------------------------------------------------------- #
def import_asset(filepath, location=(0, 0, 0), coll=None):
    """Import an .fbx/.glb/.obj if it exists; return list of new objects or []."""
    if not os.path.isfile(filepath):
        return []
    before = set(bpy.data.objects)
    ext = os.path.splitext(filepath)[1].lower()
    try:
        if ext == ".fbx":
            bpy.ops.import_scene.fbx(filepath=filepath)
        elif ext in (".glb", ".gltf"):
            bpy.ops.import_scene.gltf(filepath=filepath)
        elif ext == ".obj":
            bpy.ops.wm.obj_import(filepath=filepath)
        else:
            return []
    except Exception as exc:  # pragma: no cover
        print(f"[import_asset] failed for {filepath}: {exc}")
        return []
    new = [o for o in bpy.data.objects if o not in before]
    for o in new:
        o.location = Vector(o.location) + Vector(location)
        if coll:
            link_to_collection(o, coll)
    return new


# --------------------------------------------------------------------------- #
#  Misc math
# --------------------------------------------------------------------------- #
def lerp(a, b, t):
    return a + (b - a) * t


def remap(v, in_min, in_max, out_min, out_max):
    if in_max == in_min:
        return out_min
    return out_min + (v - in_min) * (out_max - out_min) / (in_max - in_min)
