"""
render.py — render configuration, optimization, and the VSE final edit.

Render side:
  - configure_format()    : 4K / 24fps / H.264 MPEG-4 output
  - configure_cycles()    : 512 adaptive samples, OptiX/OIDN denoise, motion blur,
                            persistent data, render layers, cryptomatte
  - configure_eevee()     : fast preview engine
  - configure_gpu()       : enable all OptiX/CUDA/HIP/Metal devices
  - add_shadow_catcher()  : turn an object into a shadow catcher (Cycles)
  - render_scene_range()  : render a SceneDef's frame range to renders/

Edit side (VSE):
  - build_vse_edit()      : assemble per-scene clips with dissolves, titles,
                            subtitles and the audio bed, then set the master
                            output for edit/final_master.mp4
"""

import os
import bpy

from config import CFG, PATHS, SCENES, scene_by_index


# --------------------------------------------------------------------------- #
#  Output format
# --------------------------------------------------------------------------- #
def video_output_available(scene=None):
    """True if this Blender build can write FFmpeg video directly."""
    scene = scene or bpy.context.scene
    ims = scene.render.image_settings
    # Blender 5.x: FFMPEG lives under media_type='VIDEO'.
    if hasattr(ims, "media_type"):
        try:
            ims.media_type = "VIDEO"
        except Exception:
            pass
    fmt_items = ims.bl_rna.properties["file_format"].enum_items.keys()
    return "FFMPEG" in fmt_items


def _set_video_format(r):
    """Configure FFmpeg H.264/MPEG-4 output. Returns True on success."""
    ims = r.image_settings
    # Blender 5.x split media type from format — select VIDEO first.
    if hasattr(ims, "media_type"):
        try:
            ims.media_type = "VIDEO"
        except Exception:
            pass
    try:
        ims.file_format = "FFMPEG"
    except TypeError:
        return False
    r.ffmpeg.format = CFG.VIDEO_CONTAINER          # MPEG4
    r.ffmpeg.codec = CFG.VIDEO_CODEC               # H264
    r.ffmpeg.constant_rate_factor = "HIGH"
    r.ffmpeg.ffmpeg_preset = "GOOD"
    r.ffmpeg.gopsize = 18
    r.ffmpeg.audio_codec = "AAC"
    r.ffmpeg.audio_bitrate = 192
    return True


def _set_png_sequence(r):
    """Fallback still-image output (always supported)."""
    ims = r.image_settings
    if hasattr(ims, "media_type"):
        try:
            ims.media_type = "IMAGE"
        except Exception:
            pass
    ims.file_format = "PNG"
    ims.color_mode = "RGB"
    ims.color_depth = "8"


# Track how the last configure_format resolved video output so callers
# (render_scene_range) know whether to point at an .mp4 or a frames folder.
LAST_FORMAT_IS_VIDEO = True


def configure_format(scene=None, video=True):
    global LAST_FORMAT_IS_VIDEO
    scene = scene or bpy.context.scene
    r = scene.render
    r.resolution_x = CFG.RES_X
    r.resolution_y = CFG.RES_Y
    r.resolution_percentage = CFG.RES_PERCENT
    r.fps = CFG.FPS
    scene.frame_start = 1
    scene.frame_end = CFG.TOTAL_FRAMES

    if video:
        if _set_video_format(r):
            LAST_FORMAT_IS_VIDEO = True
        else:
            print("[render] FFmpeg video output unavailable on this Blender "
                  "build — falling back to a PNG image sequence.")
            _set_png_sequence(r)
            LAST_FORMAT_IS_VIDEO = False
    else:
        ims = r.image_settings
        if hasattr(ims, "media_type"):
            try:
                ims.media_type = "IMAGE"
            except Exception:
                pass
        ims.file_format = "OPEN_EXR_MULTILAYER" if CFG.SAVE_EXR else CFG.FILE_FORMAT
        if ims.file_format == "PNG":
            ims.color_depth = "16"
        LAST_FORMAT_IS_VIDEO = False


