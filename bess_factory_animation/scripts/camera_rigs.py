"""
camera_rigs.py — Cinematic camera rigs.

A `CameraRig` base class wraps a camera + an animation target, with physically
based focal length, sensor size, DOF and motion-blur friendly defaults. Concrete
rigs:

  - DroneRig    : follows a bezier path, with a speed-ramp via the path eval time
  - DollyRig    : linear track between two points on a rail empty
  - CraneRig    : a boom arm (base -> pivot -> camera) that booms/orbits
  - HandheldRig : locked position + procedural F-curve noise (camera shake)

Plus helpers:
  - add_camera_shake()  : F-curve noise modifiers on loc/rot
  - focus_pull()        : animate dof.focus_distance between frames
  - aim_constraint()    : Track-To a target empty
"""

import bpy
import math
from mathutils import Vector

import utils


class CameraRig:
    """Base rig: owns a camera object and an optional aim target."""

    def __init__(self, name, coll=None, lens=35.0, sensor=36.0,
                 fstop=2.8, focus_distance=10.0):
        self.name = name
        self.coll = coll or bpy.context.scene.collection
        cam_data = bpy.data.cameras.new(name + "_cam")
        cam_data.lens = lens
        cam_data.sensor_width = sensor
        cam_data.dof.use_dof = True
        cam_data.dof.aperture_fstop = fstop
        cam_data.dof.focus_distance = focus_distance
        self.camera = bpy.data.objects.new(name, cam_data)
        self.coll.objects.link(self.camera)
        self.target = None

    # -- aiming -------------------------------------------------------------- #
    def make_target(self, location=(0, 0, 0)):
        self.target = utils.add_empty(self.name + "_target", "SPHERE",
                                      location=location, size=0.3, coll=self.coll)
        self.aim()
        return self.target

    def aim(self):
        if self.target is None:
            return
        c = self.camera.constraints.new("TRACK_TO")
        c.target = self.target
        c.track_axis = "TRACK_NEGATIVE_Z"
        c.up_axis = "UP_Y"

    # -- dof ----------------------------------------------------------------- #
    def set_fstop(self, fstop):
        self.camera.data.dof.aperture_fstop = fstop

    def focus_pull(self, frame_a, dist_a, frame_b, dist_b, interp="BEZIER"):
        """Rack focus from dist_a to dist_b between two frames."""
        dof = self.camera.data.dof
        dof.focus_distance = dist_a
        dof.keyframe_insert("focus_distance", frame=frame_a)
        dof.focus_distance = dist_b
        dof.keyframe_insert("focus_distance", frame=frame_b)
        self._ease("focus_distance", interp)

    def _ease(self, data_path, interp):
        cam = self.camera.data
        for fc in utils.fcurves_for(cam):
            if data_path in fc.data_path:
                for kp in fc.keyframe_points:
                    kp.interpolation = interp
                    kp.easing = "EASE_IN_OUT"

    def activate(self):
        bpy.context.scene.camera = self.camera


# --------------------------------------------------------------------------- #
#  Drone rig — bezier path follow with speed ramp
# --------------------------------------------------------------------------- #
class DroneRig(CameraRig):
    def __init__(self, name, path_points, coll=None, **kw):
        super().__init__(name, coll=coll, **kw)
        self.path = utils.add_bezier(name + "_path", path_points, coll=self.coll)
        self.path.data.use_path = True
        self._attach_follow()

    def _attach_follow(self):
        con = self.camera.constraints.new("FOLLOW_PATH")
        con.target = self.path
        con.use_curve_follow = True
        con.forward_axis = "FORWARD_Y"
        con.up_axis = "UP_Z"
        self.follow = con

    def animate(self, frame_start, frame_end, speed_ramp=True):
        """Animate path eval_time so the camera flies the curve.

        With speed_ramp=True the eval_time curve is eased (slow-in/slow-out) for a
        physically plausible drone accel/decel.
        """
        path_data = self.path.data
        path_data.eval_time = 0.0
        path_data.keyframe_insert("eval_time", frame=frame_start)
        path_data.eval_time = path_data.path_duration
        path_data.keyframe_insert("eval_time", frame=frame_end)
        for fc in utils.fcurves_for(path_data):
            if fc.data_path == "eval_time":
                for kp in fc.keyframe_points:
                    kp.interpolation = "BEZIER" if speed_ramp else "LINEAR"
                    kp.easing = "EASE_IN_OUT"


# --------------------------------------------------------------------------- #
#  Dolly rig — linear track
# --------------------------------------------------------------------------- #
class DollyRig(CameraRig):
    def __init__(self, name, coll=None, **kw):
        super().__init__(name, coll=coll, **kw)
        self.rail = utils.add_empty(name + "_rail", "ARROWS", size=0.5,
                                    coll=self.coll)
        utils.parent_to(self.camera, self.rail, keep_transform=False)

    def track(self, frame_start, pos_start, frame_end, pos_end, interp="BEZIER"):
        utils.key_location(self.rail, frame_start, pos_start, interp)
        utils.key_location(self.rail, frame_end, pos_end, interp)
        utils.set_easing(self.rail, "location", "EASE_IN_OUT", interp)


