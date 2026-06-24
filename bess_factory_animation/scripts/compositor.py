"""
compositor.py — post-processing node graph.

Builds a cinematic compositor chain on the active scene:

    Render Layers
      -> Denoise (if passes present)
      -> Glare (fog glow = bloom) + Glare (streaks)
      -> Mist-based depth haze mix
      -> Lens Distortion + chromatic dispersion
      -> Color Balance (lift/gamma/gain) cinematic grade
      -> RGB Curves (filmic contrast / teal-orange LUT feel)
      -> Sharpen
      -> Vignette
      -> Composite + Viewer

Call `build_compositor(scene)` after render settings exist. The function enables
the passes it needs (mist, denoising data) on the active view layer.
"""

import bpy


def _enable_passes(scene):
    vl = scene.view_layers[0]
    vl.use_pass_mist = True
    vl.use_pass_z = True
    try:
        vl.cycles.denoising_store_passes = True
    except Exception:
        pass
    # Mist range tuned for our scene scales (world may be absent).
    if scene.world is not None:
        scene.world.mist_settings.start = 5
        scene.world.mist_settings.depth = 120
        scene.world.mist_settings.falloff = "QUADRATIC"


def _get_compositor_tree(scene):
    """Return the scene's compositor node tree across Blender versions.

    - Blender 2.8-4.x : scene.use_nodes = True  ->  scene.node_tree
    - Blender 5.0+     : scene.compositing_node_group (the scene compositor was
                         moved out of the Scene into a reusable node group; the
                         old scene.node_tree / scene.use_nodes were removed).
    """
    # Legacy / 4.x path
    if hasattr(scene, "use_nodes"):
        try:
            scene.use_nodes = True
        except Exception:
            pass
    if hasattr(scene, "node_tree") and scene.node_tree is not None:
        return scene.node_tree

    # Blender 5.0+ path
    if hasattr(scene, "compositing_node_group"):
        ng = scene.compositing_node_group
        if ng is None:
            ng = bpy.data.node_groups.new("BESS_Compositor", "CompositorNodeTree")
            scene.compositing_node_group = ng
        return ng

    return None


