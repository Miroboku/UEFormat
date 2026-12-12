from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

IMAGE_EXTENSIONS: tuple[str, ...] = (
    ".png",
    ".tga",
    ".exr",
    ".tif",
    ".tiff",
    ".bmp",
    ".webp",
    ".dds",
    ".jpg",
    ".jpeg",
    ".hdr",
)

IMAGE_EXT_PRIORITY: dict[str, int] = {ext: idx for idx, ext in enumerate(IMAGE_EXTENSIONS)}

AUTO_SUBDIR_NAMES: frozenset[str] = frozenset({
    "textures",
    "texture",
    "tex",
    "materials",
    "material",
    "mats",
    "mat",
    "images",
    "img",
})

# Prefixes commonly used in Unreal Engine asset naming conventions
MATERIAL_PREFIXES: tuple[str, ...] = (
    "mi_",
    "mat_",
    "material_",
    "inst_",
    "m_",
)

MATERIAL_SUFFIXES: tuple[str, ...] = (
    "_inst",
    "_mi",
    "_mat",
    "_material",
)

TEXTURE_PREFIXES: tuple[str, ...] = (
    "t_",
    "tx_",
    "tex_",
    "texture_",
)

# Texture suffix -> canonical PBR slot name
# Ordered so longer/more specific suffixes are checked before shorter ones.
SUFFIX_TO_SLOT: tuple[tuple[str, str], ...] = (
    # Packed masks
    ("_aorm", "orm"),
    ("_orm", "orm"),
    ("_arm", "orm"),
    ("_packed", "orm"),
    ("_pack", "orm"),
    ("_p", "orm"),
    ("_mro", "mro"),
    ("_rma", "rma"),
    ("_srm", "srm"),
    ("_mr", "mr"),
    ("_rm", "rm"),
    # Base Color / Diffuse
    ("_base_color", "base_color"),
    ("_basecolor", "base_color"),
    ("_diffuse", "base_color"),
    ("_albedo", "base_color"),
    ("_color", "base_color"),
    ("_diff", "base_color"),
    ("_alb", "base_color"),
    ("_col", "base_color"),
    ("_bc", "base_color"),
    ("_d", "base_color"),
    ("_c", "base_color"),
    # Normal
    ("_normal_map", "normal"),
    ("_normalmap", "normal"),
    ("_normal", "normal"),
    ("_norm", "normal"),
    ("_nrm", "normal"),
    ("_nm", "normal"),
    ("_n", "normal"),
    # Roughness
    ("_roughness", "roughness"),
    ("_rough", "roughness"),
    ("_rgh", "roughness"),
    ("_r", "roughness"),
    # Metallic
    ("_metalness", "metallic"),
    ("_metallic", "metallic"),
    ("_metal", "metallic"),
    ("_met", "metallic"),
    ("_m", "metallic"),
    # Ambient Occlusion
    ("_ambient_occlusion", "ao"),
    ("_ambientocclusion", "ao"),
    ("_occlusion", "ao"),
    ("_occ", "ao"),
    ("_ao", "ao"),
    # Specular
    ("_specular", "specular"),
    ("_spec", "specular"),
    ("_s", "specular"),
    # Emissive
    ("_emissive", "emissive"),
    ("_emission", "emissive"),
    ("_emis", "emissive"),
    ("_glow", "emissive"),
    ("_em", "emissive"),
    ("_e", "emissive"),
    # Opacity / Alpha
    ("_opacity", "opacity"),
    ("_alpha", "opacity"),
    ("_mask", "opacity"),
    ("_op", "opacity"),
    ("_a", "opacity"),
    ("_o", "opacity"),
)

