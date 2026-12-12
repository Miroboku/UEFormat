from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import TYPE_CHECKING

import bpy

from ...logging import Log
from .texture_resolver import MaterialTextureSet, TextureSearchIndex

if TYPE_CHECKING:
    from bpy.types import Image, Material, Node, NodeSocket, NodeTree, Object

# Channel mapping (R, G, B) -> slot name for packed Unreal Engine mask textures
PACKED_CHANNEL_MAPS: dict[str, tuple[str | None, str | None, str | None]] = {
    "orm": ("ao", "roughness", "metallic"),
    "mro": ("metallic", "roughness", "ao"),
    "rma": ("roughness", "metallic", "ao"),
    "srm": ("specular", "roughness", "metallic"),
    "mr": ("metallic", "roughness", None),
    "rm": ("roughness", "metallic", None),
}


def resolve_blender_dir(path_str: str) -> Path | None:
    """Resolve a Blender directory property (supporting // relative paths)."""
    if not path_str or not path_str.strip():
        return None
    resolved = bpy.path.abspath(path_str.strip())
    path = Path(resolved)
    return path if path.is_dir() else None


def _load_image(path: Path, *, is_color: bool) -> Image | None:
    try:
        image = bpy.data.images.load(str(path), check_existing=True)
    except RuntimeError as exc:
        Log.warn(f"Failed to load texture '{path}': {exc}")
        return None

    target_space = "sRGB" if is_color else "Non-Color"
    try:
        image.colorspace_settings.name = target_space
    except TypeError:
        pass

    return image


def _get_input(node: Node, *names: str) -> NodeSocket | None:
    for name in names:
        socket = node.inputs.get(name)
        if socket is not None:
            return socket
    return None


def _create_image_node(
    nodes: bpy.types.Nodes,
    image: Image,
    label: str,
    location: tuple[float, float],
) -> Node:
    tex_node = nodes.new("ShaderNodeTexImage")
    tex_node.image = image
    tex_node.label = label
    tex_node.location = location
    return tex_node


def _has_existing_textures(bsdf: Node) -> bool:
    for socket_name in ("Base Color", "Normal", "Roughness", "Metallic", "Emission Color", "Alpha"):
        socket = bsdf.inputs.get(socket_name)
        if socket is not None and socket.is_linked:
            return True
    return False


