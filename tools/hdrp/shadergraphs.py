"""Writes the game's HDRP Shader Graphs (unity/Assets/Resources/Shaders/HD/*.shadergraph).

Each graph is only wiring: the game's shader logic lives in HLSL next to it (FS*.hlsl, ported from the Built-in
shaders), called by one Custom Function node per stage. The graphs keep the old shader names ("FS/Lit", ...) and
property names (_Color, _Grain, ...), so the C# that makes and sets the materials stays as it is.

    python -I tools/hdrp/shadergraphs.py

A spec (SPECS below):
    name      shader name under FS/ (= file name)
    hlsl      the HLSL file (in the same folder) with <frag>_float and <vert>_float
    target    "lit" | "unlit" | "hair" (HDRP Hair, Kajiya-Kay on cards: HairStrandDirection (tangent space), SpecularTint,
              SecondarySpecularTint, ... blocks instead of Metallic/anisotropy)
    props     [(reference, kind, default)], kind: float, color, vector, tex (default white|grey|black|bump), texarray
    vert      (function, [inputs], [outputs]) or None; outputs from Position, Normal, Tangent (object space)
    frag      (function, [inputs], [outputs]); outputs are block names (BaseColor, NormalTS, NormalWS, Metallic,
              Smoothness, Occlusion, Emission, Alpha, AlphaClipThreshold, CoatMask, Thickness, ...)
    inputs    built-ins: posOS normalOS tangentOS posWS (absolute world) normalWS tangentWS viewWS color uv0..uv3 time
              front screen; anything else is a property reference
    options   surface opaque|transparent, blend alpha|additive|premultiply, clip, sided (0 off, 1 on, 2 flip,
              3 mirror), material standard|translucent|subsurface|anisotropy (HDRP Lit material types: anisotropy takes the
              TangentWS + Anisotropy blocks, translucent Thickness + TransmissionMask with HDRP's foliage diffusion profile:
              thin-object transmission; subsurface takes profile "skin" for HDRP's Skin diffusion profile, else Foliage),
              coat (clear coat: CoatMask), pass (render queue type), zwrite, normal_space
              tangent|world, fog (transparent), depth_prepass
"""
import hashlib
import json
import os
import sys
import uuid

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "unity", "Assets", "Resources", "Shaders", "HD")
FOLIAGE_PROFILE = "2384dbf2c1c420f45a792fbc315fbfb1"  # HDRP's FoliageDiffusionProfile.asset
SKIN_PROFILE = "404820c4cf36ad944862fa59c56064f0"  # HDRP's SkinDiffusionProfile.asset (in the default profile list, like Foliage)
PROFILES = {"foliage": FOLIAGE_PROFILE, "skin": SKIN_PROFILE}

_counter = [0]


def oid(*parts):
    """Deterministic object ids, so a rerun changes nothing that did not change."""
    _counter[0] += 1
    return hashlib.md5(("/".join(map(str, parts)) + f"#{_counter[0]}").encode()).hexdigest()


def guid_of(name):
    return hashlib.md5(("fishfold-hd/" + name).encode()).hexdigest()


def meta(path, importer):
    g = guid_of(os.path.basename(path))
    with open(path + ".meta", "w", newline="\n") as f:
        f.write(f"fileFormatVersion: 2\nguid: {g}\n{importer}")
    return g


V0 = {"x": 0.0, "y": 0.0, "z": 0.0}


def slot(kind, sid, name, io, stage=3, **extra):
    """io 0 = input, 1 = output; stage 1 vertex, 2 fragment, 3 both."""
    types = {
        "float": "Vector1MaterialSlot", "vec2": "Vector2MaterialSlot", "vec3": "Vector3MaterialSlot",
        "vec4": "Vector4MaterialSlot", "bool": "BooleanMaterialSlot", "tex": "Texture2DInputMaterialSlot",
        "texarray": "Texture2DArrayInputMaterialSlot", "texout": "Texture2DMaterialSlot",
        "texarrayout": "Texture2DArrayMaterialSlot", "color": "ColorRGBMaterialSlot", "normal": "NormalMaterialSlot",
        "position": "PositionMaterialSlot", "tangent": "TangentMaterialSlot",
    }
    o = {"m_SGVersion": 0, "m_Type": "UnityEditor.ShaderGraph." + types[kind], "m_ObjectId": oid("slot", name),
         "m_Id": sid, "m_DisplayName": name, "m_SlotType": io, "m_Hidden": False, "m_ShaderOutputName": name,
         "m_StageCapability": stage}
    if kind == "float":
        v = extra.get("value", 0.0)
        o.update({"m_Value": v, "m_DefaultValue": v, "m_Labels": []})
    elif kind == "vec2":
        o.update({"m_Value": {"x": 0.0, "y": 0.0}, "m_DefaultValue": {"x": 0.0, "y": 0.0}, "m_Labels": []})
    elif kind in ("vec3", "normal", "position", "tangent", "color"):
        v = extra.get("value", V0)
        o.update({"m_Value": v, "m_DefaultValue": V0, "m_Labels": []})
        if kind in ("normal", "position", "tangent"):
            o["m_Space"] = extra.get("space", 0)
        if kind == "color":
            o["m_ColorMode"] = extra.get("mode", 0)
            o["m_DefaultColor"] = {"r": v["x"], "g": v["y"], "b": v["z"], "a": 1.0}
    elif kind == "vec4":
        z = {"x": 0.0, "y": 0.0, "z": 0.0, "w": 0.0}
        o.update({"m_Value": z, "m_DefaultValue": z, "m_Labels": []})
    elif kind == "bool":
        o.update({"m_Value": True, "m_DefaultValue": True})
    elif kind == "tex":
        o.update({"m_BareResource": False, "m_Texture": {"m_SerializedTexture": "", "m_Guid": ""}, "m_DefaultType": 0})
    elif kind == "texarray":
        o.update({"m_BareResource": False,
                  "m_TextureArray": {"m_SerializedTexture": "{\"textureArray\":{\"instanceID\":0}}", "m_Guid": ""}})
    elif kind in ("texout", "texarrayout"):
        o.update({"m_BareResource": False})
    return o