# Whole-token keywords (matched against identifier tokens split by non-alphanumerics)
# so short acronyms like "orm"/"arm"/"rma"/"ao" never falsely match words like "normal" or "armor".
PARAM_TOKEN_MAP: dict[str, str] = {
    "aorm": "orm",
    "orm": "orm",
    "arm": "orm",
    "packed": "orm",
    "pack": "orm",
    "packedmap": "orm",
    "p": "orm",
    "mro": "mro",
    "rma": "rma",
    "srm": "srm",
    "mr": "mr",
    "rm": "rm",
    "d": "base_color",
    "bc": "base_color",
    "c": "base_color",
    "color": "base_color",
    "col": "base_color",
    "diff": "base_color",
    "alb": "base_color",
    "n": "normal",
    "nm": "normal",
    "nrm": "normal",
    "norm": "normal",
    "r": "roughness",
    "rgh": "roughness",
    "rough": "roughness",
    "m": "metallic",
    "met": "metallic",
    "metal": "metallic",
    "ao": "ao",
    "occ": "ao",
    "s": "specular",
    "spec": "specular",
    "e": "emissive",
    "em": "emissive",
    "emis": "emissive",
    "a": "opacity",
    "o": "opacity",
    "op": "opacity",
    "mask": "opacity",
}

# Longer unambiguous material parameter keywords (substring matched)
PARAM_KEYWORDS: tuple[tuple[tuple[str, ...], str], ...] = (
    (("occlusionroughnessmetallic", "ao_rough_metal", "packedmap", "packed_map", "packed"), "orm"),
    (("metallicroughnessocclusion",), "mro"),
    (("roughnessmetallicocclusion",), "rma"),
    (("specularroughnessmetallic",), "srm"),
    (("basecolor", "base_color", "diffuse", "albedo", "colortexture", "color_map", "main_tex", "maintex", "pm_diffuse"), "base_color"),
    (("normal", "bump", "pm_normals"), "normal"),
    (("roughness", "specpower"), "roughness"),
    (("metallic", "metalness"), "metallic"),
    (("ambientocclusion", "ambient_occlusion", "occlusion", "ao_map", "aomap"), "ao"),
    (("emissive", "emission", "glow", "selfillum"), "emissive"),
    (("opacity", "alpha", "transparency", "translucency"), "opacity"),
    (("specular", "pm_specularmasks"), "specular"),
)

_BLENDER_DUP_SUFFIX_RE = re.compile(r"\.\d+$")
_UE_OBJECT_REF_RE = re.compile(r"(?:Texture2D|Texture)?'([^']+)'")


@dataclass(slots=True)
class MaterialTextureSet:
    """Resolved texture file paths for a single material."""

    base_color: Path | None = None
    normal: Path | None = None
    roughness: Path | None = None
    metallic: Path | None = None
    ao: Path | None = None
    specular: Path | None = None
    emissive: Path | None = None
    opacity: Path | None = None
    # Packed textures: (path, channel_mapping) where mapping is e.g. "orm", "mro", "rma", "srm", "mr", "rm"
    packed: tuple[Path, str] | None = None
    source_material_file: Path | None = None

    def is_empty(self) -> bool:
        return not any((
            self.base_color,
            self.normal,
            self.roughness,
            self.metallic,
            self.ao,
            self.specular,
            self.emissive,
            self.opacity,
            self.packed,
        ))

    def set_slot(self, slot: str, path: Path, *, overwrite: bool = False) -> None:
        if slot in ("orm", "mro", "rma", "srm", "mr", "rm"):
            if overwrite or self.packed is None:
                self.packed = (path, slot)
            return

        if hasattr(self, slot):
            if overwrite or getattr(self, slot) is None:
                setattr(self, slot, path)


def clean_material_name(name: str) -> str:
    """Strip Blender's .001 duplicate suffix and whitespace."""
    return _BLENDER_DUP_SUFFIX_RE.sub("", name.strip())


