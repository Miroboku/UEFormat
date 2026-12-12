<div align="center">

# UEFormat Blender Plugin

[![Blender](https://img.shields.io/badge/Blender-4.2+-blue?logo=blender&logoColor=white&color=orange)](https://www.blender.org/download/)

</div>

## Features
### Model Data (.uemodel)
- LOD Models (Level of Detail)
- Vertices
- Indices
- Normals
- Texture Coordinates
- Vertex Colors
- Materials (with automatic & manual texture assignment from `.mat`, `.json`, `.props.txt`, and filename matching)
- Weights
- Bones
- Sockets
- Morph Targets
- Collision Geometry (Convex Only)
- Virtual Bones

### Materials & Textures
- **Automatic folder search**: scans the model folder, subfolders, and neighboring folders (`Textures`, `Materials`, `Tex`, `Mats`, `Images`, etc.).
- **Manual folder selection**: pick a custom `Textures Folder` in the import dialog or the `UE Format` sidebar panel.
- **Material file parsing**: reads `.mat` (UModel), `.json` (FModel / CUE4Parse), and `.props.txt` files.
- **Smart filename fallback**: matches textures by material name with UE prefixes (`MI_`, `M_`, `T_`) and PBR suffixes (`_D`, `_BC`, `_N`, `_R`, `_M`, `_AO`, `_ORM`, `_MRO`, `_RMA`, `_E`, `_A`, etc.).
- **Principled BSDF node setup**: automatic `sRGB`/`Non-Color` color spaces, packed ORM/MRO/RMA channel splitting, AO multiplication, and optional DirectX-to-OpenGL normal green channel flip.
- **Assign Textures to Selected**: re-run texture assignment on already imported meshes or armatures from `View3D > Sidebar > UE Format`.

### Animation Data (.ueanim)
- Location Keys
- Rotation Keys
- Scale Keys
- Float Keys
    - Shape Key Animation

### Pose Data (.uepose)
- Shape Keys From Bone Influences
- Shape Keys From Curves