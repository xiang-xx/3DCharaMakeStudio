"""Workspace folder initialization, reference/model scanning, and motion library helpers."""
import hashlib
import json
import os
import re
import shutil
import urllib.parse
from pathlib import Path

_CB = None


def bind(cb):
    global _CB
    _CB = cb


WORKSPACE_FOLDERS = (
    "01_design/references",
    "01_design/expressions",
    "01_design/parts_threeview",
    "02_model_final/accessories",
    "02_model_final/alternatives",
    "03_blender/studies",
    "04_renders/latest",
    "04_renders/review",
    "05_tripo/input_images",
    "05_tripo/retex_send",
    "05_tripo/retex_returned",
    "05_tripo/returned_models",
    "05_tripo/rig",
    "05_tripo/rig_send",
    "05_tripo/rig_returned",
    "99_work/backups",
    "99_work/check_images",
    "99_work/iterations",
    "99_work/scripts",
    "99_work/temp",
    "99_work/textures",
)

_EXCLUDED_SEGMENTS = frozenset(
    ("99_work", ".git", "node_modules", "__pycache__", ".venv", "venv")
)
_EXCLUDED_WORD_RE = re.compile(
    r"(?:^|[_\-\s])(rejected|old|tmp|temp|backup|bak|draft|unused|archive)(?:$|[_\-\s.])"
)
_THREEVIEW_SPLIT_RE = re.compile(
    r"^(front|left|right|back|side|side_left|side_right|front_view|side_view|back_view)(?:[_\-]?\d+)?$"
)
MOTION_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def workspace_root():
    """作業フォルダ：設定 → 隣のフォルダが標準の作業フォルダならそこ → アプリの data/workspace。
    アプリを単体で置いたとき（ダウンロードフォルダ等）に、親フォルダ全体を探しに行かないようにする。"""
    s = _CB._settings().get("workspace_dir")
    if s:
        return Path(s)
    parent = _CB.ROOT.parent
    if not (parent / "3DCharaMakeSkills-Lida").is_dir():
        if any((parent / top).is_dir() for top in ("01_design", "02_model_final", "05_tripo")):
            return parent
    return _CB.DATA / "workspace"


SAMPLE_MODELS = (("fighter", "Fighter-Reference-r1.vrm"),)


def seed_sample_models():
    """同梱の参照モデルを、アプリ専用の作業フォルダ（data/workspace）が空のときだけ写す。
    利用者が指定した作業フォルダや、隣の作業フォルダには書き込まない。"""
    ws = workspace_root()
    if ws.resolve() != (_CB.DATA / "workspace").resolve():
        return []
    dest_dir = ws / "02_model_final"
    if dest_dir.is_dir() and any(p.suffix.lower() in _CB.MODEL_EXT for p in dest_dir.rglob("*")):
        return []
    skills = _CB.detect_skills()
    if not skills.get("found"):
        return []
    copied = []
    for folder, name in SAMPLE_MODELS:
        src = Path(skills["path"]) / "assets" / "model-reference" / folder / name
        if src.is_file():
            dest_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest_dir / name)
            copied.append(name)
    return copied


def init_workspace_folders(_body=None):
    root = workspace_root()
    created = []
    for rel in WORKSPACE_FOLDERS:
        p = root / rel
        if not p.exists():
            p.mkdir(parents=True, exist_ok=True)
            created.append(rel)
    return {
        "ok": True,
        "workspace": str(root),
        "created": created,
        "total": len(WORKSPACE_FOLDERS),
    }


def _file_sha1(path):
    h = hashlib.sha1()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _is_excluded_name(name):
    low = str(name or "").lower()
    if low in _EXCLUDED_SEGMENTS:
        return True
    if "没" in name or "旧" in name:
        return True
    return bool(_EXCLUDED_WORD_RE.search(low))


def _is_excluded_rel(parts):
    return any(_is_excluded_name(part) for part in parts)


def _iter_workspace_files(scan_dirs, exts, ws, app_root, data_root, on_dir=None):
    """Common filtered walk over workspace directories excluding app/data/work folders."""
    for base_dir in scan_dirs:
        if not base_dir.is_dir():
            continue
        for cur, dirnames, filenames in os.walk(base_dir):
            cur_p = Path(cur).resolve()
            kept = []
            for d in dirnames:
                dp = (cur_p / d).resolve()
                if dp == app_root or dp == data_root or _is_excluded_name(d):
                    continue
                kept.append(d)
            dirnames[:] = kept
            if on_dir is not None:
                on_dir(cur_p, filenames)
            for fn in filenames:
                p = (cur_p / fn).resolve()
                if p.suffix.lower() not in exts or not p.is_file():
                    continue
                try:
                    rel = p.relative_to(ws)
                except ValueError:
                    continue
                if _is_excluded_rel(rel.parts):
                    continue
                yield cur_p, p, rel