# block -> (descriptor, slot kind, display name, extra)
BLOCKS = {
    "Position": ("VertexDescription.Position", "position", "Position", {"stage": 1}),
    "Normal": ("VertexDescription.Normal", "normal", "Normal", {"stage": 1}),
    "Tangent": ("VertexDescription.Tangent", "tangent", "Tangent", {"stage": 1}),
    "BaseColor": ("SurfaceDescription.BaseColor", "color", "Base Color", {"stage": 2, "value": {"x": 0.5, "y": 0.5, "z": 0.5}}),
    "NormalTS": ("SurfaceDescription.NormalTS", "normal", "Normal (Tangent Space)", {"stage": 2, "space": 3}),
    "NormalWS": ("SurfaceDescription.NormalWS", "normal", "Normal (World Space)", {"stage": 2, "space": 2}),
    "BentNormal": ("SurfaceDescription.BentNormal", "normal", "Bent Normal", {"stage": 2, "space": 3}),
    "Metallic": ("SurfaceDescription.Metallic", "float", "Metallic", {"stage": 2}),
    "Smoothness": ("SurfaceDescription.Smoothness", "float", "Smoothness", {"stage": 2, "value": 0.5}),
    "Occlusion": ("SurfaceDescription.Occlusion", "float", "Ambient Occlusion", {"stage": 2, "value": 1.0}),
    "Emission": ("SurfaceDescription.Emission", "color", "Emission", {"stage": 2, "mode": 1}),
    "Alpha": ("SurfaceDescription.Alpha", "float", "Alpha", {"stage": 2, "value": 1.0}),
    "AlphaClipThreshold": ("SurfaceDescription.AlphaClipThreshold", "float", "Alpha Clip Threshold", {"stage": 2, "value": 0.5}),
    "CoatMask": ("SurfaceDescription.CoatMask", "float", "Coat Mask", {"stage": 2}),
    "Thickness": ("SurfaceDescription.Thickness", "float", "Thickness", {"stage": 2, "value": 1.0}),
    "SpecularOcclusion": ("SurfaceDescription.SpecularOcclusion", "float", "Specular Occlusion", {"stage": 2, "value": 1.0}),
    "SubsurfaceMask": ("SurfaceDescription.SubsurfaceMask", "float", "Subsurface Mask", {"stage": 2, "value": 1.0}),
    "TransmissionMask": ("SurfaceDescription.TransmissionMask", "float", "Transmission Mask", {"stage": 2, "value": 1.0}),
    "TangentWS": ("SurfaceDescription.TangentWS", "tangent", "Tangent (World Space)", {"stage": 2, "space": 2}),
    "Anisotropy": ("SurfaceDescription.Anisotropy", "float", "Anisotropy", {"stage": 2}),
    # HDRP Hair (Kajiya-Kay, "Approximate")
    "HairStrandDirection": ("SurfaceDescription.HairStrandDirection", "vec3", "Hair Strand Direction", {"stage": 2, "value": {"x": 0.0, "y": -1.0, "z": 0.0}}),
    "Transmittance": ("SurfaceDescription.Transmittance", "vec3", "Transmittance", {"stage": 2, "value": {"x": 0.3, "y": 0.195, "z": 0.09}}),
    "RimTransmissionIntensity": ("SurfaceDescription.RimTransmissionIntensity", "float", "Rim Transmission Intensity", {"stage": 2, "value": 0.2}),
    "SpecularTint": ("SurfaceDescription.SpecularTint", "color", "Specular Tint", {"stage": 2, "value": {"x": 1.0, "y": 1.0, "z": 1.0}}),
    "SpecularShift": ("SurfaceDescription.SpecularShift", "float", "Specular Shift", {"stage": 2, "value": 0.1}),
    "SecondarySpecularTint": ("SurfaceDescription.SecondarySpecularTint", "color", "Secondary Specular Tint", {"stage": 2, "value": {"x": 0.5, "y": 0.5, "z": 0.5}}),
    "SecondarySmoothness": ("SurfaceDescription.SecondarySmoothness", "float", "Secondary Smoothness", {"stage": 2, "value": 0.5}),
    "SecondarySpecularShift": ("SurfaceDescription.SecondarySpecularShift", "float", "Secondary Specular Shift", {"stage": 2, "value": -0.1}),
}
BLOCK_KIND = {"position": "vec3", "normal": "vec3", "tangent": "vec3", "color": "vec3", "vec3": "vec3", "float": "float"}

# built-in inputs: (node type, extra fields, output slot kind, slot id)
BUILTINS = {
    "posOS": ("PositionNode", {"m_SGVersion": 1, "m_Space": 0, "m_PositionSource": 0}, "vec3"),
    "posWS": ("PositionNode", {"m_SGVersion": 1, "m_Space": 4, "m_PositionSource": 0}, "vec3"),
    "posRWS": ("PositionNode", {"m_SGVersion": 1, "m_Space": 2, "m_PositionSource": 0}, "vec3"),
    "normalOS": ("NormalVectorNode", {"m_Space": 0}, "vec3"),
    "normalWS": ("NormalVectorNode", {"m_Space": 2}, "vec3"),
    "tangentOS": ("TangentVectorNode", {"m_Space": 0}, "vec3"),
    "tangentWS": ("TangentVectorNode", {"m_Space": 2}, "vec3"),
    "bitangentWS": ("BitangentVectorNode", {"m_Space": 2}, "vec3"),
    "viewWS": ("ViewDirectionNode", {"m_SGVersion": 1, "m_Space": 2}, "vec3"),
    "color": ("VertexColorNode", {}, "vec4"),
    "uv0": ("UVNode", {"m_OutputChannel": 0}, "vec4"),
    "uv1": ("UVNode", {"m_OutputChannel": 1}, "vec4"),
    "uv2": ("UVNode", {"m_OutputChannel": 2}, "vec4"),
    "uv3": ("UVNode", {"m_OutputChannel": 3}, "vec4"),
    "time": ("TimeNode", {}, "float"),
    "front": ("IsFrontFaceNode", {}, "bool"),
    "screen": ("ScreenPositionNode", {"m_ScreenSpaceType": 0}, "vec4"),
}
VERTEX_OK = {"posOS", "posWS", "posRWS", "normalOS", "normalWS", "tangentOS", "tangentWS", "color", "uv0", "uv1", "uv2", "uv3", "time"}

PROP_TYPES = {
    "float": ("Internal.Vector1ShaderProperty", "float"),
    "color": ("Internal.ColorShaderProperty", "vec4"),
    "vector": ("Internal.Vector4ShaderProperty", "vec4"),
    "tex": ("Internal.Texture2DShaderProperty", "tex"),
    "texarray": ("Internal.Texture2DArrayShaderProperty", "texarray"),
}
TEX_DEFAULT = {"white": 0, "black": 1, "grey": 2, "gray": 2, "bump": 3}


def node(kind, name, slots, **fields):
    o = {"m_SGVersion": 0, "m_Type": "UnityEditor.ShaderGraph." + kind, "m_ObjectId": oid("node", kind, name),
         "m_Group": {"m_Id": ""}, "m_Name": name,
         "m_DrawState": {"m_Expanded": True, "m_Position": {"serializedVersion": "2", "x": 0.0, "y": 0.0, "width": 200.0, "height": 100.0}},
         "m_Slots": [{"m_Id": s["m_ObjectId"]} for s in slots], "synonyms": [], "m_Precision": 0,
         "m_PreviewExpanded": False, "m_DismissedVersion": 0, "m_PreviewMode": 0, "m_CustomColors": {"m_SerializableColors": []}}
    o.update(fields)
    return o