def extract_asset_stem(ref: str) -> str:
    """Extract the bare asset name from a UE reference or file path.

    Examples:
        "Texture2D'/Game/Char/T_Body_D.T_Body_D'" -> "T_Body_D"
        "/Game/Char/T_Body_D.0" -> "T_Body_D"
        "T_Body_D.png" -> "T_Body_D"
    """
    ref = ref.strip().strip('"').strip("'")
    match = _UE_OBJECT_REF_RE.search(ref)
    if match:
        ref = match.group(1)

    # Take last path segment
    ref = ref.replace("\\", "/").rsplit("/", 1)[-1]

    # Strip Unreal object suffix like ".T_Body_D" or ".0", or file extension
    if "." in ref:
        left, right = ref.rsplit(".", 1)
        if right.lower() in {ext.lstrip(".") for ext in IMAGE_EXTENSIONS} or right.isdigit() or right == left:
            ref = left
        else:
            # Handle "Package.AssetName" where AssetName is more specific
            ref = right

    return ref.strip()


def classify_parameter_name(param_name: str, texture_stem: str = "") -> str | None:
    """Map a material parameter name (or fallback texture stem) to a PBR slot."""
    lower = param_name.strip().lower()
    compact = re.sub(r"[^a-z0-9]", "", lower)
    tokens = [tok for tok in re.split(r"[^a-z0-9]+", lower) if tok]

    def disambiguate(slot: str) -> str:
        # Disambiguate generic "Specular" or "Mask" if texture stem clearly says ORM/MRO/RMA
        if slot in ("specular", "opacity") and texture_stem:
            stem_slot = classify_texture_suffix(texture_stem)
            if stem_slot in ("orm", "mro", "rma", "srm", "mr", "rm"):
                return stem_slot
        return slot

    # 1. Exact full parameter match against token map
    if lower in PARAM_TOKEN_MAP:
        return disambiguate(PARAM_TOKEN_MAP[lower])

    # 2. Unambiguous longer keyword match
    for keywords, slot in PARAM_KEYWORDS:
        for kw in keywords:
            if kw in lower or kw in compact:
                return disambiguate(slot)

    # 3. Token-level match (e.g. "Body_ORM", "Main_AO", "Hero_Spec")
    for tok in tokens:
        if tok in PARAM_TOKEN_MAP:
            return disambiguate(PARAM_TOKEN_MAP[tok])

    # 4. Fallback: inspect the texture filename suffix itself
    if texture_stem:
        return classify_texture_suffix(texture_stem)

    return None


def classify_texture_suffix(stem: str) -> str | None:
    """Detect PBR slot from a texture filename stem's suffix."""
    lower = stem.lower()
    for suffix, slot in SUFFIX_TO_SLOT:
        if lower.endswith(suffix):
            return slot
    return None


def _strip_prefix(name: str, prefixes: tuple[str, ...]) -> str:
    lower = name.lower()
    for prefix in prefixes:
        if lower.startswith(prefix) and len(name) > len(prefix):
            return name[len(prefix):]
    return name


def _strip_suffix(name: str, suffixes: tuple[str, ...]) -> str:
    lower = name.lower()
    for suffix in suffixes:
        if lower.endswith(suffix) and len(name) > len(suffix):
            return name[: -len(suffix)]
    return name


def _material_base_candidates(material_name: str, material_path: str = "") -> list[str]:
    """Generate ordered base-name candidates for matching texture filenames."""
    raw_names: list[str] = []
    cleaned = clean_material_name(material_name)
    if cleaned:
        raw_names.append(cleaned)

    if material_path:
        path_stem = clean_material_name(extract_asset_stem(material_path))
        if path_stem and path_stem.lower() != cleaned.lower():
            raw_names.append(path_stem)

    candidates: list[str] = []
    seen: set[str] = set()

    def add(value: str) -> None:
        key = value.lower()
        if value and key not in seen:
            seen.add(key)
            candidates.append(key)

    for raw in raw_names:
        add(raw)
        no_prefix = _strip_prefix(raw, MATERIAL_PREFIXES)
        add(no_prefix)
        no_suffix = _strip_suffix(raw, MATERIAL_SUFFIXES)
        add(no_suffix)
        add(_strip_suffix(no_prefix, MATERIAL_SUFFIXES))

    return candidates


