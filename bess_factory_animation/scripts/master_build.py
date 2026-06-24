"""
master_build.py — orchestrates the entire BESS factory animation.

Responsibilities:
  1. Put /scripts on sys.path so sibling modules import when run by Blender.
  2. Parse CLI args passed after `--`.
  3. Clear the scene.
  4. Build all (or one) scene(s) into their collections.
  5. Set the master timeline (1 .. TOTAL_FRAMES).
  6. Configure render settings (Cycles final or EEVEE preview) + GPU.
  7. Build the compositor.
  8. Optionally render per-scene clips and assemble the VSE master.
  9. Save the master .blend.

Run examples (see README):
  blender -b --python scripts/master_build.py -- --build
  blender -b --python scripts/master_build.py -- --build --render --edit
  blender -b --python scripts/master_build.py -- --build --render --scene 4 --preview
"""

import os
import sys
import argparse

import bpy


# --------------------------------------------------------------------------- #
#  Make sibling modules importable regardless of how Blender launched us.
# --------------------------------------------------------------------------- #
def _ensure_path():
    """Locate the /scripts folder whether launched from the Text Editor, the
    command line, or imported — and put it on sys.path so siblings import."""
    candidates = []

    # 1. Normal case: __file__ points at this script on disk.
    try:
        candidates.append(os.path.dirname(os.path.abspath(__file__)))
    except NameError:
        pass

    # 2. Blender Text Editor: read the running text block's real filepath.
    try:
        import bpy
        # the active text in the scripting space
        space = getattr(bpy.context, "space_data", None)
        if space and getattr(space, "text", None) and space.text.filepath:
            candidates.append(os.path.dirname(
                bpy.path.abspath(space.text.filepath)))
        # any opened text named master_build.py
        for txt in bpy.data.texts:
            if txt.filepath and os.path.basename(txt.filepath).startswith("master_build"):
                candidates.append(os.path.dirname(bpy.path.abspath(txt.filepath)))
    except Exception:
        pass

    # 3. Current working directory + /scripts.
    candidates.append(os.path.join(os.getcwd(), "scripts"))
    candidates.append(os.getcwd())

    # Pick the first candidate that actually contains utils.py.
    here = None
    for c in candidates:
        if c and os.path.isfile(os.path.join(c, "utils.py")):
            here = c
            break
    if here is None:
        here = candidates[0] if candidates else os.getcwd()
        print(f"[master] WARNING: could not verify scripts dir; using {here}")

    if here not in sys.path:
        sys.path.insert(0, here)
    print(f"[master] scripts dir: {here}")
    return here


SCRIPT_DIR = _ensure_path()

import utils                       # noqa: E402
import lighting                    # noqa: E402
import compositor                  # noqa: E402
import render as render_mod        # noqa: E402
from config import PATHS, SCENES, CFG, scene_by_index   # noqa: E402

# Import scene modules lazily so a syntax error in one doesn't kill the rest.
SCENE_MODULES = [f"scene_{i:02d}" for i in range(1, 11)]

# Base modules in dependency order — reloaded before every build so that edits
# on disk take effect even when re-running inside Blender (which caches modules).
_BASE_MODULES = ["config", "utils", "materials", "lighting", "camera_rigs",
                 "animation", "fx", "scene_common", "compositor", "render"]


def reload_project_modules():
    """Force-reload all project modules from disk (defeats Blender's cache)."""
    import importlib
    for name in _BASE_MODULES:
        mod = sys.modules.get(name)
        if mod is not None:
            try:
                importlib.reload(mod)
            except Exception as exc:
                print(f"[master] reload failed for {name}: {exc}")
    print("[master] project modules reloaded from disk.")


# --------------------------------------------------------------------------- #
#  Argument parsing (only the part after `--`)
# --------------------------------------------------------------------------- #
def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    p = argparse.ArgumentParser(description="BESS factory animation build")
    p.add_argument("--build", action="store_true", help="build scene graph")
    p.add_argument("--render", action="store_true", help="render frames")
    p.add_argument("--edit", action="store_true", help="assemble VSE master")
    p.add_argument("--preview", action="store_true", help="EEVEE preview quality")
    p.add_argument("--scene", type=int, default=0, help="build/render one scene")
    p.add_argument("--no-save", action="store_true", help="don't save .blend")
    return p.parse_args(argv)


# --------------------------------------------------------------------------- #
#  Build
# --------------------------------------------------------------------------- #
def build_all(only_scene=0):
    import importlib
    built = []
    targets = [only_scene] if only_scene else [s.index for s in SCENES]
    for idx in targets:
        modname = f"scene_{idx:02d}"
        try:
            mod = importlib.import_module(modname)
            importlib.reload(mod)
            mod.build()
            built.append(idx)
        except Exception as exc:
            import traceback
            print(f"[master] scene {idx} FAILED: {exc}")
            traceback.print_exc()
    print(f"[master] built scenes: {built}")
    return built


def set_master_timeline():
    scn = bpy.context.scene
    scn.frame_start = 1
    scn.frame_end = CFG.TOTAL_FRAMES
    scn.frame_current = 1
    scn.render.fps = CFG.FPS


def save_blend(name="bess_master.blend"):
    PATHS.ensure()
    path = os.path.join(PATHS.scenes, name)
    bpy.ops.wm.save_as_mainfile(filepath=path)
    print(f"[master] saved {path}")
    return path


# --------------------------------------------------------------------------- #
#  Main
# --------------------------------------------------------------------------- #
def main():
    args = parse_args()
    PATHS.ensure()
    reload_project_modules()   # ensure on-disk edits take effect on re-run

    # Default behaviour if no flags: do a full build (no render).
    do_build = args.build or not (args.render or args.edit)

    if do_build:
        print("[master] clearing scene...")
        utils.clear_scene()
        build_all(only_scene=args.scene)
        set_master_timeline()

        # Render settings (so the saved file is render-ready).
        if args.preview:
            render_mod.configure_eevee()
        else:
            render_mod.configure_cycles()
            render_mod.configure_gpu()
        render_mod.configure_format(bpy.context.scene, video=False)

        # Compositor post chain — skip in preview (adds cost, no benefit at
        # preview quality). Non-fatal otherwise: polish only, never abort.
        if not args.preview:
            try:
                compositor.build_compositor(bpy.context.scene)
            except Exception as exc:
                import traceback
                print(f"[master] compositor skipped: {exc}")
                traceback.print_exc()

        if not args.no_save:
            save_blend()

    if args.render:
        scenes = [args.scene] if args.scene else [s.index for s in SCENES]
        for idx in scenes:
            render_mod.render_scene_range(idx, preview=args.preview)

    if args.edit:
        render_mod.build_vse_edit(with_audio=True)
        render_mod.render_final_master()

    print("[master] done.")


if __name__ == "__main__":
    main()
