"""
materials.py — PBR material library for the BESS factory.

A single `MaterialLibrary` builds and caches every shader. All materials are
node-based and physically plausible. Principled-BSDF socket assignment goes
through `set_principled()` which probes the node so the code survives the Blender
4.0 socket renames (Specular -> "Specular IOR Level", etc.) and older builds.

Special shaders (thermal imaging, hologram, LED emission, energy flow) are also
here because they are reused across scenes/VFX.
"""

import bpy


# Map of "friendly name" -> list of candidate real socket names across versions.
_PRINCIPLED_ALIASES = {
    "base_color":        ["Base Color"],
    "metallic":          ["Metallic"],
    "roughness":         ["Roughness"],
    "ior":               ["IOR"],
    "alpha":             ["Alpha"],
    "specular":          ["Specular IOR Level", "Specular"],
    "transmission":      ["Transmission Weight", "Transmission"],
    "coat":              ["Coat Weight", "Clearcoat"],
    "coat_roughness":    ["Coat Roughness", "Clearcoat Roughness"],
    "sheen":             ["Sheen Weight", "Sheen"],
    "subsurface":        ["Subsurface Weight", "Subsurface"],
    "emission_color":    ["Emission Color", "Emission"],
    "emission_strength": ["Emission Strength"],
    "anisotropic":       ["Anisotropic"],
    "normal":            ["Normal"],
}


def set_principled(node, **kwargs):
    """Set Principled BSDF inputs by friendly name, ignoring unknown sockets."""
    for key, value in kwargs.items():
        names = _PRINCIPLED_ALIASES.get(key, [key])
        for sock_name in names:
            if sock_name in node.inputs:
                node.inputs[sock_name].default_value = value
                break


