"""Local HTTP server, request handler, and bridge token/process helpers."""
import json
import os
import secrets
import socket
import subprocess
import threading
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

_CB = None


def bind(cb):
    global _CB
    _CB = cb


class Handler(BaseHTTPRequestHandler):
    server_version = "CharaBridge/1"
    token = ""
    port = 0

    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="application/json; charset=utf-8", extra=None):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False).encode("utf-8")
        elif isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy", "frame-ancestors 'none'")
        self.send_header("Referrer-Policy", "no-referrer")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _host_ok(self):
        return self.headers.get("Host", "") in ("127.0.0.1:%d" % self.port, "localhost:%d" % self.port)

    def _origin_ok(self):
        o = self.headers.get("Origin")
        return o is None or o in ("http://127.0.0.1:%d" % self.port, "http://localhost:%d" % self.port)

    def _token_ok(self, q=None):
        t = self.headers.get("X-Bridge-Token") or (q or {}).get("t", [""])[0]
        return secrets.compare_digest(t, self.token)

    def do_GET(self):
        if not self._host_ok():
            return self._send(403, {"error": "host"})
        u = urllib.parse.urlparse(self.path)
        q = urllib.parse.parse_qs(u.query)
        if u.path in ("/", "/index.html"):
            html = _CB.APP.read_text(encoding="utf-8")
            inject = "<script>window.BRIDGE=%s;</script>\n</head>" % json.dumps({"token": self.token, "port": self.port})
            return self._send(200, html.replace("</head>", inject, 1), "text/html; charset=utf-8")
        if u.path == "/api/ping":
            return self._send(200, {"app": "3d-chara-make-studio", "stamp": _CB.STAMP, "pid": os.getpid()})
        if u.path == "/api/state":
            if not self._token_ok():
                return self._send(403, {"error": "token"})
            conn = _CB.load_connection_state()
            return self._send(
                200,
                {
                    "agent_seen_sec": conn["agent_seen_sec"],
                    "connection": conn,
                    "credits": _CB.load_credits(),
                    "secrets": _CB.secrets_status(),
                    "skills": _CB.detect_skills(),
                    "kanzashi": _CB.detect_kanzashi(),
                    "project_updated_at": _CB.project_updated_at(),
                    "requests": [_CB.public(r) for r in _CB.all_reqs()[:15]],
                },
            )
        if u.path == "/api/project":
            if not self._token_ok():
                return self._send(403, {"error": "token"})
            return self._send(200, _CB.load_project())
        if u.path == "/api/models":
            if not self._token_ok(q):
                return self._send(403, {"error": "token"})
            return self._send(200, _CB.list_workspace_models())
        if u.path == "/api/motions":
            if not self._token_ok(q):
                return self._send(403, {"error": "token"})
            return self._send(200, _CB.list_motions())
        if u.path == "/api/motion":
            if not self._token_ok(q):
                return self._send(403, {"error": "token"})
            code, payload = _CB.load_motion_by_id(q.get("id", [""])[0])
            return self._send(code, payload)
        if u.path == "/api/workspace_file":
            if not self._token_ok(q):
                return self._send(403, {"error": "token"})
            try:
                rel = q.get("rel", [""])[0]
                if not rel:
                    raise ValueError
                ws = _CB.workspace_root().resolve()
                app_root = _CB.ROOT.resolve()
                data_root = _CB.DATA.resolve()
                p = (ws / rel).resolve()
                ws_inside_app = ws == app_root or app_root in ws.parents
                ws_inside_data = ws == data_root or data_root in ws.parents
                if (
                    ws not in p.parents
                    or (not ws_inside_app and (p == app_root or app_root in p.parents))
                    or (not ws_inside_data and (p == data_root or data_root in p.parents))
                    or not p.is_file()
                    or p.suffix.lower() not in _CB.SHOW_EXT
                ):
                    raise ValueError
            except Exception:  # noqa: BLE001
                return self._send(404, {"error": "not found"})
            return self._send(200, p.read_bytes(), _CB.SHOW_EXT[p.suffix.lower()])
        if u.path in ("/api/file", "/api/ref"):
            if not self._token_ok(q):
                return self._send(403, {"error": "token"})
            try:
                base = _CB.REFS.resolve() if u.path == "/api/ref" else (_CB.req_dir(q.get("id", [""])[0]) / "results").resolve()
                p = (base / Path(q.get("name", [""])[0]).name).resolve()
                if p.parent != base or not p.is_file() or p.suffix.lower() not in _CB.SHOW_EXT:
                    raise ValueError
            except Exception:  # noqa: BLE001
                return self._send(404, {"error": "not found"})
            return self._send(200, p.read_bytes(), _CB.SHOW_EXT[p.suffix.lower()])
        return self._send(404, {"error": "not found"})

    def do_POST(self):
        if not (self._host_ok() and self._origin_ok()):
            return self._send(403, {"error": "host"})
        if not self._token_ok():
            return self._send(403, {"error": "token"})
        n = int(self.headers.get("Content-Length") or 0)
        if n <= 0 or n > _CB.MAX_BODY:
            return self._send(413, {"error": "size"})
        try:
            body = json.loads(self.rfile.read(n).decode("utf-8"))
        except Exception:  # noqa: BLE001
            return self._send(400, {"error": "json"})
        if self.path == "/api/request":
            req = _CB.create_request(body)
            _CB.log("request:", req["id"], "step=%s" % req["step"], req["type"])
            return self._send(200, {"id": req["id"]})
        if self.path in _CB.POST_API:
            try:
                return self._send(200, _CB.POST_API[self.path](body))
            except Exception as e:  # noqa: BLE001
                return self._send(400, {"error": str(e)})
        if self.path == "/api/cancel":
            try:
                req = _CB.load_req(body.get("id"))
            except ValueError:
                return self._send(404, {"error": "not found"})
            if req["status"] in ("pending", "working", "waiting_user"):
                req["status"] = "cancelled"
                _CB.add_message(req, "アプリから取り消しました")
                _CB.save_req(req)
            return self._send(200, {"ok": True})
        if self.path == "/api/retry":
            try:
                req = _CB.load_req(body.get("id"))
            except ValueError:
                return self._send(404, {"error": "not found"})
            if req["status"] not in ("error", "cancelled"):
                return self._send(400, {"error": "再実行できる状態ではありません"})
            req["status"] = "pending"
            req.pop("limit_noted", None)
            _CB.add_message(req, "アプリから再実行しました")
            _CB.save_req(req)
            _CB.log("retry:", req["id"])
            return self._send(200, {"ok": True, "id": req["id"], "status": "pending"})
        if self.path == "/api/resume":
            try:
                req = _CB.load_req(body.get("id"))
            except ValueError:
                return self._send(404, {"error": "not found"})
            if req["status"] != "waiting_user":
                return self._send(400, {"error": "確認待ち状態ではありません"})
            req["status"] = "working"
            _CB.add_message(req, "アプリから実行中へ戻しました")
            _CB.save_req(req)
            _CB.touch_seen()
            _CB.log("resume:", req["id"])
            return self._send(200, {"ok": True, "id": req["id"], "status": "working"})
        return self._send(404, {"error": "not found"})


