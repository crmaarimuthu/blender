"""
animation.py — Reusable motion systems.

  - follow_path()        : constrain any object to a curve and animate eval_time
  - RobotArm             : a procedural 6-DOF arm with keyframeable joints + IK opt
  - agv_route()          : an AGV that follows a floor path with wheel spin
  - conveyor_belt()      : looping UV / texture scroll + parts riding the belt
  - spin()               : continuous rotation driver (wheels, turbines, fans)
  - wheel_roll_driver()  : rotation locked to forward travel distance
"""

import bpy
import math
from mathutils import Vector

import utils


# --------------------------------------------------------------------------- #
#  Path following
# --------------------------------------------------------------------------- #
def follow_path(obj, curve, frame_start, frame_end, follow_rotation=True,
                forward="FORWARD_Y", up="UP_Z", ease=True, offset=0.0):
    """Make `obj` travel along `curve` over a frame range via eval_time."""
    curve.data.use_path = True
    con = obj.constraints.new("FOLLOW_PATH")
    con.target = curve
    con.use_curve_follow = follow_rotation
    con.forward_axis = forward
    con.up_axis = up
    cdata = curve.data
    cdata.eval_time = offset
    cdata.keyframe_insert("eval_time", frame=frame_start)
    cdata.eval_time = cdata.path_duration + offset
    cdata.keyframe_insert("eval_time", frame=frame_end)
    for fc in utils.fcurves_for(cdata):
        if fc.data_path == "eval_time":
            for kp in fc.keyframe_points:
                kp.interpolation = "BEZIER" if ease else "LINEAR"
                if ease:
                    kp.easing = "EASE_IN_OUT"
    return con


# --------------------------------------------------------------------------- #
#  Robot arm (procedural 6-DOF)
# --------------------------------------------------------------------------- #
class RobotArm:
    """A stylised industrial 6-axis robot built from empties + link meshes.

    Joints are empties parented in a chain; you keyframe joint angles directly,
    or call `point_at()` for a simple 2-bone planar IK on J2/J3.
    """

    LINK_LENGTHS = [0.6, 1.4, 1.2, 0.5, 0.3]   # base..wrist

    def __init__(self, name, base_location=(0, 0, 0), material=None, coll=None):
        self.name = name
        self.coll = coll or bpy.context.scene.collection
        self.mat = material
        self.joints = []
        self.links = []
        self._build(base_location)

    def _build(self, base_location):
        # Base
        base = utils.add_cylinder(f"{self.name}_base", radius=0.45, depth=0.4,
                                  location=base_location, coll=self.coll)
        self._mat(base)
        prev = utils.add_empty(f"{self.name}_J0", "ARROWS", size=0.4,
                               location=base_location, coll=self.coll)
        utils.parent_to(prev, base, keep_transform=False)
        self.joints.append(prev)

        z = base_location[2] + 0.4
        for i, length in enumerate(self.LINK_LENGTHS):
            joint = utils.add_empty(f"{self.name}_J{i+1}", "ARROWS", size=0.3,
                                    coll=self.coll)
            joint.location = (0, 0, 0 if i else 0.2)
            utils.parent_to(joint, prev, keep_transform=False)
            # link mesh from this joint upward
            link = utils.add_box(f"{self.name}_L{i+1}",
                                 dims=(0.22, 0.22, length), coll=self.coll)
            link.location = (0, 0, length / 2)
            utils.parent_to(link, joint, keep_transform=False)
            self._mat(link)
            self.links.append(link)
            # next joint sits at the far end of this link
            prev = utils.add_empty(f"{self.name}_J{i+1}b", "PLAIN_AXES",
                                   size=0.2, coll=self.coll)
            prev.location = (0, 0, length)
            utils.parent_to(prev, joint, keep_transform=False)
            self.joints.append(joint)
        # End effector / gripper
        self.tcp = utils.add_box(f"{self.name}_TCP", dims=(0.3, 0.3, 0.15),
                                 coll=self.coll)
        utils.parent_to(self.tcp, prev, keep_transform=False)
        self._mat(self.tcp)

    def _mat(self, obj):
        if self.mat:
            utils.apply_material(obj, self.mat)

    def key_pose(self, frame, angles_deg):
        """Keyframe a list of joint angles (deg). angles map to joints[1..]."""
        for j, ang in zip(self.joints[1:], angles_deg):
            # rotate each joint about an alternating axis for a believable arm
            idx = self.joints.index(j)
            axis = (0, 0, ang) if idx == 1 else (ang, 0, 0)
            utils.key_rotation(j, frame, axis)

    def animate_cycle(self, frame_start, frame_end, poses):
        """Distribute a list of pose angle-lists evenly across the range."""
        n = len(poses)
        if n < 2:
            return
        for i, pose in enumerate(poses):
            f = utils.lerp(frame_start, frame_end, i / (n - 1))
            self.key_pose(int(f), pose)


