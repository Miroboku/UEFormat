from typing import cast

from bpy.types import Context, Operator, Panel

from ..typing import UFormatContext, UFSettings


class UEFORMAT_PT_Panel(Panel):  # noqa: N801
    bl_category = "UE Format"
    bl_label = "UE Format"
    bl_region_type = "UI"
    bl_space_type = "VIEW_3D"

    def draw(self, context: Context | UFormatContext) -> None:
        assert hasattr(context.scene, "uf_settings")  # noqa: S101

        context = cast(UFormatContext, context)
        uf_settings = context.scene.uf_settings

        self.draw_general_options(self, uf_settings)
        self.draw_model_options(self, uf_settings)
        self.draw_anim_options(self, uf_settings)
        self.draw_pose_options(self, uf_settings)

    @staticmethod
    def draw_general_options(obj: Panel | Operator, settings: UFSettings) -> None:
        box = obj.layout.box()
        box.label(text="General", icon="SETTINGS")
        box.row().prop(settings, "scale_factor")

    @staticmethod
    def draw_model_options(
        obj: Panel | Operator,
        settings: UFSettings,
        *,
        import_menu: bool = False,
    ) -> None:
        box = obj.layout.box()
        box.label(text="Model", icon="OUTLINER_OB_MESH")
        box.row().prop(settings, "target_lod")
        box.row().prop(settings, "import_collision")
        box.row().prop(settings, "import_morph_targets")
        box.row().prop(settings, "import_sockets")
        box.row().prop(settings, "import_virtual_bones")
        box.row().prop(settings, "reorient_bones")
        box.row().prop(settings, "bone_length")

        tex_box = box.box()
        tex_box.label(text="Materials & Textures", icon="MATERIAL")
        tex_box.row().prop(settings, "import_textures")
        if settings.import_textures or not import_menu:
            tex_box.row().prop(settings, "auto_search_textures")
            tex_box.row().prop(settings, "texture_directory")
            tex_box.row().prop(settings, "flip_normal_green")
            tex_box.row().prop(settings, "overwrite_material_nodes")

        if not import_menu:
            box.row().operator("uf.import_uemodel", icon="MESH_DATA")
            box.row().operator("uf.assign_textures", icon="TEXTURE")

    @staticmethod
    def draw_anim_options(
        obj: Panel | Operator,
        settings: UFSettings,
        *,
        import_menu: bool = False,
    ) -> None:
        box = obj.layout.box()
        box.label(text="Animation", icon="ACTION")
        box.row().prop(settings, "rotation_only")
        box.row().prop(settings, "import_curves")

        if not import_menu:
            box.row().operator("uf.import_ueanim", icon="ANIM")

    @staticmethod
    def draw_pose_options(
            obj: Panel | Operator,
            settings: UFSettings,
            *,
            import_menu: bool = False,
    ) -> None:
        box = obj.layout.box()
        box.label(text="Pose", icon="OUTLINER_OB_ARMATURE")

        if not import_menu:
            box.row().operator("uf.import_uepose", icon="ARMATURE_DATA")