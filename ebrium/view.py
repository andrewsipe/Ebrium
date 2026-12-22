"""`ebrium view`: a page on this computer that draws the metrics in dropped fonts over the planned ones."""

from __future__ import annotations

import contextlib
import copy
import io
import json
import tempfile
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

import FontCore.core_console_styles as cs
from FontCore.core_console_styles import get_console

from .application import USE_TYPO_METRICS, planned_values
from .config import MetricsConfig
from .font_io import _read_ttfont
from .measurements import measure_fonts
from .models import FontMeasures
from .one_box import plan_one_box
from .ornaments import is_ornament_font
from .planning import build_plans

PORT = 8790
MAX_BYTES = 100_000_000
PAGE = Path(__file__).with_name("view.html")


class Fonts:
    """The fonts dropped so far. Only the measurements stay; each dropped copy is deleted once it is read."""

    def __init__(self) -> None:
        self.items: list[dict[str, Any]] = []
        self.next_id = 0

    def add(self, name: str, data: bytes) -> int | None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / Path(name.replace("\\", "/")).name
            path.write_bytes(data)
            with contextlib.redirect_stdout(io.StringIO()):
                measures = measure_fonts([str(path)])
            if not measures:
                return None
            font = _read_ttfont(str(path))
            try:
                if "OS/2" not in font or "hhea" not in font:
                    return None
                os2, hhea = font["OS/2"], font["hhea"]
                style = font["name"].getBestSubFamilyName() if "name" in font else None
                variable = "fvar" in font
                fm = measures[0]
                fm.is_ornament = is_ornament_font(font, fm.family_name, style or "", path.stem)
            finally:
                font.close()
        self.next_id += 1
        self.items.append({
            "id": self.next_id, "file": path.name, "style": style or path.stem, "variable": variable,
            "fm": fm, "os2": os2, "hhea": hhea,
        })
        return self.next_id

    def families(self) -> list[dict[str, Any]]:
        groups: dict[str, list[dict[str, Any]]] = {}
        for item in self.items:
            groups.setdefault(item["fm"].family_name, []).append(item)
        return [{"name": name, "fonts": _family(name, groups[name])} for name in sorted(groups, key=str.casefold)]


def _family(name: str, items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    config = MetricsConfig()
    items = sorted(items, key=lambda i: (i["fm"].is_ornament, i["os2"].usWidthClass, i["os2"].usWeightClass, i["os2"].fsSelection & 1, i["file"]))
    # Planning marks the measurements it is given, so each plan gets its own copies.
    today: list[FontMeasures] = [copy.copy(i["fm"]) for i in items]
    one: list[FontMeasures] = [copy.copy(i["fm"]) for i in items]
    with contextlib.redirect_stdout(io.StringIO()):
        build_plans({name: today}, config, emit_review_report=False)
    plan_one_box(one, config)

    fonts = []
    for item, a, b in zip(items, today, one):
        fm, os2, hhea = item["fm"], item["os2"], item["hhea"]
        now, by_today = planned_values(a, os2, hhea)
        by_one = planned_values(b, os2, hhea)[1]
        fonts.append({
            "id": item["id"], "file": item["file"], "style": item["style"], "variable": item["variable"], "upm": fm.upm,
            "fixed": fm.line_box_moves, "ornament": fm.is_ornament,
            "marks": {
                "cap": fm.cap_optical or fm.cap_height, "x": fm.x_height,
                "up": fm.ascender_max, "down": fm.descender_min, "top": fm.max_y, "bottom": fm.min_y,
            },
            "boxes": {"now": _boxes(now), "one": _boxes(by_one), "today": _boxes(by_today)},
        })
    return fonts


def _boxes(v: dict[str, int]) -> dict[str, list[int]]:
    """Above the baseline, below it and the gap, as Mac and Windows apps read them."""
    mac = [v["hhea.ascent"], v["hhea.descent"], v["hhea.lineGap"]]
    if v["fsSelection"] & USE_TYPO_METRICS:
        windows = [v["sTypoAscender"], v["sTypoDescender"], v["sTypoLineGap"]]
    else:
        # Without Use Typo Metrics, Windows takes the clipping box and adds what is left of the hhea gap.
        win = v["usWinAscent"] + v["usWinDescent"]
        windows = [v["usWinAscent"], -v["usWinDescent"], max(0, mac[2] - (win - (mac[0] - mac[1])))]
    return {"mac": mac, "windows": windows, "clip": [v["usWinAscent"], -v["usWinDescent"]]}


def make_server(port: int) -> ThreadingHTTPServer:
    fonts, lock = Fonts(), threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        def _send(self, status: int, body: bytes, kind: str = "application/json") -> None:
            self.send_response(status)
            self.send_header("Content-Type", f"{kind}; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _ours(self) -> bool:
            """Only this page may talk to the server, not another site open in the same browser."""
            host = self.headers.get("Host", "")
            here = {f"{name}:{self.server.server_address[1]}" for name in ("127.0.0.1", "localhost")}
            origin = self.headers.get("Origin")
            if host in here and origin in (None, f"http://{host}"):
                return True
            self.close_connection = True
            self._send(403, b"{}")
            return False

        def do_GET(self) -> None:
            if not self._ours():
                return
            if self.path == "/":
                self._send(200, PAGE.read_bytes(), "text/html")
            elif self.path == "/families":
                with lock:
                    self._send(200, json.dumps(fonts.families()).encode())
            else:
                self._send(404, b"{}")

        def do_POST(self) -> None:
            if not self._ours():
                return
            url = urlsplit(self.path)
            size = int(self.headers.get("Content-Length") or 0)
            if size > MAX_BYTES:
                self.close_connection = True
                self._send(413, b"{}")
                return
            data = self.rfile.read(size)
            with lock:
                if url.path == "/clear":
                    fonts.items.clear()
                    self._send(200, b"{}")
                elif url.path == "/font":
                    try:
                        added = fonts.add(parse_qs(url.query).get("name", [""])[0] or "font", data)
                    except Exception:  # a damaged font can fail anywhere in fontTools; the page says so
                        added = None
                    self._send(422 if added is None else 200, json.dumps({"id": added}).encode())
                else:
                    self._send(404, b"{}")

        def log_message(self, *_args: Any) -> None:
            pass

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def run() -> None:
    try:
        server = make_server(PORT)
    except OSError:  # already in use, perhaps by another ebrium view
        server = make_server(0)
    url = f"http://127.0.0.1:{server.server_address[1]}/"
    cs.StatusIndicator("info").add_message(f"Drop fonts on {url}").add_item(
        "Fonts stay on this computer, and your files are not changed. Press Ctrl-C to stop."
    ).emit(get_console())
    webbrowser.open(url)
    with server, contextlib.suppress(KeyboardInterrupt):
        server.serve_forever()
