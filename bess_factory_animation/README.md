# BESS Factory Animation — Production Blender Project

A fully procedural, production-grade Blender 4.x project that builds and renders a
**2-minute (140 s) 4K cinematic** of the complete **Battery Energy Storage System
(BESS) manufacturing pipeline** — from factory exterior through cell receiving,
module/pack/PCS assembly, container integration, HV testing, the SCADA control
room, shipping and finally a grid-scale utility installation.

Everything is generated in code with the Blender Python API (`bpy`). No manual
modelling, no external `.blend` dependencies. Run one script and the entire scene
graph, materials, lighting, cameras, FX, compositor, render settings and the VSE
edit are built for you.

> Blender version target: **4.2 LTS** (works on 4.0–4.4; the code probes the API
> so renamed sockets and the EEVEE-Next rename are handled automatically).

---

## 1. Project structure

```
bess_factory_animation/
├── assets/              # optional external asset drop-in (HDRIs, audio, models)
│   ├── factory/ robots/ agv/ battery_cells/ modules/ packs/ pcs/
│   ├── containers/ trucks/ environment/
│   └── hdris/           # put .exr/.hdr files here (see Asset list below)
├── scripts/
│   ├── config.py        # single source of truth: resolution, fps, timing, paths
│   ├── utils.py         # scene/collection helpers, primitives, keyframe helpers
│   ├── materials.py     # PBR MaterialLibrary (steel, aluminium, glass, …)
│   ├── lighting.py      # HDRI, sun, volumetrics, area lights, world fog
│   ├── camera_rigs.py   # drone / dolly / crane / handheld rigs + shake + focus
│   ├── animation.py     # path-follow, robot IK, AGV, conveyors, wheels
│   ├── fx.py            # particles (sparks/dust/fog/smoke) + VFX (laser/arc/holo)
│   ├── compositor.py    # glare, bloom, mist, grade, lens distortion, LUT
│   ├── render.py        # Cycles/EEVEE settings, denoise, cryptomatte, GPU, VSE
│   ├── scene_01.py … scene_10.py
│   └── master_build.py  # orchestrates the full build
├── scenes/              # per-scene .blend saves (written by master_build)
├── renders/             # frame output + per-scene mp4s + final master
├── edit/                # VSE project + final_master.mp4
└── README.md
```

`config.py`, `utils.py`, `animation.py` and `fx.py` are additive helper modules
beyond the original spec list — they hold the reusable systems the spec asks for
(animation system, particle system, VFX) so the scene files stay readable.

---

## 2. Installation

1. **Install Blender** — 4.2 LTS (https://www.blender.org/download/lts/) or any
   4.x/5.x release. Tested on **5.1.2**; the scripts probe the API for version
   differences (see "Blender 5.x notes" below).
2. Clone / copy this folder anywhere. No `pip` packages are required — everything
   uses the `bpy` that ships inside Blender.
3. (Optional) Drop an HDRI into `assets/hdris/`. Recommended free sources:
   - https://polyhaven.com/hdris (e.g. `kloppenheim_06_4k.exr` for the sunrise,
     `studio_small_09_4k.exr` for interiors). If none is present the code builds a
     procedural sky/world so the project still runs.
4. (Optional) Drop audio into `assets/` (see Audio list). Missing audio is skipped
   gracefully.

### Running

Everything is driven by `scripts/master_build.py`. Arguments after `--` are parsed
by the script (Blender ignores them):

| Flag | Effect |
|------|--------|
| `--build` | Clear the scene and build all 10 scenes (default if no flag given) |
| `--render` | Render the scene frame ranges to `renders/` |
| `--edit` | Assemble the per-scene clips into `edit/final_master.mp4` (VSE) |
| `--preview` | Fast tier: EEVEE, 16 samples, 1280×720, no volumetrics/motion-blur/compositor |
| `--scene N` | Build/render only scene N (1–10) — fast iteration |
| `--no-save` | Don't write the `.blend` |

> **Command line is strongly recommended** (the GUI Text Editor caches modules and
> mis-detects script paths). Headless avoids both.

#### Windows / PowerShell (Blender 5.1)

Set the exe path once, then call it. Adjust the version folder to match your install
(`Blender 5.1`, `Blender 4.2`, …):

```powershell
$BLENDER = "C:\Program Files\Blender Foundation\Blender 5.1\blender.exe"
$PROJ    = "c:\maari\work_mari\active\blender\factory_simulation_animation\bess_factory_animation\scripts\master_build.py"

# 1) Build the whole project, save scenes/bess_master.blend (no render):
& $BLENDER -b --python $PROJ -- --build

# 2) SMOKE TEST one scene fast (EEVEE 720p) — do this first:
& $BLENDER -b --python $PROJ -- --build --render --scene 1 --preview

# 3) Render every scene (fast EEVEE) AND build the final cut:
& $BLENDER -b --python $PROJ -- --build --render --edit --preview

# 4) Final 4K Cycles render of one scene (slow; needs a GPU to be practical):
& $BLENDER -b --python $PROJ -- --build --render --scene 1
```

