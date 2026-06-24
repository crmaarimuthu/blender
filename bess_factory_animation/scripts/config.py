"""
config.py — Single source of truth for the BESS factory animation.

Everything that another module might need to agree on (resolution, fps, the frame
range of every scene, output paths, global render quality) lives here so it can be
changed in exactly one place.

Import as:  from config import CFG, SCENES
"""

import os
import math


# --------------------------------------------------------------------------- #
#  Paths
# --------------------------------------------------------------------------- #
def _detect_project_root():
    """Resolve the project root whether run from /scripts or elsewhere."""
    here = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
    # /scripts -> project root
    root = os.path.dirname(here) if os.path.basename(here) == "scripts" else here
    return root


PROJECT_ROOT = _detect_project_root()


class _Paths:
    root = PROJECT_ROOT
    assets = os.path.join(PROJECT_ROOT, "assets")
    hdris = os.path.join(PROJECT_ROOT, "assets", "hdris")
    scenes = os.path.join(PROJECT_ROOT, "scenes")
    renders = os.path.join(PROJECT_ROOT, "renders")
    edit = os.path.join(PROJECT_ROOT, "edit")

    def ensure(self):
        for p in (self.assets, self.hdris, self.scenes, self.renders, self.edit):
            os.makedirs(p, exist_ok=True)


PATHS = _Paths()


# --------------------------------------------------------------------------- #
#  Global config
# --------------------------------------------------------------------------- #
class Config:
    # --- Format ---
    FPS = 24
    RES_X = 3840
    RES_Y = 2160
    RES_PERCENT = 100

    # --- Timing ---
    DURATION_S = 140          # full film length in seconds
    TOTAL_FRAMES = DURATION_S * FPS  # 3360

    # --- Quality ---
    CYCLES_SAMPLES = 512
    PREVIEW_SAMPLES = 16
    ADAPTIVE_THRESHOLD = 0.01
    MOTION_BLUR_SHUTTER = 0.5

    # --- Preview (EEVEE / fast) overrides ---
    # 4K software-EEVEE is ~2-3 min/frame; 720p is ~9x faster and watchable.
    PREVIEW_RES_X = 1280
    PREVIEW_RES_Y = 720
    PREVIEW_PERCENT = 100
    PREVIEW_VOLUMETRICS = False     # world fog is very costly without a GPU
    PREVIEW_MOTION_BLUR = False

    # --- Output ---
    SAVE_EXR = False          # True -> also save multilayer EXR per frame
    FILE_FORMAT = "PNG"       # per-frame still format when SAVE_EXR is False
    VIDEO_CODEC = "H264"
    VIDEO_CONTAINER = "MPEG4"

    # --- HDRI filenames (looked up in assets/hdris, optional) ---
    HDRI_SUNRISE = "kloppenheim_06_4k.exr"
    HDRI_INTERIOR = "studio_small_09_4k.exr"
    HDRI_DUSK = "the_sky_is_on_fire_4k.exr"


CFG = Config()


# --------------------------------------------------------------------------- #
#  Scene table — the timeline lives here.
# --------------------------------------------------------------------------- #
class SceneDef:
    """A single scene's metadata."""

    def __init__(self, index, name, start_s, end_s, rig, title, subtitle):
        self.index = index
        self.name = name
        self.start_s = start_s
        self.end_s = end_s
        self.rig = rig
        self.title = title
        self.subtitle = subtitle

    @property
    def frame_start(self):
        return int(self.start_s * CFG.FPS) + 1

    @property
    def frame_end(self):
        return int(self.end_s * CFG.FPS)

    @property
    def duration_frames(self):
        return self.frame_end - self.frame_start + 1

    @property
    def collection_name(self):
        return f"SC{self.index:02d}_{self.name}"

    def __repr__(self):
        return f"<Scene {self.index:02d} {self.name} f{self.frame_start}-{self.frame_end}>"


SCENES = [
    SceneDef(1,  "Exterior",       0,   12,  "drone",        "BESS MANUFACTURING",      "Scandinavia  ·  Sunrise"),
    SceneDef(2,  "CellReceiving",  12,  24,  "dolly",        "CELL RECEIVING",          "Automated warehouse"),
    SceneDef(3,  "ModuleAssembly", 24,  36,  "crane",        "MODULE ASSEMBLY",         "Robotic line"),
    SceneDef(4,  "PackAssembly",   36,  48,  "handheld",     "PACK ASSEMBLY",           "Laser welding"),
    SceneDef(5,  "PCSAssembly",    48,  60,  "dolly",        "POWER CONVERSION",        "PCS / IGBT line"),
    SceneDef(6,  "Container",      60,  78,  "crane",        "CONTAINER INTEGRATION",   "20-ft BESS"),
    SceneDef(7,  "Testing",        78,  96,  "handheld",     "HIGH-VOLTAGE TESTING",    "Validation lab"),
    SceneDef(8,  "SCADA",          96,  108, "dolly",        "DIGITAL MONITORING",      "SCADA / EMS"),
    SceneDef(9,  "Shipping",       108, 120, "crane",        "SHIPPING",                "Logistics"),
    SceneDef(10, "Utility",        120, 140, "drone",        "GRID-SCALE STORAGE",      "Wind + Solar + BESS"),
]


def scene_by_index(i):
    for s in SCENES:
        if s.index == i:
            return s
    raise KeyError(f"No scene with index {i}")


# Handy unit helpers --------------------------------------------------------- #
def sec(t):
    """Seconds -> frame number (1-based)."""
    return int(round(t * CFG.FPS)) + 1


def deg(d):
    return math.radians(d)
