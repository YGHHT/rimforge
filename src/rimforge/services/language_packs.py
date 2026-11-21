"""翻译语言包识别与归属判定 (RimCrow language_pack_ownership 语义)。

三件事：

1. 识别：``Languages/`` 目录下有语言子目录且含 XML、同时没有程序集与
   贴图/音频内容 → 视为纯翻译语言包（RimCrow wide_detection 的轻量实现）。
2. 归属：语言包翻译谁？候选来自 About.xml 的 ``modDependencies`` 与
   ``loadAfter``；过滤硬噪声（核心/DLC/Harmony/HugsLib）与其他语言包后，
   按候选数量与来源给置信度（单一 dependency=high、单一 loadAfter=medium、
   多候选=medium/low、目标未安装=low）。用户可在 UI 覆盖归属结果。
3. 贴边：排序后处理——把语言包移到它最后一个可用归属模组之后，
   仅在不破坏现有约束时移动（RimCrow ``language_packs_follow_targets``）。

无文件操作：语言包本身就是 RimWorld 的翻译覆盖机制，这里只做识别、
归属与排序贴边，不做任何安装/替换。
"""

from __future__ import annotations

import json
import os
import re
import unicodedata
from pathlib import Path
from typing import Any

# RimCrow HARD_NOISE_IDS + Core/DLC 前缀
HARD_NOISE_IDS = {"brrainz.harmony", "unlimitedhugs.hugslib", "ludeon.rimworld"}
HARD_NOISE_PREFIXES = ("ludeon.rimworld.",)

# RimCrow 语言注册表 + RimWorld 自带语言全集:Languages/ 目录名 → 标准语言码。
# 键为 _lookup_key 的产物(小写、NFKD 去变音符、剔除符号、跨脚本保留字母);
# 社区目录名十分随意(简体中文 / SCHINESE / ChineseSimplified (简体中文)),
# 组合名靠整名 + 逐词段两级匹配,语序颠倒靠 simplifiedchinese/traditionalchinese 兜底。
LANGUAGE_ALIASES = {
    "chinesesimplified": "zh-CN",
    "simplifiedchinese": "zh-CN",
    "简体中文": "zh-CN",
    "schinese": "zh-CN",
    "zhcn": "zh-CN",
    "zhans": "zh-CN",
    "chinesetraditional": "zh-TW",
    "traditionalchinese": "zh-TW",
    "繁體中文": "zh-TW",
    "tchinese": "zh-TW",
    "zhtw": "zh-TW",
    "zhant": "zh-TW",
    "english": "en",
    "en": "en",
    "japanese": "ja",
    "日本語": "ja",
    "korean": "ko",
    "한국어": "ko",
    "koreana": "ko",
    "russian": "ru",
    "русский": "ru",
    "german": "de",
    "deutsch": "de",
    "french": "fr",
    "francais": "fr",
    "spanish": "es",
    "espanol": "es",
    "spanishlatinamerican": "es-419",
    "latinamerican": "es-419",
    "latam": "es-419",
    "portuguesebrazilian": "pt-BR",
    "brazilian": "pt-BR",
    "ptbr": "pt-BR",
    "portuguese": "pt",
    "portugueseportugal": "pt-PT",
    "ptpt": "pt-PT",
    "polish": "pl",
    "polski": "pl",
    "turkish": "tr",
    "turkce": "tr",
    "italian": "it",
    "italiano": "it",
    "ukrainian": "uk",
    "українська": "uk",
    "czech": "cs",
    "cestina": "cs",
    "dutch": "nl",
    "nederlands": "nl",
    "hungarian": "hu",
    "magyar": "hu",
    "danish": "da",
    "dansk": "da",
    "estonian": "et",
    "finnish": "fi",
    "suomi": "fi",
    "romanian": "ro",
    "romana": "ro",
    "vietnamese": "vi",
    "tiengviet": "vi",
    "swedish": "sv",
    "svenska": "sv",
    "norwegian": "nb",
    "norsk": "nb",
    "greek": "el",
    "arabic": "ar",
    "thai": "th",
    "indonesian": "id",
    "hebrew": "he",
    "bulgarian": "bg",
    "serbian": "sr",
    "croatian": "hr",
    "persian": "fa",
    "farsi": "fa",
}

