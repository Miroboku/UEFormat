## UEFormat Blender Plugin — Automatic & Manual Texture Assignment

### Highlights
- **Automatic Texture Assignment on `.uemodel` Import**:
  - Parses material definition files exported by **UModel** (`.mat`, `.props.txt`) and **FModel / CUE4Parse** (`.json`).
  - Falls back to smart filename matching using material names (stripping UE prefixes like `MI_`, `M_`, `MAT_`, `T_`) and common PBR suffixes (`_D`, `_BC`, `_N`, `_R`, `_M`, `_AO`, `_ORM`, `_MRO`, `_RMA`, `_SRM`, `_E`, `_A`, etc.).
- **Flexible Folder Search**:
  - **Auto Search Folders**: automatically searches the model's folder, its subfolders, and neighboring folders (`Textures`, `Materials`, `Tex`, `Mats`, `Images`, etc.).
  - **Manual Textures Folder**: choose any custom folder directly in the import dialog or sidebar (takes priority over auto-search).
- **Principled BSDF Shader Setup**:
  - Sets `sRGB` for Base Color / Emissive and `Non-Color` for data maps.
  - Splits packed Unreal Engine masks (`ORM`, `ARM`, `MRO`, `RMA`, `SRM`, `MR`, `RM`) and multiplies AO with Base Color.
  - Includes **Flip Normal Green (DirectX)** option to convert Unreal Engine DirectX normal maps to Blender OpenGL format.
- **Assign Textures to Selected**:
  - New button in `View3D > Sidebar > UE Format` to apply or update textures on already imported models without re-importing.

### Installation (Blender 4.2+)
1. Download `ueformat-blender.zip` from the assets below.
2. In Blender, go to **Edit → Preferences → Add-ons** (or **Get Extensions**).
3. Disable/remove any older version of `UEFormat`.
4. Open the top-right menu → **Install from Disk...** and select `ueformat-blender.zip`.

### Contributors
- [@Miroboku](https://github.com/Miroboku)
- Gemini (AI Co-author)
- Based on [h4lfheart/UEFormat](https://github.com/h4lfheart/UEFormat)