class MaterialLibrary:
    """Lazily builds and caches all project materials. Use library.steel etc."""

    def __init__(self):
        self._cache = {}

    # -- internal helpers ---------------------------------------------------- #
    def _new(self, name):
        if name in bpy.data.materials:
            return bpy.data.materials[name], False
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        return mat, True

    def _principled_mat(self, name, **kwargs):
        mat, created = self._new(name)
        if not created:
            return mat
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        set_principled(bsdf, **kwargs)
        return mat

    def get(self, name):
        """Resolve by string key (used by data-driven scene code)."""
        attr = name.lower().replace(" ", "_")
        if hasattr(self, attr):
            return getattr(self, attr)
        return self.painted_metal

    # ===================================================================== #
    #  1. MATERIAL SYSTEM (the eight required PBR materials + extras)
    # ===================================================================== #
    @property
    def steel(self):
        if "steel" not in self._cache:
            mat = self._principled_mat(
                "M_Steel", base_color=(0.56, 0.57, 0.58, 1.0),
                metallic=1.0, roughness=0.35, specular=0.5)
            self._add_subtle_roughness_noise(mat, 0.25, 0.45, scale=60)
            self._cache["steel"] = mat
        return self._cache["steel"]

    @property
    def aluminum(self):
        if "aluminum" not in self._cache:
            mat = self._principled_mat(
                "M_Aluminum", base_color=(0.91, 0.92, 0.94, 1.0),
                metallic=1.0, roughness=0.18, anisotropic=0.4)
            self._cache["aluminum"] = mat
        return self._cache["aluminum"]

    @property
    def glass(self):
        if "glass" not in self._cache:
            mat = self._principled_mat(
                "M_Glass", base_color=(0.95, 0.97, 1.0, 1.0),
                metallic=0.0, roughness=0.02, transmission=1.0, ior=1.45)
            mat.use_screen_refraction = True
            try:
                mat.blend_method = "BLEND"
            except Exception:
                pass
            self._cache["glass"] = mat
        return self._cache["glass"]

    @property
    def battery_cell(self):
        """Cylindrical 21700-style cell: brushed metal can + blue wrap top/bottom."""
        if "battery_cell" not in self._cache:
            mat, created = self._new("M_BatteryCell")
            if created:
                nt = mat.node_tree
                bsdf = nt.nodes.get("Principled BSDF")
                set_principled(bsdf, metallic=1.0, roughness=0.22)
                # gradient from blue wrap to bright nickel rim using object Z
                tex = nt.nodes.new("ShaderNodeTexCoord")
                sep = nt.nodes.new("ShaderNodeSeparateXYZ")
                ramp = nt.nodes.new("ShaderNodeValToRGB")
                nt.links.new(tex.outputs["Generated"], sep.inputs["Vector"])
                nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
                ramp.color_ramp.elements[0].position = 0.08
                ramp.color_ramp.elements[0].color = (0.85, 0.86, 0.88, 1)  # rim
                ramp.color_ramp.elements[1].position = 0.18
                ramp.color_ramp.elements[1].color = (0.02, 0.15, 0.45, 1)  # blue wrap
                nt.links.new(ramp.outputs["Color"],
                             bsdf.inputs["Base Color"])
            self._cache["battery_cell"] = mat
        return self._cache["battery_cell"]

    @property
    def painted_metal(self):
        if "painted_metal" not in self._cache:
            mat = self._principled_mat(
                "M_PaintedMetal", base_color=(0.05, 0.08, 0.12, 1.0),
                metallic=0.1, roughness=0.45, coat=0.4, coat_roughness=0.15)
            self._cache["painted_metal"] = mat
        return self._cache["painted_metal"]

    def painted(self, name, rgb):
        """Factory variant: arbitrary painted colour (cached by name)."""
        key = f"painted_{name}"
        if key not in self._cache:
            mat = self._principled_mat(
                f"M_Paint_{name}", base_color=(*rgb, 1.0),
                metallic=0.1, roughness=0.4, coat=0.35, coat_roughness=0.12)
            self._cache[key] = mat
        return self._cache[key]

    @property
    def asphalt(self):
        if "asphalt" not in self._cache:
            mat, created = self._new("M_Asphalt")
            if created:
                nt = mat.node_tree
                bsdf = nt.nodes.get("Principled BSDF")
                set_principled(bsdf, base_color=(0.03, 0.03, 0.035, 1),
                               metallic=0.0, roughness=0.9)
                noise = nt.nodes.new("ShaderNodeTexNoise")
                noise.inputs["Scale"].default_value = 120
                bump = nt.nodes.new("ShaderNodeBump")
                bump.inputs["Strength"].default_value = 0.15
                nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
                nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
            self._cache["asphalt"] = mat
        return self._cache["asphalt"]

    @property
    def concrete(self):
        if "concrete" not in self._cache:
            mat, created = self._new("M_Concrete")
            if created:
                nt = mat.node_tree
                bsdf = nt.nodes.get("Principled BSDF")
                set_principled(bsdf, base_color=(0.45, 0.45, 0.43, 1),
                               metallic=0.0, roughness=0.8)
                noise = nt.nodes.new("ShaderNodeTexNoise")
                noise.inputs["Scale"].default_value = 8
                noise.inputs["Detail"].default_value = 6
                ramp = nt.nodes.new("ShaderNodeValToRGB")
                ramp.color_ramp.elements[0].color = (0.38, 0.38, 0.37, 1)
                ramp.color_ramp.elements[1].color = (0.5, 0.5, 0.48, 1)
                nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
                nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
                bump = nt.nodes.new("ShaderNodeBump")
                bump.inputs["Strength"].default_value = 0.1
                nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
                nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
            self._cache["concrete"] = mat
        return self._cache["concrete"]

    @property
    def cable_insulation(self):
        if "cable_insulation" not in self._cache:
            mat = self._principled_mat(
                "M_CableInsulation", base_color=(0.01, 0.01, 0.01, 1.0),
                metallic=0.0, roughness=0.35, sheen=0.3)
            self._cache["cable_insulation"] = mat
        return self._cache["cable_insulation"]

    # ===================================================================== #
    #  Extra industrial / sci-fi materials reused by scenes & FX
    # ===================================================================== #
    @property
    def copper(self):
        if "copper" not in self._cache:
            self._cache["copper"] = self._principled_mat(
                "M_Copper", base_color=(0.95, 0.55, 0.28, 1),
                metallic=1.0, roughness=0.25)
        return self._cache["copper"]

    @property
    def pcb_green(self):
        if "pcb" not in self._cache:
            mat = self._principled_mat(
                "M_PCB", base_color=(0.02, 0.18, 0.05, 1),
                metallic=0.2, roughness=0.4, coat=0.3)
            self._cache["pcb"] = mat
        return self._cache["pcb"]

    @property
    def rubber(self):
        if "rubber" not in self._cache:
            self._cache["rubber"] = self._principled_mat(
                "M_Rubber", base_color=(0.015, 0.015, 0.015, 1),
                metallic=0.0, roughness=0.7)
        return self._cache["rubber"]

    @property
    def solar_panel(self):
        if "solar" not in self._cache:
            mat, created = self._new("M_SolarPanel")
            if created:
                nt = mat.node_tree
                bsdf = nt.nodes.get("Principled BSDF")
                set_principled(bsdf, base_color=(0.01, 0.02, 0.06, 1),
                               metallic=0.6, roughness=0.12, coat=0.6)
                # subtle blue iridescence via fresnel-driven emission
                fres = nt.nodes.new("ShaderNodeFresnel")
                fres.inputs["IOR"].default_value = 1.6
                set_principled(bsdf, emission_color=(0.0, 0.05, 0.2, 1),
                               emission_strength=0.0)
                nt.links.new(fres.outputs["Fac"], bsdf.inputs["Emission Strength"])
            self._cache["solar"] = mat
        return self._cache["solar"]

    # -- emissive / LED ------------------------------------------------------ #
    def led(self, name, rgb, strength=8.0):
        key = f"led_{name}"
        if key not in self._cache:
            mat, created = self._new(f"M_LED_{name}")
            if created:
                nt = mat.node_tree
                bsdf = nt.nodes.get("Principled BSDF")
                set_principled(bsdf, base_color=(*rgb, 1),
                               emission_color=(*rgb, 1),
                               emission_strength=strength)
            self._cache[key] = mat
        return self._cache[key]

    def emission(self, name, rgb, strength=20.0):
        """Pure emission shader (for laser cores, energy lines, screens)."""
        key = f"emit_{name}"
        if key not in self._cache:
            mat, created = self._new(f"M_Emit_{name}")
            if created:
                nt = mat.node_tree
                nt.nodes.clear()
                emit = nt.nodes.new("ShaderNodeEmission")
                out = nt.nodes.new("ShaderNodeOutputMaterial")
                emit.inputs["Color"].default_value = (*rgb, 1)
                emit.inputs["Strength"].default_value = strength
                nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
            self._cache[key] = mat
        return self._cache[key]

    # -- screen / SCADA panel (image or animated emission) ------------------- #
    def screen(self, name, rgb=(0.05, 0.4, 0.9), strength=4.0):
        return self.emission(f"screen_{name}", rgb, strength)

    # ===================================================================== #
    #  6. VFX SHADERS — thermal imaging + hologram
    # ===================================================================== #
    @property
    def thermal(self):
        """Thermal-camera shader: maps facing ratio + noise to an iron LUT."""
        if "thermal" not in self._cache:
            mat, created = self._new("M_Thermal")
            if created:
                nt = mat.node_tree
                nt.nodes.clear()
                geo = nt.nodes.new("ShaderNodeNewGeometry")
                noise = nt.nodes.new("ShaderNodeTexNoise")
                noise.inputs["Scale"].default_value = 4.0
                mix = nt.nodes.new("ShaderNodeMix")
                mix.data_type = "FLOAT"
                ramp = nt.nodes.new("ShaderNodeValToRGB")
                # iron palette: black -> purple -> red -> orange -> yellow -> white
                cr = ramp.color_ramp
                cr.elements[0].position = 0.0
                cr.elements[0].color = (0.0, 0.0, 0.1, 1)
                cr.elements[1].position = 1.0
                cr.elements[1].color = (1.0, 1.0, 0.9, 1)
                for pos, col in [(0.3, (0.4, 0.0, 0.5, 1)),
                                 (0.55, (0.9, 0.1, 0.0, 1)),
                                 (0.78, (1.0, 0.6, 0.0, 1))]:
                    e = cr.elements.new(pos)
                    e.color = col
                emit = nt.nodes.new("ShaderNodeEmission")
                out = nt.nodes.new("ShaderNodeOutputMaterial")
                nt.links.new(geo.outputs["Pointiness"], mix.inputs["A"])
                nt.links.new(noise.outputs["Fac"], mix.inputs["B"])
                mix.inputs["Factor"].default_value = 0.4
                nt.links.new(mix.outputs["Result"], ramp.inputs["Fac"])
                nt.links.new(ramp.outputs["Color"], emit.inputs["Color"])
                emit.inputs["Strength"].default_value = 1.5
                nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
            self._cache["thermal"] = mat
        return self._cache["thermal"]

    @property
    def hologram(self):
        """Transparent additive hologram with fresnel rim and scanlines."""
        if "hologram" not in self._cache:
            mat, created = self._new("M_Hologram")
            if created:
                mat.blend_method = "BLEND"
                mat.show_transparent_back = False
                nt = mat.node_tree
                nt.nodes.clear()
                out = nt.nodes.new("ShaderNodeOutputMaterial")
                emit = nt.nodes.new("ShaderNodeEmission")
                transp = nt.nodes.new("ShaderNodeBsdfTransparent")
                mix = nt.nodes.new("ShaderNodeMixShader")
                fres = nt.nodes.new("ShaderNodeFresnel")
                fres.inputs["IOR"].default_value = 1.3
                wave = nt.nodes.new("ShaderNodeTexWave")
                wave.inputs["Scale"].default_value = 60
                add = nt.nodes.new("ShaderNodeMath")
                add.operation = "MULTIPLY_ADD"
                emit.inputs["Color"].default_value = (0.1, 0.8, 1.0, 1)
                emit.inputs["Strength"].default_value = 3.0
                nt.links.new(fres.outputs["Fac"], add.inputs[0])
                add.inputs[1].default_value = 0.7
                nt.links.new(wave.outputs["Fac"], add.inputs[2])
                nt.links.new(add.outputs["Value"], mix.inputs["Fac"])
                nt.links.new(transp.outputs["BSDF"], mix.inputs[1])
                nt.links.new(emit.outputs["Emission"], mix.inputs[2])
                nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
            self._cache["hologram"] = mat
        return self._cache["hologram"]

    # ===================================================================== #
    #  helpers
    # ===================================================================== #
    def _add_subtle_roughness_noise(self, mat, lo, hi, scale=50):
        nt = mat.node_tree
        bsdf = nt.nodes.get("Principled BSDF")
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = scale
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.35
        ramp.color_ramp.elements[0].color = (lo, lo, lo, 1)
        ramp.color_ramp.elements[1].position = 0.65
        ramp.color_ramp.elements[1].color = (hi, hi, hi, 1)
        nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
        if "Roughness" in bsdf.inputs:
            nt.links.new(ramp.outputs["Color"], bsdf.inputs["Roughness"])


# Module-level singleton so every scene shares one cache.
LIB = MaterialLibrary()


def get_library():
    return LIB