def build(spec):
    _counter[0] = 0
    objs, nodes, edges = [], [], []
    props, prop_kind, prop_node = [], {}, {}

    def add(o):
        objs.append(o)
        return o

    def edge(src_node, src_slot, dst_node, dst_slot):
        edges.append({"m_OutputSlot": {"m_Node": {"m_Id": src_node}, "m_SlotId": src_slot},
                      "m_InputSlot": {"m_Node": {"m_Id": dst_node}, "m_SlotId": dst_slot}})

    for ref, kind, default in spec.get("props", []):
        ptype, skind = PROP_TYPES[kind]
        p = {"m_SGVersion": 1 if kind in ("float", "vector") else (2 if kind == "color" else 0),
             "m_Type": "UnityEditor.ShaderGraph." + ptype, "m_ObjectId": oid("prop", ref),
             "m_Guid": {"m_GuidSerialized": str(uuid.UUID(hashlib.md5(ref.encode()).hexdigest()))},
             "m_Name": ref.lstrip("_"), "m_DefaultReferenceName": "", "m_OverrideReferenceName": ref,
             "m_GeneratePropertyBlock": True, "m_Precision": 0, "overrideHLSLDeclaration": False,
             "hlslDeclarationOverride": 0, "m_Hidden": False}
        if kind == "float":
            p.update({"m_Value": float(default), "m_FloatType": 0, "m_RangeValues": {"x": 0.0, "y": 1.0}})
        elif kind in ("color", "vector"):
            r, g, b, a = (list(default) + [1.0] * 4)[:4]
            p["m_Value"] = {"r": r, "g": g, "b": b, "a": a} if kind == "color" else {"x": r, "y": g, "z": b, "w": a}
            if kind == "color":
                p["m_ColorMode"] = 1 if spec.get("hdr_colors") and ref in spec["hdr_colors"] else 0
        elif kind == "tex":
            p.update({"m_Value": {"m_SerializedTexture": "{\"texture\":{\"instanceID\":0}}", "m_Guid": ""},
                      "m_Modifiable": True, "m_DefaultType": TEX_DEFAULT[default or "white"]})
        elif kind == "texarray":
            p.update({"m_Value": {"m_SerializedTexture": "{\"textureArray\":{\"instanceID\":0}}", "m_Guid": ""},
                      "m_Modifiable": True})
        add(p)
        props.append(p)
        prop_kind[ref] = skind

    builtin_nodes = {}

    def source(name, stage):
        """(node id, slot id, kind) feeding an input called name."""
        if name in BUILTINS:
            key = (name, stage)
            if key not in builtin_nodes:
                ntype, fields, kind = BUILTINS[name]
                if name == "time":
                    s = [add(slot("float", i, n, 1)) for i, n in enumerate(["Time", "Sine Time", "Cosine Time", "Delta Time", "Smooth Delta"])]
                else:
                    s = [add(slot(kind, 0, "Out", 1))]
                n = node(ntype, f"{name}{stage}", s, **fields)
                add(n)
                nodes.append(n)
                builtin_nodes[key] = (n["m_ObjectId"], 0, kind)
            return builtin_nodes[key]
        if name not in prop_kind:
            raise SystemExit(f"{spec['name']}: unknown input {name}")
        key = (name, stage)
        if key not in prop_node:
            kind = prop_kind[name]
            out_kind = {"tex": "texout", "texarray": "texarrayout"}.get(kind, kind)
            s = add(slot(out_kind, 0, "Out", 1))
            p = next(p for p in props if p["m_OverrideReferenceName"] == name)
            n = node("PropertyNode", name, [s], m_Property={"m_Id": p["m_ObjectId"]})
            add(n)
            nodes.append(n)
            prop_node[key] = (n["m_ObjectId"], 0, kind)
        return prop_node[key]

    blocks = {}

    def block(name):
        if name not in blocks:
            desc, kind, disp, extra = BLOCKS[name]
            extra = dict(extra)
            stage = extra.pop("stage")
            if name in ("Thickness",) and spec.get("thickness") is not None:
                extra["value"] = spec["thickness"]
            s = add(slot(kind, 0, disp, 0, stage, **extra))
            s["m_ShaderOutputName"] = desc.split(".")[1]
            n = node("BlockNode", desc, [s], m_SerializedDescriptor=desc)
            add(n)
            blocks[name] = n
        return blocks[name]

    def function(fn, ins, outs, stage):
        slots, i = [], 0
        for name in ins:
            kind = source(name, stage)[2]
            slots.append(add(slot(kind, i, name, 0, stage)))
            i += 1
        out_ids = {}
        for name in outs:
            kind = BLOCK_KIND[BLOCKS[name][1]]
            slots.append(add(slot(kind, i, name, 1, stage)))
            out_ids[name] = i
            i += 1
        n = node("CustomFunctionNode", fn, slots, m_SGVersion=1, m_SourceType=0, m_FunctionName=fn,
                 m_FunctionSource=spec["hlsl_guid"], m_FunctionSourceUsePragmas=True, m_FunctionBody="")
        add(n)
        nodes.append(n)
        for k, name in enumerate(ins):
            src = source(name, stage)
            edge(src[0], src[1], n["m_ObjectId"], k)
        for name, sid in out_ids.items():
            b = block(name)
            edge(n["m_ObjectId"], sid, b["m_ObjectId"], 0)

    vert_blocks = ["Position", "Normal", "Tangent"]
    if spec.get("vert"):
        fn, ins, outs = spec["vert"]
        bad = [x for x in ins if x in BUILTINS and x not in VERTEX_OK]
        if bad:
            raise SystemExit(f"{spec['name']}: {bad} not available in the vertex stage")
        function(fn, ins, outs, 1)
    for b in vert_blocks:
        block(b)
    fn, ins, outs = spec["frag"]
    function(fn, ins, outs, 2)
    hair = spec.get("target") == "hair"
    lit = spec.get("target", "lit") in ("lit", "hair")
    frag_blocks = ["BaseColor", "Emission", "Alpha"] if not lit else ["BaseColor", "NormalWS" if spec.get("normal_space") == "world" else "NormalTS",
                                                                     "BentNormal", "Metallic", "Smoothness", "Occlusion", "Emission", "Alpha"]
    if hair:
        frag_blocks.remove("Metallic")   # the hair's specular is its own (Kajiya-Kay's two tinted lobes)
    if spec.get("clip"):
        frag_blocks.append("AlphaClipThreshold")
    if lit and spec.get("coat"):
        frag_blocks.append("CoatMask")
    if lit and spec.get("material") in ("translucent", "subsurface"):
        frag_blocks.append("Thickness")
    if lit and spec.get("material") == "anisotropy":
        frag_blocks += ["TangentWS", "Anisotropy"]
    for b in outs:
        if b not in frag_blocks:
            frag_blocks.append(b)
    for b in frag_blocks:
        block(b)
    if lit and spec.get("material") in ("translucent", "subsurface"):
        s = add({"m_SGVersion": 0, "m_Type": "UnityEditor.Rendering.HighDefinition.DiffusionProfileInputMaterialSlot",
                 "m_ObjectId": oid("slot", "diffusion"), "m_Id": 0, "m_DisplayName": "Diffusion Profile", "m_SlotType": 0,
                 "m_Hidden": False, "m_ShaderOutputName": "DiffusionProfileHash", "m_StageCapability": 2, "m_Value": 0.0,
                 "m_DefaultValue": 0.0, "m_Labels": [], "m_DiffusionProfile": {"selectedEntry": 0, "popupEntries": []},
                 "m_SerializedDiffusionProfile": json.dumps({"diffusionProfileAsset": {"fileID": 11400000, "guid": PROFILES[spec.get("profile", "foliage")], "type": 2}}),
                 "m_Version": 1})
        n = node("BlockNode", "SurfaceDescription.DiffusionProfileHash", [s], m_SerializedDescriptor="SurfaceDescription.DiffusionProfileHash")
        add(n)
        blocks["DiffusionProfileHash"] = n
        frag_blocks.append("DiffusionProfileHash")
    for b in blocks.values():
        if b not in nodes:
            nodes.append(b)

    # target
    hd = "UnityEditor.Rendering.HighDefinition.ShaderGraph."
    transparent = spec.get("surface") == "transparent"
    system = add({"m_SGVersion": 0, "m_Type": hd + "SystemData", "m_ObjectId": oid("system"), "m_MaterialNeedsUpdateHash": 0,
                  "m_SurfaceType": 1 if transparent else 0,
                  "m_RenderingPass": spec.get("pass", 4 if transparent else 1),
                  "m_BlendMode": {"alpha": 0, "additive": 1, "premultiply": 2}[spec.get("blend", "alpha")],
                  "m_ZTest": 4, "m_ZWrite": spec.get("zwrite", not transparent),
                  "m_TransparentCullMode": 2, "m_OpaqueCullMode": 2, "m_SortPriority": 0,
                  "m_AlphaTest": bool(spec.get("clip")), "m_TransparentDepthPrepass": bool(spec.get("depth_prepass")),
                  "m_TransparentDepthPostpass": False, "m_SupportLodCrossFade": False,
                  "m_DoubleSidedMode": spec.get("sided", 0), "m_DOTSInstancing": False, "m_Version": 0,
                  "m_FirstTimeMigrationExecuted": True, "inspectorFoldoutMask": 0})
    builtin = add({"m_SGVersion": 0, "m_Type": hd + "BuiltinData", "m_ObjectId": oid("builtin"), "m_Distortion": False,
                   "m_DistortionMode": 0, "m_DistortionDepthTest": True, "m_AddPrecomputedVelocity": False,
                   "m_TransparentWritesMotionVec": False, "m_AlphaToMask": False, "m_DepthOffset": False,
                   "m_TransparencyFog": spec.get("fog", True), "m_AlphaTestShadow": bool(spec.get("clip")),
                   "m_BackThenFrontRendering": False, "m_TransparentDepthPrepass": False,
                   "m_TransparentDepthPostpass": False, "m_SupportLodCrossFade": False})
    datas = [system, builtin]
    if lit:
        material = {"standard": 0, "subsurface": 1, "anisotropy": 2, "translucent": 5}[spec.get("material", "standard")]
        # m_MaterialType is what a never-migrated graph (version 0) is upgraded from; the mask is HDRP 17's own field
        mask = {0: 2, 1: 1}.get(material, 1 << material)
        litdata = add({"m_SGVersion": 0, "m_Type": hd + "HDLitData", "m_ObjectId": oid("litdata"), "m_RayTracing": False,
                       "m_MaterialType": material, "m_MaterialTypeMask": mask, "m_RefractionModel": 0, "m_SSSTransmission": True,
                       "m_EnergyConservingSpecular": True, "m_ClearCoat": bool(spec.get("coat"))})
        lighting = add({"m_SGVersion": 0, "m_Type": hd + "LightingData", "m_ObjectId": oid("lighting"),
                        "m_NormalDropOffSpace": 2 if spec.get("normal_space") == "world" else 0,
                        "m_BlendPreserveSpecular": True, "m_ReceiveDecals": spec.get("decals", True), "m_ReceiveSSR": True,
                        "m_ReceiveSSRTransparent": bool(spec.get("ssr_transparent")), "m_SpecularAA": False,
                        # Custom (3) when the graph writes its own Specular Occlusion block, else from the AO (1)
                        "m_SpecularOcclusionMode": 3 if "SpecularOcclusion" in spec["frag"][2] else 1,
                        "m_OverrideBakedGI": False})
        if hair:
            # Approximate (Kajiya-Kay) on cards: the two lobes' tints are the graph's own blocks
            hairdata = add({"m_SGVersion": 0, "m_Type": hd + "HairData", "m_ObjectId": oid("hairdata"), "m_MaterialType": 0,
                            "m_DirectionalFractionMode": 0, "m_ColorParameterization": 0, "m_GeometryType": 0,
                            "m_EnvironmentSamples": 1, "m_AreaLightSamples": 1})
            datas += [hairdata, lighting]
            sub = add({"m_SGVersion": 0, "m_Type": hd + "HairSubTarget", "m_ObjectId": oid("subtarget")})
        else:
            datas += [litdata, lighting]
            sub = add({"m_SGVersion": 0, "m_Type": hd + "HDLitSubTarget", "m_ObjectId": oid("subtarget")})
    else:
        unlit = add({"m_SGVersion": 0, "m_Type": hd + "HDUnlitData", "m_ObjectId": oid("unlitdata"),
                     "m_EnableShadowMatte": False, "m_DistortionOnly": False})
        datas.append(unlit)
        sub = add({"m_SGVersion": 0, "m_Type": hd + "HDUnlitSubTarget", "m_ObjectId": oid("subtarget")})
    target = add({"m_SGVersion": 0, "m_Type": hd + "HDTarget", "m_ObjectId": oid("target"),
                  "m_ActiveSubTarget": {"m_Id": sub["m_ObjectId"]}, "m_Datas": [{"m_Id": d["m_ObjectId"]} for d in datas],
                  "m_CustomEditorGUI": "", "m_SupportVFX": False, "m_SupportLineRendering": False})
    category = add({"m_SGVersion": 0, "m_Type": "UnityEditor.ShaderGraph.CategoryData", "m_ObjectId": oid("category"),
                    "m_Name": "", "m_ChildObjectList": [{"m_Id": p["m_ObjectId"]} for p in props]})

    graph = {"m_SGVersion": 3, "m_Type": "UnityEditor.ShaderGraph.GraphData", "m_ObjectId": oid("graph"),
             "m_Properties": [{"m_Id": p["m_ObjectId"]} for p in props], "m_Keywords": [], "m_Dropdowns": [],
             "m_CategoryData": [{"m_Id": category["m_ObjectId"]}],
             "m_Nodes": [{"m_Id": n["m_ObjectId"]} for n in nodes], "m_GroupDatas": [], "m_StickyNoteDatas": [],
             "m_Edges": edges,
             "m_VertexContext": {"m_Position": {"x": 0.0, "y": 0.0}, "m_Blocks": [{"m_Id": blocks[b]["m_ObjectId"]} for b in vert_blocks]},
             "m_FragmentContext": {"m_Position": {"x": 0.0, "y": 200.0}, "m_Blocks": [{"m_Id": blocks[b]["m_ObjectId"]} for b in frag_blocks]},
             "m_PreviewData": {"serializedMesh": {"m_SerializedMesh": "{\"mesh\":{\"instanceID\":0}}", "m_Guid": ""}, "preventRotation": False},
             "m_Path": "FS", "m_GraphPrecision": 1, "m_PreviewMode": 2, "m_OutputNode": {"m_Id": ""}, "m_SubDatas": [],
             "m_ActiveTargets": [{"m_Id": target["m_ObjectId"]}]}
    return "\n\n".join(json.dumps(o, indent=4) for o in [graph] + objs) + "\n"