# --------------------------------------------------------------------------- #
#  Engines
# --------------------------------------------------------------------------- #
def configure_cycles(scene=None, samples=None):
    scene = scene or bpy.context.scene
    scene.render.engine = "CYCLES"
    c = scene.cycles
    c.samples = samples or CFG.CYCLES_SAMPLES
    c.use_adaptive_sampling = True
    c.adaptive_threshold = CFG.ADAPTIVE_THRESHOLD
    c.adaptive_min_samples = 0
    c.use_denoising = True
    # Prefer OptiX, fall back to OpenImageDenoise.
    try:
        c.denoiser = "OPTIX"
    except TypeError:
        c.denoiser = "OPENIMAGEDENOISE"
    c.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    c.denoising_use_gpu = True

    # Volumetrics
    c.volume_step_rate = 1.0
    c.volume_max_steps = 1024

    # Performance
    scene.render.use_persistent_data = True
    c.use_light_tree = True

    # Motion blur + DOF
    scene.render.use_motion_blur = True
    scene.render.motion_blur_shutter = CFG.MOTION_BLUR_SHUTTER

    # Color management
    scene.view_settings.view_transform = "AgX" if _has_agx() else "Filmic"
    scene.view_settings.look = "AgX - Medium High Contrast" if _has_agx() else "Medium High Contrast"

    _enable_render_layers(scene)
    print(f"[render] Cycles configured @ {c.samples} samples.")


def _has_agx():
    try:
        return "AgX" in [t.name for t in bpy.context.scene.view_settings.bl_rna.
                         properties["view_transform"].enum_items]
    except Exception:
        return False


def configure_eevee(scene=None, samples=None, fast=True):
    """Configure EEVEE for fast preview. `fast=True` trims everything expensive
    (samples, volumetrics, motion blur, raytracing) so software EEVEE (no GPU)
    is usable."""
    scene = scene or bpy.context.scene
    # EEVEE Next (4.2+) vs legacy EEVEE engine id
    for eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            scene.render.engine = eng
            break
        except TypeError:
            continue
    ev = scene.eevee
    n_samples = samples or CFG.PREVIEW_SAMPLES

    def _try(setter):
        try:
            setter()
        except Exception:
            pass

    _try(lambda: setattr(ev, "taa_render_samples", n_samples))
    _try(lambda: setattr(ev, "use_gtao", True))

    if fast:
        # Kill the big cost centres for software rendering.
        _try(lambda: setattr(ev, "use_raytracing", False))
        _try(lambda: setattr(ev, "use_volumetric_shadows", False))
        # Lower volumetric resolution / disable the world volume cheaply.
        if not CFG.PREVIEW_VOLUMETRICS:
            _disable_world_volume(scene)
        scene.render.use_motion_blur = CFG.PREVIEW_MOTION_BLUR
        # Lower res for preview.
        scene.render.resolution_x = CFG.PREVIEW_RES_X
        scene.render.resolution_y = CFG.PREVIEW_RES_Y
        scene.render.resolution_percentage = CFG.PREVIEW_PERCENT
    else:
        scene.render.use_motion_blur = True

    print(f"[render] EEVEE configured ({n_samples} samples, "
          f"{scene.render.resolution_x}x{scene.render.resolution_y}, "
          f"fast={fast}).")


def _disable_world_volume(scene):
    """Mute the world's Principled Volume so EEVEE skips costly fog."""
    w = scene.world
    if not w or not w.use_nodes:
        return
    out = next((n for n in w.node_tree.nodes if n.type == "OUTPUT_WORLD"), None)
    if out and out.inputs.get("Volume") and out.inputs["Volume"].is_linked:
        for link in list(out.inputs["Volume"].links):
            w.node_tree.links.remove(link)


def _enable_render_layers(scene):
    """Enable the passes used by the compositor + cryptomatte."""
    vl = scene.view_layers[0]
    vl.use_pass_combined = True
    vl.use_pass_z = True
    vl.use_pass_mist = True
    vl.use_pass_normal = True
    # Cryptomatte
    vl.use_pass_cryptomatte_object = True
    vl.use_pass_cryptomatte_material = True
    vl.pass_cryptomatte_depth = 6


