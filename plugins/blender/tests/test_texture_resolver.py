from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

MODULE_PATH = (
    Path(__file__).resolve().parents[1]
    / "io_scene_ueformat"
    / "importer"
    / "create"
    / "texture_resolver.py"
)

spec = importlib.util.spec_from_file_location("texture_resolver", MODULE_PATH)
assert spec is not None and spec.loader is not None
texture_resolver = importlib.util.module_from_spec(spec)
sys.modules["texture_resolver"] = texture_resolver
spec.loader.exec_module(texture_resolver)

TextureSearchIndex = texture_resolver.TextureSearchIndex


def _touch(path: Path, content: str = "") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


class TestTextureResolver(unittest.TestCase):
    def test_auto_search_model_and_sibling_folders(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            model_dir = root / "Meshes"
            model_dir.mkdir()
            tex_dir = root / "Textures"
            mat_dir = root / "Materials"

            d_tex = _touch(tex_dir / "T_Hero_Body_D.png")
            n_tex = _touch(tex_dir / "T_Hero_Body_N.png")
            orm_tex = _touch(tex_dir / "Sub" / "T_Hero_Body_ORM.png")
            _touch(
                mat_dir / "MI_Hero_Body.mat",
                "Diffuse=T_Hero_Body_D\nNormal=T_Hero_Body_N\nSpecular=T_Hero_Body_ORM\n",
            )

            index = TextureSearchIndex.build(model_dir=model_dir, auto_search=True)
            tex_set = index.resolve_material("MI_Hero_Body")

            self.assertEqual(tex_set.base_color, d_tex.resolve())
            self.assertEqual(tex_set.normal, n_tex.resolve())
            self.assertEqual(tex_set.packed, (orm_tex.resolve(), "orm"))
            self.assertIsNotNone(tex_set.source_material_file)

    def test_fmodel_json_material_parsing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            model_dir = root / "Character"
            tex_dir = model_dir / "Textures"
            mat_dir = model_dir / "Materials"

            bc = _touch(tex_dir / "T_Armor_BC.tga")
            nm = _touch(tex_dir / "T_Armor_N.png")
            em = _touch(tex_dir / "T_Armor_E.png")

            payload = [
                {
                    "Type": "MaterialInstanceConstant",
                    "Name": "MI_Armor",
                    "Properties": {
                        "TextureParameterValues": [
                            {
                                "ParameterInfo": {"Name": "BaseColor"},
                                "ParameterValue": {
                                    "ObjectName": "Texture2D'T_Armor_BC'",
                                    "ObjectPath": "/Game/Char/Textures/T_Armor_BC.0",
                                },
                            },
                            {
                                "ParameterInfo": {"Name": "NormalMap"},
                                "ParameterValue": {
                                    "ObjectPath": "/Game/Char/Textures/T_Armor_N.0",
                                },
                            },
                        ],
                    },
                    "Textures": {
                        "Emissive": "/Game/Char/Textures/T_Armor_E",
                    },
                },
            ]
            _touch(mat_dir / "MI_Armor.json", json.dumps(payload))

            index = TextureSearchIndex.build(model_dir=model_dir, auto_search=True)
            tex_set = index.resolve_material("MI_Armor.001")

            self.assertEqual(tex_set.base_color, bc.resolve())
            self.assertEqual(tex_set.normal, nm.resolve())
            self.assertEqual(tex_set.emissive, em.resolve())

    def test_props_txt_material_parsing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            model_dir = root / "Props"
            bc = _touch(model_dir / "T_Crate_D.png")
            rough = _touch(model_dir / "T_Crate_R.png")
            _touch(
                model_dir / "M_Crate.props.txt",
                (
                    "TextureParameterValues[0] =\n"
                    "{\n"
                    "    ParameterInfo = { Name=Diffuse }\n"
                    "    ParameterValue = Texture2D'/Game/Props/T_Crate_D.T_Crate_D'\n"
                    "}\n"
                    "TextureParameterValues[1] =\n"
                    "{\n"
                    "    ParameterInfo = { Name=Roughness }\n"
                    "    ParameterValue = Texture2D'/Game/Props/T_Crate_R.T_Crate_R'\n"
                    "}\n"
                ),
            )

            index = TextureSearchIndex.build(model_dir=model_dir, auto_search=True)
            tex_set = index.resolve_material("M_Crate")

            self.assertEqual(tex_set.base_color, bc.resolve())
            self.assertEqual(tex_set.roughness, rough.resolve())

    def test_direct_filename_matching_without_material_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            model_dir = root / "Weapon"
            bc = _touch(model_dir / "T_Rifle_D.png")
            nm = _touch(model_dir / "T_Rifle_N.png")
            met = _touch(model_dir / "T_Rifle_M.png")
            rough = _touch(model_dir / "T_Rifle_R.png")
            ao = _touch(model_dir / "T_Rifle_AO.png")

            index = TextureSearchIndex.build(model_dir=model_dir, auto_search=True)
            tex_set = index.resolve_material("MI_Rifle_Inst")

            self.assertEqual(tex_set.base_color, bc.resolve())
            self.assertEqual(tex_set.normal, nm.resolve())
            self.assertEqual(tex_set.metallic, met.resolve())
            self.assertEqual(tex_set.roughness, rough.resolve())
            self.assertEqual(tex_set.ao, ao.resolve())

    def test_manual_directory_takes_priority_over_auto_search(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            model_dir = root / "Model"
            manual_dir = root / "CustomTextures"

            _touch(model_dir / "T_Skin_D.png")
            manual_tga = _touch(manual_dir / "T_Skin_D.tga")

            index = TextureSearchIndex.build(
                model_dir=model_dir,
                texture_dir=manual_dir,
                auto_search=True,
            )
            tex_set = index.resolve_material("MI_Skin")
            self.assertEqual(tex_set.base_color, manual_tga.resolve())

    def test_manual_only_when_auto_search_disabled(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            model_dir = root / "Model"
            manual_dir = root / "ManualOnly"

            _touch(model_dir / "T_Prop_D.png")
            manual_n = _touch(manual_dir / "T_Prop_N.png")

            index = TextureSearchIndex.build(
                model_dir=model_dir,
                texture_dir=manual_dir,
                auto_search=False,
            )
            tex_set = index.resolve_material("M_Prop")
            self.assertIsNone(tex_set.base_color)
            self.assertEqual(tex_set.normal, manual_n.resolve())


    def test_packed_p_suffix_mapped_to_orm(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            model_dir = root / "Character"
            bc = _touch(model_dir / "T_Suit_D.png")
            nm = _touch(model_dir / "T_Suit_N.png")
            packed_p = _touch(model_dir / "T_Suit_P.png")

            index = TextureSearchIndex.build(model_dir=model_dir, auto_search=True)
            tex_set = index.resolve_material("MI_Suit")

            self.assertEqual(tex_set.base_color, bc.resolve())
            self.assertEqual(tex_set.normal, nm.resolve())
            self.assertEqual(tex_set.packed, (packed_p.resolve(), "orm"))


if __name__ == "__main__":
    unittest.main()