SPECS = []


def spec(**kw):
    SPECS.append(kw)


# ---- FS/Lit: vertex colour x world grain; vertex alpha < 1 sways in the wind ------------------------------------------
spec(name="Lit", hlsl="FSLit.hlsl",
     props=[("_Color", "color", (1, 1, 1, 1)), ("_Glossiness", "float", 0.12), ("_Metallic", "float", 0.0),
            ("_Grain", "tex", "grey"), ("_GrainScale", "float", 0.35), ("_GrainStrength", "float", 0.35),
            ("_Wind", "float", 0.0), ("_Cull", "float", 2.0)],
     vert=("FSLitVert", ["posOS", "posWS", "color", "time", "_Wind"], ["Position"]),
     frag=("FSLitFrag", ["posWS", "normalWS", "color", "_Color", "_Glossiness", "_Metallic", "_Grain", "_GrainScale", "_GrainStrength"],
           ["BaseColor", "Metallic", "Smoothness"]))

# ---- unlit ------------------------------------------------------------------------------------------------------------
spec(name="Unlit", hlsl="FSUnlit.hlsl", target="unlit", props=[("_Color", "color", (1, 1, 1, 1))],
     frag=("FSUnlitFrag", ["color", "_Color"], ["BaseColor", "Alpha"]))
