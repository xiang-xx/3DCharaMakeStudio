"""3D Chara Make Studio <-> agent bridge / 3Dキャラメイクスタジオ連携ブリッジ
(Python standard library only / 追加インストールなし)

  python chara_bridge.py serve [--port 8766] [--open]
      Serve the app at http://127.0.0.1:8766/ (this PC only). Requests are stored in data/requests/.
  python chara_bridge.py mcp [--port 8766]
      MCP server (stdio) for agents.
  python chara_bridge.py wait [--timeout sec]
      Wait until a request arrives, print it and exit.
  python chara_bridge.py tool <name> <JSON | @file>
      Call an MCP tool without MCP.
  python chara_bridge.py infheart <tool> [JSON | @file]
      Call a tool of the InfHeartOS MCP server inside Blender (local).

Listens on 127.0.0.1 only.
"""
import base64
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import webbrowser
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import bridge_http as _http  # noqa: E402
import bridge_infheart as _infheart  # noqa: E402
import bridge_policies as _policies  # noqa: E402
import bridge_workspace as _workspace  # noqa: E402

ROOT = HERE.parent
APP = ROOT / "3DCharaMakeStudio.html"
GUIDE_JA = ROOT / "docs" / "AGENT_GUIDE.ja.md"
DEFAULT_PORT = 8766

DATA = ROOT / "data"
REQS = DATA / "requests"
REFS = DATA / "library" / "refs"
SEEN = DATA / "agent_seen.json"
CREDITS = DATA / "credits.json"
SETTINGS = DATA / "settings.json"
SECRETS = DATA / "secrets.json"
PROJECT = DATA / "project.json"
HEALTH = DATA / "health.json"
TOKEN_FILE = DATA / ".bridge_token"
WAIT_HB = DATA / "wait_heartbeat.json"
IH_CONN = Path(tempfile.gettempdir()) / "3d_chara_make_studio" / "infheart_conn.json"
IH_START = Path(__file__).with_name("infheart_start.py")
_IH_LOCK = threading.Lock()


def _default_ih_state():
    return {
        "started": 0.0,
        "session_id": None,
        "endpoint": None,
        "token": None,
        "cache": None,
        "cache_at": 0.0,
        "last_ok_at": 0.0,
        "last_ok_out": None,
        "fail_count": 0,
        "last_error": "",
    }


IH = _default_ih_state()
PROVIDER_RE = re.compile(r"^[a-z0-9_]{1,64}$")
DEFAULT_SECRET_PROVIDERS = ("openai_gpt_image_26",)

MAX_BODY = 60 * 1024 * 1024
IMG_EXT = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".gif": "image/gif"}
VID_EXT = {".mp4": "video/mp4", ".webm": "video/webm"}
MODEL_EXT = {".glb": "model/gltf-binary", ".vrm": "model/gltf-binary"}
SHOW_EXT = {**IMG_EXT, **VID_EXT, **MODEL_EXT}
ASSET_EXT = (".blend", ".glb", ".gltf", ".fbx", ".obj", ".vrm", ".usd", ".usdz", ".stl")
DATA_URL = re.compile(r"^data:image/(png|jpeg|webp);base64,")
ID_RE = re.compile(r"^[0-9]{8}-[0-9]{6}-[0-9a-f]{4}$")
STAMP = str(int(Path(__file__).stat().st_mtime))

PICK_CODE = (
    "import sys, tkinter as tk\n"
    "from tkinter import filedialog\n"
    "sys.stdout.reconfigure(encoding='utf-8')\n"
    "r = tk.Tk(); r.withdraw(); r.attributes('-topmost', True)\n"
    "print(filedialog.askdirectory(title='モデル・素材フォルダを選択', mustexist=True) or '')\n"
)

# Re-export constants & functions from split modules for 100% backward compatibility.
DIAG_KEYS = _policies.DIAG_KEYS
STEP_CHECK_COUNTS = _policies.STEP_CHECK_COUNTS
INSTRUCTIONS = _policies.INSTRUCTIONS

WORKSPACE_FOLDERS = _workspace.WORKSPACE_FOLDERS
MOTION_ID_RE = _workspace.MOTION_ID_RE
workspace_root = _workspace.workspace_root
init_workspace_folders = _workspace.init_workspace_folders
sync_workspace_refs = _workspace.sync_workspace_refs
list_workspace_models = _workspace.list_workspace_models
find_motion_dir = _workspace.find_motion_dir
list_motions = _workspace.list_motions
load_motion_by_id = _workspace.load_motion_by_id

find_blender = _infheart.find_blender
infheart_addon = _infheart.infheart_addon
_read_ih_conn = _infheart._read_ih_conn
_parse_mcp_response = _infheart._parse_mcp_response
infheart_call = _infheart.infheart_call
_classify_ih_error = _infheart._classify_ih_error
infheart_status = _infheart.infheart_status
infheart_start = _infheart.infheart_start
run_infheart = _infheart.run_infheart

Handler = _http.Handler
OneOwnerServer = _http.OneOwnerServer
ping = _http.ping
port_owner = _http.port_owner
replace_old = _http.replace_old
load_or_create_token = _http.load_or_create_token
start_http = _http.start_http


def log(*a):
    print("[chara-bridge]", *a, file=sys.stderr, flush=True)


def _settings():
    try:
        return json.loads(SETTINGS.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}