# 标准语言码 → 原生显示名(徽标与 tooltip 用;未知码原样回显)
LANGUAGE_DISPLAY = {
    "zh-CN": "简体中文",
    "zh-TW": "繁體中文",
    "en": "English",
    "ja": "日本語",
    "ko": "한국어",
    "ru": "Русский",
    "de": "Deutsch",
    "fr": "Français",
    "es": "Español",
    "es-419": "Español (Latinoamérica)",
    "pt": "Português",
    "pt-BR": "Português (Brasil)",
    "pt-PT": "Português (Portugal)",
    "pl": "Polski",
    "tr": "Türkçe",
    "it": "Italiano",
    "uk": "Українська",
    "cs": "Čeština",
    "nl": "Nederlands",
    "hu": "Magyar",
    "da": "Dansk",
    "et": "Eesti",
    "fi": "Suomi",
    "ro": "Română",
    "vi": "Tiếng Việt",
    "sv": "Svenska",
    "nb": "Norsk",
    "el": "Ελληνικά",
    "ar": "العربية",
    "th": "ไทย",
    "id": "Bahasa Indonesia",
    "he": "עברית",
    "bg": "Български",
    "sr": "Српски",
    "hr": "Hrvatski",
    "fa": "فارسی",
}

# RimCrow:归属判定只信任 high/medium;low 只展示不参与移动
USABLE_CONFIDENCES = {"high", "medium"}

# 归一 lookup 键:小写 → NFKD 去变音符(è→e) → 只保留字母/数字。\w 跨脚本
# 保留拉丁/CJK/西里尔/韩文等字母,其余(空格/括号/标点/下划线)剔除
_SYMBOL_RE = re.compile(r"[\W_]+", re.UNICODE)
_WORD_RE = re.compile(r"\w+", re.UNICODE)