spec(name="Flame", hlsl="FSUnlit.hlsl", target="unlit", surface="transparent", blend="additive", sided=1, fog=False,
     props=[("_Color", "color", (1, 0.6, 0.2, 1)), ("_Strength", "float", 1.0)],
     frag=("FSFlameFrag", ["uv0", "color", "time", "_Color", "_Strength"], ["BaseColor", "Alpha"]))
spec(name="Mayfly", hlsl="FSUnlit.hlsl", target="unlit", clip=True, sided=1,
     props=[("_Fade", "float", 1.0), ("_Light", "float", 1.0), ("_Tint", "color", (0.95, 0.9, 0.78, 1))],
     vert=("FSMayflyVert", ["uv0", "uv1", "time", "_Fade"], ["Position"]),
     frag=("FSMayflyFrag", ["uv0", "uv1", "time", "_Fade", "_Light", "_Tint"], ["BaseColor", "Alpha", "AlphaClipThreshold"]))
spec(name="Mist", hlsl="FSUnlit.hlsl", target="unlit", surface="transparent", sided=1,
     props=[("_Noise", "tex", "grey"), ("_MistColor", "color", (0.86, 0.88, 0.9, 1)), ("_Density", "float", 0.0)],
     frag=("FSMistFrag", ["posWS", "uv1", "_Noise", "_MistColor", "_Density"], ["BaseColor", "Alpha"]))
spec(name="Rain", hlsl="FSUnlit.hlsl", target="unlit", surface="transparent", sided=1,
     props=[("_Area", "vector", (40, 14, 40, 0)), ("_Speed", "float", 9.0), ("_Slant", "float", 0.12), ("_Length", "float", 0.32),
            ("_Tint", "color", (1, 1, 1, 0.32)), ("_Shown", "float", 1.0)],
     vert=("FSRainVert", ["uv0", "uv1", "time", "_Area", "_Speed", "_Slant", "_Length", "_Shown"], ["Position"]),
     frag=("FSRainFrag", ["posWS", "uv0", "_Tint"], ["BaseColor", "Alpha"]))
spec(name="RiseRing", hlsl="FSUnlit.hlsl", target="unlit", surface="transparent", sided=1,
     props=[("_Age", "float", 1.0), ("_Tint", "color", (0.7, 0.78, 0.84, 1)), ("_Light", "float", 1.0)],
     vert=("FSRiseRingVert", ["posWS"], ["Position"]),
     frag=("FSRiseRingFrag", ["uv0", "_Age", "_Tint", "_Light"], ["BaseColor", "Alpha"]))
spec(name="FishingLine", hlsl="FSLine.hlsl", target="unlit", surface="transparent", sided=1,
     props=[("_Diameter", "float", 0.00016), ("_MinPixels", "float", 1.0), ("_Bands", "float", 0.0), ("_BandColor", "color", (0.1, 0.1, 0.1, 1))],
     vert=("FSLineVert", ["posWS", "normalWS", "uv0", "_Diameter", "_MinPixels"], ["Position"]),
     frag=("FSLineFrag", ["posWS", "normalWS", "uv0", "color", "_Diameter", "_MinPixels", "_Bands", "_BandColor"], ["BaseColor", "Alpha"]))

# ---- nature -----------------------------------------------------------------------------------------------------------
# vegetation (stage 4b): leaves, grass and plants are Translucent (HDRP's Foliage diffusion profile: the sun through
# them from behind) with a thickness from the depth in the crown / on the blade, and their own specular occlusion
spec(name="Plant", hlsl="FSNature.hlsl", sided=1, material="translucent", thickness=0.45,
     props=[("_Float", "float", 0.0), ("_Sway", "float", 1.0), ("_Gloss", "float", 0.25)],
     vert=("FSPlantVert", ["posWS", "color", "_Float", "_Sway"], ["Position"]),
     frag=("FSPlantFrag", ["color", "_Gloss"], ["BaseColor", "Smoothness", "Thickness", "SpecularOcclusion"]))
