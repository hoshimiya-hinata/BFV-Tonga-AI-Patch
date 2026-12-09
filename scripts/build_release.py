#!/usr/bin/env python3
"""
Build a standalone Windows x64 release ZIP bundling the official Python Embeddable runtime.
Gamers can unzip and double-click the .bat launchers without installing Python.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

PATCH_ROOT = Path(__file__).resolve().parent.parent
MANIFEST_PATH = PATCH_ROOT / "patches" / "manifest.json"
DIST_DIR = PATCH_ROOT / "dist"
CACHE_DIR = DIST_DIR / "cache"

DEFAULT_PY_VERSION = "3.13.9"
PY_EMBED_URL_TMPL = "https://www.python.org/ftp/python/{ver}/python-{ver}-embed-amd64.zip"

INCLUDE_FILES = [
    "README.md",
    "一键安装.bat",
    "一键卸载还原.bat",
    "校验状态.bat",
    "参数控制台.bat",
]

INCLUDE_DIRS = [
    "overlay",
    "patches",
    "schema",
    "scripts",
    "gui",
]

EXCLUDE_DIR_NAMES = {"__pycache__", ".git", "backups", "dist", "runtime", ".scratch"}
EXCLUDE_SUFFIXES = {".pyc", ".pyo", ".log"}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest().lower()


def download_embed_zip(py_version: str, proxy: str | None) -> Path:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    zip_name = f"python-{py_version}-embed-amd64.zip"
    cached = CACHE_DIR / zip_name
    if cached.exists() and cached.stat().st_size > 1_000_000:
        print(f"[cache] 使用已缓存的官方运行库: {cached}")
        return cached

    url = PY_EMBED_URL_TMPL.format(ver=py_version)
    print(f"[download] 正在下载官方 Python Embeddable: {url}")
    handlers = []
    if proxy:
        handlers.append(urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    opener = urllib.request.build_opener(*handlers)
    opener.addheaders = [("User-Agent", "BFV-Tonga-AI-Patch-Builder/1.0")]

    tmp_path = cached.with_suffix(".zip.part")
    with opener.open(url, timeout=60) as resp, tmp_path.open("wb") as out:
        shutil.copyfileobj(resp, out)
    tmp_path.replace(cached)
    print(f"[download] 下载完成 ({cached.stat().st_size / 1024 / 1024:.2f} MB)")
    return cached


def add_dir_to_zip(zf: zipfile.ZipFile, src_dir: Path, arc_prefix: str) -> int:
    count = 0
    for root, dirs, files in os.walk(src_dir):
        dirs[:] = [d for d in dirs if d not in EXCLUDE_DIR_NAMES]
        root_p = Path(root)
        for fname in sorted(files):
            fp = root_p / fname
            if fp.suffix.lower() in EXCLUDE_SUFFIXES:
                continue
            rel = fp.relative_to(PATCH_ROOT).as_posix()
            zf.write(fp, f"{arc_prefix}/{rel}")
            count += 1
    return count


def build_release(py_version: str, proxy: str | None, local_py_zip: str | None) -> Path:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    version = manifest["version"]
    pkg_name = f"BFV-Tonga-AI-Patch-v{version}-win-x64"
    DIST_DIR.mkdir(parents=True, exist_ok=True)
    out_zip = DIST_DIR / f"{pkg_name}.zip"

    embed_zip = Path(local_py_zip) if local_py_zip else download_embed_zip(py_version, proxy)
    if not embed_zip.is_file():
        raise FileNotFoundError(f"找不到 Python embeddable 压缩包: {embed_zip}")

    with tempfile.TemporaryDirectory() as td:
        runtime_dir = Path(td) / "runtime"
        runtime_dir.mkdir()
        with zipfile.ZipFile(embed_zip, "r") as ez:
            ez.extractall(runtime_dir)

        with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
            file_count = 0
            for rel in INCLUDE_FILES:
                fp = PATCH_ROOT / rel
                if fp.is_file():
                    zf.write(fp, f"{pkg_name}/{rel}")
                    file_count += 1
            for d in INCLUDE_DIRS:
                dp = PATCH_ROOT / d
                if dp.is_dir():
                    file_count += add_dir_to_zip(zf, dp, pkg_name)
            for root, _, files in os.walk(runtime_dir):
                root_p = Path(root)
                for fname in sorted(files):
                    fp = root_p / fname
                    rel = fp.relative_to(runtime_dir).as_posix()
                    zf.write(fp, f"{pkg_name}/runtime/{rel}")
                    file_count += 1

    digest = sha256_file(out_zip)
    sha_file = DIST_DIR / "SHA256SUMS.txt"
    sha_file.write_text(f"{digest}  {out_zip.name}\n", encoding="utf-8")
    print(f"[ok] 已生成独立发布包: {out_zip} ({out_zip.stat().st_size / 1024 / 1024:.2f} MB, {file_count} files)")
    print(f"[sha256] {digest}")
    return out_zip


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Build standalone Windows Release ZIP with embedded Python")
    parser.add_argument("--python-version", default=DEFAULT_PY_VERSION)
    parser.add_argument("--proxy", default=None, help="HTTP proxy, e.g. http://127.0.0.1:10808")
    parser.add_argument("--python-zip", default=None, help="Use an already-downloaded python-embed-amd64.zip")
    args = parser.parse_args()

    build_release(args.python_version, args.proxy, args.python_zip)
    return 0


if __name__ == "__main__":
    sys.exit(main())
