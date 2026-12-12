from bpy.props import BoolProperty, FloatProperty, IntProperty, StringProperty
from bpy.types import PropertyGroup
from typing import Any


class UFSettings(PropertyGroup):
    scale_factor: FloatProperty(name="Scale", default=0.01, min=0.01)
    
    bone_length: FloatProperty(name="Bone Length", default=4.0, min=0.1)
    reorient_bones: BoolProperty(name="Reorient Bones", default=False)
    target_lod: IntProperty(name="Level of Detail", default=0, min=0)
    import_collision: BoolProperty(name="Import Collision", default=False)
    import_morph_targets: BoolProperty(name="Import Morph Targets", default=True)
    import_sockets: BoolProperty(name="Import Sockets", default=True)
    import_virtual_bones: BoolProperty(name="Import Virtual Bones", default=False)

    import_textures: BoolProperty(
        name="Import Textures",
        description="Automatically find and assign textures to imported model materials",
        default=True,
    )
    auto_search_textures: BoolProperty(
        name="Auto Search Folders",
        description="Search for textures and material files in the model folder and neighboring folders (Textures, Materials, etc.)",
        default=True,
    )
    texture_directory: StringProperty(
        name="Textures Folder",
        description="Optional manual folder to search for textures and material files (.mat, .json, .props.txt)",
        subtype="DIR_PATH",
        default="",
    )
    flip_normal_green: BoolProperty(
        name="Flip Normal Green (DirectX)",
        description="Invert the Green channel of normal maps to convert from Unreal Engine (DirectX) to Blender (OpenGL)",
        default=True,
    )
    overwrite_material_nodes: BoolProperty(
        name="Overwrite Existing Materials",
        description="Replace shader nodes on materials that already have textures connected",
        default=False,
    )

    rotation_only: BoolProperty(name="Rotation Only", default=False)
    import_curves: BoolProperty(name="Import Curves", default=True)

    def get_props(self) -> dict[str, Any]:
        props = {}

        for key in getattr(type(self), '__annotations__', {}).keys():
            props[key] = getattr(self, key)

        return props