def collect_search_directories(
    model_dir: Path | None = None,
    texture_dir: Path | None = None,
    *,
    auto_search: bool = True,
) -> tuple[list[Path], list[Path]]:
    """Return (recursive_dirs, shallow_dirs) in search priority order.

    Manual `texture_dir` always has the highest priority.
    When `auto_search` is enabled, searches:
      1. `model_dir` (recursive)
      2. Named subdirectories of `model_dir` (covered by recursive `model_dir`, but listed explicitly if needed)
      3. Named sibling directories in `model_dir.parent` (e.g., ../Textures, ../Materials) (recursive)
      4. `model_dir.parent` itself (shallow only, to avoid crawling huge parent folders)
    """
    recursive_dirs: list[Path] = []
    shallow_dirs: list[Path] = []
    seen_recursive: set[Path] = set()
    seen_shallow: set[Path] = set()

    def add_recursive(path: Path) -> None:
        try:
            resolved = path.resolve()
        except OSError:
            return
        if resolved.is_dir() and resolved not in seen_recursive:
            seen_recursive.add(resolved)
            recursive_dirs.append(resolved)

    def add_shallow(path: Path) -> None:
        try:
            resolved = path.resolve()
        except OSError:
            return
        if resolved.is_dir() and resolved not in seen_recursive and resolved not in seen_shallow:
            seen_shallow.add(resolved)
            shallow_dirs.append(resolved)

    if texture_dir is not None:
        add_recursive(texture_dir)

    if auto_search and model_dir is not None:
        add_recursive(model_dir)

        parent = model_dir.parent
        if parent != model_dir and parent.is_dir():
            try:
                siblings = sorted(parent.iterdir(), key=lambda p: p.name.lower())
            except OSError:
                siblings = []

            for sibling in siblings:
                if sibling.is_dir() and sibling.name.lower() in AUTO_SUBDIR_NAMES:
                    add_recursive(sibling)

            add_shallow(parent)

    return recursive_dirs, shallow_dirs


def parse_umodel_mat(path: Path) -> dict[str, str]:
    """Parse a UModel `.mat` file (Key=Value lines)."""
    result: dict[str, str] = {}
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return result

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith(("#", "//", ";")) or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if key and value:
            result[key] = value
    return result


def parse_props_txt(path: Path) -> dict[str, str]:
    """Parse a UModel/FModel `.props.txt` file for texture parameters."""
    result: dict[str, str] = {}
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return result

    # Match blocks like:
    # ParameterInfo = { Name=BaseColor }
    # ParameterValue = Texture2D'/Game/.../T_Foo_D.T_Foo_D'
    pending_param: str | None = None
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        if "ParameterInfo" in line:
            name_match = re.search(r"Name\s*=\s*([A-Za-z0-9_\- ]+)", line)
            if name_match:
                pending_param = name_match.group(1).strip()
            continue

        if pending_param is None and line.startswith("Name") and "=" in line:
            _, val = line.split("=", 1)
            pending_param = val.strip().strip('"').strip("'")
            continue

        if "ParameterValue" in line and "Texture" in line:
            ref_match = _UE_OBJECT_REF_RE.search(line)
            if ref_match and pending_param:
                result[pending_param] = ref_match.group(1)
                pending_param = None
            continue

        # Direct property assignment: Diffuse = Texture2D'...'
        if "=" in line and "Texture2D'" in line:
            key, val = line.split("=", 1)
            key = key.strip()
            ref_match = _UE_OBJECT_REF_RE.search(val)
            if key and ref_match and key != "ParameterValue":
                result[key] = ref_match.group(1)

    return result