# --------------------------------------------------------------------------- #
#  AGV (automated guided vehicle)
# --------------------------------------------------------------------------- #
def build_agv(name, location=(0, 0, 0), material=None, payload=None, coll=None):
    """A low flat AGV chassis with 4 wheels and an optional payload on top."""
    coll = coll or bpy.context.scene.collection
    body = utils.add_box(f"{name}_body", dims=(1.4, 2.0, 0.35),
                         location=(location[0], location[1], location[2] + 0.25),
                         coll=coll)
    if material:
        utils.apply_material(body, material)
    utils.add_bevel(body, 0.03, 2)
    wheels = []
    for wx, wy in [(-0.6, 0.7), (0.6, 0.7), (-0.6, -0.7), (0.6, -0.7)]:
        w = utils.add_cylinder(f"{name}_wheel", radius=0.18, depth=0.12,
                               location=(location[0] + wx, location[1] + wy,
                                         location[2] + 0.18),
                               rotation=(0, math.radians(90), 0), coll=coll)
        utils.parent_to(w, body, keep_transform=True)
        wheels.append(w)
    if payload:
        utils.parent_to(payload, body, keep_transform=True)
    return body, wheels


def agv_route(agv_body, wheels, points, frame_start, frame_end, coll=None):
    """Route an AGV along floor points with looking-ahead heading + wheel spin."""
    coll = coll or bpy.context.scene.collection
    path = utils.add_bezier(agv_body.name + "_route", points, coll=coll)
    follow_path(agv_body, path, frame_start, frame_end, follow_rotation=True,
                forward="FORWARD_Y", up="UP_Z", ease=True)
    for w in wheels:
        spin(w, frame_start, frame_end, turns=8, axis="X")
    return path


# --------------------------------------------------------------------------- #
#  Conveyor belt
# --------------------------------------------------------------------------- #
def conveyor_belt(name, length=6.0, width=1.2, location=(0, 0, 0.5),
                  material=None, coll=None):
    """A belt surface whose material UVs scroll to fake motion."""
    coll = coll or bpy.context.scene.collection
    belt = utils.add_box(f"{name}_belt", dims=(width, length, 0.08),
                         location=location, coll=coll)
    if material is None:
        material = bpy.data.materials.new(f"M_{name}_belt")
        material.use_nodes = True
    utils.apply_material(belt, material)
    # rollers
    rollers = []
    for end in (-length / 2, length / 2):
        r = utils.add_cylinder(f"{name}_roller", radius=0.12, depth=width,
                               location=(location[0], location[1] + end,
                                         location[2] - 0.04),
                               rotation=(0, math.radians(90), 0), coll=coll)
        rollers.append(r)
    return belt, material, rollers