#### macOS / Linux (bash)

```bash
BLENDER=blender   # or /Applications/Blender.app/Contents/MacOS/Blender
PROJ=scripts/master_build.py

$BLENDER -b --python $PROJ -- --build
$BLENDER -b --python $PROJ -- --build --render --scene 1 --preview
$BLENDER -b --python $PROJ -- --build --render --edit --preview
```

#### GUI (alternative)

Scripting workspace → open `scripts/master_build.py` → **Run Script**. If you re-run
after editing a module, use **Text → Reload** first; the script force-reloads all
sibling modules each run, so disk edits take effect.

> **Outputs:** preview/Cycles renders land in `renders/scene_XX.mp4` (or a
> `renders/scene_XX/` PNG-sequence folder if the Blender build can't write FFmpeg
> video). `--edit` writes the stitched master to `edit/final_master.mp4`.

### Blender 5.x notes

This project was authored against 4.2 but is patched to run on **Blender 5.1**:
- Slotted Actions (no `action.fcurves`) — handled by `utils.fcurves_for()`.
- Scene compositor moved to `scene.compositing_node_group` — handled in
  `compositor.py`; some Compositor nodes (MixRGB, Composite) no longer exist and are
  skipped gracefully.
- Video output moved behind `image_settings.media_type = 'VIDEO'` before `FFMPEG`
  becomes selectable — handled in `render.configure_format()`, with a PNG-sequence
  fallback.

### Performance reality check

4K EEVEE **in software** (no GPU detected → CPU) runs ~2–3 min/frame. The
`--preview` tier (720p, 16 samples, no volumetrics) brings that down to roughly
10–20 s/frame. For full-quality 4K Cycles you need a working GPU — see §8. To make
preview even faster, lower `PREVIEW_RES_X/Y` in `scripts/config.py`.

---

## 3. Render & export pipeline

| Stage | Engine | Notes |
|-------|--------|-------|
| Layout / preview | EEVEE | `--preview`, 16 samples, 720p, no volumetrics — fast |
| Final beauty | Cycles | 512+ adaptive samples, OptiX denoise |
| Compositing | Cycles compositor | glare/bloom, mist DOF, grade, LUT, lens distort |
| Per-scene encode | FFmpeg H.264 | `renders/scene_XX.mp4` |
| Final edit | VSE | cuts, cross-dissolves, titles, subtitles, audio |
| Master export | FFmpeg H.264 | `edit/final_master.mp4`, 3840×2160 @ 24 fps |

Output container: **MPEG-4 / H.264 (high quality)**, 4:2:0, with AAC audio when
audio assets are present.

---

## 4. Animation timeline (24 fps, 140 s = 3360 frames)

| Scene | Time (s) | Frames | Content | Hero camera |
|-------|----------|--------|---------|-------------|
| 01 | 0–12   | 1–288     | Factory exterior, sunrise, trucks | Drone bezier + speed ramp |
| 02 | 12–24  | 289–576   | Cell receiving, AGVs, robots | Dolly tracking |
| 03 | 24–36  | 577–864   | Module assembly line | Crane descend |
| 04 | 36–48  | 865–1152  | Pack assembly, laser welding | Handheld |
| 05 | 48–60  | 1153–1440 | PCS / IGBT / busbar / PCB | Dolly macro + focus pull |
| 06 | 60–78  | 1441–1872 | Container integration, crane | Crane orbit |
| 07 | 78–96  | 1873–2304 | HV testing, arc flash, thermal | Handheld |
| 08 | 96–108 | 2305–2592 | SCADA control room | Slow dolly |
| 09 | 108–120| 2593–2880 | Shipping, gantry crane, trucks | Crane + dolly |
| 10 | 120–140| 2881–3360 | Utility install, wind+solar, grid | Drone fly-over |

(Frame ranges come straight from `config.SCENES`; change them in one place.)

---

## 5. Camera keyframes table (representative — see `camera_rigs.py`)

| Scene | Rig | Key frames | Path / move | DOF f-stop | Shake |
|-------|-----|-----------|-------------|-----------|-------|
| 01 | Drone | 1, 144, 288 | Bezier descent over roof, speed-ramp ease | 2.8 | light |
| 02 | Dolly | 289, 432, 576 | Lateral track along receiving aisle | 2.0 | none |
| 03 | Crane | 577, 720, 864 | Boom-down onto module line | 2.8 | none |
| 04 | Handheld | 865–1152 | Locked-off w/ procedural noise | 1.8 | heavy |
| 05 | Dolly | 1153–1440 | Macro push-in + rack focus 1.0→0.4 m | 1.4 | none |
| 06 | Crane | 1441–1872 | 90° orbit around container | 3.2 | light |
| 07 | Handheld | 1873–2304 | Roaming test bay | 2.0 | heavy |
| 08 | Dolly | 2305–2592 | Slow lateral past video wall | 2.8 | none |
| 09 | Crane+Dolly | 2593–2880 | Boom-up reveal of loaded truck | 4.0 | light |
| 10 | Drone | 2881–3360 | High fly-over of the energy park | 5.6 | light |