def parse_fmodel_json(path: Path) -> dict[str, str]:
    """Parse an FModel / CUE4Parse `.json` material file."""
    result: dict[str, str] = {}
    try:
        data: Any = json.loads(path.read_text(encoding="utf-8", errors="ignore"))
    except (OSError, json.JSONDecodeError):
        return result

    entries: list[dict[str, Any]] = []
    if isinstance(data, list):
        entries = [item for item in data if isinstance(item, dict)]
    elif isinstance(data, dict):
        entries = [data]

    for entry in entries:
        # Format 1: Top-level "Textures": {"Diffuse": "/Game/.../T_Foo_D", ...}
        textures_dict = entry.get("Textures")
        if isinstance(textures_dict, dict):
            for key, val in textures_dict.items():
                if isinstance(val, str) and val:
                    result[str(key)] = val

        # Format 2: Properties -> TextureParameterValues
        props = entry.get("Properties")
        if isinstance(props, dict):
            tex_params = props.get("TextureParameterValues")
            if isinstance(tex_params, list):
                for item in tex_params:
                    if not isinstance(item, dict):
                        continue
                    param_info = item.get("ParameterInfo")
                    param_name = ""
                    if isinstance(param_info, dict):
                        param_name = str(param_info.get("Name", "")).strip()
                    elif isinstance(item.get("Name"), str):
                        param_name = item["Name"].strip()

                    param_val = item.get("ParameterValue")
                    tex_ref = ""
                    if isinstance(param_val, dict):
                        tex_ref = str(param_val.get("ObjectPath") or param_val.get("ObjectName") or "").strip()
                    elif isinstance(param_val, str):
                        tex_ref = param_val.strip()

                    if param_name and tex_ref:
                        result[param_name] = tex_ref

    return result