def apply_textures_to_material(
    mat: Material,
    tex_set: MaterialTextureSet,
    *,
    flip_normal_green: bool = True,
    overwrite_existing: bool = False,
) -> bool:
    """Build or update a Principled BSDF node tree for `mat` using `tex_set`."""
    if tex_set.is_empty():
        return False

    mat.use_nodes = True
    node_tree: NodeTree | None = mat.node_tree
    if node_tree is None:
        return False

    nodes = node_tree.nodes
    links = node_tree.links

    bsdf = next((n for n in nodes if n.type == "BSDF_PRINCIPLED"), None)
    output = next((n for n in nodes if n.type == "OUTPUT_MATERIAL"), None)

    if bsdf is not None and not overwrite_existing and _has_existing_textures(bsdf):
        return False

    if overwrite_existing:
        nodes.clear()
        bsdf = None
        output = None

    if bsdf is None:
        bsdf = nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.location = (0, 0)

    if output is None:
        output = nodes.new("ShaderNodeOutputMaterial")
        output.location = (320, 0)

    if not output.inputs["Surface"].is_linked:
        links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])

    # Prepare packed channels (ORM / MRO / RMA / SRM / MR / RM) if present
    packed_sockets: dict[str, NodeSocket] = {}
    if tex_set.packed is not None:
        packed_path, packed_mode = tex_set.packed
        packed_img = _load_image(packed_path, is_color=False)
        if packed_img is not None:
            packed_node = _create_image_node(
                nodes,
                packed_img,
                f"Packed ({packed_mode.upper()})",
                (-760, -80),
            )
            sep_node = nodes.new("ShaderNodeSeparateColor")
            sep_node.label = f"Split {packed_mode.upper()}"
            sep_node.location = (-440, -80)
            links.new(packed_node.outputs["Color"], sep_node.inputs["Color"])

            channel_map = PACKED_CHANNEL_MAPS.get(packed_mode, (None, None, None))
            for ch_name, slot in zip(("Red", "Green", "Blue"), channel_map):
                if slot is not None:
                    packed_sockets[slot] = sep_node.outputs[ch_name]

    # Ambient Occlusion socket (dedicated AO takes priority over packed AO)
    ao_socket: NodeSocket | None = None
    if tex_set.ao is not None:
        ao_img = _load_image(tex_set.ao, is_color=False)
        if ao_img is not None:
            ao_node = _create_image_node(nodes, ao_img, "Ambient Occlusion", (-760, 220))
            ao_socket = ao_node.outputs["Color"]
    elif "ao" in packed_sockets:
        ao_socket = packed_sockets["ao"]

    # Base Color (multiplied by AO if both are available)
    base_color_input = _get_input(bsdf, "Base Color")
    if tex_set.base_color is not None and base_color_input is not None:
        bc_img = _load_image(tex_set.base_color, is_color=True)
        if bc_img is not None:
            bc_node = _create_image_node(nodes, bc_img, "Base Color", (-760, 500))
            if ao_socket is not None:
                mix_node = nodes.new("ShaderNodeMix")
                mix_node.data_type = "RGBA"
                mix_node.blend_type = "MULTIPLY"
                mix_node.label = "Base Color x AO"
                mix_node.location = (-280, 380)
                mix_node.inputs["Factor"].default_value = 1.0
                links.new(bc_node.outputs["Color"], mix_node.inputs["A"])
                links.new(ao_socket, mix_node.inputs["B"])
                links.new(mix_node.outputs["Result"], base_color_input)
            else:
                links.new(bc_node.outputs["Color"], base_color_input)

    # Metallic
    metallic_input = _get_input(bsdf, "Metallic")
    if metallic_input is not None:
        if tex_set.metallic is not None:
            met_img = _load_image(tex_set.metallic, is_color=False)
            if met_img is not None:
                met_node = _create_image_node(nodes, met_img, "Metallic", (-760, -340))
                links.new(met_node.outputs["Color"], metallic_input)
        elif "metallic" in packed_sockets:
            links.new(packed_sockets["metallic"], metallic_input)

    # Roughness
    roughness_input = _get_input(bsdf, "Roughness")
    if roughness_input is not None:
        if tex_set.roughness is not None:
            rough_img = _load_image(tex_set.roughness, is_color=False)
            if rough_img is not None:
                rough_node = _create_image_node(nodes, rough_img, "Roughness", (-760, -600))
                links.new(rough_node.outputs["Color"], roughness_input)
        elif "roughness" in packed_sockets:
            links.new(packed_sockets["roughness"], roughness_input)

    # Specular
    spec_input = _get_input(bsdf, "Specular IOR Level", "Specular")
    if spec_input is not None:
        if tex_set.specular is not None:
            spec_img = _load_image(tex_set.specular, is_color=False)
            if spec_img is not None:
                spec_node = _create_image_node(nodes, spec_img, "Specular", (-760, -860))
                links.new(spec_node.outputs["Color"], spec_input)
        elif "specular" in packed_sockets:
            links.new(packed_sockets["specular"], spec_input)

    # Normal (with optional DirectX -> OpenGL green channel flip)
    normal_input = _get_input(bsdf, "Normal")
    if tex_set.normal is not None and normal_input is not None:
        norm_img = _load_image(tex_set.normal, is_color=False)
        if norm_img is not None:
            norm_tex = _create_image_node(nodes, norm_img, "Normal", (-980, -1140))
            norm_map = nodes.new("ShaderNodeNormalMap")
            norm_map.location = (-220, -1140)

            if flip_normal_green:
                sep = nodes.new("ShaderNodeSeparateColor")
                sep.location = (-680, -1140)
                inv_g = nodes.new("ShaderNodeMath")
                inv_g.operation = "SUBTRACT"
                inv_g.label = "Flip Normal G (DX->GL)"
                inv_g.inputs[0].default_value = 1.0
                inv_g.location = (-510, -1180)
                comb = nodes.new("ShaderNodeCombineColor")
                comb.location = (-350, -1140)

                links.new(norm_tex.outputs["Color"], sep.inputs["Color"])
                links.new(sep.outputs["Red"], comb.inputs["Red"])
                links.new(sep.outputs["Green"], inv_g.inputs[1])
                links.new(inv_g.outputs["Value"], comb.inputs["Green"])
                links.new(sep.outputs["Blue"], comb.inputs["Blue"])
                links.new(comb.outputs["Color"], norm_map.inputs["Color"])
            else:
                links.new(norm_tex.outputs["Color"], norm_map.inputs["Color"])

            links.new(norm_map.outputs["Normal"], normal_input)

    # Emissive
    emissive_input = _get_input(bsdf, "Emission Color", "Emission")
    if tex_set.emissive is not None and emissive_input is not None:
        emis_img = _load_image(tex_set.emissive, is_color=True)
        if emis_img is not None:
            emis_node = _create_image_node(nodes, emis_img, "Emissive", (-760, -1420))
            links.new(emis_node.outputs["Color"], emissive_input)
            emis_strength = _get_input(bsdf, "Emission Strength")
            if emis_strength is not None:
                emis_strength.default_value = 1.0

    # Opacity / Alpha
    alpha_input = _get_input(bsdf, "Alpha")
    if tex_set.opacity is not None and alpha_input is not None:
        alpha_img = _load_image(tex_set.opacity, is_color=False)
        if alpha_img is not None:
            alpha_node = _create_image_node(nodes, alpha_img, "Opacity", (-760, -1680))
            links.new(alpha_node.outputs["Color"], alpha_input)

    Log.info(f"Assigned textures to material '{mat.name}'")
    return True


