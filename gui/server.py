#!/usr/bin/env python3
"""
Local Web Console Server for BFV-Tonga-AI-Patch.
Pure Python stdlib (ThreadingHTTPServer), binds to 127.0.0.1 only.
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import socket
import sys
import threading
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

GUI_DIR = Path(__file__).resolve().parent
STATIC_DIR = GUI_DIR / "static"
PATCH_ROOT = GUI_DIR.parent
sys.path.insert(0, str(PATCH_ROOT / "scripts"))

import patcher  # noqa: E402


class AppState:
    def __init__(self, explicit_target: str | None = None) -> None:
        self.lock = threading.Lock()
        self.target: Path | None = patcher.detect_target(explicit_target)


def make_handler(state: AppState):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args) -> None:  # noqa: A002
            return

        def _send_json(self, payload: dict, status: int = 200) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _read_json(self) -> dict:
            length = int(self.headers.get("Content-Length", "0") or "0")
            raw = self.rfile.read(length) if length > 0 else b"{}"
            return json.loads(raw.decode("utf-8"))

        def _serve_static(self, rel_path: str) -> None:
            if not rel_path or rel_path == "/":
                rel_path = "index.html"
            rel_path = rel_path.lstrip("/")
            full = (STATIC_DIR / rel_path).resolve()
            if not str(full).startswith(str(STATIC_DIR.resolve())) or not full.is_file():
                self.send_error(HTTPStatus.NOT_FOUND)
                return
            mime, _ = mimetypes.guess_type(str(full))
            data = full.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", f"{mime or 'application/octet-stream'}; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            if parsed.path == "/api/bootstrap":
                with state.lock:
                    target = state.target
                    status = patcher.get_status(target)
                    settings = patcher.read_effective_settings(target)
                    schema = patcher.load_schema()
                    custom_presets = patcher.load_custom_presets()
                    logs = patcher.parse_tonga_logs()
                self._send_json(
                    {
                        "schema": schema,
                        "custom_presets": custom_presets,
                        "status": status,
                        "settings": settings,
                        "logs": logs,
                    }
                )
                return
            if parsed.path == "/api/logs":
                self._send_json(patcher.parse_tonga_logs())
                return
            self._serve_static(parsed.path)

        def do_POST(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            try:
                body = self._read_json()
            except Exception as exc:
                self._send_json({"ok": False, "error": f"无效请求数据: {exc}"}, status=400)
                return

            with state.lock:
                if parsed.path == "/api/target":
                    raw_path = str(body.get("target_dir", "")).strip()
                    cand = patcher.detect_target(raw_path)
                    state.target = cand
                    st = patcher.get_status(cand)
                    if st["found"] and cand:
                        patcher.save_target(cand)
                    self._send_json(
                        {
                            "ok": st["found"],
                            "status": st,
                            "settings": patcher.read_effective_settings(cand),
                        }
                    )
                    return

                if parsed.path == "/api/settings":
                    if not state.target:
                        self._send_json({"ok": False, "error": "尚未定位 Tonga-Bots 插件目录"}, status=400)
                        return
                    values = body.get("values") or {}
                    preset_id = body.get("preset")
                    res = patcher.write_settings(state.target, values, preset_id)
                    self._send_json(res, status=200 if res.get("ok") else 400)
                    return

                if parsed.path == "/api/presets":
                    name = str(body.get("name", ""))
                    subtitle = str(body.get("subtitle", ""))
                    values = body.get("values") or {}
                    res = patcher.save_custom_preset(name, values, subtitle)
                    self._send_json(res, status=200 if res.get("ok") else 400)
                    return

                if parsed.path == "/api/install":
                    if not state.target:
                        self._send_json({"ok": False, "error": "尚未定位 Tonga-Bots 插件目录"}, status=400)
                        return
                    res = patcher.install_patch(state.target, dry_run=False)
                    if res.get("ok"):
                        res["settings"] = patcher.read_effective_settings(state.target)
                    self._send_json(res, status=200 if res.get("ok") else 400)
                    return

                if parsed.path == "/api/uninstall":
                    if not state.target:
                        self._send_json({"ok": False, "error": "尚未定位 Tonga-Bots 插件目录"}, status=400)
                        return
                    res = patcher.uninstall_patch(state.target)
                    if res.get("ok"):
                        res["settings"] = patcher.read_effective_settings(state.target)
                    self._send_json(res, status=200 if res.get("ok") else 400)
                    return

            self._send_json({"ok": False, "error": "未知接口"}, status=404)

        def do_DELETE(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            if parsed.path == "/api/presets":
                qs = parse_qs(parsed.query)
                pid = (qs.get("id") or [""])[0]
                with state.lock:
                    res = patcher.delete_custom_preset(pid)
                self._send_json(res, status=200 if res.get("ok") else 404)
                return
            self._send_json({"ok": False, "error": "未知接口"}, status=404)

    return Handler


def find_free_port(start: int = 18865, attempts: int = 20) -> int:
    for port in range(start, start + attempts):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="BFV Tonga-Bots AI Patch Web Console")
    parser.add_argument("--port", type=int, default=18865)
    parser.add_argument("--target", default=None)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()

    port = find_free_port(args.port)
    if port == 0:
        print("无法找到可用的本地端口", file=sys.stderr)
        return 1

    state = AppState(args.target)
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(state))
    url = f"http://127.0.0.1:{port}/"
    print(f"Tonga-Bots 调校台已启动: {url}", flush=True)
    if not args.no_browser:
        threading.Timer(0.35, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