@dataclass
class TextureSearchIndex:
    """Pre-indexed view of image and material files across search directories."""

    images_by_stem: dict[str, list[Path]] = field(default_factory=dict)
    images_by_stripped_stem: dict[str, list[Path]] = field(default_factory=dict)
    material_files: dict[str, list[Path]] = field(default_factory=dict)
    searched_dirs: list[Path] = field(default_factory=list)

    @classmethod
    def build(
        cls,
        model_dir: Path | None = None,
        texture_dir: Path | None = None,
        *,
        auto_search: bool = True,
    ) -> TextureSearchIndex:
        index = cls()
        recursive_dirs, shallow_dirs = collect_search_directories(
            model_dir=model_dir,
            texture_dir=texture_dir,
            auto_search=auto_search,
        )
        index.searched_dirs = [*recursive_dirs, *shallow_dirs]

        seen_files: set[Path] = set()
        raw_images_by_stem: dict[str, list[tuple[int, Path]]] = {}
        raw_images_by_stripped: dict[str, list[tuple[int, Path]]] = {}

        def register_file(file_path: Path, dir_rank: int) -> None:
            if file_path in seen_files:
                return
            seen_files.add(file_path)

            name_lower = file_path.name.lower()
            ext_lower = file_path.suffix.lower()

            if ext_lower in IMAGE_EXT_PRIORITY:
                stem_lower = file_path.stem.lower()
                raw_images_by_stem.setdefault(stem_lower, []).append((dir_rank, file_path))

                stripped = _strip_prefix(stem_lower, TEXTURE_PREFIXES)
                if stripped != stem_lower:
                    raw_images_by_stripped.setdefault(stripped, []).append((dir_rank, file_path))
            elif name_lower.endswith(".props.txt"):
                mat_stem = name_lower[: -len(".props.txt")]
                index.material_files.setdefault(mat_stem, []).append(file_path)
            elif ext_lower in (".mat", ".json"):
                mat_stem = file_path.stem.lower()
                index.material_files.setdefault(mat_stem, []).append(file_path)

        rank = 0
        for directory in recursive_dirs:
            try:
                for path in directory.rglob("*"):
                    if path.is_file():
                        register_file(path, rank)
            except OSError:
                pass
            rank += 1

        for directory in shallow_dirs:
            try:
                for path in directory.iterdir():
                    if path.is_file():
                        register_file(path, rank)
            except OSError:
                pass
            rank += 1

        # Directory priority wins first, then extension quality within the same search root.
        for stem, entries in raw_images_by_stem.items():
            entries.sort(key=lambda item: (item[0], IMAGE_EXT_PRIORITY.get(item[1].suffix.lower(), 999), str(item[1])))
            index.images_by_stem[stem] = [p for _, p in entries]

        for stem, entries in raw_images_by_stripped.items():
            entries.sort(key=lambda item: (item[0], IMAGE_EXT_PRIORITY.get(item[1].suffix.lower(), 999), str(item[1])))
            index.images_by_stripped_stem[stem] = [p for _, p in entries]

        return index

    def find_image(self, texture_ref: str) -> Path | None:
        """Find an image file matching a texture name or Unreal object reference."""
        stem = extract_asset_stem(texture_ref).lower()
        if not stem:
            return None

        if stem in self.images_by_stem:
            return self.images_by_stem[stem][0]

        stripped = _strip_prefix(stem, TEXTURE_PREFIXES)
        if stripped in self.images_by_stem:
            return self.images_by_stem[stripped][0]
        if stripped in self.images_by_stripped_stem:
            return self.images_by_stripped_stem[stripped][0]

        return None

    def find_material_files(self, material_name: str, material_path: str = "") -> list[Path]:
        """Find `.mat`, `.json`, or `.props.txt` files for the given material."""
        keys: list[str] = []
        cleaned = clean_material_name(material_name).lower()
        if cleaned:
            keys.append(cleaned)
        if material_path:
            path_stem = clean_material_name(extract_asset_stem(material_path)).lower()
            if path_stem and path_stem not in keys:
                keys.append(path_stem)

        found: list[Path] = []
        seen: set[Path] = set()
        # Prefer .mat > .json > .props.txt
        ext_order = {".mat": 0, ".json": 1, ".txt": 2}
        for key in keys:
            for path in sorted(
                self.material_files.get(key, []),
                key=lambda p: ext_order.get(p.suffix.lower(), 9),
            ):
                if path not in seen:
                    seen.add(path)
                    found.append(path)
        return found

    def resolve_material(self, material_name: str, material_path: str = "") -> MaterialTextureSet:
        """Resolve textures for a material using material definition files and filename matching."""
        tex_set = MaterialTextureSet()

        # 1. Try material definition files (.mat / .json / .props.txt)
        for mat_file in self.find_material_files(material_name, material_path):
            name_lower = mat_file.name.lower()
            if name_lower.endswith(".mat"):
                params = parse_umodel_mat(mat_file)
            elif name_lower.endswith(".json"):
                params = parse_fmodel_json(mat_file)
            elif name_lower.endswith(".props.txt"):
                params = parse_props_txt(mat_file)
            else:
                params = {}

            matched_any = False
            for param_name, tex_ref in params.items():
                tex_path = self.find_image(tex_ref)
                if tex_path is None:
                    continue
                slot = classify_parameter_name(param_name, tex_path.stem)
                if slot is not None:
                    tex_set.set_slot(slot, tex_path)
                    matched_any = True

            if matched_any and tex_set.source_material_file is None:
                tex_set.source_material_file = mat_file

        # 2. Complement / fallback with direct filename matching
        base_candidates = _material_base_candidates(material_name, material_path)
        for base in base_candidates:
            # Exact stem match -> base_color
            for lookup in (self.images_by_stem, self.images_by_stripped_stem):
                if base in lookup:
                    tex_set.set_slot("base_color", lookup[base][0])

            # Suffix matches: "<base>_<suffix>"
            for suffix, slot in SUFFIX_TO_SLOT:
                target = f"{base}{suffix}"
                for lookup in (self.images_by_stem, self.images_by_stripped_stem):
                    if target in lookup:
                        tex_set.set_slot(slot, lookup[target][0])

        return tex_set