---

## 6. Scene-by-scene storyboard

1. **Exterior** — Cold Scandinavian dawn. Volumetric god-rays cut through fog. A
   drone falls from the sky over a solar-clad roof; two trucks roll through the gate.
2. **Cell receiving** — Cavernous automated warehouse. AGVs glide pallets of
   cylindrical cells; a 6-axis robot lifts a tray onto a moving conveyor.
3. **Module assembly** — Synchronised robot arms place cells into module trays;
   engineers watch HMI screens; green/amber LED strips pulse.
4. **Pack assembly** — Laser-weld stations throw sparks; busbars drop in; arms
   torque fasteners under hard rim light.
5. **PCS** — Macro on IGBT power modules and copper busbars; a PCB closeup with a
   focus pull; technicians in ESD coats.
6. **Container integration** — A 20-ft BESS container; overhead crane lowers a
   battery rack; a forklift crosses frame.
7. **Testing** — Dark HV lab; oscilloscope traces glow; an arc flash snaps; a
   thermal-camera overlay sweeps a pack.
8. **SCADA** — A control room video wall: SOC gauge, PCS power, grid frequency,
   solar & wind generation, EMS dispatch, alarms, forecast curves — all animated.
9. **Shipping** — Loading dock at blue hour; a gantry crane sets a container on a
   flatbed; the truck pulls away.
10. **Utility install** — Aerial of a grid-scale site: rows of containers beside a
    solar farm and turning wind turbines, with animated energy flowing down the
    power lines.

---

## 7. Asset requirements list

Everything is procedural, so assets are **optional enhancements**:

- **HDRIs** (`assets/hdris/`): a sunrise EXR (scene 01/10) and a soft studio EXR
  (interiors). 4K resolution recommended.
- **Audio** (`assets/`): `ambience_industrial.wav`, `robotics.wav`,
  `welding.wav`, `cinematic_rise.wav`, `music_epic.wav`, `sfx_*` one-shots.
- **Optional models**: drop `.fbx`/`.glb` trucks, forklifts, robots into the
  matching `assets/*` folder; `utils.import_asset()` will load and place them,
  otherwise the procedural stand-ins are used.

---

## 8. Performance optimization guide

- **GPU**: `render.configure_gpu()` enables OptiX/CUDA/HIP/Metal automatically and
  turns on all detected devices. Confirm in *Preferences → System*.
- **Adaptive sampling** on with `noise_threshold = 0.01` caps wasted samples.
- **Denoising**: OptiX denoiser (NVIDIA) or OpenImageDenoise fallback, with
  Albedo+Normal passes for detail retention.
- **Persistent data** (`render.use_persistent_data`) keeps BVH between frames.
- **Volumetrics**: step size is tuned per scene; raise `volume_step_rate` to speed
  up at the cost of fog detail.
- **Tile/threads**: Cycles auto-tiles on GPU; leave default.
- **Iterate in EEVEE** (`--preview`) for blocking, switch to Cycles for finals.
- **Render layers / cryptomatte** let you re-grade without re-rendering.

---

## 9. Estimated render time

Per 4K frame @ 512 adaptive samples + OptiX denoise (single RTX 4090 class GPU):

| Scene type | ~sec/frame | Frames | ~Scene total |
|------------|-----------|--------|--------------|
| Volumetric exterior (01, 10) | 25–40 s | 288 / 480 | 2.0–5.3 h |
| Interior assembly (02–06, 08, 09) | 12–22 s | ~288–432 | 1.0–2.6 h |
| Dark FX lab (07) | 18–30 s | 432 | 2.2–3.6 h |

**Whole film (3360 frames): ≈ 18–30 GPU-hours.** EEVEE-Next preview of the full
film: **≈ 20–40 minutes**. Use a render farm or `--scene` splitting for parallelism.

---

## 10. Final export pipeline

1. `master_build.py --build` constructs all scenes into one `.blend`
   (`scenes/bess_master.blend`) plus per-scene `.blend` saves.
2. `--render` renders each scene's frame range to `renders/scene_XX/####.png`
   (EXR multilayer if `config.SAVE_EXR`) and encodes `renders/scene_XX.mp4`.
3. `--edit` assembles the per-scene clips in the VSE, adds dissolves, titles,
   lower-third subtitles and the audio bed, then renders `edit/final_master.mp4`.

---

## License / credits

Generated procedurally for industrial/educational visualization. Replace optional
HDRIs/audio with assets you are licensed to use before any public release.
