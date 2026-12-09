#!/usr/bin/env python3
"""
BFV-Tonga-AI-Patch core patcher, settings manager, and TONGA log analyzer.
Zero external dependencies (Python 3.10+ stdlib only).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

PATCH_ROOT = Path(__file__).resolve().parent.parent
MANIFEST_PATH = PATCH_ROOT / "patches" / "manifest.json"
SCHEMA_PATH = PATCH_ROOT / "schema" / "params.json"
OVERLAY_DIR = PATCH_ROOT / "overlay"
BACKUP_DIR = PATCH_ROOT / "backups" / "vanilla_snapshot"
STATE_FILE = PATCH_ROOT / "patcher_config.json"
CUSTOM_PRESETS_FILE = PATCH_ROOT / "custom_presets.json"

DEFAULT_CANDIDATES = [
    Path(r"D:\Program Files\steam\steamapps\common\Battlefield V\plugins\Tonga-Bots"),
    Path(r"C:\Program Files (x86)\Steam\steamapps\common\Battlefield V\plugins\Tonga-Bots"),
    Path(r"C:\Program Files\EA Games\Battlefield V\plugins\Tonga-Bots"),
    Path(r"D:\SteamLibrary\steamapps\common\Battlefield V\plugins\Tonga-Bots"),
    Path(r"E:\SteamLibrary\steamapps\common\Battlefield V\plugins\Tonga-Bots"),
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def load_manifest() -> dict[str, Any]:
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


def load_schema() -> dict[str, Any]:
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


def load_custom_presets() -> list[dict[str, Any]]:
    if not CUSTOM_PRESETS_FILE.exists():
        return []
    try:
        data = json.loads(CUSTOM_PRESETS_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def save_custom_preset(name: str, values: dict[str, Any], subtitle: str = "") -> dict[str, Any]:
    clean_name = name.strip()
    if not clean_name:
        return {"ok": False, "error": "预设名称不能为空"}
    if len(clean_name) > 32:
        return {"ok": False, "error": "预设名称请控制在 32 个字符以内"}

    schema = load_schema()
    valid_keys = {p["key"] for p in schema["params"]}
    filtered = {k: values[k] for k in valid_keys if k in values}

    presets = load_custom_presets()
    slug = re.sub(r"[^a-zA-Z0-9_\u4e00-\u9fff]+", "_", clean_name).strip("_") or "custom"
    preset_id = f"user_{slug}"
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    entry = {
        "id": preset_id,
        "name": clean_name,
        "subtitle": subtitle.strip() or f"自定义预设（保存于 {now}）",
        "created_at": now,
        "values": filtered,
        "custom": True,
    }

    replaced = False
    for idx, existing in enumerate(presets):
        if existing.get("id") == preset_id or existing.get("name") == clean_name:
            presets[idx] = entry
            replaced = True
            break
    if not replaced:
        presets.append(entry)

    CUSTOM_PRESETS_FILE.write_text(json.dumps(presets, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "preset": entry, "custom_presets": presets}


def delete_custom_preset(preset_id: str) -> dict[str, Any]:
    presets = load_custom_presets()
    next_list = [p for p in presets if p.get("id") != preset_id]
    if len(next_list) == len(presets):
        return {"ok": False, "error": "未找到要删除的自定义预设"}
    CUSTOM_PRESETS_FILE.write_text(json.dumps(next_list, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "custom_presets": next_list}


def load_saved_target() -> Path | None:
    if STATE_FILE.exists():
        try:
            data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
            p = data.get("target_dir")
            if p and Path(p).exists():
                return Path(p)
        except Exception:
            pass
    return None


def save_target(target_dir: Path) -> None:
    STATE_FILE.write_text(
        json.dumps({"target_dir": str(target_dir)}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def detect_target(explicit: str | None = None) -> Path | None:
    if explicit:
        p = Path(explicit)
        if (p / "plugin.json").exists():
            return p
        if (p / "plugins" / "Tonga-Bots" / "plugin.json").exists():
            return p / "plugins" / "Tonga-Bots"
        return p
    saved = load_saved_target()
    if saved and (saved / "plugin.json").exists():
        return saved
    for cand in DEFAULT_CANDIDATES:
        if (cand / "plugin.json").exists():
            return cand
    return None


def _read_norm(path: Path) -> tuple[str, str]:
    raw = path.read_bytes()
    eol = "\r\n" if b"\r\n" in raw else "\n"
    text = raw.decode("utf-8-sig")
    return text.replace("\r\n", "\n"), eol


def _write_norm(path: Path, text: str, eol: str) -> None:
    out = text.replace("\n", eol).encode("utf-8")
    path.write_bytes(out)


def check_file_state(target_dir: Path, entry: dict[str, Any]) -> dict[str, Any]:
    rel = entry["path"]
    fp = target_dir / rel
    if not fp.exists():
        return {"path": rel, "state": "missing", "sha256": None, "hunks_applied": 0, "hunks_total": len(entry["hunks"])}
    current_hash = sha256_file(fp)
    text, _ = _read_norm(fp)
    hunks = entry["hunks"]
    applied_count = sum(1 for h in hunks if h["replace"] in text)
    find_count = sum(1 for h in hunks if text.count(h["find"]) == 1)

    if applied_count == len(hunks):
        state = "patched"
    elif current_hash == entry["vanilla_sha256"] and find_count == len(hunks):
        state = "vanilla"
    elif find_count == len(hunks):
        state = "upstream_compatible"
    else:
        state = "incompatible"

    return {
        "path": rel,
        "state": state,
        "sha256": current_hash,
        "vanilla_sha256": entry["vanilla_sha256"],
        "hunks_applied": applied_count,
        "hunks_matched": find_count,
        "hunks_total": len(hunks),
    }


def get_status(target_dir: Path | None) -> dict[str, Any]:
    manifest = load_manifest()
    if not target_dir or not target_dir.exists() or not (target_dir / "plugin.json").exists():
        return {
            "found": False,
            "target_dir": str(target_dir) if target_dir else "",
            "overall": "not_found",
            "version": manifest["version"],
            "has_backup": BACKUP_DIR.exists(),
            "files": [],
            "overlays": [],
        }

    file_states = [check_file_state(target_dir, e) for e in manifest["files"]]
    overlay_states = []
    for rel in manifest["overlay_files"]:
        src = OVERLAY_DIR / rel
        dst = target_dir / rel
        same = dst.exists() and sha256_file(src) == sha256_file(dst)
        overlay_states.append({"path": rel, "exists": dst.exists(), "up_to_date": same})

    states = {f["state"] for f in file_states}
    all_overlays_ok = all(o["up_to_date"] for o in overlay_states)
    if states == {"patched"} and all_overlays_ok:
        overall = "installed"
    elif states <= {"vanilla"} and not any(o["exists"] for o in overlay_states):
        overall = "vanilla"
    elif "incompatible" in states or "missing" in states:
        overall = "incompatible"
    elif states <= {"vanilla", "upstream_compatible"}:
        overall = "ready_to_install"
    else:
        overall = "partial"

    return {
        "found": True,
        "target_dir": str(target_dir),
        "overall": overall,
        "version": manifest["version"],
        "target_plugin_version": manifest["target_plugin_version"],
        "has_backup": BACKUP_DIR.exists() and (BACKUP_DIR / "backup_meta.json").exists(),
        "files": file_states,
        "overlays": overlay_states,
    }


def install_patch(target_dir: Path, dry_run: bool = False) -> dict[str, Any]:
    manifest = load_manifest()
    st = get_status(target_dir)
    if not st["found"]:
        return {"ok": False, "error": f"未找到 Tonga-Bots 插件目录: {target_dir}"}

    # If already partially or fully patched and we have a clean vanilla backup, re-base cleanly on vanilla first.
    has_backup = st["has_backup"]
    source_files: dict[str, tuple[str, str]] = {}
    errors: list[str] = []

    for entry in manifest["files"]:
        rel = entry["path"]
        dst = target_dir / rel
        if not dst.exists():
            errors.append(f"缺少文件: {rel}")
            continue

        fstate = check_file_state(target_dir, entry)
        if fstate["state"] == "patched" and has_backup and (BACKUP_DIR / rel).exists():
            text, eol = _read_norm(BACKUP_DIR / rel)
        else:
            text, eol = _read_norm(dst)

        # Verify every hunk uniquely matches the base text.
        missing_hunks = []
        for h in entry["hunks"]:
            cnt = text.count(h["find"])
            if cnt != 1:
                missing_hunks.append(f"{h['id']} (matches={cnt})")
        if missing_hunks:
            errors.append(f"{rel} 锚点校验失败: {', '.join(missing_hunks)}")
            continue

        patched = text
        for h in entry["hunks"]:
            patched = patched.replace(h["find"], h["replace"], 1)
        source_files[rel] = (patched, eol)

    if errors:
        return {"ok": False, "error": "锚点校验未通过，已中止写入（原文件未改动）", "details": errors}

    if dry_run:
        return {"ok": True, "dry_run": True, "files_checked": len(source_files)}

    # Create pure vanilla backup on first install (only if backup does not exist yet).
    if not has_backup:
        BACKUP_DIR.mkdir(parents=True, exist_ok=True)
        backed_up = {}
        for entry in manifest["files"]:
            rel = entry["path"]
            src = target_dir / rel
            dst = BACKUP_DIR / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            backed_up[rel] = sha256_file(dst)
        (BACKUP_DIR / "backup_meta.json").write_text(
            json.dumps(
                {
                    "created_at": datetime.now().isoformat(timespec="seconds"),
                    "source_dir": str(target_dir),
                    "hashes": backed_up,
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )

    # Write overlay files.
    for rel in manifest["overlay_files"]:
        src = OVERLAY_DIR / rel
        dst = target_dir / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)

    # Write patched upstream files.
    for rel, (patched_text, eol) in source_files.items():
        _write_norm(target_dir / rel, patched_text, eol)

    save_target(target_dir)
    return {
        "ok": True,
        "message": f"成功安装 {manifest['name']} v{manifest['version']}（已改动 {len(source_files)} 个脚本，新增 {len(manifest['overlay_files'])} 个模块）",
        "status": get_status(target_dir),
    }


def uninstall_patch(target_dir: Path) -> dict[str, Any]:
    manifest = load_manifest()
    if not target_dir or not (target_dir / "plugin.json").exists():
        return {"ok": False, "error": f"未找到 Tonga-Bots 插件目录: {target_dir}"}
    if not (BACKUP_DIR / "backup_meta.json").exists():
        return {"ok": False, "error": "未找到原版纯净备份（backups/vanilla_snapshot），无法自动还原"}

    restored = 0
    for entry in manifest["files"]:
        rel = entry["path"]
        bak = BACKUP_DIR / rel
        if bak.exists():
            shutil.copy2(bak, target_dir / rel)
            restored += 1

    removed = 0
    for rel in manifest["overlay_files"]:
        p = target_dir / rel
        if p.exists():
            p.unlink()
            removed += 1

    # Strip tune-specific keys from data/settings.txt so vanilla Tonga-Bots logs no warnings.
    settings_path = target_dir / "data" / "settings.txt"
    if settings_path.exists():
        schema = load_schema()
        tune_keys = {p["key"].lower() for p in schema["params"]} | {"tunepreset"}
        kept = []
        for line in settings_path.read_text(encoding="utf-8").splitlines():
            m = re.match(r"^\s*(\S+)\s+", line)
            if m and m.group(1).lower() in tune_keys:
                continue
            if line.strip():
                kept.append(line)
        if kept:
            settings_path.write_text("\n".join(kept) + "\n", encoding="utf-8")
        else:
            settings_path.unlink()

    return {
        "ok": True,
        "message": f"已还原 {restored} 个原版文件并清理 {removed} 个扩展模块",
        "status": get_status(target_dir),
    }


def _format_lua_setting_val(val: Any) -> str:
    if isinstance(val, bool):
        return "true" if val else "false"
    if isinstance(val, (int, float)):
        if isinstance(val, float) and val.is_integer():
            return str(int(val))
        return f"{val:g}"
    s = str(val).replace("\\", "\\\\").replace('"', '\\"')
    return f'"{s}"'


def _parse_lua_setting_val(raw: str, expected_type: str) -> Any:
    raw = raw.strip()
    if expected_type == "boolean":
        return raw.lower() in ("true", "on", "yes", "1")
    if expected_type == "string":
        if len(raw) >= 2 and raw[0] == '"' and raw[-1] == '"':
            return raw[1:-1].replace('\\"', '"').replace("\\\\", "\\")
        return raw
    try:
        v = float(raw)
        return int(v) if v.is_integer() and "." not in raw else v
    except ValueError:
        return None


def read_effective_settings(target_dir: Path | None) -> dict[str, Any]:
    schema = load_schema()
    presets_by_id = {p["id"]: p["values"] for p in schema["presets"]}
    # Default in patched Config.lua is balanced.
    effective = dict(presets_by_id["balanced"])
    effective["TunePreset"] = "balanced"
    type_map = {p["key"]: p["type"] for p in schema["params"]}
    type_map["TunePreset"] = "string"
    key_lookup = {k.lower(): k for k in type_map}

    settings_path = (target_dir / "data" / "settings.txt") if target_dir else None
    if settings_path and settings_path.exists():
        for line in settings_path.read_text(encoding="utf-8").splitlines():
            m = re.match(r"^\s*(\S+)\s+(.-?.*)$", line.strip())
            if not m:
                continue
            k_raw, v_raw = m.group(1), m.group(2)
            canon = key_lookup.get(k_raw.lower())
            if canon:
                parsed = _parse_lua_setting_val(v_raw, type_map[canon])
                if parsed is not None:
                    effective[canon] = parsed

    # Detect whether values match a known preset exactly.
    matched_preset = "custom"
    for pid, pvals in presets_by_id.items():
        if all(
            (abs(float(effective.get(k, 0)) - float(v)) < 1e-4 if isinstance(v, (int, float)) and not isinstance(v, bool) else effective.get(k) == v)
            for k, v in pvals.items()
        ):
            matched_preset = pid
            break
    effective["TunePreset"] = matched_preset
    return effective


def write_settings(target_dir: Path, values: dict[str, Any], preset_id: str | None = None) -> dict[str, Any]:
    if not target_dir or not (target_dir / "plugin.json").exists():
        return {"ok": False, "error": "未找到 Tonga-Bots 插件目录"}
    schema = load_schema()
    type_map = {p["key"]: p["type"] for p in schema["params"]}
    presets_by_id = {p["id"]: p["values"] for p in schema["presets"]}
    balanced_defaults = presets_by_id["balanced"]

    data_dir = target_dir / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    settings_path = data_dir / "settings.txt"

    # Keep non-tune settings untouched.
    tune_keys_lower = {k.lower() for k in type_map} | {"tunepreset"}
    preserved: list[str] = []
    if settings_path.exists():
        for line in settings_path.read_text(encoding="utf-8").splitlines():
            m = re.match(r"^\s*(\S+)\s+", line)
            if m and m.group(1).lower() in tune_keys_lower:
                continue
            if line.strip():
                preserved.append(line)

    # Determine preset label.
    chosen_preset = preset_id or "custom"
    for pid, pvals in presets_by_id.items():
        if all(
            (abs(float(values.get(k, balanced_defaults[k])) - float(v)) < 1e-4 if isinstance(v, (int, float)) and not isinstance(v, bool) else values.get(k, balanced_defaults[k]) == v)
            for k, v in pvals.items()
        ):
            chosen_preset = pid
            break

    tune_lines: list[str] = []
    if chosen_preset != "balanced":
        tune_lines.append(f"TunePreset {_format_lua_setting_val(chosen_preset)}")

    for k in sorted(type_map.keys()):
        if k not in values:
            continue
        val = values[k]
        default_val = balanced_defaults[k]
        same = (
            abs(float(val) - float(default_val)) < 1e-4
            if isinstance(default_val, (int, float)) and not isinstance(default_val, bool)
            else val == default_val
        )
        if not same:
            tune_lines.append(f"{k} {_format_lua_setting_val(val)}")

    all_lines = preserved + tune_lines
    if all_lines:
        settings_path.write_text("\n".join(all_lines) + "\n", encoding="utf-8")
    elif settings_path.exists():
        settings_path.unlink()

    return {
        "ok": True,
        "preset": chosen_preset,
        "saved_keys": len(tune_lines),
        "settings_path": str(settings_path),
        "values": read_effective_settings(target_dir),
    }


def parse_tonga_logs(max_files: int = 4) -> dict[str, Any]:
    appdata = os.environ.get("APPDATA", "")
    log_dir = Path(appdata) / "TONGA" / "logs"
    if not log_dir.exists():
        return {"found": False, "log_dir": str(log_dir), "rounds": []}

    log_files = sorted(log_dir.glob("*-TONGA.log"), key=lambda p: p.stat().st_mtime, reverse=True)[:max_files]
    rounds: list[dict[str, Any]] = []

    hit_re = re.compile(r"infantry (\d+)/(\d+) hits \(([\d.]+)%\).*?<15/15-40/40-80/>80 m:\s*(\d+/\d+),\s*(\d+/\d+),\s*(\d+/\d+),\s*(\d+/\d+)")
    simple_hit_re = re.compile(r"real bullets - (\d+) hit\(s\) accepted by the server in (\d+) on-target shots \(([\d.]+)%\)")
    stat_re = re.compile(r"\b(rocketsStarted|lungeCharges|minesPlaced|armourHits|tankShots|noticed|tuneATClaimCapped)\s+(\d+)")
    preset_re = re.compile(r"applied preset (\S+)|setting TunePreset = \"([^\"]+)\"")

    for lf in log_files:
        try:
            text = lf.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue
        lines = text.splitlines()
        latest_summary: dict[str, Any] = {
            "file": lf.name,
            "modified": datetime.fromtimestamp(lf.stat().st_mtime).strftime("%Y-%m-%d %H:%M"),
            "hits": 0,
            "shots": 0,
            "hit_pct": None,
            "buckets": None,
            "rockets": 0,
            "lunges": 0,
            "mines": 0,
            "armour_hits": 0,
            "tank_shots": 0,
            "noticed": 0,
            "at_capped": 0,
            "preset": "原版 / 未记录",
        }
        for line in lines:
            pm = preset_re.search(line)
            if pm:
                latest_summary["preset"] = pm.group(1) or pm.group(2)
            hm = hit_re.search(line)
            if hm:
                latest_summary["hits"] = int(hm.group(1))
                latest_summary["shots"] = int(hm.group(2))
                latest_summary["hit_pct"] = float(hm.group(3))
                latest_summary["buckets"] = {
                    "under15": hm.group(4),
                    "15to40": hm.group(5),
                    "40to80": hm.group(6),
                    "over80": hm.group(7),
                }
            else:
                sm = simple_hit_re.search(line)
                if sm and int(sm.group(2)) >= latest_summary["shots"]:
                    latest_summary["hits"] = int(sm.group(1))
                    latest_summary["shots"] = int(sm.group(2))
                    latest_summary["hit_pct"] = float(sm.group(3))
            if "TEST SUMMARY" in line or "rocketsStarted" in line:
                for key, val in stat_re.findall(line):
                    iv = int(val)
                    if key == "rocketsStarted":
                        latest_summary["rockets"] = max(latest_summary["rockets"], iv)
                    elif key == "lungeCharges":
                        latest_summary["lunges"] = max(latest_summary["lunges"], iv)
                    elif key == "minesPlaced":
                        latest_summary["mines"] = max(latest_summary["mines"], iv)
                    elif key == "armourHits":
                        latest_summary["armour_hits"] = max(latest_summary["armour_hits"], iv)
                    elif key == "tankShots":
                        latest_summary["tank_shots"] = max(latest_summary["tank_shots"], iv)
                    elif key == "noticed":
                        latest_summary["noticed"] = max(latest_summary["noticed"], iv)
                    elif key == "tuneATClaimCapped":
                        latest_summary["at_capped"] = max(latest_summary["at_capped"], iv)
        rounds.append(latest_summary)

    return {"found": True, "log_dir": str(log_dir), "rounds": rounds}


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(description="BFV Tonga-Bots AI Patch Manager")
    parser.add_argument("action", choices=["status", "install", "uninstall", "dry-run", "preset"])
    parser.add_argument("--target", default=None, help="Path to Battlefield V or plugins/Tonga-Bots")
    parser.add_argument("--preset", default=None, help="Preset id when action=preset")
    parser.add_argument("--friendly", action="store_true", help="Print human-readable Chinese output for .bat launchers")
    args = parser.parse_args()

    target = detect_target(args.target)

    if args.friendly:
        manifest = load_manifest()
        print("====================================================")
        print(f"  BFV Tonga-Bots AI 优化补丁 v{manifest['version']}")
        print("====================================================")
        if args.action == "status":
            st = get_status(target)
            if not st["found"]:
                print(f"[未找到] 未检测到 Tonga-Bots 插件目录: {st['target_dir'] or '默认路径'}")
                return 1
            print(f"插件目录: {st['target_dir']}")
            print(f"整体状态: {st['overall']} | 原版备份: {'已建立' if st['has_backup'] else '尚未建立'}")
            for f in st["files"]:
                print(f"  - {f['path']:<34} [{f['state']}]")
            return 0
        if args.action == "install":
            if not target:
                print("[失败] 未找到 Tonga-Bots 插件目录，可通过 --target 指定路径。")
                return 1
            print(f"目标目录: {target}")
            res = install_patch(target, dry_run=False)
            if not res.get("ok"):
                print(f"[失败] {res.get('error', '安装失败')}")
                for d in res.get("details") or []:
                    print(f"  * {d}")
                print("原版文件未被修改。")
                return 1
            print(f"[完成] {res.get('message')}")
            print("       默认启用「标准平衡」预设，原版文件已自动备份。")
            print("       游戏内聊天框输入 !bots preset 可随时切换预设，")
            print("       或双击「参数控制台.bat」打开图形调校台。")
            return 0
        if args.action == "uninstall":
            if not target:
                print("[失败] 未找到 Tonga-Bots 插件目录。")
                return 1
            res = uninstall_patch(target)
            if not res.get("ok"):
                print(f"[失败] {res.get('error', '还原失败')}")
                return 1
            print(f"[完成] {res.get('message')}")
            return 0

    if args.action == "status":
        st = get_status(target)
        print(json.dumps(st, ensure_ascii=False, indent=2))
        return 0 if st["found"] else 1
    if args.action == "dry-run":
        res = install_patch(target, dry_run=True) if target else {"ok": False, "error": "未找到 Tonga-Bots"}
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res.get("ok") else 1
    if args.action == "install":
        res = install_patch(target, dry_run=False) if target else {"ok": False, "error": "未找到 Tonga-Bots"}
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res.get("ok") else 1
    if args.action == "uninstall":
        res = uninstall_patch(target) if target else {"ok": False, "error": "未找到 Tonga-Bots"}
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res.get("ok") else 1
    if args.action == "preset":
        if not target:
            print("未找到 Tonga-Bots 插件目录", file=sys.stderr)
            return 1
        schema = load_schema()
        pmap = {p["id"]: p["values"] for p in schema["presets"]}
        if args.preset not in pmap:
            print(f"未知预设: {args.preset}，可选: {', '.join(pmap.keys())}", file=sys.stderr)
            return 1
        res = write_settings(target, pmap[args.preset], args.preset)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res.get("ok") else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