# --------------------------------------------------------------------------- #
#  GPU
# --------------------------------------------------------------------------- #
def configure_gpu():
    prefs = bpy.context.preferences
    if "cycles" not in prefs.addons:
        try:
            bpy.ops.preferences.addon_enable(module="cycles")
        except Exception:
            pass
    cprefs = prefs.addons["cycles"].preferences
    chosen = None
    for backend in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
        try:
            cprefs.compute_device_type = backend
            cprefs.get_devices()
            if any(d.type == backend for d in cprefs.devices):
                chosen = backend
                break
        except Exception:
            continue
    if chosen:
        for d in cprefs.devices:
            d.use = (d.type != "CPU") or (chosen == "CPU")
        bpy.context.scene.cycles.device = "GPU"
        print(f"[render] GPU backend: {chosen}")
    else:
        bpy.context.scene.cycles.device = "CPU"
        print("[render] No GPU found — using CPU.")
    return chosen


# --------------------------------------------------------------------------- #
#  Shadow catcher
# --------------------------------------------------------------------------- #
def add_shadow_catcher(obj):
    """Mark an object as a Cycles shadow catcher (for comp over plates)."""
    obj.is_shadow_catcher = True
    return obj


# --------------------------------------------------------------------------- #
#  Scene isolation — show only one scene's collection + its camera
# --------------------------------------------------------------------------- #
def _find_scene_camera(sdef):
    """The camera object for a scene (named CAM_<Name>, or any cam in its coll)."""
    cam = bpy.data.objects.get(f"CAM_{sdef.name}")
    if cam and cam.type == "CAMERA":
        return cam
    coll = bpy.data.collections.get(sdef.collection_name)
    if coll:
        for o in coll.objects:
            if o.type == "CAMERA":
                return o
    return None


def isolate_scene(scene_index):
    """Exclude every other SCxx collection from the view layer and set the
    active camera, so the render shows only this scene (they all sit at origin)."""
    sdef = scene_by_index(scene_index)
    scene = bpy.context.scene
    vl = scene.view_layers[0]
    target = sdef.collection_name
    for lc in vl.layer_collection.children:
        if lc.name.startswith("SC") and lc.name[2:4].isdigit():
            lc.exclude = (lc.name != target)
    cam = _find_scene_camera(sdef)
    if cam:
        scene.camera = cam
        print(f"[render] active camera: {cam.name}")
    else:
        print(f"[render] WARNING: no camera found for scene {scene_index}")
    return cam


# --------------------------------------------------------------------------- #
#  Render a scene's range
# --------------------------------------------------------------------------- #
def render_scene_range(scene_index, preview=False):
    """Render one SceneDef's frame range to renders/scene_XX.mp4."""
    sdef = scene_by_index(scene_index)
    scene = bpy.context.scene
    PATHS.ensure()
    if preview:
        configure_eevee(scene)
    else:
        configure_cycles(scene)
        configure_gpu()
    configure_format(scene, video=True)

    if preview:
        # configure_format resets resolution to 4K — re-apply preview res last.
        scene.render.resolution_x = CFG.PREVIEW_RES_X
        scene.render.resolution_y = CFG.PREVIEW_RES_Y
        scene.render.resolution_percentage = CFG.PREVIEW_PERCENT

    isolate_scene(scene_index)        # show only this scene + its camera

    scene.frame_start = sdef.frame_start
    scene.frame_end = sdef.frame_end

    if LAST_FORMAT_IS_VIDEO:
        out = os.path.join(PATHS.renders, f"scene_{scene_index:02d}.mp4")
        scene.render.filepath = out
    else:
        # PNG-sequence fallback: frames go in renders/scene_XX/####.png
        folder = os.path.join(PATHS.renders, f"scene_{scene_index:02d}")
        os.makedirs(folder, exist_ok=True)
        scene.render.filepath = os.path.join(folder, "frame_")
        out = folder
    print(f"[render] Rendering scene {scene_index} -> {out} "
          f"(f{sdef.frame_start}-{sdef.frame_end})")
    bpy.ops.render.render(animation=True)
    return out