def _classify_ref(rel_str, filename):
    low = (rel_str + "/" + filename).lower().replace("\\", "/")
    stem = Path(filename).stem
    if any(k in low for k in ("design_sheet", "designsheet", "character_design", "キャラデザイン", "デザインシート")):
        return (0, "全身", "キャラクターデザインシート")
    if any(k in low for k in ("head", "hair", "頭", "髪")):
        lbl = f"頭部三面図（{stem}）" if any(t in low for t in ("3view", "threeview", "三面")) else f"頭部・髪型参考（{stem}）"
        return (3, "顔・頭", lbl)
    if any(k in low for k in ("prop", "ribbon", "knot", "weapon", "accessory", "小物", "飾り")):
        return (4, "小物・飾り", f"小物・飾り（{stem}）")
    if any(k in low for k in ("expr", "expression", "表情")):
        return (5, "表情", f"表情・顔参考（{stem}）")
    if any(k in low for k in ("3view", "threeview", "三面", "front", "side", "back", "full")):
        return (2, "全身", f"三面図・全身（{stem}）")
    if any(k in low for k in ("concept", "コンセプト", "採用", "approved")):
        return (1, "全身", f"コンセプト・基準図（{stem}）")
    return (6, "全身", f"デザイン素材（{stem}）")


def _classify_model(rel_str, filename):
    low = (rel_str + "/" + filename).lower().replace("\\", "/")
    if "02_model_final" in low or any(k in low for k in ("final", "complete", "vrm_export")):
        return "完成・最終"
    if any(k in low for k in ("rig", "autorig", "skeleton")):
        return "リグ・骨格"
    if any(k in low for k in ("prop", "ribbon", "knot", "accessory", "weapon")):
        return "小物・飾り"
    if any(k in low for k in ("head_hair", "head/", "hair")):
        return "髪ありの頭"
    if any(k in low for k in ("outfit", "segment", "body", "base", "tripo")):
        return "全身・ベース"
    return "3Dモデル"


def sync_workspace_refs(body=None):
    """01_design 配下（および旧互換 02_threeview / 03_expressions）の正式デザイン画像を重複排除して参照素材へ自動登録する"""
    body = body if isinstance(body, dict) else {}
    ws = workspace_root().resolve()
    app_root = _CB.ROOT.resolve()
    data_root = _CB.DATA.resolve()
    # 01_design is the canonical folder; 02_threeview / 03_expressions are kept for legacy project layouts.
    scan_dirs = [ws / name for name in ("01_design", "02_threeview", "03_expressions") if (ws / name).is_dir()]
    candidates = []
    seen_file_paths = set()
    dir_has_threeview = {}

    def _mark_threeview(cur_p, filenames):
        has_3v = False
        for fn in filenames:
            low_fn = fn.lower()
            if Path(fn).suffix.lower() in _CB.IMG_EXT and not _is_excluded_name(fn):
                if "3view" in low_fn or "threeview" in low_fn:
                    has_3v = True
                    break
        dir_has_threeview[cur_p] = has_3v

    raw_files = list(_iter_workspace_files(scan_dirs, _CB.IMG_EXT, ws, app_root, data_root, on_dir=_mark_threeview))

    for cur_p, p, rel in raw_files:
        if dir_has_threeview.get(cur_p) and _THREEVIEW_SPLIT_RE.match(p.stem.lower()):
            continue
        key = str(p)
        if key in seen_file_paths:
            continue
        seen_file_paths.add(key)
        try:
            st = p.stat()
        except OSError:
            continue
        rel_str = rel.as_posix()
        prio, part, label = _classify_ref(rel_str, p.name)
        candidates.append((prio, -st.st_mtime, rel_str, p, part, label))

    candidates.sort(key=lambda x: (x[0], x[1], x[2]))
    scanned = len(candidates)
    selected = candidates[:12]

    _CB.REFS.mkdir(parents=True, exist_ok=True)
    known_hashes = set()
    for h in body.get("dismissed_hashes") or []:
        if isinstance(h, str) and h.strip():
            known_hashes.add(h.strip().lower())
    for rf in _CB.REFS.iterdir():
        if rf.is_file() and rf.suffix.lower() in _CB.IMG_EXT:
            try:
                known_hashes.add(_file_sha1(rf))
            except OSError:
                pass
    existing_paths_norm = set()
    for ep in body.get("existing_paths") or []:
        if not ep:
            continue
        ep_s = str(ep)
        existing_paths_norm.add(ep_s.replace("\\", "/").lower())
        ep_p = Path(ep_s)
        if ep_p.is_file():
            try:
                known_hashes.add(_file_sha1(ep_p))
            except OSError:
                pass
    existing_names = {str(n) for n in (body.get("existing_names") or []) if n}

    added = []
    for _prio, _neg_mt, rel_str, src, part, label in selected:
        if str(src).replace("\\", "/").lower() in existing_paths_norm:
            continue
        try:
            sha1 = _file_sha1(src)
        except OSError:
            continue
        if sha1 in known_hashes:
            continue
        dest_name = "auto_%s_%s" % (sha1[:8], _CB.safe_name(src.name, src.suffix.lower()))
        if dest_name in existing_names:
            known_hashes.add(sha1)
            continue
        dest = _CB.REFS / dest_name
        if not dest.is_file():
            shutil.copyfile(src, dest)
        known_hashes.add(sha1)
        existing_names.add(dest_name)
        added.append(
            {
                "label": label,
                "name": dest_name,
                "path": str(dest),
                "role": "目標・了承形",
                "part": part,
                "auto": True,
                "source_rel": rel_str,
                "sha1": sha1,
            }
        )
    return {"ok": True, "added": added, "scanned": scanned}