def detect_skills():
    """隣接する 3DCharaMakeSkills-Lida のスキル一式を自動検出する（読むだけ）"""
    cands = []
    if _settings().get("skills_dir"):
        cands.append(Path(_settings()["skills_dir"]))
    cands.append(ROOT.parent / "3DCharaMakeSkills-Lida" / "skills" / "lida-avatar-workflow")
    cands.append(ROOT / "skills" / "lida-avatar-workflow")
    for p in cands:
        skill_md = p / "SKILL.md"
        if skill_md.is_file():
            scripts_dir = p / "scripts"
            tools = sorted(f.name for f in scripts_dir.glob("lida_*.py")) if scripts_dir.is_dir() else []
            mref = p / "assets" / "model-reference"
            refs = sorted(f.name for f in mref.glob("*/*") if f.suffix.lower() in (".vrm", ".blend")) if mref.is_dir() else []
            return {
                "found": True,
                "path": str(p.resolve()),
                "skill_md": str(skill_md.resolve()),
                "tools": tools,
                "has_reference_vrm": any(n.lower().endswith(".vrm") for n in refs),
                "reference_models": refs,
                "bundled": p.resolve() == (ROOT / "skills" / "lida-avatar-workflow").resolve(),
            }
    return {"found": False, "path": None, "skill_md": None, "tools": [], "has_reference_vrm": False}


def detect_kanzashi():
    """同梱（または設定）の Kanzashi アドオン ZIP とスクリプトを探す（読むだけ）"""
    cands = []
    if _settings().get("kanzashi_dir"):
        cands.append(Path(_settings()["kanzashi_dir"]))
    cands.append(ROOT / "addons" / "kanzashi")
    for p in cands:
        zips = sorted(p.glob("Kanzashi-addon-*.zip")) if p.is_dir() else []
        scripts = p / "scripts"
        if zips or (scripts / "kanzashi_run.py").is_file():
            addon = zips[-1] if zips else None
            ver = addon.stem.rsplit("-", 1)[-1] if addon else None
            return {
                "found": True,
                "path": str(p.resolve()),
                "version": ver,
                "addon_zip": str(addon.resolve()) if addon else None,
                "scripts": str(scripts.resolve()) if scripts.is_dir() else None,
                "bundled": p.resolve() == (ROOT / "addons" / "kanzashi").resolve(),
            }
    return {"found": False, "path": None, "version": None, "addon_zip": None, "scripts": None, "bundled": False}


# ---------------------------------------------------------------- 依頼の保存
def write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def req_dir(rid):
    if not ID_RE.match(rid or ""):
        raise ValueError("依頼の ID が正しくありません: %r" % rid)
    return REQS / rid


def load_req(rid):
    p = req_dir(rid) / "request.json"
    if not p.is_file():
        raise ValueError("その ID の依頼はありません: %s" % rid)
    return json.loads(p.read_text(encoding="utf-8"))


def save_req(req):
    req["updated"] = time.time()
    write_json(req_dir(req["id"]) / "request.json", req)


def all_reqs():
    out = []
    if REQS.is_dir():
        for d in REQS.iterdir():
            p = d / "request.json"
            if ID_RE.match(d.name) and p.is_file():
                try:
                    out.append(json.loads(p.read_text(encoding="utf-8")))
                except Exception:  # noqa: BLE001
                    pass
    return sorted(out, key=lambda r: r["id"], reverse=True)


def add_message(req, text):
    req.setdefault("messages", []).append({"t": time.time(), "text": str(text)[:2000]})


def _clean_design_config(raw):
    if not isinstance(raw, dict):
        return {}
    out = {}
    for k, v in raw.items():
        ks = str(k)[:64]
        low = ks.lower()
        if any(w in low for w in ("api_key", "apikey", "secret", "token", "password")):
            continue
        if isinstance(v, (str, int, float, bool)) or v is None:
            out[ks] = v[:1000] if isinstance(v, str) else v
    return out


def _opt_float(val):
    if val is None or val == "":
        return None
    try:
        return max(0.0, float(val))
    except (TypeError, ValueError):
        return None


def create_request(body):
    rid = time.strftime("%Y%m%d-%H%M%S-") + secrets.token_hex(2)
    d = req_dir(rid)
    d.mkdir(parents=True, exist_ok=True)
    req = {
        "id": rid,
        "lang": "en" if body.get("lang") == "en" else "ja",
        "step": int(body.get("step") or 1),
        "type": str(body.get("type", "step"))[:40],
        "title": str(body.get("title", ""))[:100],
        "character_name": str(body.get("character_name", ""))[:80],
        "text": str(body.get("text", ""))[:8000],
        "prompt": str(body.get("prompt", ""))[:4000],
        "status": "pending",
        "created": time.time(),
        "messages": [],
        "results": [],
        "files": {},
        "tripo": body.get("tripo") if isinstance(body.get("tripo"), dict) else {},
        "design_config": _clean_design_config(body.get("design_config")),
    }
    req["credit_limit"] = _opt_float(body.get("credit_limit"))
    req["credit_limit_infheart"] = _opt_float(body.get("credit_limit_infheart"))
    req["credit_limit_mcp"] = _opt_float(body.get("credit_limit_mcp"))
    req["estimated_mcp_credits"] = _opt_float(body.get("estimated_mcp_credits"))

    plan = body.get("plan")
    if isinstance(plan, dict):
        write_json(d / "plan.json", plan)
        req["files"]["plan"] = str(d / "plan.json")

    lib = body.get("library")
    if isinstance(lib, dict):
        req["library"] = {
            "references": [
                {k: str(r.get(k, ""))[:400] for k in ("role", "part", "label", "path")}
                for r in (lib.get("references") or [])[:60]
                if isinstance(r, dict)
            ],
            "model_folders": [
                {
                    "label": str(s.get("label", ""))[:200],
                    "path": str(s.get("path", ""))[:400],
                    "files": s.get("files") if isinstance(s.get("files"), dict) else None,
                }
                for s in (lib.get("model_folders") or [])[:30]
                if isinstance(s, dict)
            ],
        }

    save_req(req)
    return req