# --------------------------------------------------------------------------- #
#  VSE — final edit
# --------------------------------------------------------------------------- #
def build_vse_edit(scene_name="EDIT", with_audio=True):
    """Assemble per-scene clips in the VSE with transitions, titles & audio."""
    # Use a dedicated scene for the edit so it doesn't fight the 3D scene.
    if scene_name in bpy.data.scenes:
        edit = bpy.data.scenes[scene_name]
    else:
        edit = bpy.data.scenes.new(scene_name)
    bpy.context.window.scene = edit
    configure_format(edit, video=True)
    edit.frame_start = 1
    edit.frame_end = CFG.TOTAL_FRAMES

    if not edit.sequence_editor:
        edit.sequence_editor_create()
    seq = edit.sequence_editor
    for s in list(seq.sequences_all):
        seq.sequences.remove(s)

    channel = 1
    prev_strip = None
    dissolve = CFG.FPS // 2     # 12-frame cross-dissolve
    playhead = 1

    for sdef in SCENES:
        clip = os.path.join(PATHS.renders, f"scene_{sdef.index:02d}.mp4")
        if not os.path.isfile(clip):
            print(f"[vse] missing clip {clip} — placing color strip instead.")
            strip = seq.sequences.new_effect(
                f"SC{sdef.index:02d}_missing", "COLOR", channel,
                frame_start=playhead,
                frame_end=playhead + sdef.duration_frames)
            strip.color = (0.02, 0.03, 0.05)
        else:
            strip = seq.sequences.new_movie(
                f"SC{sdef.index:02d}", clip, channel, playhead)

        # Cross dissolve with the previous strip
        if prev_strip is not None:
            seq.sequences.new_effect(
                f"X{sdef.index:02d}", "CROSS",
                channel + 1,
                frame_start=playhead,
                frame_end=playhead + dissolve,
                seq1=prev_strip, seq2=strip)

        # Title card (text) for the first ~3 s of each scene
        _add_text(seq, f"T{sdef.index:02d}", sdef.title, channel + 2,
                  playhead + 6, playhead + 3 * CFG.FPS, size=120, y=0.16)
        # Lower-third subtitle
        _add_text(seq, f"S{sdef.index:02d}", sdef.subtitle, channel + 3,
                  playhead + 6, playhead + 4 * CFG.FPS, size=60, y=-0.34)

        prev_strip = strip
        playhead += sdef.duration_frames

    # Audio bed
    if with_audio:
        _add_audio(seq, "ambience_industrial.wav", channel=8, start=1, volume=0.5)
        _add_audio(seq, "music_epic.wav", channel=9, start=1, volume=0.8)
        _add_audio(seq, "cinematic_rise.wav", channel=10,
                   start=CFG.TOTAL_FRAMES - 6 * CFG.FPS, volume=0.9)

    edit.render.filepath = os.path.join(PATHS.edit, "final_master.mp4")
    print(f"[vse] edit assembled -> {edit.render.filepath}")
    return edit


def _add_text(seq, name, text, channel, frame_start, frame_end, size=100,
              y=0.0, color=(1, 1, 1, 1)):
    strip = seq.sequences.new_effect(name, "TEXT", channel,
                                     frame_start=int(frame_start),
                                     frame_end=int(frame_end))
    strip.text = text
    strip.font_size = size
    strip.location = (0.5, 0.5 + y)
    strip.align_x = "CENTER"
    strip.align_y = "CENTER"
    strip.use_shadow = True
    strip.color = color
    # fade in/out
    strip.blend_type = "ALPHA_OVER"
    return strip


def _add_audio(seq, filename, channel, start, volume=1.0):
    path = os.path.join(PATHS.assets, filename)
    if not os.path.isfile(path):
        print(f"[vse] audio not found, skipping: {filename}")
        return None
    snd = seq.sequences.new_sound(filename, path, channel, int(start))
    snd.volume = volume
    return snd


def render_final_master():
    """Render the assembled VSE edit to edit/final_master.mp4."""
    edit = bpy.data.scenes.get("EDIT")
    if edit is None:
        print("[vse] no EDIT scene — run build_vse_edit() first.")
        return
    bpy.context.window.scene = edit
    edit.render.filepath = os.path.join(PATHS.edit, "final_master.mp4")
    bpy.ops.render.render(animation=True)
    print(f"[vse] final master rendered -> {edit.render.filepath}")