def list_workspace_models(_body=None):
    """ワークスペースおよび直近依頼成果物から .glb / .vrm モデル一覧を新しい順で返す"""
    ws = workspace_root().resolve()
    app_root = _CB.ROOT.resolve()
    data_root = _CB.DATA.resolve()
    models = []
    seen_hashes = {}

    for _cur_p, p, rel in _iter_workspace_files([ws], _CB.MODEL_EXT, ws, app_root, data_root):
        try:
            st = p.stat()
            sha1 = _file_sha1(p)
        except OSError:
            continue
        rel_str = rel.as_posix()
        cat = _classify_model(rel_str, p.name)
        seen_hashes[sha1] = len(models)
        models.append(
            {
                "id": "ws:" + rel_str,
                "source": "workspace",
                "rel": rel_str,
                "req_id": "",
                "name": p.name,
                "label": p.stem,
                "category": cat,
                "size": st.st_size,
                "mtime": st.st_mtime,
                "ext": p.suffix.lower(),
                "url": "/api/workspace_file?rel=" + urllib.parse.quote(rel_str, safe="/"),
            }
        )

    for r in _CB.all_reqs()[:20]:
        rid = r.get("id", "")
        if not _CB.ID_RE.match(rid):
            continue
        res_base = (_CB.REQS / rid / "results").resolve()
        for it in r.get("results") or []:
            if it.get("kind") != "model" or not it.get("name"):
                continue
            rf = (res_base / Path(str(it["name"])).name).resolve()
            if rf.parent != res_base or not rf.is_file() or rf.suffix.lower() not in _CB.MODEL_EXT:
                continue
            try:
                sha1 = _file_sha1(rf)
                st = rf.stat()
            except OSError:
                continue
            lbl = str(it.get("label") or "").strip()
            if sha1 in seen_hashes:
                existing = models[seen_hashes[sha1]]
                if lbl:
                    existing["label"] = lbl
                if not existing["req_id"]:
                    existing["req_id"] = rid
                continue
            cat = _classify_model("", rf.name)
            models.append(
                {
                    "id": "req:%s:%s" % (rid, rf.name),
                    "source": "request",
                    "rel": "",
                    "req_id": rid,
                    "name": rf.name,
                    "label": lbl or rf.name,
                    "category": cat,
                    "size": st.st_size,
                    "mtime": max(st.st_mtime, float(r.get("updated") or 0)),
                    "ext": rf.suffix.lower(),
                    "url": "/api/file?id=%s&name=%s"
                    % (urllib.parse.quote(rid), urllib.parse.quote(rf.name)),
                }
            )

    models.sort(key=lambda m: (m["mtime"], m["name"]), reverse=True)
    return {"ok": True, "models": models, "workspace": str(ws)}


def find_motion_dir():
    cands = []
    s = _CB._settings().get("motion_library_dir")
    if s:
        cands.append(Path(s))
    env_dir = os.environ.get("CHARA_STUDIO_MOTION_DIR")
    if env_dir:
        cands.append(Path(env_dir))
    cands.append(_CB.ROOT / "motions")
    cands.append(_CB.ROOT.parent / "motions")
    for p in cands:
        try:
            if (p / "index.json").is_file():
                return p
        except OSError:
            pass
    return None


def list_motions():
    mdir = find_motion_dir()
    if mdir is None:
        return {"ok": True, "motions": [], "dir": ""}
    try:
        idx = json.loads((mdir / "index.json").read_text(encoding="utf-8"))
        rows = idx.get("motions") if isinstance(idx, dict) else []
        if not isinstance(rows, list):
            rows = []
    except Exception:  # noqa: BLE001
        rows = []
    return {"ok": True, "motions": rows, "dir": str(mdir)}


def load_motion_by_id(motion_id):
    mid = str(motion_id or "").strip()
    if not MOTION_ID_RE.match(mid):
        return 400, {"error": "invalid motion id"}
    mdir = find_motion_dir()
    if mdir is None:
        return 404, {"error": "motion library not found"}
    base = mdir.resolve()
    target = (base / f"{mid}.json").resolve()
    if target.parent != base or not target.is_file():
        return 404, {"error": "motion not found"}
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return 500, {"error": "failed to read motion"}
    return 200, data