spec(name="Foliage", hlsl="FSNature.hlsl", sided=1, clip=True, material="translucent", thickness=0.3,
     props=[("_MainTex", "tex", "white"), ("_Translucency", "color", (0.55, 0.65, 0.25, 1))],
     vert=("FSFoliageVert", ["posOS", "posWS"], ["Position"]),
     frag=("FSFoliageFrag", ["posWS", "uv0", "color", "_MainTex", "_Translucency"],
           ["BaseColor", "Occlusion", "Smoothness", "Alpha", "AlphaClipThreshold", "Thickness", "SpecularOcclusion"]))
spec(name="GrassCard", hlsl="FSNature.hlsl", sided=1, clip=True, material="translucent", thickness=0.5,
     props=[("_MainTex", "tex", "white"), ("_CellHeight", "vector", (0.5, 0.5, 0.5, 0.5)), ("_CellWidth", "vector", (1, 1, 1, 1)),
            ("_CardMean", "color", (0.1, 0.12, 0.05, 1)), ("_Noise", "tex", "grey")],
     vert=("FSGrassCardVert", ["posOS", "normalOS", "uv0", "_CellHeight", "_CellWidth", "_Noise"], ["Position", "Normal"]),
     frag=("FSGrassCardFrag", ["uv0", "_MainTex", "_CellHeight", "_CellWidth", "_CardMean", "_Noise"],
           ["BaseColor", "Emission", "Occlusion", "Smoothness", "Alpha", "AlphaClipThreshold", "Thickness", "SpecularOcclusion"]))
# sided=1 (normals kept on the back face): Forest.CrownDepth bends the cards' normals out of the crown on both faces
spec(name="PlantLeaf", hlsl="FSNature.hlsl", sided=1, clip=True, material="translucent", thickness=0.4,
     props=[("_MainTex", "tex", "white"), ("_Translucency", "color", (0.55, 0.65, 0.25, 1)), ("_Cutoff", "float", 0.45), ("_Photo", "float", 0.0)],
     vert=("FSPlantLeafVert", ["posOS", "color"], ["Position"]),
     frag=("FSPlantLeafFrag", ["posWS", "uv0", "uv1", "color", "_MainTex", "_Translucency", "_Cutoff", "_Photo"],
           ["BaseColor", "Occlusion", "Smoothness", "Alpha", "AlphaClipThreshold", "Thickness", "SpecularOcclusion"]))
spec(name="PlantBark", hlsl="FSNature.hlsl", normal_space="world",
     props=[("_MainTex", "tex", "white"), ("_BarkNormal", "tex", "grey"), ("_NormalStrength", "float", 1.0), ("_WoodExposure", "float", 1.0),
            ("_Color", "color", (1, 1, 1, 1)), ("_Relief", "float", 0.004), ("_BarkTriplanar", "float", 0.0), ("_BarkScan", "float", 0.0)],
     vert=("FSPlantBarkVert", ["posOS"], ["Position"]),
     frag=("FSPlantBarkFrag", ["posOS", "posRWS", "normalOS", "normalWS", "uv0", "_MainTex", "_BarkNormal", "_NormalStrength", "_WoodExposure",
                              "_Color", "_Relief", "_BarkTriplanar", "_BarkScan"], ["BaseColor", "NormalWS", "Smoothness", "Occlusion"]))
spec(name="Bark", hlsl="FSNature.hlsl",
     props=[("_MainTex", "tex", "grey"), ("_BumpMap", "tex", "bump"), ("_Mean", "color", (0.3, 0.3, 0.3, 1)), ("_Relief", "float", 1.2),
            ("_Rough", "float", 0.88)],
     frag=("FSBarkFrag", ["posWS", "uv0", "_MainTex", "_BumpMap", "_Mean", "_Relief", "_Rough"], ["BaseColor", "NormalTS", "Occlusion", "Smoothness"]))
spec(name="Rock", hlsl="FSNature.hlsl", normal_space="world",
     props=[("_GroundAlb", "texarray", None), ("_GroundNrm", "texarray", None), ("_Noise", "tex", "grey"),
            ("_RockMean", "color", (0.15, 0.15, 0.15, 1)), ("_MossTint", "color", (0.22, 0.32, 0.1, 1)), ("_Moss", "float", 0.7), ("_Tile", "float", 2.0)],
     frag=("FSRockFrag", ["posWS", "normalWS", "_GroundAlb", "_GroundNrm", "_Noise", "_RockMean", "_MossTint", "_Moss", "_Tile"],
           ["BaseColor", "NormalWS", "Smoothness"]))
spec(name="RockModel", hlsl="FSNature.hlsl", normal_space="world",
     props=[("_MainTex", "tex", "white"), ("_BumpMap", "tex", "bump"), ("_Noise", "tex", "grey"), ("_MossTint", "color", (0.2, 0.29, 0.09, 1)),
            ("_Moss", "float", 0.6), ("_Gloss", "float", 0.18)],
     frag=("FSRockModelFrag", ["posWS", "normalWS", "tangentWS", "bitangentWS", "uv0", "_MainTex", "_BumpMap", "_Noise", "_MossTint", "_Moss", "_Gloss"],
           ["BaseColor", "NormalWS", "Smoothness"]))
spec(name="Backdrop", hlsl="FSTerrain.hlsl", normal_space="world",
     props=[("_Grain", "tex", "grey"), ("_Noise", "tex", "grey"), ("_GroundAlb", "texarray", None), ("_GroundNrm", "texarray", None),
            ("_HasPhotos", "float", 0.0)],
     frag=("FSLandFrag", ["posWS", "normalWS", "color", "uv0", "uv1", "_Grain", "_Noise", "_GroundAlb", "_GroundNrm", "_HasPhotos"],
           ["BaseColor", "NormalWS", "Smoothness", "Occlusion"]))
spec(name="Terrain", hlsl="FSTerrain.hlsl", sided=1, normal_space="world",
     props=[("_GroundAlb", "texarray", None), ("_GroundNrm", "texarray", None), ("_Noise", "tex", "grey"), ("_Caustics", "tex", "black"),
            ("_Tile", "float", 2.0), ("_Bump", "float", 1.0), ("_SnowLine", "float", 26.0), ("_RockLine", "float", 10.5),
            ("_DarkGrassTint", "vector", (1, 1, 1, 0)), ("_ShoreMix", "vector", (0, 0, 0, 0)), ("_Plaza", "vector", (0, 0, 0, 0))],
     frag=("FSTerrainFrag", ["posWS", "normalWS", "uv0", "uv1", "color", "_GroundAlb", "_GroundNrm", "_Noise", "_Caustics", "_Tile", "_Bump",
                            "_SnowLine", "_RockLine", "_DarkGrassTint", "_ShoreMix", "_Plaza"], ["BaseColor", "NormalWS", "Smoothness", "Occlusion", "Emission"]))