def ping(port):
    op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with op.open("http://127.0.0.1:%d/api/ping" % port, timeout=3) as r:
            d = json.loads(r.read().decode("utf-8"))
            return d if d.get("app") == "3d-chara-make-studio" else {}
    except urllib.error.HTTPError:
        return {}
    except Exception:  # noqa: BLE001
        return None


def port_owner(port):
    if os.name != "nt":
        return []
    ps = (
        "Get-NetTCPConnection -LocalPort %d -State Listen -ErrorAction SilentlyContinue | ForEach-Object { "
        "$p = Get-CimInstance Win32_Process -Filter \"ProcessId=$($_.OwningProcess)\"; "
        "[Console]::Out.WriteLine(\"$($_.OwningProcess)`t$($p.CommandLine)\") }"
    ) % port
    try:
        out = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps],
            capture_output=True,
            timeout=20,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ).stdout.decode("utf-8", "replace")
        rows = []
        for ln in out.splitlines():
            pid, _, cmd = ln.partition("\t")
            if pid.strip().isdigit() and int(pid) != os.getpid():
                rows.append((int(pid), cmd))
        return rows
    except Exception:  # noqa: BLE001
        return []


def replace_old(port):
    info = ping(port)
    if info is None or info.get("stamp") == _CB.STAMP:
        return False
    done = False
    for pid, cmd in port_owner(port):
        if "chara_bridge" not in cmd:
            continue
        _CB.log("古い版のブリッジ（プロセス %d）を止めて入れ替えます。" % pid)
        subprocess.run(
            ["taskkill", "/PID", str(pid), "/F"],
            capture_output=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        done = True
    return done


class OneOwnerServer(ThreadingHTTPServer):
    allow_reuse_address = False

    def server_bind(self):
        if os.name == "nt":
            self.socket.setsockopt(socket.SOL_SOCKET, getattr(socket, "SO_EXCLUSIVEADDRUSE", -5), 1)
        super().server_bind()


def load_or_create_token():
    try:
        t = _CB.TOKEN_FILE.read_text(encoding="utf-8").strip()
        if len(t) >= 16:
            return t
    except Exception:  # noqa: BLE001
        pass
    t = secrets.token_urlsafe(24)
    try:
        _CB.TOKEN_FILE.parent.mkdir(parents=True, exist_ok=True)
        _CB.TOKEN_FILE.write_text(t, encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass
    return t


def start_http(port, quiet=False):
    Handler.token = load_or_create_token()
    Handler.port = port
    try:
        srv = OneOwnerServer(("127.0.0.1", port), Handler)
    except OSError:
        return None
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    if not quiet:
        _CB.log("app: http://127.0.0.1:%d/" % port)
    return srv