def build_compositor(scene=None, grade="teal_orange"):
    scene = scene or bpy.context.scene
    _enable_passes(scene)
    tree = _get_compositor_tree(scene)
    if tree is None:
        print("[compositor] no compositor node tree available on this Blender "
              "build — skipping post FX (render still works).")
        return None
    tree.nodes.clear()
    n = tree.nodes
    L = tree.links

    def new_node(bl_idname, loc):
        """Create a node, tolerating type names that differ across versions.
        Returns None silently if the type doesn't exist on this Blender build
        (several Compositor* node ids were renamed/removed in 5.x)."""
        try:
            node = n.new(bl_idname)
            node.location = loc
            return node
        except Exception:
            return None

    rl = new_node("CompositorNodeRLayers", (-800, 0))
    if rl is None:
        print("[compositor] no Render Layers node — aborting post FX.")
        return tree
    last = rl.outputs["Image"]

    def link(out_sock, in_sock):
        if out_sock is not None and in_sock is not None:
            try:
                L.new(out_sock, in_sock)
                return True
            except Exception:
                pass
        return False

    def out_of(node, *names):
        for nm in names:
            if node and nm in node.outputs:
                return node.outputs[nm]
        return node.outputs[0] if node and len(node.outputs) else None

    def in_of(node, *names):
        for nm in names:
            if node and nm in node.inputs:
                return node.inputs[nm]
        return node.inputs[0] if node and len(node.inputs) else None

    # Each stage is independent: on any failure we keep `last` and move on.
    def stage(fn):
        nonlocal last
        try:
            result = fn()
            if result is not None:
                last = result
        except Exception as exc:
            print(f"[compositor] stage skipped: {exc}")

    # --- Denoise (uses Cycles denoising passes when present) ---
    def _denoise():
        if "Denoising Normal" not in rl.outputs:
            return None
        den = new_node("CompositorNodeDenoise", (-600, 0))
        if not den:
            return None
        link(last, in_of(den, "Image"))
        link(rl.outputs.get("Denoising Normal"), in_of(den, "Normal"))
        link(rl.outputs.get("Denoising Albedo"), in_of(den, "Albedo"))
        return out_of(den, "Image")
    stage(_denoise)

    # --- Bloom via fog-glow glare ---
    def _bloom():
        glow = new_node("CompositorNodeGlare", (-400, 120))
        if not glow:
            return None
        _safe_set(glow, "glare_type", "FOG_GLOW", "BLOOM")
        _safe_set(glow, "quality", "HIGH")
        _safe_set(glow, "threshold", 1.0)
        _safe_set(glow, "size", 8)
        _safe_set(glow, "mix", -0.55)
        link(last, in_of(glow, "Image"))
        return out_of(glow, "Image")
    stage(_bloom)

    # --- Streaks for anamorphic highlights ---
    def _streaks():
        streak = new_node("CompositorNodeGlare", (-220, 120))
        if not streak:
            return None
        _safe_set(streak, "glare_type", "STREAKS")
        _safe_set(streak, "streaks", 6)
        _safe_set(streak, "threshold", 1.2)
        _safe_set(streak, "mix", -0.7)
        link(last, in_of(streak, "Image"))
        return out_of(streak, "Image")
    stage(_streaks)

    # --- Depth haze: mix toward a cool colour by mist factor ---
    def _haze():
        if "Mist" not in rl.outputs:
            return None
        haze = new_node("CompositorNodeMixRGB", (-40, 0)) or \
            new_node("CompositorNodeMix", (-40, 0))
        if not haze:
            return None
        _safe_set(haze, "blend_type", "MIX")
        # second colour input (works for both MixRGB and Mix node layouts)
        try:
            haze.inputs[2].default_value = (0.55, 0.62, 0.72, 1.0)
        except Exception:
            pass
        link(rl.outputs.get("Mist"), in_of(haze, "Fac", "Factor"))
        link(last, haze.inputs[1])
        return out_of(haze, "Image", "Result")
    stage(_haze)

    # --- Lens distortion + dispersion ---
    def _lens():
        lens = new_node("CompositorNodeLensdist", (160, 0))
        if not lens:
            return None
        _safe_set(lens, "use_projector", False)
        _safe_set_input(lens, "Distort", 0.012)
        _safe_set_input(lens, "Dispersion", 0.012)
        link(last, in_of(lens, "Image"))
        return out_of(lens, "Image")
    stage(_lens)

    # --- Cinematic grade: color balance (lift/gamma/gain) ---
    def _grade():
        cb = new_node("CompositorNodeColorBalance", (340, 0))
        if not cb:
            return None
        _safe_set(cb, "correction_method", "LIFT_GAMMA_GAIN")
        if grade == "teal_orange":
            _safe_set(cb, "lift", (0.98, 1.0, 1.06))
            _safe_set(cb, "gamma", (1.02, 1.0, 0.98))
            _safe_set(cb, "gain", (1.06, 1.0, 0.94))
        link(last, in_of(cb, "Image"))
        return out_of(cb, "Image")
    stage(_grade)

    # --- Filmic contrast curve (LUT feel) ---
    def _curve():
        curves = new_node("CompositorNodeCurveRGB", (520, 0))
        if not curves:
            return None
        c = curves.mapping.curves[3]
        c.points[0].location = (0.0, 0.02)
        c.points[1].location = (1.0, 0.98)
        c.points.new(0.25, 0.18)
        c.points.new(0.75, 0.82)
        curves.mapping.update()
        link(last, in_of(curves, "Image"))
        return out_of(curves, "Image")
    stage(_curve)

    # --- Sharpen ---
    def _sharp():
        sharp = new_node("CompositorNodeFilter", (700, 0))
        if not sharp:
            return None
        _safe_set(sharp, "filter_type", "SHARPEN")
        _safe_set_input(sharp, "Fac", 0.25)
        link(last, in_of(sharp, "Image"))
        return out_of(sharp, "Image")
    stage(_sharp)

    # --- Output (always connect whatever `last` is) ---
    # Legacy compositor: a Composite output node.
    comp = new_node("CompositorNodeComposite", (1100, 60))
    if comp is not None:
        link(last, in_of(comp, "Image"))
    else:
        # Blender 5.x: the scene compositor is a node group whose result is
        # taken from its Group Output socket — wire `last` there instead.
        _wire_group_output(tree, last, L)

    viewer = new_node("CompositorNodeViewer", (1100, -120))
    if viewer is not None:
        link(last, in_of(viewer, "Image"))

    print("[compositor] cinematic graph built.")
    return tree


def _wire_group_output(tree, last_socket, links):
    """Ensure a Group Output node + output socket and connect `last_socket`."""
    if last_socket is None:
        return
    # Make sure the node group exposes an image output socket.
    iface = getattr(tree, "interface", None)
    if iface is not None:
        has_output = any(getattr(it, "in_out", None) == "OUTPUT"
                         for it in iface.items_tree)
        if not has_output:
            try:
                iface.new_socket("Image", in_out="OUTPUT",
                                 socket_type="NodeSocketColor")
            except Exception as exc:
                print(f"[compositor] could not add group output socket: {exc}")
    # Find or create the Group Output node.
    gout = next((nd for nd in tree.nodes if nd.type == "GROUP_OUTPUT"), None)
    if gout is None:
        try:
            gout = tree.nodes.new("NodeGroupOutput")
            gout.location = (1100, 60)
        except Exception as exc:
            print(f"[compositor] no group output node: {exc}")
            return
    if len(gout.inputs):
        try:
            links.new(last_socket, gout.inputs[0])
        except Exception as exc:
            print(f"[compositor] group output link failed: {exc}")


def _safe_set(node, attr, *values):
    """Set node.attr to the first value that assigns without error."""
    if not hasattr(node, attr):
        return False
    for v in values:
        try:
            setattr(node, attr, v)
            return True
        except Exception:
            continue
    return False


def _safe_set_input(node, name, value):
    if name in node.inputs:
        try:
            node.inputs[name].default_value = value
            return True
        except Exception:
            pass
    return False