# ---- models: characters, buildings, fish, tackle ------------------------------------------------------------------
spec(name="LitTex", hlsl="FSModels.hlsl", clip=True, coat=True,
     props=[("_MainTex", "tex", "white"), ("_Color", "color", (1, 1, 1, 1)), ("_BumpMap", "tex", "bump"), ("_BumpScale", "float", 0.0),
            ("_AOMap", "tex", "white"), ("_AOStrength", "float", 0.0), ("_AOLight", "float", 0.0), ("_Glossiness", "float", 0.3),
            ("_Spec", "float", 0.5), ("_Rim", "float", 0.0), ("_RimTint", "float", 0.5), ("_Clearcoat", "float", 0.0), ("_Cutoff", "float", 0.0),
            ("_Cull", "float", 2.0)],
     frag=("FSLitTexFrag", ["uv0", "_MainTex", "_Color", "_BumpMap", "_BumpScale", "_AOMap", "_AOStrength", "_AOLight", "_Glossiness", "_Clearcoat", "_Cutoff"],
           ["BaseColor", "NormalTS", "Occlusion", "Smoothness", "CoatMask", "Alpha", "AlphaClipThreshold"]))
spec(name="Weathered", hlsl="FSModels.hlsl", normal_space="world",
     props=[("_MainTex", "tex", "white"), ("_NormalTex", "tex", "bump"), ("_Tint", "color", (1, 1, 1, 1)), ("_Rough", "float", 0.85),
            ("_NormalStrength", "float", 1.1), ("_UVScale", "float", 0.5), ("_Triplanar", "float", 1.0), ("_Weathering", "float", 1.0),
            ("_Moss", "float", 0.4), ("_DampHeight", "float", 0.7), ("_BaseY", "float", -10000.0), ("_Cull", "float", 2.0),
            ("_VertexColour", "float", 0.0), ("_Mean", "color", (0.5, 0.5, 0.5, 1)), ("_Grain", "float", 0.6)],
     frag=("FSWeatheredFrag", ["posOS", "posWS", "normalWS", "uv0", "color", "_MainTex", "_NormalTex", "_Tint", "_Rough", "_NormalStrength", "_UVScale",
                              "_Triplanar", "_Weathering", "_Moss", "_DampHeight", "_BaseY", "_VertexColour", "_Mean", "_Grain"],
           ["BaseColor", "NormalWS", "Smoothness"]))
# stage 5: the fish are translucent (thin fins let light through) under a wet clear coat; the tackle anisotropic + coat
spec(name="Fish", hlsl="FSModels.hlsl", sided=2, coat=True, normal_space="world", material="translucent", thickness=1.0,
     props=[("_MainTex", "tex", "white"), ("_Color", "color", (1, 1, 1, 1)), ("_BumpMap", "tex", "bump"), ("_BumpScale", "float", 1.0),
            ("_Smooth", "float", 0.5), ("_Metal", "float", 0.1), ("_ScaleRelief", "float", 1.0), ("_Sheen", "float", 0.35),
            ("_SwimPhase", "float", 0.0), ("_SwimAmp", "float", 0.0), ("_Wet", "float", 1.0), ("_FinMap", "tex", "black"),
            ("_Eye", "vector", (0, 0, 0, 0))],
     vert=("FSFishVert", ["posOS", "normalOS", "_SwimPhase", "_SwimAmp"], ["Position", "Normal"]),
     frag=("FSFishFrag", ["posOS", "posWS", "normalWS", "tangentWS", "bitangentWS", "uv0", "_MainTex", "_Color", "_BumpMap", "_BumpScale", "_Smooth",
                         "_Metal", "_ScaleRelief", "_Sheen", "_Wet", "_FinMap", "_Eye"],
           ["BaseColor", "NormalWS", "Smoothness", "CoatMask", "Thickness", "TransmissionMask"]))
spec(name="Tackle", hlsl="FSModels.hlsl", coat=True, normal_space="world", material="anisotropy",
     props=[("_Color", "color", (0.05, 0.05, 0.06, 1)), ("_Color2", "color", (1, 0.4, 0.05, 1)), ("_Mode", "float", 0.0), ("_TipFrom", "float", 1000.0),
            ("_Smooth", "float", 0.6), ("_Metal", "float", 0.0), ("_Coat", "float", 1.0), ("_Pitch", "float", 0.0005), ("_Braid", "float", 0.0)],
     frag=("FSTackleFrag", ["posOS", "posRWS", "normalWS", "_Color", "_Color2", "_Mode", "_TipFrom", "_Smooth", "_Metal", "_Coat", "_Pitch", "_Braid"],
           ["BaseColor", "NormalWS", "Metallic", "Smoothness", "CoatMask", "TangentWS", "Anisotropy"]))
spec(name="TackleTex", hlsl="FSModels.hlsl", coat=True, normal_space="world", material="anisotropy",
     props=[("_MainTex", "tex", "white"), ("_Color", "color", (1, 1, 1, 1)), ("_BumpMap", "tex", "bump"), ("_BumpScale", "float", 1.0),
            ("_MRMap", "tex", "white"), ("_MetalF", "float", 1.0), ("_RoughF", "float", 1.0), ("_Detail", "float", 1.0), ("_Unit", "float", 1.0)],
     frag=("FSTackleTexFrag", ["posOS", "posRWS", "normalWS", "tangentWS", "bitangentWS", "uv0", "_MainTex", "_Color", "_BumpMap", "_BumpScale",
                              "_MRMap", "_MetalF", "_RoughF", "_Detail", "_Unit"],
           ["BaseColor", "NormalWS", "Metallic", "Smoothness", "CoatMask", "TangentWS", "Anisotropy"]))

# ---- the factory angler (Project Precision V0.4: Game/AnglerMotion) -------------------------------------------------
# skin: subsurface scattering with HDRP's Skin profile; hair, brows, lashes: anisotropic strands, cut out, both faces;
# eyes: the iris refracted under a wet cornea (clear coat); the model's own cornea (v03h on): clear, transparent, only
# the highlights; cloth: woven micro-relief over the garment's normal map
# (realism stage 0: pores and weave in metres from TEXCOORD_1, which tools/unity/angler_import.py writes on the skin and
# the clothes; the skin's thickness from its metal-roughness picture's alpha)
spec(name="Skin", hlsl="FSCharacter.hlsl", normal_space="world", material="subsurface", profile="skin", thickness=0.35,
     props=[("_MainTex", "tex", "white"), ("_Color", "color", (1, 1, 1, 1)), ("_BumpMap", "tex", "bump"), ("_BumpScale", "float", 1.0),
            ("_MRMap", "tex", "white"), ("_UseMR", "float", 0.0), ("_Smooth", "float", 0.42), ("_Pores", "float", 1.0),
            ("_PoreScale", "float", 900.0), ("_Thickness", "float", 0.35), ("_Cull", "float", 2.0)],
     frag=("FSSkinFrag", ["posRWS", "normalWS", "tangentWS", "bitangentWS", "uv0", "uv1", "_MainTex", "_Color", "_BumpMap", "_BumpScale", "_MRMap", "_UseMR",
                         "_Smooth", "_Pores", "_PoreScale", "_Thickness"],
           ["BaseColor", "NormalWS", "Smoothness", "Occlusion", "Thickness", "SubsurfaceMask"]))