def assign_textures_to_objects(
    objects: Iterable[Object],
    *,
    model_dir: Path | None = None,
    texture_dir: Path | None = None,
    auto_search: bool = True,
    flip_normal_green: bool = True,
    overwrite_existing: bool = True,
) -> tuple[int, int]:
    """Assign resolved textures to all materials on the given Blender objects.

    Returns (updated_material_count, total_material_count).
    """
    materials: list[Material] = []
    seen_mats: set[str] = set()
    inferred_model_dir = model_dir

    for obj in objects:
        if obj.type == "ARMATURE":
            for child in obj.children:
                if child.type == "MESH" and child.data is not None:
                    if inferred_model_dir is None and "ue_model_dir" in child:
                        candidate = Path(str(child["ue_model_dir"]))
                        if candidate.is_dir():
                            inferred_model_dir = candidate
                    for mat in child.data.materials:
                        if mat is not None and mat.name not in seen_mats:
                            seen_mats.add(mat.name)
                            materials.append(mat)
        elif obj.type == "MESH" and obj.data is not None:
            if inferred_model_dir is None and "ue_model_dir" in obj:
                candidate = Path(str(obj["ue_model_dir"]))
                if candidate.is_dir():
                    inferred_model_dir = candidate
            for mat in obj.data.materials:
                if mat is not None and mat.name not in seen_mats:
                    seen_mats.add(mat.name)
                    materials.append(mat)

    if not materials:
        return 0, 0

    index = TextureSearchIndex.build(
        model_dir=inferred_model_dir,
        texture_dir=texture_dir,
        auto_search=auto_search,
    )

    updated = 0
    for mat in materials:
        mat_path = str(mat.get("ue_material_path", ""))
        tex_set = index.resolve_material(mat.name, mat_path)
        if apply_textures_to_material(
            mat,
            tex_set,
            flip_normal_green=flip_normal_green,
            overwrite_existing=overwrite_existing,
        ):
            updated += 1

    return updated, len(materials)
