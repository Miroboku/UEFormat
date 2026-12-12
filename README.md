<div align="center">

# UEFormat (Texture Auto-Assign Fork)

An intermediate 3D exchange format for Unreal Engine asset extraction, extended with automatic & manual material texture assignment in the Blender plugin.

[![Blender](https://img.shields.io/badge/Blender-4.2+-blue?logo=blender&logoColor=white&color=orange)](https://www.blender.org/download/)
[![Unreal](https://img.shields.io/badge/Unreal-5.8+-blue?logo=unreal-engine&logoColor=white&color=white)](https://www.unrealengine.com/en-US/download)
[![Release](https://img.shields.io/github/release/Miroboku/UEFormat)](https://github.com/Miroboku/UEFormat/releases)
[![Downloads](https://img.shields.io/github/downloads/Miroboku/UEFormat/total?color=green)](https://github.com/Miroboku/UEFormat/releases)

</div>

## What's New in This Fork
- **Automatic Texture & Material Assignment** on `.uemodel` import:
  - Reads material definitions from **UModel** (`.mat`, `.props.txt`) and **FModel / CUE4Parse** (`.json`).
  - Falls back to smart filename matching by material name (handling UE prefixes like `MI_`, `M_`, `T_` and PBR suffixes like `_D`, `_BC`, `_N`, `_R`, `_M`, `_AO`, `_ORM`, `_MRO`, `_RMA`, `_E`, `_A`).
- **Auto Folder Search**: automatically scans the model's directory, its subfolders, and neighboring folders (`Textures`, `Materials`, `Tex`, `Mats`, `Images`, etc.).
- **Manual Texture Folder Picker**: specify a custom `Textures Folder` in the import dialog or sidebar (takes highest priority).
- **Principled BSDF Node Setup**:
  - Proper `sRGB` / `Non-Color` color spaces.
  - Automatic unpacking of packed UE masks (`ORM`, `ARM`, `MRO`, `RMA`, `SRM`, `MR`, `RM`) and AO multiplication into Base Color.
  - Optional **Flip Normal Green (DirectX -> OpenGL)** toggle for Unreal Engine normal maps.
- **Assign Textures to Selected**: button in `View3D > Sidebar > UE Format` to apply or re-apply textures to already imported models without re-importing.

## Installation (Blender 4.2+)
1. Download `ueformat-blender.zip` from [Releases](https://github.com/Miroboku/UEFormat/releases).
2. In Blender, open **Edit → Preferences → Add-ons** (or **Get Extensions**).
3. Disable/remove any previous version of `UEFormat`.
4. Click the menu icon (top-right) → **Install from Disk...** and select `ueformat-blender.zip`.

## Plugins
- [Blender](https://github.com/Miroboku/UEFormat/tree/main/plugins/blender)
- [Unreal Engine](https://github.com/Miroboku/UEFormat/tree/main/plugins/unreal)

## Supported Exporters
- [FortnitePorting](https://github.com/h4lfheart/FortnitePorting)
- [FModel](https://github.com/4sval/FModel)
- [CUE4Parse](https://github.com/FabianFG/CUE4Parse)
- [UModel (UE Viewer)](https://www.gildor.org/en/projects/umodel)

## Format Specification
- [Generic](docs/generic.md)
- [UEModel](docs/uemodel.md)
- [UEAnim](docs/ueanim.md)
- [UEPose](docs/uepose.md)

## Credits & Contributors
- **Original Project**: [h4lfheart/UEFormat](https://github.com/h4lfheart/UEFormat)
- **Fork & Texture Assignment Feature**: [@Miroboku](https://github.com/Miroboku) & Gemini