spec(name="Hair", hlsl="FSCharacter.hlsl", target="hair", normal_space="world", clip=True, sided=1,
     props=[("_MainTex", "tex", "white"), ("_Color", "color", (1, 1, 1, 1)), ("_BumpMap", "tex", "bump"), ("_BumpScale", "float", 1.0),
            ("_Smooth", "float", 0.55), ("_Cutoff", "float", 0.45), ("_StrandAxis", "float", 1.0), ("_Aniso", "float", 0.8), ("_Cull", "float", 0.0)],
     frag=("FSHairFrag", ["normalWS", "tangentWS", "bitangentWS", "uv0", "_MainTex", "_Color", "_BumpMap", "_BumpScale", "_Smooth", "_Cutoff",
                         "_StrandAxis", "_Aniso"],
           ["BaseColor", "NormalWS", "Smoothness", "Occlusion", "Alpha", "AlphaClipThreshold", "HairStrandDirection", "Transmittance",
            "RimTransmissionIntensity", "SpecularTint", "SpecularShift", "SecondarySpecularTint", "SecondarySmoothness", "SecondarySpecularShift"]))
spec(name="Eye", hlsl="FSCharacter.hlsl", normal_space="world", coat=True,
     props=[("_MainTex", "tex", "white"), ("_Color", "color", (1, 1, 1, 1)), ("_Iris", "vector", (0.293, 0.291, 0.707, 0.703)),
            ("_IrisRadius", "float", 0.11), ("_IrisDepth", "float", 0.0025), ("_Limbal", "float", 0.45), ("_Smooth", "float", 0.9),
            ("_Cull", "float", 2.0)],
     frag=("FSEyeFrag", ["posRWS", "normalWS", "tangentWS", "bitangentWS", "viewWS", "uv0", "_MainTex", "_Color", "_Iris", "_IrisRadius", "_IrisDepth",
                        "_Limbal", "_Smooth"],
           ["BaseColor", "NormalWS", "Smoothness", "CoatMask"]))
spec(name="Cornea", hlsl="FSCharacter.hlsl", normal_space="world", surface="transparent", blend="alpha",
     props=[("_Color", "color", (1, 1, 1, 1)), ("_Smooth", "float", 0.97), ("_Alpha", "float", 0.06), ("_Cull", "float", 2.0)],
     frag=("FSCorneaFrag", ["normalWS", "_Color", "_Smooth", "_Alpha"], ["BaseColor", "NormalWS", "Smoothness", "Alpha"]))
spec(name="Cloth", hlsl="FSCharacter.hlsl", normal_space="world",
     props=[("_MainTex", "tex", "white"), ("_Color", "color", (1, 1, 1, 1)), ("_BumpMap", "tex", "bump"), ("_BumpScale", "float", 1.0),
            ("_Smooth", "float", 0.15), ("_Weave", "float", 0.0), ("_Threads", "float", 900.0), ("_Detail", "float", 1.0), ("_Sheen", "float", 0.08),
            ("_DetailMap", "tex", "grey"), ("_DetailTile", "float", 0.0), ("_Cull", "float", 2.0)],
     frag=("FSClothFrag", ["posRWS", "normalWS", "tangentWS", "bitangentWS", "viewWS", "uv0", "uv1", "_MainTex", "_Color", "_BumpMap", "_BumpScale", "_Smooth", "_Weave",
                          "_Threads", "_Detail", "_Sheen", "_DetailMap", "_DetailTile"],
           ["BaseColor", "NormalWS", "Smoothness", "Occlusion"]))

# ---- the lake ---------------------------------------------------------------------------------------------------------
# two-sided: from under the water (WaterLook's underwater view) the surface shows the Snell window and the reflected water
spec(name="Water", hlsl="FSWater.hlsl", surface="transparent", normal_space="world", zwrite=True, ssr_transparent=True, decals=False, sided=1,
     props=[("_Shallow", "color", (0.04, 0.26, 0.26, 1)), ("_Deep", "color", (0.01, 0.07, 0.11, 1)), ("_Clarity", "float", 2.6),
            ("_Extinction", "vector", (2.4, 1.0, 0.8, 0)), ("_Wind", "float", 0.3), ("_Rain", "float", 0.0), ("_Murk", "float", 0.0), ("_Detail", "float", 1.0),
            ("_SsrSteps", "float", 20.0), ("_MaxDepth", "float", 16.0), ("_OpenDepth", "float", 16.0), ("_MapRect", "vector", (-170, -200, 340, 240)),
            ("_DepthMap", "tex", "black"), ("_Ripples", "tex", "grey"), ("_FoamNoise", "tex", "grey")],
     vert=("FSWaterVert", ["posWS"], ["Position"]),
     frag=("FSWaterFrag", ["posWS", "front", "_DepthMap", "_Ripples", "_FoamNoise", "_Shallow", "_Deep", "_Clarity", "_Extinction", "_Wind", "_Rain", "_Murk", "_Detail",
                          "_MaxDepth", "_OpenDepth", "_MapRect"], ["BaseColor", "NormalWS", "Smoothness", "Emission", "Alpha"]))


def main():
    only = set(sys.argv[1:])
    os.makedirs(OUT, exist_ok=True)
    for s in SPECS:
        if only and s["name"] not in only:
            continue
        hlsl = os.path.join(OUT, s["hlsl"])
        if not os.path.exists(hlsl):
            raise SystemExit(f"missing {hlsl}")
        s["hlsl_guid"] = meta(hlsl, "ShaderIncludeImporter:\n  externalObjects: {}\n  userData: \n  assetBundleName: \n  assetBundleVariant: \n")
        path = os.path.join(OUT, s["name"] + ".shadergraph")
        text = build(s)
        with open(path, "w", newline="\n") as f:
            f.write(text)
        meta(path, "ScriptedImporter:\n  internalIDToNameTable: []\n  externalObjects: {}\n  serializedVersion: 2\n  userData: \n"
                   "  assetBundleName: \n  assetBundleVariant: \n  script: {fileID: 11500000, guid: 625f186215c104763be7675aa2d941aa, type: 3}\n")
        print("wrote", os.path.relpath(path, ROOT))


if __name__ == "__main__":
    main()