def _lookup_key(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return _SYMBOL_RE.sub("", "".join(ch for ch in decomposed if not unicodedata.combining(ch)))


def _lookup_keys(text: str) -> list[str]:
    """候选键:NFKD 去变音符版在前,原样去符号版在后。

    只有折叠版会把可分解字母错位(俄文 й → и),所以原样版必须并存:
    français→francais 走折叠,русский 走原样,两路都试。
    """
    lower = text.lower()
    keys = [_lookup_key(lower)]
    raw = _SYMBOL_RE.sub("", lower)
    if raw not in keys:
        keys.append(raw)
    return keys


def normalize_language_code(value: Any) -> str:
    """Languages/ 目录名 → 标准语言码;未知目录名原样返回(仅去空白)。

    社区目录名常见「Latin (CJK)」组合(如 ``ChineseSimplified (简体中文)``):
    先试整名两级键,再退到逐词段匹配;``Spanish (Latin American)`` 这类多词名
    整名即命中,``Chinese (Simplified)`` 与 ``Simplified Chinese`` 两种语序都有别名。
    """
    text = str(value or "").strip()
    if not text:
        return ""
    for key in _lookup_keys(text):
        if code := LANGUAGE_ALIASES.get(key):
            return code
    for run in _WORD_RE.findall(text.lower()):
        for key in _lookup_keys(run):
            if code := LANGUAGE_ALIASES.get(key):
                return code
    return text


def is_hard_noise(package_id: str) -> bool:
    normalized = str(package_id or "").strip().lower()
    return normalized in HARD_NOISE_IDS or normalized.startswith(HARD_NOISE_PREFIXES)


def inspect_language_pack_dir(mod_path: Path) -> list[str] | None:
    """RimCrow wide_detection 轻量实现:纯 Languages 内容 → 语言码列表。

    - ``Languages/`` 缺失或没有任何含 XML 的语言子目录 → None(绝大多数模组
      在第一步就返回,成本一次 stat)
    - 有程序集(除 Source 外)或贴图/音频内容目录 → None
    """
    languages_dir = mod_path / "Languages"
    if not languages_dir.is_dir():
        return None
    codes: list[str] = []
    seen: set[str] = set()
    for child in sorted(languages_dir.iterdir()):
        if not child.is_dir() or child.name.startswith("."):
            continue
        if any(child.rglob("*.xml")):
            code = normalize_language_code(child.name) or child.name
            # 同一语言常以多个目录名并存(ChineseSimplified + 简体中文),去重保序
            if code not in seen:
                seen.add(code)
                codes.append(code)
    if not codes:
        return None
    for _current, dirs, files in os.walk(mod_path):
        dirs[:] = [name for name in dirs if name.lower() not in ("source", ".git", "obj")]
        if any(name.lower().endswith(".dll") for name in files):
            return None
        for name in files:
            parent = Path(_current).name.lower()
            if parent in ("textures", "sounds", "audio", "sprites") and name.lower().endswith(
                (".png", ".jpg", ".jpeg", ".dds", ".wav", ".ogg", ".mp3")
            ):
                return None
    return codes


def resolve_ownership(
    pack: dict[str, Any],
    mods_index: dict[str, dict[str, Any]],
    pack_ids: set[str],
    override: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """RimCrow resolve_language_pack_ownership_for_mod 语义。

    pack/mods_index 条目需要 package_id/name/dependencies/load_after;
    override 形如 {"owners": [pid...], "replace": bool}(用户覆盖)。
    """
    pack_pid = str(pack.get("package_id") or "").strip().lower()
    candidate_sources: dict[str, set[str]] = {}
    for key, flag in (("dependencies", "dependency"), ("load_after", "load_after")):
        for target in pack.get(key) or []:
            normalized = str(target or "").strip().lower()
            if normalized and normalized != pack_pid:
                candidate_sources.setdefault(normalized, set()).add(flag)

    override_ids: list[str] = []
    override_replace = False
    if isinstance(override, dict):
        raw_owners = override.get("owners")
        if isinstance(raw_owners, list):
            for owner in raw_owners:
                normalized = str(owner or "").strip().lower()
                if normalized and normalized != pack_pid and normalized not in override_ids:
                    override_ids.append(normalized)
        override_replace = bool(override.get("replace")) and bool(override_ids)
    for owner_id in override_ids:
        candidate_sources.setdefault(owner_id, set()).add("user_override")

    def build_candidate(target_pid: str, flags: set[str]) -> dict[str, Any]:
        target = mods_index.get(target_pid)
        return {
            "package_id": target_pid,
            "source_flags": sorted(flags),
            "is_hard_noise": is_hard_noise(target_pid),
            "is_language_pack_target": target_pid in pack_ids,
            "is_installed": target is not None,
        }

    analyzed_candidates = [
        candidate
        for candidate in (
            build_candidate(pid, flags) for pid, flags in candidate_sources.items()
        )
        if not candidate["is_hard_noise"] and not candidate["is_language_pack_target"]
    ]
    analyzed_owners, relation_type, confidence = _resolve_candidate_set(analyzed_candidates)

    if override_ids:
        override_candidates = [build_candidate(pid, {"user_override"}) for pid in override_ids]
        owners = (
            override_candidates
            if override_replace
            else _merge_unique(analyzed_owners, override_candidates)
        )
        relation_type = "single" if len(owners) == 1 else "multiple"
        confidence = "high"
        source = "user" if override_replace else "mixed"
    else:
        owners = analyzed_owners
        source = "auto"

    return {
        "owners": owners,
        "relation_type": relation_type,
        "summary_confidence": confidence,
        "source": source,
    }


def _resolve_candidate_set(
    candidates: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], str, str]:
    """RimCrow _resolve_candidate_set 置信度矩阵。"""
    if not candidates:
        return [], "unknown", "unknown"
    if len(candidates) == 1:
        candidate = candidates[0]
        if "user_override" in candidate["source_flags"]:
            return [candidate], "single", "high"
        if not candidate["is_installed"]:
            return [candidate], "single", "low"
        if "dependency" in candidate["source_flags"]:
            return [candidate], "single", "high"
        return [candidate], "single", "medium"

    dependency_candidates = [c for c in candidates if "dependency" in c["source_flags"]]
    load_after_candidates = [c for c in candidates if "load_after" in c["source_flags"]]
    if not any(candidate["is_installed"] for candidate in candidates):
        return candidates, "multiple", "low"
    if len(dependency_candidates) == 1:
        return [dependency_candidates[0]], "single", "high"
    if not dependency_candidates and len(load_after_candidates) == 1:
        return [load_after_candidates[0]], "single", "medium"
    if len(dependency_candidates) > 1:
        return dependency_candidates, "multiple", "medium"
    if len(load_after_candidates) > 1:
        return load_after_candidates, "multiple", "medium"
    return [], "unknown", "unknown"


def _merge_unique(
    *groups: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    merged: list[dict[str, Any]] = []
    seen: set[str] = set()
    for group in groups:
        for candidate in group:
            pid = str(candidate.get("package_id") or "").strip().lower()
            if not pid or pid in seen:
                continue
            seen.add(pid)
            merged.append(candidate)
    return merged


def tighten_language_packs(
    order: list[str],
    ownership: dict[str, dict[str, Any]],
    mods_index: dict[str, dict[str, Any]],
) -> tuple[list[str], list[dict[str, Any]]]:
    """RimCrow _tighten_language_pack_groups 的单模组简化版。

    把语言包移到最后一个「可用归属」(high/medium 置信)在当前顺序中的位置
    之后;移动前检查 (insert_pos, 当前位置] 区间内没有模组依赖/前置该语言包,
    且该语言包自己的 loadBefore 与 loadAfter/dependencies 目标不会被挪到
    违规位置(贴边不得越过包自身声明的前置,如翻译包 loadAfter 原模组),
    否则放弃移动。返回 (新顺序, 移动记录)。
    """
    order = list(order)
    moved: list[dict[str, Any]] = []
    positions = {pid: index for index, pid in enumerate(order)}
    # 从后往前处理:先处理靠后的语言包,前面的移动不影响已处理位置的语义
    for pid in sorted(
        (pid for pid in ownership if pid in positions),
        key=lambda item: positions[item],
        reverse=True,
    ):
        current = positions.get(pid)
        if current is None:
            continue
        result = ownership.get(pid) or {}
        if str(result.get("summary_confidence") or "") not in USABLE_CONFIDENCES:
            continue
        owner_positions = [
            positions[owner["package_id"]]
            for owner in result.get("owners", [])
            if isinstance(owner, dict)
            and owner.get("package_id") in positions
            and positions[owner["package_id"]] < current
        ]
        if not owner_positions:
            continue
        insert_after = max(owner_positions)
        insert_pos = insert_after + 1
        if insert_pos >= current:
            continue
        mod = mods_index.get(pid) or {}
        load_before = {str(item).strip().lower() for item in (mod.get("load_before") or [])}
        # 包自身声明的前置(dependencies + loadAfter)必须保持在新位置之前:
        # 归属判定只看 dependencies/loadAfter 的候选,可能漏掉同声明里的其他目标
        own_predecessors = {str(item).strip().lower() for item in (mod.get("load_after") or [])}
        own_predecessors.update(str(item).strip().lower() for item in (mod.get("dependencies") or []))
        blocked = False
        for index in range(insert_pos, current):
            other_pid = order[index]
            other = mods_index.get(other_pid) or {}
            dependents = {str(item).strip().lower() for item in (other.get("dependencies") or [])}
            dependents.update(str(item).strip().lower() for item in (other.get("load_before") or []))
            if pid in dependents or other_pid in load_before or other_pid in own_predecessors:
                blocked = True
                break
        if blocked:
            continue
        order.pop(current)
        order.insert(insert_pos, pid)
        moved.append({"package_id": pid, "after": order[insert_after], "from": current, "to": insert_pos})
        positions = {item: index for index, item in enumerate(order)}
    return order, moved


class LanguagePackService:
    """语言包识别 + 归属判定 + 用户覆盖持久化 (data/language_packs/)。"""

    def __init__(self, data_root: Path) -> None:
        self._overrides_path = data_root / "language_packs" / "overrides.json"

    # ---- 用户覆盖 ----

    def _load_overrides(self) -> dict[str, dict[str, Any]]:
        try:
            payload = json.loads(self._overrides_path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            return {}
        return payload if isinstance(payload, dict) else {}

    def _save_overrides(self, overrides: dict[str, dict[str, Any]]) -> None:
        self._overrides_path.parent.mkdir(parents=True, exist_ok=True)
        self._overrides_path.write_text(
            json.dumps(overrides, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )

    def set_override(self, package_id: str, owners: list[str], *, replace: bool = True) -> None:
        normalized = str(package_id or "").strip().lower()
        if not normalized:
            return
        overrides = self._load_overrides()
        overrides[normalized] = {
            "owners": [str(owner).strip().lower() for owner in owners if str(owner).strip()],
            "replace": bool(replace),
        }
        self._save_overrides(overrides)

    def clear_override(self, package_id: str) -> bool:
        normalized = str(package_id or "").strip().lower()
        overrides = self._load_overrides()
        if normalized in overrides:
            del overrides[normalized]
            self._save_overrides(overrides)
            return True
        return False

    # ---- 扫描与归属 ----

    def scan(self, mods: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
        """返回 {package_id: 语言包信息};mods 为 bridge 原始扫描结果。"""
        index: dict[str, dict[str, Any]] = {}
        for pid, mod in mods.items():
            index[str(pid)] = {
                "package_id": str(pid),
                "name": str(mod.get("name") or pid),
                "dependencies": list(mod.get("dependencies") or []),
                "load_after": list(mod.get("load_after") or []),
            }
        # 两遍:先识别全部语言包(归属过滤需要完整 pack 集合),再统一归属判定
        detected: list[tuple[str, list[str]]] = []
        for pid, mod in mods.items():
            path = str(mod.get("path") or "")
            if not path:
                continue
            if is_hard_noise(pid):
                # 官方本体/DLC 与 Harmony/HugsLib 自带 Languages 目录但绝不是翻译包
                # (Waylith 等分支的官方包没有 DLL,单靠内容规则会把 Core 识别成 English 包)
                continue
            languages = inspect_language_pack_dir(Path(path))
            if languages is not None:
                detected.append((str(pid), languages))
        pack_ids = {pid for pid, _languages in detected}
        overrides = self._load_overrides()
        packs: dict[str, dict[str, Any]] = {}
        for pid, languages in detected:
            ownership = resolve_ownership(index[pid], index, pack_ids, overrides.get(pid))
            packs[pid] = {
                "package_id": pid,
                "name": index[pid]["name"],
                "languages": languages,
                # 与 languages 平行的原生显示名列表(简体中文/繁體中文…),UI 徽标用
                "language_labels": [LANGUAGE_DISPLAY.get(code, code) for code in languages],
                "has_override": pid in overrides,
                **ownership,
            }
        return packs