# --------------------------------------------------------------------------- #
#  Crane rig — boom arm: base -> pivot -> camera
# --------------------------------------------------------------------------- #
class CraneRig(CameraRig):
    def __init__(self, name, base_location=(0, 0, 0), arm_length=6.0,
                 coll=None, **kw):
        super().__init__(name, coll=coll, **kw)
        self.base = utils.add_empty(name + "_base", "CIRCLE", size=1.0,
                                    location=base_location, coll=self.coll)
        self.pivot = utils.add_empty(name + "_pivot", "SINGLE_ARROW", size=1.5,
                                     location=base_location, coll=self.coll)
        utils.parent_to(self.pivot, self.base, keep_transform=False)
        self.camera.location = (0, arm_length, 0)
        utils.parent_to(self.camera, self.pivot, keep_transform=False)

    def boom(self, frame_start, tilt_start, frame_end, tilt_end):
        """Boom up/down by rotating the pivot on X (degrees)."""
        utils.key_rotation(self.pivot, frame_start, (tilt_start, 0, 0))
        utils.key_rotation(self.pivot, frame_end, (tilt_end, 0, 0))
        utils.set_easing(self.pivot, "rotation_euler", "EASE_IN_OUT")

    def orbit(self, frame_start, yaw_start, frame_end, yaw_end):
        """Orbit around the base by rotating it on Z (degrees)."""
        utils.key_rotation(self.base, frame_start, (0, 0, yaw_start))
        utils.key_rotation(self.base, frame_end, (0, 0, yaw_end))
        utils.set_easing(self.base, "rotation_euler", "EASE_IN_OUT")


# --------------------------------------------------------------------------- #
#  Handheld rig — fixed + procedural shake
# --------------------------------------------------------------------------- #
class HandheldRig(CameraRig):
    def __init__(self, name, location, look_at=(0, 0, 0), coll=None, **kw):
        super().__init__(name, coll=coll, **kw)
        self.camera.location = location
        self.make_target(look_at)
        add_camera_shake(self.camera, intensity="heavy")


# --------------------------------------------------------------------------- #
#  Shared helpers
# --------------------------------------------------------------------------- #
_SHAKE_PRESETS = {
    "none":  dict(loc=0.0,  rot=0.0,   scale=18),
    "light": dict(loc=0.012, rot=0.002, scale=22),
    "medium":dict(loc=0.03, rot=0.005, scale=18),
    "heavy": dict(loc=0.06, rot=0.010, scale=14),
}


def add_camera_shake(camera, intensity="light", seed_spread=11.0):
    """Add F-curve noise to camera loc & rot to simulate handheld operation."""
    preset = _SHAKE_PRESETS.get(intensity, _SHAKE_PRESETS["light"])
    if preset["loc"] <= 0 and preset["rot"] <= 0:
        return
    for axis in range(3):
        if preset["loc"] > 0:
            utils.add_noise_modifier(camera, "location", axis,
                                     strength=preset["loc"],
                                     scale=preset["scale"],
                                     phase=axis * seed_spread)
        if preset["rot"] > 0:
            utils.add_noise_modifier(camera, "rotation_euler", axis,
                                     strength=preset["rot"],
                                     scale=preset["scale"] * 0.8,
                                     phase=100 + axis * seed_spread)


def aim_constraint(camera, target):
    c = camera.constraints.new("TRACK_TO")
    c.target = target
    c.track_axis = "TRACK_NEGATIVE_Z"
    c.up_axis = "UP_Y"
    return c


# --------------------------------------------------------------------------- #
#  Factory — build the right rig for a scene definition
# --------------------------------------------------------------------------- #
def build_rig_for_scene(scene_def, coll, look_at=(0, 0, 1.5),
                        cam_location=(12, -12, 6), path_points=None,
                        fstop=2.8):
    """Return an activated rig appropriate to scene_def.rig."""
    rig_kind = scene_def.rig
    name = f"CAM_{scene_def.name}"

    if rig_kind == "drone":
        pts = path_points or [(-30, -30, 30), (0, -10, 18), (20, 15, 8)]
        rig = DroneRig(name, pts, coll=coll, lens=28, fstop=fstop)
        rig.make_target(look_at)
        rig.animate(scene_def.frame_start, scene_def.frame_end, speed_ramp=True)
        add_camera_shake(rig.camera, "light")

    elif rig_kind == "dolly":
        rig = DollyRig(name, coll=coll, lens=50, fstop=fstop)
        rig.make_target(look_at)
        a = (cam_location[0] - 6, cam_location[1], cam_location[2])
        b = (cam_location[0] + 6, cam_location[1], cam_location[2])
        rig.track(scene_def.frame_start, a, scene_def.frame_end, b)

    elif rig_kind == "crane":
        rig = CraneRig(name, base_location=(0, 0, 0.5), arm_length=10,
                       coll=coll, lens=35, fstop=fstop)
        rig.make_target(look_at)
        rig.boom(scene_def.frame_start, 70, scene_def.frame_end, 25)
        rig.orbit(scene_def.frame_start, -25, scene_def.frame_end, 25)
        add_camera_shake(rig.camera, "light")

    elif rig_kind == "handheld":
        rig = HandheldRig(name, cam_location, look_at=look_at, coll=coll,
                          lens=35, fstop=fstop)

    else:
        rig = CameraRig(name, coll=coll)
        rig.camera.location = cam_location
        rig.make_target(look_at)

    rig.activate()
    return rig