def scroll_belt_uv(material, frame_start, frame_end, speed=4.0):
    """Animate a Mapping node's Y location to scroll the belt texture."""
    nt = material.node_tree
    if "Image Texture" not in nt.nodes and not any(
            n.type == "TEX_IMAGE" for n in nt.nodes):
        # add a simple checker so the scroll is visible
        bsdf = nt.nodes.get("Principled BSDF")
        checker = nt.nodes.new("ShaderNodeTexChecker")
        checker.inputs["Scale"].default_value = 20
        mapping = nt.nodes.new("ShaderNodeMapping")
        texco = nt.nodes.new("ShaderNodeTexCoord")
        nt.links.new(texco.outputs["UV"], mapping.inputs["Vector"])
        nt.links.new(mapping.outputs["Vector"], checker.inputs["Vector"])
        if bsdf:
            nt.links.new(checker.outputs["Color"], bsdf.inputs["Base Color"])
    else:
        mapping = next((n for n in nt.nodes if n.type == "MAPPING"), None)
        if mapping is None:
            mapping = nt.nodes.new("ShaderNodeMapping")
    loc = mapping.inputs["Location"]
    loc.default_value[1] = 0.0
    loc.keyframe_insert("default_value", index=1, frame=frame_start)
    loc.default_value[1] = speed
    loc.keyframe_insert("default_value", index=1, frame=frame_end)
    # make it linear so the belt moves at constant speed
    for fc in utils.fcurves_for(nt):
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"


def parts_on_belt(part_factory, count, length, frame_start, frame_end,
                  location=(0, 0, 0.6), spacing=None, coll=None):
    """Spawn `count` parts and slide them along the belt's Y over the range."""
    coll = coll or bpy.context.scene.collection
    spacing = spacing or (length / count)
    parts = []
    for i in range(count):
        p = part_factory(i)
        start_y = location[1] - length / 2 - i * spacing
        end_y = start_y + length + count * spacing
        utils.key_location(p, frame_start,
                           (location[0], start_y, location[2]), interp="LINEAR")
        utils.key_location(p, frame_end,
                           (location[0], end_y, location[2]), interp="LINEAR")
        parts.append(p)
    return parts


# --------------------------------------------------------------------------- #
#  Continuous rotation
# --------------------------------------------------------------------------- #
def spin(obj, frame_start, frame_end, turns=1.0, axis="Z"):
    """Keyframe a constant-speed rotation (linear) over the range."""
    idx = {"X": 0, "Y": 1, "Z": 2}[axis]
    rot = list(obj.rotation_euler)
    rot[idx] = 0.0
    obj.rotation_euler = rot
    obj.keyframe_insert("rotation_euler", index=idx, frame=frame_start)
    rot[idx] = math.radians(360 * turns)
    obj.rotation_euler = rot
    obj.keyframe_insert("rotation_euler", index=idx, frame=frame_end)
    for fc in utils.fcurves_for(obj):
        if fc.data_path == "rotation_euler" and fc.array_index == idx:
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"


def spin_driver(obj, rpm=30.0, axis="Z"):
    """Add a driver that rotates forever based on frame (good for turbines)."""
    idx = {"X": 0, "Y": 1, "Z": 2}[axis]
    fcurve = obj.driver_add("rotation_euler", idx)
    drv = fcurve.driver
    drv.type = "SCRIPTED"
    drv.expression = f"frame * {math.radians(rpm * 6) / 24:.6f}"  # rpm@24fps
    return fcurve


def wheel_roll_driver(wheel, body, radius=0.18, axis="X"):
    """Lock a wheel's spin to the forward distance of `body` (no slip)."""
    idx = {"X": 0, "Y": 1, "Z": 2}[axis]
    fcurve = wheel.driver_add("rotation_euler", idx)
    drv = fcurve.driver
    drv.type = "SCRIPTED"
    var = drv.variables.new()
    var.name = "y"
    var.type = "TRANSFORMS"
    tgt = var.targets[0]
    tgt.id = body
    tgt.transform_type = "LOC_Y"
    tgt.transform_space = "WORLD_SPACE"
    drv.expression = f"y / {radius:.5f}"
    return fcurve