def safe_name(name, ext):
    stem = re.sub(r"[^\w\-ぁ-んァ-ヶ一-龠ー]+", "_", Path(str(name)).stem)[:40] or "image"
    return "%s_%s_%s%s" % (time.strftime("%Y%m%d-%H%M%S"), secrets.token_hex(2), stem, ext)


def upload_ref(body):
    data = str(body.get("data", ""))
    m = DATA_URL.match(data)
    if not m:
        raise ValueError("png / jpg / webp の画像だけ登録できます")
    name = safe_name(body.get("name", ""), {"png": ".png", "jpeg": ".jpg", "webp": ".webp"}[m.group(1)])
    REFS.mkdir(parents=True, exist_ok=True)
    (REFS / name).write_bytes(base64.b64decode(data.split(",", 1)[1]))
    return {"name": name, "path": str(REFS / name)}


def keep_result(body):
    base = (req_dir(body.get("id")) / "results").resolve()
    src = (base / Path(str(body.get("name", ""))).name).resolve()
    if src.parent != base or not src.is_file() or src.suffix.lower() not in IMG_EXT:
        raise ValueError("その結果はありません")
    name = "%s_%s" % (body.get("id"), src.name)
    REFS.mkdir(parents=True, exist_ok=True)
    if not (REFS / name).is_file():
        shutil.copyfile(src, REFS / name)
    return {"name": name, "path": str(REFS / name)}


def scan_path(body):
    """登録するパスがあるかと、中のファイルの数（種類ごと）。中身は読まない"""
    p = Path(str(body.get("path", "")))
    exts = tuple(IMG_EXT) if body.get("kind") == "ref" else ASSET_EXT
    if not p.exists():
        return {"exists": False}
    if p.is_file():
        return {"exists": True, "is_dir": False, "counts": {p.suffix.lower(): 1}}
    counts, seen = {}, 0
    for _, _, files in os.walk(p):
        for f in files:
            e = os.path.splitext(f)[1].lower()
            if e in exts:
                counts[e] = counts.get(e, 0) + 1
            seen += 1
        if seen > 20000:
            break
    return {"exists": True, "is_dir": True, "counts": counts}


def pick_folder(_body=None):
    r = subprocess.run([sys.executable, "-c", PICK_CODE], capture_output=True, timeout=600)
    return {"path": r.stdout.decode("utf-8", "replace").strip()}


# ---------------------------------------------------------------- ローカル API キー管理（Git 除外）
def _load_secrets():
    try:
        d = json.loads(SECRETS.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def _mask_secret(val):
    s = str(val or "").strip()
    if not s:
        return ""
    return "****" + s[-4:] if len(s) > 4 else "****"


def secrets_status():
    raw = _load_secrets()
    out = {}
    for prov in DEFAULT_SECRET_PROVIDERS:
        v = str(raw.get(prov) or "").strip()
        out[prov] = {"configured": bool(v), "masked": _mask_secret(v) if v else ""}
    for prov, val in raw.items():
        if not PROVIDER_RE.match(str(prov)):
            continue
        v = str(val or "").strip()
        if v:
            out[prov] = {"configured": True, "masked": _mask_secret(v)}
    return out


def save_secret(body):
    provider = str(body.get("provider") or "").strip()
    if not PROVIDER_RE.match(provider):
        raise ValueError("プロバイダ名が正しくありません（英小文字・数字・_ のみ）")
    api_key = str(body.get("api_key") or "").strip()
    data = _load_secrets()
    if api_key:
        data[provider] = api_key[:512]
    else:
        data.pop(provider, None)
    write_json(SECRETS, data)
    return secrets_status()


def _strip_secret_keys(obj):
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            low = str(k).lower()
            if any(w in low for w in ("api_key", "apikey", "secret", "token", "password")):
                continue
            out[k] = _strip_secret_keys(v)
        return out
    if isinstance(obj, list):
        return [_strip_secret_keys(x) for x in obj]
    return obj


def load_project():
    if not PROJECT.is_file():
        return {"exists": False, "state": None}
    try:
        st = json.loads(PROJECT.read_text(encoding="utf-8"))
        if not isinstance(st, dict):
            return {"exists": False, "state": None}
        return {"exists": True, "state": st}
    except Exception:  # noqa: BLE001
        return {"exists": False, "state": None}


def save_project(body):
    state = body.get("state")
    if not isinstance(state, dict):
        raise ValueError("state はオブジェクトで指定してください")
    clean = _strip_secret_keys(state)
    now = time.time()
    clean["updated_at"] = now
    write_json(PROJECT, clean)
    return {"ok": True, "saved_at": now}


# ---------------------------------------------------------------- 接続ヘルス・TripoMCP 設定検出
def _load_health():
    try:
        d = json.loads(HEALTH.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def detect_tripo_mcp_config():
    """標準 MCP 設定ファイルを読むだけで確認し、tripo サーバー設定の有無と検出元種別名のみ返す（パス・シークレット非返却）"""
    home = Path.home()
    cands = [
        ("antigravity", home / ".gemini" / "antigravity" / "mcp_config.json", "json"),
        ("claude", home / ".claude.json", "json"),
        ("claude", home / ".claude" / "settings.json", "json"),
        ("codex", home / ".codex" / "config.toml", "toml"),
    ]
    sources = []
    for src_name, path, kind in cands:
        if src_name in sources:
            continue
        try:
            if not path.is_file():
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            found = False
            if kind == "json":
                obj = json.loads(text)
                if isinstance(obj, dict):
                    servers = obj.get("mcpServers")
                    if not isinstance(servers, dict):
                        servers = obj.get("servers") if isinstance(obj.get("servers"), dict) else {}
                    found = any("tripo" in str(k).lower() for k in servers.keys())
            else:
                found = bool(re.search(r"^\s*\[mcp_servers\.[^\]]*tripo[^\]]*\]", text, re.IGNORECASE | re.MULTILINE))
            if found:
                sources.append(src_name)
        except Exception:  # noqa: BLE001
            pass
    return {"detected": bool(sources), "sources": sources}


def _agent_seen_sec():
    try:
        return round(time.time() - json.loads(SEEN.read_text(encoding="utf-8"))["t"])
    except Exception:  # noqa: BLE001
        return None


def _tripo_check_needed():
    h = _load_health()
    st = str(h.get("tripo_state") or "unknown")
    checked = float(h.get("checked_at") or 0)
    requested = float(h.get("check_requested_at") or 0)
    return st != "ready" or requested > checked


def _detect_codex_env():
    """Codex 実行環境かどうかを環境変数名の有無だけで判定する（値は絶対に返さない）"""
    for k in os.environ:
        ku = k.upper()
        if ku.startswith("CODEX") or ku == "OPENAI_CODEX":
            return True
    return False


def _touch_wait_hb():
    try:
        write_json(WAIT_HB, {"t": time.time(), "pid": os.getpid(), "is_codex": _detect_codex_env()})
    except Exception:  # noqa: BLE001
        pass


def _clear_wait_hb():
    try:
        if WAIT_HB.is_file():
            hb = json.loads(WAIT_HB.read_text(encoding="utf-8"))
            if not isinstance(hb, dict) or hb.get("pid") in (None, os.getpid()):
                WAIT_HB.unlink()
    except Exception:  # noqa: BLE001
        try:
            WAIT_HB.unlink()
        except OSError:
            pass


def _read_wait_hb():
    try:
        hb = json.loads(WAIT_HB.read_text(encoding="utf-8"))
        if isinstance(hb, dict) and (time.time() - float(hb.get("t", 0))) < 12:
            return hb
    except Exception:  # noqa: BLE001
        pass
    return None


def _wait_active():
    return _read_wait_hb() is not None


def _wait_hb_is_codex():
    hb = _read_wait_hb()
    return bool(hb and hb.get("is_codex"))


def load_connection_state():
    seen = _agent_seen_sec()
    hb = _read_wait_hb()
    wait_active = hb is not None
    has_working = any(r.get("status") in ("working", "waiting_user") for r in all_reqs())
    agent_state = "working" if has_working else "listening" if wait_active else "stopped"
    h = _load_health()
    ih = infheart_status()
    st = str(h.get("tripo_state") or "unknown")
    if st not in ("ready", "error", "unknown"):
        st = "unknown"
    note = str(h.get("tripo_note") or "")
    if ih.get("state") == "ready":
        st = "ready"
        if not note:
            note = "InfHeartOS 接続済"
    agent_name = str(h.get("agent_name") or "")
    is_codex = bool("codex" in agent_name.lower() or h.get("is_codex") or (hb and hb.get("is_codex")))
    return {
        "agent_seen_sec": seen,
        "wait_active": wait_active,
        "agent_connected": bool(wait_active or has_working),
        "agent_working": has_working,
        "agent_state": agent_state,
        "is_codex": is_codex,
        "tripo_config": detect_tripo_mcp_config(),
        "tripo_state": st,
        "tripo_note": note,
        "infheart": ih,
        "agent_name": agent_name,
        "checked_at": h.get("checked_at"),
        "check_requested_at": h.get("check_requested_at"),
    }


def request_connection_check(_body=None):
    h = _load_health()
    h["check_requested_at"] = time.time()
    write_json(HEALTH, h)
    return load_connection_state()


def set_mcp_balance(body):
    try:
        c = json.loads(CREDITS.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        c = {"rates": {}}
    val = body.get("balance")
    if val is None or (isinstance(val, str) and not val.strip()):
        c.pop("mcp_balance", None)
        c.pop("mcp_t", None)
    else:
        try:
            c["mcp_balance"] = max(0.0, float(val))
        except (TypeError, ValueError):
            raise ValueError("残高は数値で指定してください")
        c["mcp_t"] = time.time()
    write_json(CREDITS, c)
    return load_credits()


POST_API = {
    "/api/upload_ref": upload_ref,
    "/api/keep_result": keep_result,
    "/api/sync_refs": sync_workspace_refs,
    "/api/scan": scan_path,
    "/api/pick_folder": pick_folder,
    "/api/secrets": save_secret,
    "/api/project": save_project,
    "/api/check_connection": request_connection_check,
    "/api/infheart": infheart_status,
    "/api/infheart_start": infheart_start,
    "/api/init_folders": init_workspace_folders,
    "/api/mcp_balance": set_mcp_balance,
}


def project_updated_at():
    if not PROJECT.is_file():
        return None
    try:
        st = json.loads(PROJECT.read_text(encoding="utf-8"))
        if isinstance(st, dict) and isinstance(st.get("updated_at"), (int, float)):
            return float(st["updated_at"])
    except Exception:  # noqa: BLE001
        pass
    try:
        return PROJECT.stat().st_mtime
    except OSError:
        return None


def _apply_project_progress(step=None, checked_indices=None, check_all=False, diag_updates=None, expected_len=None):
    loaded = load_project()
    st = dict(loaded["state"]) if loaded.get("exists") and isinstance(loaded.get("state"), dict) else {}
    if step is not None and (checked_indices is not None or check_all):
        s_int = int(step)
        if not (1 <= s_int <= 10):
            raise ValueError("step は 1〜10 で指定してください")
        checks = st.get("checks") if isinstance(st.get("checks"), dict) else {}
        key = str(s_int)
        cur = list(checks.get(key)) if isinstance(checks.get(key), list) else []
        idxs = [
            int(i)
            for i in (checked_indices or [])
            if isinstance(i, (int, float)) and not isinstance(i, bool) and 0 <= int(i) < 32
        ]
        if check_all:
            fallback = (
                int(expected_len)
                if isinstance(expected_len, int) and not isinstance(expected_len, bool) and expected_len > 0
                else STEP_CHECK_COUNTS.get(s_int, 4)
            )
            target_len = max(len(cur), (max(idxs) + 1) if idxs else 0, fallback)
            cur = [True] * target_len
        elif idxs:
            need = max(idxs) + 1
            if len(cur) < need:
                cur.extend([False] * (need - len(cur)))
            for i in idxs:
                cur[i] = True
        checks[key] = cur
        st["checks"] = checks
    if isinstance(diag_updates, dict) and diag_updates:
        diag = st.get("diag") if isinstance(st.get("diag"), dict) else {}
        for k, v in diag_updates.items():
            if k not in DIAG_KEYS or not isinstance(v, dict):
                continue
            entry = dict(diag.get(k)) if isinstance(diag.get(k), dict) else {}
            if "status" in v:
                entry["status"] = str(v["status"])[:32]
            if "note" in v:
                entry["note"] = str(v["note"])[:500]
            diag[k] = entry
        st["diag"] = diag
    now = time.time()
    st["updated_at"] = now
    write_json(PROJECT, _strip_secret_keys(st))
    return {"ok": True, "updated_at": now, "checks": st.get("checks", {}), "diag": st.get("diag", {})}


def public(req):
    return {
        k: req.get(k)
        for k in (
            "id", "step", "type", "title", "character_name", "prompt", "status", "created",
            "messages", "results", "credits_used", "credits_used_infheart", "credits_used_mcp",
            "credit_limit", "credit_limit_infheart", "credit_limit_mcp", "estimated_mcp_credits",
            "tripo", "design_config",
        )
    }


def load_credits():
    try:
        c = json.loads(CREDITS.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {"balance": None, "age_sec": None, "mcp_balance": None, "mcp_age_sec": None, "rates": {}}
    age = round(time.time() - c.get("t", 0)) if c.get("balance") is not None else None
    mcp_age = round(time.time() - c.get("mcp_t", 0)) if c.get("mcp_balance") is not None and c.get("mcp_t") is not None else None
    return {
        "balance": c.get("balance"),
        "age_sec": age,
        "mcp_balance": c.get("mcp_balance"),
        "mcp_age_sec": mcp_age,
        "rates": c.get("rates", {}),
    }


# ---------------------------------------------------------------- MCP（stdio）
def touch_seen():
    try:
        write_json(SEEN, {"t": time.time()})
    except Exception:  # noqa: BLE001
        pass


def for_agent(req, with_plan=False):
    out = {
        k: req.get(k)
        for k in ("id", "lang", "step", "type", "title", "character_name", "text", "prompt", "status", "files", "library", "tripo", "design_config", "messages", "results")
    }
    out["results_dir"] = str(req_dir(req["id"]) / "results")
    out["credit_limit"] = req.get("credit_limit")
    out["credit_limit_infheart"] = req.get("credit_limit_infheart")
    out["credit_limit_mcp"] = req.get("credit_limit_mcp")
    out["estimated_mcp_credits"] = req.get("estimated_mcp_credits")
    out["credits_used"] = req.get("credits_used") or 0
    out["credits_used_infheart"] = req.get("credits_used_infheart") or 0
    out["credits_used_mcp"] = req.get("credits_used_mcp") or 0
    out["skills"] = detect_skills()
    out["kanzashi"] = detect_kanzashi()
    out["workspace_root"] = str(workspace_root())
    out["external_auth"] = {
        "secrets_status": secrets_status(),
        "secrets_file": str(SECRETS),
        "note": "生APIキーはログ・結果・Gitへ絶対に出力しないこと",
    }
    out.update(_policies.build_agent_policies(req))
    if with_plan and req.get("files", {}).get("plan"):
        out["plan"] = json.loads(Path(req["files"]["plan"]).read_text(encoding="utf-8"))
    return out


def t_guide(_a):
    sk = detect_skills()
    header = "Detected 3DCharaMakeSkills-Lida: %s\n\n" % (sk["skill_md"] or "not found")
    body = GUIDE_JA.read_text(encoding="utf-8") if GUIDE_JA.is_file() else "guide not found: %s" % GUIDE_JA
    return header + body


def t_open(a):
    url = "http://127.0.0.1:%d/" % Handler.port
    if (ping(Handler.port) or {}).get("stamp") != STAMP:
        subprocess.Popen(
            [sys.executable, str(Path(__file__)), "serve", "--port", str(Handler.port)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
        )
        time.sleep(3)
    if a.get("open_browser", True):
        webbrowser.open(url)
    return {"url": url, "note": "Requests can be sent from the buttons of 3D Chara Make Studio."}


def t_wait(a):
    end = time.time() + max(0, min(float(a.get("timeout_seconds", 45)), 50))
    try:
        while True:
            touch_seen()
            _touch_wait_hb()
            pend = [r for r in all_reqs() if r["status"] == "pending"]
            if pend:
                req = pend[-1]
                req["status"] = "working"
                add_message(req, "エージェントが受け取りました")
                save_req(req)
                return {
                    "request": for_agent(req, with_plan=True),
                    "more_pending": len(pend) - 1,
                    "tripo_check_needed": _tripo_check_needed(),
                }
            if time.time() >= end:
                return {
                    "request": None,
                    "note": "いまは依頼がありません。",
                    "tripo_check_needed": _tripo_check_needed(),
                }
            time.sleep(1.0)
    finally:
        _clear_wait_hb()


def t_list(_a):
    return [{k: r.get(k) for k in ("id", "step", "type", "title", "character_name", "status", "prompt")} for r in all_reqs()[:30]]


def t_get(a):
    return for_agent(load_req(a.get("id")), bool(a.get("include_plan", True)))


def t_progress(a):
    req = load_req(a.get("id"))
    add_message(req, a.get("message", ""))
    waiting = bool(a.get("waiting_user", False))
    if waiting:
        req["status"] = "waiting_user"
    elif req["status"] in ("pending", "waiting_user"):
        req["status"] = "working"
    save_req(req)
    return {"ok": True, "status": req["status"]}


def t_confirm(a):
    req = load_req(a.get("id"))
    req["status"] = "waiting_user"
    add_message(req, a.get("message") or "確認をお待ちしています")
    save_req(req)
    touch_seen()
    return {"ok": True, "status": "waiting_user"}


def t_result(a):
    req = load_req(a.get("id"))
    src = Path(str(a.get("path", "")))
    if not src.is_file():
        raise ValueError("ファイルがありません: %s" % src)
    label = str(a.get("label") or src.name)[:120]
    ext = src.suffix.lower()
    kind = "image" if ext in IMG_EXT else "video" if ext in VID_EXT else "model" if ext in MODEL_EXT else "file"
    if kind == "video" and src.stat().st_size > 300 * 1024 * 1024:
        kind = "file"
    elif kind == "model" and src.stat().st_size > 150 * 1024 * 1024:
        kind = "file"
    item = {"label": label, "kind": kind, "path": str(src), "name": ""}
    if kind != "file":
        out = req_dir(req["id"]) / "results"
        out.mkdir(parents=True, exist_ok=True)
        name = "%02d_%s%s" % (len(req["results"]) + 1, secrets.token_hex(3), src.suffix.lower())
        shutil.copyfile(src, out / name)
        item["name"] = name
    req["results"].append(item)
    add_message(req, "結果を追加: " + label)
    save_req(req)
    return {"ok": True, "shown_in_app": kind != "file"}


def t_credits(a):
    try:
        c = json.loads(CREDITS.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        c = {"rates": {}}
    backend = str(a.get("backend") or "").strip().lower()
    if a.get("mcp_balance") is not None:
        c["mcp_balance"], c["mcp_t"] = max(0.0, float(a["mcp_balance"])), time.time()
    if a.get("balance") is not None:
        if backend == "mcp":
            c["mcp_balance"], c["mcp_t"] = max(0.0, float(a["balance"])), time.time()
        else:
            c["balance"], c["t"] = float(a["balance"]), time.time()
    used, kind, count = a.get("used"), str(a.get("kind") or ""), a.get("count") or 1
    if used is not None:
        used = max(0.0, float(used))
        if backend == "mcp" and a.get("balance") is None and a.get("mcp_balance") is None and c.get("mcp_balance") is not None:
            c["mcp_balance"] = max(0.0, round(float(c["mcp_balance"]) - used, 2))
            c["mcp_t"] = time.time()
        if kind in ("image", "sheet", "model", "autorig", "retexture") and used > 0:
            c.setdefault("rates", {})[kind] = {
                "per_unit": round(used / max(1, int(count)), 2),
                "model": str(a.get("model") or "")[:60],
                "t": time.time(),
            }
        if a.get("id"):
            req = load_req(a["id"])
            req["credits_used"] = round(float(req.get("credits_used") or 0) + used, 2)
            if backend == "infheart":
                req["credits_used_infheart"] = round(float(req.get("credits_used_infheart") or 0) + used, 2)
                used_for_lim = req["credits_used_infheart"]
                lim = req.get("credit_limit_infheart") if req.get("credit_limit_infheart") is not None else req.get("credit_limit")
                lim_label = "Tripo InfHeartOS"
                noted_key = "limit_noted_infheart"
            elif backend == "mcp":
                req["credits_used_mcp"] = round(float(req.get("credits_used_mcp") or 0) + used, 2)
                used_for_lim = req["credits_used_mcp"]
                lim = req.get("credit_limit_mcp") if req.get("credit_limit_mcp") is not None else req.get("credit_limit")
                lim_label = "TripoMCP"
                noted_key = "limit_noted_mcp"
            else:
                used_for_lim = req["credits_used"]
                lim = req.get("credit_limit")
                lim_label = "Tripo"
                noted_key = "limit_noted"
            if lim is not None:
                left = round(lim - used_for_lim, 2)
                budget = {
                    "backend": backend or "all",
                    "limit": lim,
                    "used": used_for_lim,
                    "left": left,
                    "note": "上限に達しました。生成を止めて報告してください。" if left <= 0 else "残り %s クレジットまで。" % left,
                }
                if left <= 0 and not req.get(noted_key):
                    req[noted_key] = True
                    add_message(req, "%s クレジットの使用上限（%s）に達しました。生成を止めます。" % (lim_label, lim))
            save_req(req)
    write_json(CREDITS, c)
    out = {"ok": True, "credits": load_credits()}
    if a.get("id") and used is not None and "budget" in locals():
        out["budget"] = budget
    return out


def t_connection(a):
    touch_seen()
    h = _load_health()
    st = str(a.get("tripo_state") or "unknown").strip().lower()
    if st not in ("ready", "error", "unknown"):
        st = "unknown"
    h["tripo_state"] = st
    if "tripo_note" in a:
        h["tripo_note"] = str(a.get("tripo_note") or "")[:300]
    if "agent_name" in a:
        h["agent_name"] = str(a.get("agent_name") or "")[:80]
    h["is_codex"] = bool("codex" in str(h.get("agent_name") or "").lower() or _detect_codex_env())
    h["checked_at"] = time.time()
    write_json(HEALTH, h)
    if a.get("credits") is not None:
        t_credits({"balance": a["credits"]})
    return {"ok": True, "connection": load_connection_state()}


def t_update_progress(a):
    touch_seen()
    return _apply_project_progress(
        step=a.get("step"),
        checked_indices=a.get("checked_indices"),
        check_all=bool(a.get("check_all", False)),
        diag_updates=a.get("diag_updates"),
    )


def t_complete(a):
    req = load_req(a.get("id"))
    req["status"] = "done"
    add_message(req, a.get("summary") or "完了しました")
    save_req(req)
    out = {"ok": True}
    checked_idxs = a.get("checked_indices")
    check_all = bool(a.get("check_all", False))
    expected_len = None
    plan_path = req.get("files", {}).get("plan")
    if plan_path and Path(plan_path).exists():
        try:
            plan = json.loads(Path(plan_path).read_text(encoding="utf-8"))
            if isinstance(plan, dict):
                checklist = plan.get("step_checklist")
                if isinstance(checklist, list) and len(checklist) > 0:
                    expected_len = len(checklist)
                step_num = req.get("step")
                sub_key = "step4_sub_check_indices" if step_num == 4 else "step8_sub_check_indices" if step_num == 8 else None
                if checked_idxs is None and check_all and sub_key:
                    sub_idxs = plan.get(sub_key)
                    if isinstance(sub_idxs, list):
                        valid_sub_idxs = [i for i in sub_idxs if isinstance(i, int) and not isinstance(i, bool)]
                        if valid_sub_idxs:
                            checked_idxs = valid_sub_idxs
                            check_all = False
        except Exception:  # noqa: BLE001
            pass
    if checked_idxs is not None or check_all or a.get("diag_updates"):
        out["project_updated"] = _apply_project_progress(
            step=req.get("step"),
            checked_indices=checked_idxs,
            check_all=check_all,
            diag_updates=a.get("diag_updates"),
            expected_len=expected_len,
        )
    return out


def t_fail(a):
    req = load_req(a.get("id"))
    req["status"] = "error"
    add_message(req, a.get("reason") or "できませんでした")
    save_req(req)
    return {"ok": True}


def S(props=None, required=None):
    return {"type": "object", "properties": props or {}, "required": required or []}


ID = {"id": {"type": "string", "description": "request id"}}
TOOLS = [
    ("get_workflow_guide", "Returns the workflow guide of 3D Chara Make Studio and the detected path to 3DCharaMakeSkills-Lida.", S(), t_guide),
    ("open_app", "Returns the address of 3D Chara Make Studio and opens it in a browser.", S({"open_browser": {"type": "boolean"}}), t_open),
    ("wait_for_request", "Receive one request sent from the app buttons (waits up to 50 s).", S({"timeout_seconds": {"type": "number"}}), t_wait),
    ("list_requests", "List requests, newest first.", S(), t_list),
    ("get_request", "Details of one request including plan.json and reference materials.", S(dict(ID, include_plan={"type": "boolean"}), ["id"]), t_get),
    ("report_progress", "Show one line of progress in the app (optionally set waiting_user=true when awaiting user reply).", S(dict(ID, message={"type": "string"}, waiting_user={"type": "boolean"}), ["id", "message"]), t_progress),
    ("request_user_confirmation", "Pause a request in waiting_user state to ask the user for confirmation or approval.", S(dict(ID, message={"type": "string"}), ["id", "message"]), t_confirm),
    ("add_result", "Attach a result file (image/video/model) to a request.", S(dict(ID, path={"type": "string"}, label={"type": "string"}), ["id", "path"]), t_result),
    ("report_credits", "Report Tripo credit balance and usage (optionally specify backend: infheart or mcp, or mcp_balance).", S(dict(ID, balance={"type": "number"}, mcp_balance={"type": "number"}, used={"type": "number"}, kind={"type": "string"}, count={"type": "integer"}, model={"type": "string"}, backend={"type": "string", "enum": ["infheart", "mcp"]})), t_credits),
    ("report_connection_status", "Report agent and TripoMCP connection health status to the app.", S({"agent_name": {"type": "string"}, "tripo_state": {"type": "string", "enum": ["ready", "error", "unknown"]}, "tripo_note": {"type": "string"}, "credits": {"type": "number"}}), t_connection),
    ("update_project_progress", "Update step checklist items and/or 8-point diagnostic board in project.json for real-time app sync.", S({"step": {"type": "integer"}, "checked_indices": {"type": "array", "items": {"type": "integer"}}, "check_all": {"type": "boolean"}, "diag_updates": {"type": "object"}}), t_update_progress),
    ("complete_request", "Mark a request as done with a concise summary (optionally auto-update checklist and diagnostics).", S(dict(ID, summary={"type": "string"}, checked_indices={"type": "array", "items": {"type": "integer"}}, check_all={"type": "boolean"}, diag_updates={"type": "object"}), ["id"]), t_complete),
    ("fail_request", "Close a request as failed with a reason.", S(dict(ID, reason={"type": "string"}), ["id", "reason"]), t_fail),
]


def run_mcp(port):
    Handler.port = port
    out = sys.stdout.buffer

    def send(obj):
        out.write((json.dumps(obj, ensure_ascii=False) + "\n").encode("utf-8"))
        out.flush()

    for raw in sys.stdin.buffer:
        line = raw.decode("utf-8", "replace").strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except Exception:  # noqa: BLE001
            continue
        mid, method, params = msg.get("id"), msg.get("method"), msg.get("params") or {}
        if mid is None:
            continue
        try:
            if method == "initialize":
                res = {
                    "protocolVersion": params.get("protocolVersion") or "2025-06-18",
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "3d-chara-make-studio", "version": "0.1.0"},
                    "instructions": INSTRUCTIONS,
                }
            elif method == "ping":
                res = {}
            elif method == "tools/list":
                res = {"tools": [{"name": n, "description": d, "inputSchema": s} for n, d, s, _ in TOOLS]}
            elif method == "tools/call":
                fn = {n: f for n, _, _, f in TOOLS}.get(params.get("name"))
                if not fn:
                    raise KeyError("unknown tool")
                touch_seen()
                try:
                    val = fn(params.get("arguments") or {})
                    text = val if isinstance(val, str) else json.dumps(val, ensure_ascii=False, indent=2)
                    res = {"content": [{"type": "text", "text": text}]}
                except Exception as e:  # noqa: BLE001
                    res = {"content": [{"type": "text", "text": "error: %s" % e}], "isError": True}
            else:
                send({"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": "method not found"}})
                continue
            send({"jsonrpc": "2.0", "id": mid, "result": res})
        except Exception as e:  # noqa: BLE001
            send({"jsonrpc": "2.0", "id": mid, "error": {"code": -32603, "message": str(e)}})


def run_wait(timeout=0):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass
    end = time.time() + timeout if timeout > 0 else None
    try:
        while True:
            touch_seen()
            _touch_wait_hb()
            pend = [r for r in all_reqs() if r["status"] == "pending"]
            if pend:
                print("3D Chara Make Studio: %d request(s) waiting (oldest first)" % len(pend))
                for r in reversed(pend):
                    print("- id=%s step=%s type=%s \"%s\" chara=%s" % (r["id"], r.get("step"), r.get("type"), r.get("title"), r.get("character_name") or "-"))
                    print("  folder: %s" % req_dir(r["id"]))
                print("手順書（%s）と 3DCharaMakeSkills-Lida の該当章に従って進めてください。" % GUIDE_JA)
                if _tripo_check_needed():
                    print("tripo_check_needed: true")
                return 0
            if end and time.time() >= end:
                print("いまは依頼がありません。")
                if _tripo_check_needed():
                    print("tripo_check_needed: true")
                return 0
            time.sleep(2.0)
    finally:
        _clear_wait_hb()


def run_tool(args):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass
    name = args[0] if args else ""
    raw = args[1] if len(args) > 1 else "{}"
    if raw.startswith("@"):
        raw = Path(raw[1:]).read_text(encoding="utf-8-sig")
    a = json.loads(raw)
    for t in TOOLS:
        if t[0] == name:
            touch_seen()
            out = t[3](a)
            print(out if isinstance(out, str) else json.dumps(out, ensure_ascii=False, indent=2))
            return 0
    print("unknown tool: %s (available: %s)" % (name, ", ".join(t[0] for t in TOOLS)))
    return 1


def main():
    args = sys.argv[1:]
    mode = args[0] if args else "serve"
    port = int(args[args.index("--port") + 1]) if "--port" in args else DEFAULT_PORT
    DATA.mkdir(parents=True, exist_ok=True)
    if mode == "tool":
        return run_tool(args[1:])
    if mode == "infheart":
        return run_infheart(args[1:])
    if mode == "wait":
        return run_wait(float(args[args.index("--timeout") + 1]) if "--timeout" in args else 0)
    if mode == "mcp":
        return run_mcp(port)
    try:
        seeded = _workspace.seed_sample_models()
        if seeded:
            print("同梱の参照モデルを作業フォルダへ置きました: %s" % ", ".join(seeded))
    except OSError as e:
        log("参照モデルを作業フォルダへ置けませんでした: %s" % e)
    srv = start_http(port)
    url = "http://127.0.0.1:%d/" % port
    if not srv and replace_old(port):
        for _ in range(20):
            time.sleep(0.5)
            srv = start_http(port)
            if srv:
                break
    if not srv:
        log("port %d は使用中です: %s" % (port, url))
    if "--open" in args:
        webbrowser.open(url)
    if not srv:
        return 0
    print("3D Chara Make Studio: %s" % url)
    print("この窓を閉じるとエージェント連携が止まります。")
    print("エージェントに「3Dキャラメイクスタジオを待ち受けて」と 1 回伝えてください。")
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        pass
    return 0


# Bind split modules to this module instance so monkey-patching in tests works seamlessly.
_infheart.bind(sys.modules[__name__])
_workspace.bind(sys.modules[__name__])
_http.bind(sys.modules[__name__])

if __name__ == "__main__":
    sys.exit(main())
