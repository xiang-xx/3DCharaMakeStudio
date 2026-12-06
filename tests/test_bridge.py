"""Unit tests for 3D Chara Make Studio bridge (Python standard library only)."""

import base64
import json
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BRIDGE_DIR = ROOT / "bridge"
if str(BRIDGE_DIR) not in sys.path:
    sys.path.insert(0, str(BRIDGE_DIR))

import chara_bridge  # noqa: E402

# Minimal valid 1x1 transparent PNG
PNG_1X1_B64 = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII="
)
PNG_1X1_BYTES = base64.b64decode(PNG_1X1_B64)
PNG_1X1_DATA_URL = "data:image/png;base64," + PNG_1X1_B64


class _IsolatedDataMixin:
    """Redirect bridge data directories into a temporary directory."""

    def _isolate_data(self):
        self._tmpdir = tempfile.TemporaryDirectory()
        tmp = Path(self._tmpdir.name)
        self._orig_paths = {
            "DATA": chara_bridge.DATA,
            "REQS": chara_bridge.REQS,
            "REFS": chara_bridge.REFS,
            "SEEN": chara_bridge.SEEN,
            "CREDITS": chara_bridge.CREDITS,
            "SETTINGS": chara_bridge.SETTINGS,
            "SECRETS": chara_bridge.SECRETS,
            "PROJECT": chara_bridge.PROJECT,
            "HEALTH": chara_bridge.HEALTH,
            "IH_CONN": chara_bridge.IH_CONN,
            "TOKEN_FILE": chara_bridge.TOKEN_FILE,
            "WAIT_HB": chara_bridge.WAIT_HB,
        }
        self._orig_ih = dict(chara_bridge.IH)
        chara_bridge.IH.clear()
        chara_bridge.IH.update(chara_bridge._default_ih_state())
        chara_bridge.DATA = tmp / "data"
        chara_bridge.REQS = chara_bridge.DATA / "requests"
        chara_bridge.REFS = chara_bridge.DATA / "library" / "refs"
        chara_bridge.SEEN = chara_bridge.DATA / "agent_seen.json"
        chara_bridge.CREDITS = chara_bridge.DATA / "credits.json"
        chara_bridge.SETTINGS = chara_bridge.DATA / "settings.json"
        chara_bridge.SECRETS = chara_bridge.DATA / "secrets.json"
        chara_bridge.PROJECT = chara_bridge.DATA / "project.json"
        chara_bridge.HEALTH = chara_bridge.DATA / "health.json"
        chara_bridge.IH_CONN = tmp / "infheart_conn.json"
        chara_bridge.TOKEN_FILE = chara_bridge.DATA / ".bridge_token"
        chara_bridge.WAIT_HB = chara_bridge.DATA / "wait_heartbeat.json"
        chara_bridge.DATA.mkdir(parents=True, exist_ok=True)
        self.addCleanup(self._restore_data)

    def _restore_data(self):
        for k, v in self._orig_paths.items():
            setattr(chara_bridge, k, v)
        chara_bridge.IH.clear()
        chara_bridge.IH.update(self._orig_ih)
        self._tmpdir.cleanup()


class TestDetectSkills(_IsolatedDataMixin, unittest.TestCase):
    def setUp(self):
        self._isolate_data()

    def test_detect_adjacent_skills_repo(self):
        sk = chara_bridge.detect_skills()
        self.assertTrue(sk["found"], "Adjacent 3DCharaMakeSkills-Lida should be detected")
        self.assertIsNotNone(sk["skill_md"])
        skill_md = Path(sk["skill_md"])
        self.assertTrue(skill_md.is_file())
        self.assertEqual(skill_md.name, "SKILL.md")
        self.assertIsInstance(sk["tools"], list)
        self.assertGreater(len(sk["tools"]), 0, "Expected lida_*.py tools in scripts/")
        for name in sk["tools"]:
            self.assertTrue(name.startswith("lida_") and name.endswith(".py"), name)


class TestHTTPBridge(_IsolatedDataMixin, unittest.TestCase):
    def setUp(self):
        self._isolate_data()
        self._orig_token = chara_bridge.Handler.token
        self._orig_port = chara_bridge.Handler.port
        self.srv = chara_bridge.start_http(0, quiet=True)
        self.assertIsNotNone(self.srv, "Failed to start ephemeral HTTP server")
        self.port = self.srv.server_address[1]
        chara_bridge.Handler.port = self.port
        self.token = chara_bridge.Handler.token
        self.base_url = "http://127.0.0.1:%d" % self.port
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        self.addCleanup(self._stop_server)

    def _stop_server(self):
        self.srv.shutdown()
        self.srv.server_close()
        chara_bridge.Handler.token = self._orig_token
        chara_bridge.Handler.port = self._orig_port

    def _req(self, method, path, body=None, headers=None):
        hdrs = dict(headers or {})
        data = None
        if body is not None:
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
            hdrs.setdefault("Content-Type", "application/json; charset=utf-8")
        req = urllib.request.Request(self.base_url + path, data=data, headers=hdrs, method=method)
        try:
            with self.opener.open(req, timeout=5) as resp:
                raw = resp.read()
                ctype = resp.headers.get("Content-Type", "")
                parsed = json.loads(raw.decode("utf-8")) if "application/json" in ctype else raw
                return resp.status, parsed
        except urllib.error.HTTPError as e:
            raw = e.read()
            try:
                parsed = json.loads(raw.decode("utf-8"))
            except Exception:
                parsed = raw
            return e.code, parsed

    def test_ping(self):
        code, data = self._req("GET", "/api/ping")
        self.assertEqual(code, 200)
        self.assertEqual(data["app"], "3d-chara-make-studio")
        self.assertIn("stamp", data)
        self.assertIn("pid", data)

    def test_token_required_for_state_and_post(self):
        code, data = self._req("GET", "/api/state")
        self.assertEqual(code, 403)
        self.assertEqual(data.get("error"), "token")

        code, data = self._req("GET", "/api/state", headers={"X-Bridge-Token": "wrong-token"})
        self.assertEqual(code, 403)

        code, data = self._req("POST", "/api/request", body={"step": 1, "title": "no token"})
        self.assertEqual(code, 403)

    def test_state_request_upload_ref_and_cancel(self):
        auth = {"X-Bridge-Token": self.token}

        # /api/state
        code, st = self._req("GET", "/api/state", headers=auth)
        self.assertEqual(code, 200)
        self.assertTrue(st["skills"]["found"])
        self.assertEqual(st["requests"], [])

        # /api/request (saves request.json and plan.json)
        payload = {
            "lang": "ja",
            "step": 2,
            "type": "step",
            "title": "3Dベース生成テスト",
            "character_name": "TestChara",
            "text": "テスト依頼",
            "prompt": "anime girl, T-pose",
            "credit_limit": 200,
            "tripo": {"mode": "image_to_model", "smartmesh": "P2.0", "pose": "T-pose"},
            "plan": {"character": "TestChara", "steps": [1, 2, 3]},
            "library": {
                "references": [
                    {"role": "concept", "part": "全身", "label": "front", "path": "ref1.png"}
                ],
                "model_folders": [],
            },
        }
        code, res = self._req("POST", "/api/request", body=payload, headers=auth)
        self.assertEqual(code, 200)
        rid = res["id"]
        req_folder = chara_bridge.REQS / rid
        self.assertTrue((req_folder / "request.json").is_file())
        self.assertTrue((req_folder / "plan.json").is_file())

        saved_req = json.loads((req_folder / "request.json").read_text(encoding="utf-8"))
        saved_plan = json.loads((req_folder / "plan.json").read_text(encoding="utf-8"))
        self.assertEqual(saved_req["character_name"], "TestChara")
        self.assertEqual(saved_req["library"]["references"][0]["part"], "全身")
        self.assertEqual(saved_plan["character"], "TestChara")

        # /api/upload_ref + /api/ref
        code, up = self._req(
            "POST",
            "/api/upload_ref",
            body={"name": "front_view.png", "data": PNG_1X1_DATA_URL},
            headers=auth,
        )
        self.assertEqual(code, 200)
        self.assertTrue((chara_bridge.REFS / up["name"]).is_file())

        q = urllib.parse.urlencode({"name": up["name"], "t": self.token})
        code, raw = self._req("GET", "/api/ref?" + q)
        self.assertEqual(code, 200)
        self.assertEqual(raw, PNG_1X1_BYTES)

        # Invalid image rejected
        code, _ = self._req(
            "POST",
            "/api/upload_ref",
            body={"name": "bad.txt", "data": "data:text/plain;base64,aGk="},
            headers=auth,
        )
        self.assertEqual(code, 400)

        # t_result (.glb/.vrm previewable model) + /api/file delivery
        glb_src = Path(self._tmpdir.name) / "preview_model.glb"
        glb_bytes = b"glTF\x02\x00\x00\x00"
        glb_src.write_bytes(glb_bytes)
        r_glb = chara_bridge.t_result({"id": rid, "path": str(glb_src), "label": "3Dモデル"})
        self.assertTrue(r_glb["ok"])
        self.assertTrue(r_glb["shown_in_app"])
        saved_req_after = chara_bridge.load_req(rid)
        model_item = saved_req_after["results"][-1]
        self.assertEqual(model_item["kind"], "model")
        self.assertTrue(model_item["name"].endswith(".glb"))
        q_file = urllib.parse.urlencode({"id": rid, "name": model_item["name"], "t": self.token})
        code, raw_glb = self._req("GET", "/api/file?" + q_file)
        self.assertEqual(code, 200)
        self.assertEqual(raw_glb, glb_bytes)

        # /api/cancel (also works on waiting_user) and /api/resume (waiting_user -> working)
        chara_bridge.t_progress({"id": rid, "message": "承認待ち", "waiting_user": True})
        self.assertEqual(chara_bridge.load_req(rid)["status"], "waiting_user")
        code, rsm = self._req("POST", "/api/resume", body={"id": rid}, headers=auth)
        self.assertEqual(code, 200)
        self.assertTrue(rsm["ok"])
        self.assertEqual(rsm["status"], "working")
        self.assertEqual(chara_bridge.load_req(rid)["status"], "working")
        code, _ = self._req("POST", "/api/resume", body={"id": rid}, headers=auth)
        self.assertEqual(code, 400)
        code, _ = self._req("POST", "/api/resume", body={"id": "20260101-000000-0000"}, headers=auth)
        self.assertEqual(code, 404)

        retex_req = chara_bridge.create_request({"step": 4, "type": "retexture", "tripo": {"mode": "retexture", "backend": "TripoMCP（既定）"}})
        agent_retex = chara_bridge.for_agent(retex_req)
        self.assertNotIn("infheart_cli", agent_retex)
        self.assertIn("Tripo InfHeartOS の起動・接続は不要", agent_retex["tripo_rule"])

        chara_bridge.t_progress({"id": rid, "message": "再度承認待ち", "waiting_user": True})
        self.assertEqual(chara_bridge.load_req(rid)["status"], "waiting_user")
        code, cres = self._req("POST", "/api/cancel", body={"id": rid}, headers=auth)
        self.assertEqual(code, 200)
        self.assertTrue(cres["ok"])
        cancelled = chara_bridge.load_req(rid)
        self.assertEqual(cancelled["status"], "cancelled")

        # Unknown id cancel -> 404
        code, _ = self._req("POST", "/api/cancel", body={"id": "20260101-000000-0000"}, headers=auth)
        self.assertEqual(code, 404)

        # /api/retry: cancelled -> pending (200), pending -> 400, error -> pending (200), unknown -> 404
        code, rres = self._req("POST", "/api/retry", body={"id": rid}, headers=auth)
        self.assertEqual(code, 200)
        self.assertTrue(rres["ok"])
        self.assertEqual(rres["status"], "pending")
        self.assertEqual(chara_bridge.load_req(rid)["status"], "pending")

        code, _ = self._req("POST", "/api/retry", body={"id": rid}, headers=auth)
        self.assertEqual(code, 400)

        chara_bridge.t_fail({"id": rid, "reason": "一時エラー"})
        code, rres2 = self._req("POST", "/api/retry", body={"id": rid}, headers=auth)
        self.assertEqual(code, 200)
        self.assertEqual(rres2["status"], "pending")

        code, _ = self._req("POST", "/api/retry", body={"id": "20260101-000000-0000"}, headers=auth)
        self.assertEqual(code, 404)

        # InfHeartOS endpoint and startup script
        self.assertTrue((BRIDGE_DIR / "infheart_start.py").is_file())
        code, ih = self._req("POST", "/api/infheart", body={}, headers=auth)
        self.assertEqual(code, 200)
        self.assertIn(ih.get("state"), ("ready", "signin", "starting", "stopped", "no_addon", "no_blender"))

        # /api/secrets: save, masked in /api/state (no raw key leak), reject invalid provider, delete
        raw_secret = "sk-test-secret-key-9876"
        code, sec = self._req(
            "POST",
            "/api/secrets",
            body={"provider": "openai_gpt_image_26", "api_key": raw_secret},
            headers=auth,
        )
        self.assertEqual(code, 200)
        self.assertNotIn(raw_secret, json.dumps(sec))
        self.assertTrue(sec["openai_gpt_image_26"]["configured"])
        self.assertEqual(sec["openai_gpt_image_26"]["masked"], "****9876")

        code, st2 = self._req("GET", "/api/state", headers=auth)
        self.assertEqual(code, 200)
        self.assertNotIn(raw_secret, json.dumps(st2))
        self.assertTrue(st2["secrets"]["openai_gpt_image_26"]["configured"])

        code, _ = self._req(
            "POST",
            "/api/secrets",
            body={"provider": "../invalid", "api_key": "abc"},
            headers=auth,
        )
        self.assertEqual(code, 400)

        code, sec_del = self._req(
            "POST",
            "/api/secrets",
            body={"provider": "openai_gpt_image_26", "api_key": ""},
            headers=auth,
        )
        self.assertEqual(code, 200)
        self.assertFalse((sec_del.get("openai_gpt_image_26") or {}).get("configured", False))

        # GET / POST /api/project (auth, save, secret stripping, reload, invalid state)
        code, _ = self._req("GET", "/api/project")
        self.assertEqual(code, 403)

        code, p0 = self._req("GET", "/api/project", headers=auth)
        self.assertEqual(code, 200)
        self.assertFalse(p0["exists"])
        self.assertIsNone(p0["state"])

        code, psave = self._req(
            "POST",
            "/api/project",
            body={
                "state": {
                    "step": 4,
                    "charaName": "Fighter",
                    "api_key": "must-strip",
                    "nested": {"secret": "must-strip-too", "ok": 1},
                }
            },
            headers=auth,
        )
        self.assertEqual(code, 200)
        self.assertTrue(psave["ok"])
        self.assertIn("saved_at", psave)

        code, p1 = self._req("GET", "/api/project", headers=auth)
        self.assertEqual(code, 200)
        self.assertTrue(p1["exists"])
        self.assertEqual(p1["state"]["charaName"], "Fighter")
        self.assertNotIn("api_key", p1["state"])
        self.assertNotIn("secret", p1["state"]["nested"])
        self.assertEqual(p1["state"]["nested"]["ok"], 1)

        code, _ = self._req("POST", "/api/project", body={"state": "not-a-dict"}, headers=auth)
        self.assertEqual(code, 400)

        # POST /api/check_connection & GET /api/state connection
        code, conn = self._req("POST", "/api/check_connection", body={}, headers=auth)
        self.assertEqual(code, 200)
        self.assertIn("tripo_config", conn)
        self.assertIsInstance(conn["tripo_config"]["detected"], bool)
        for src in conn["tripo_config"]["sources"]:
            self.assertNotIn(":", src)
            self.assertNotIn("/", src)
            self.assertNotIn("\\", src)
        self.assertIsNotNone(conn.get("check_requested_at"))

        code, st3 = self._req("GET", "/api/state", headers=auth)
        self.assertEqual(code, 200)
        self.assertIn("connection", st3)

        # POST /api/init_folders (creates 6-folder workspace inside isolated DATA / workspace)
        code, finit = self._req("POST", "/api/init_folders", body={}, headers=auth)
        self.assertEqual(code, 200)
        self.assertTrue(finit["ok"])
        self.assertEqual(finit["total"], len(chara_bridge.WORKSPACE_FOLDERS))
        ws = Path(finit["workspace"])
        self.assertTrue((ws / "01_design" / "parts_threeview").is_dir())
        self.assertTrue((ws / "05_tripo" / "rig_returned").is_dir())
        self.assertTrue((ws / "99_work" / "iterations").is_dir())

        # POST /api/mcp_balance (set & clear)
        code, mb = self._req("POST", "/api/mcp_balance", body={"balance": 1200}, headers=auth)
        self.assertEqual(code, 200)
        self.assertEqual(mb["mcp_balance"], 1200.0)
        code, mb_clr = self._req("POST", "/api/mcp_balance", body={"balance": ""}, headers=auth)
        self.assertEqual(code, 200)
        self.assertIsNone(mb_clr["mcp_balance"])

    def test_sync_refs_and_workspace_models(self):
        import hashlib

        auth = {"X-Bridge-Token": self.token}
        ws = Path(self._tmpdir.name) / "ws"
        (ws / "01_design" / "head_hair").mkdir(parents=True, exist_ok=True)
        (ws / "01_design" / "props").mkdir(parents=True, exist_ok=True)
        (ws / "99_work" / "temp").mkdir(parents=True, exist_ok=True)
        (ws / "05_tripo" / "outfit_segmented").mkdir(parents=True, exist_ok=True)

        chara_bridge.write_json(chara_bridge.SETTINGS, {"workspace_dir": str(ws)})

        b_sheet = PNG_1X1_BYTES + b"sheet"
        b_head = PNG_1X1_BYTES + b"head3v"
        b_front = PNG_1X1_BYTES + b"front"
        b_work = PNG_1X1_BYTES + b"work"
        b_rej = PNG_1X1_BYTES + b"rejected"
        b_ribbon = PNG_1X1_BYTES + b"ribbon"

        (ws / "01_design" / "character_design_sheet.png").write_bytes(b_sheet)
        (ws / "01_design" / "head_hair" / "head_hair_3view.png").write_bytes(b_head)
        (ws / "01_design" / "head_hair" / "front.png").write_bytes(b_front)
        (ws / "99_work" / "temp" / "ignore.png").write_bytes(b_work)
        (ws / "01_design" / "rejected_concept.png").write_bytes(b_rej)

        # /api/sync_refs auto-registers design sheet + head_hair_3view (skipping front.png split, 99_work, rejected_)
        code, sync1 = self._req("POST", "/api/sync_refs", body={}, headers=auth)
        self.assertEqual(code, 200)
        self.assertTrue(sync1["ok"])
        rels = {item["source_rel"]: item for item in sync1["added"]}
        self.assertIn("01_design/character_design_sheet.png", rels)
        self.assertIn("01_design/head_hair/head_hair_3view.png", rels)
        self.assertNotIn("01_design/head_hair/front.png", rels)
        self.assertNotIn("99_work/temp/ignore.png", rels)
        self.assertNotIn("01_design/rejected_concept.png", rels)
        self.assertEqual(rels["01_design/character_design_sheet.png"]["part"], "全身")
        self.assertEqual(rels["01_design/head_hair/head_hair_3view.png"]["part"], "顔・頭")
        self.assertTrue(rels["01_design/character_design_sheet.png"]["auto"])

        # Calling again deduplicates via REFS sha1
        code, sync2 = self._req("POST", "/api/sync_refs", body={}, headers=auth)
        self.assertEqual(code, 200)
        self.assertEqual(sync2["added"], [])

        # dismissed_hashes prevents re-adding deleted auto-refs
        ribbon_path = ws / "01_design" / "props" / "ribbon.png"
        ribbon_path.write_bytes(b_ribbon)
        ribbon_sha1 = hashlib.sha1(b_ribbon).hexdigest()
        code, sync3 = self._req(
            "POST",
            "/api/sync_refs",
            body={"dismissed_hashes": [ribbon_sha1]},
            headers=auth,
        )
        self.assertEqual(code, 200)
        self.assertEqual(sync3["added"], [])

        code, sync4 = self._req("POST", "/api/sync_refs", body={}, headers=auth)
        self.assertEqual(code, 200)
        self.assertEqual(len(sync4["added"]), 1)
        self.assertEqual(sync4["added"][0]["part"], "小物・飾り")

        # /api/models + /api/workspace_file (with 99_work exclusion and traversal block)
        glb_bytes = b"glTF\x02\x00\x00\x00\x14\x00\x00\x00"
        (ws / "05_tripo" / "outfit_segmented" / "body.glb").write_bytes(glb_bytes)
        (ws / "99_work" / "temp" / "bad.glb").write_bytes(glb_bytes)

        code, mod_res = self._req("GET", "/api/models", headers=auth)
        self.assertEqual(code, 200)
        self.assertTrue(mod_res["ok"])
        names = [m["name"] for m in mod_res["models"]]
        self.assertIn("body.glb", names)
        self.assertNotIn("bad.glb", names)

        q_ok = urllib.parse.urlencode({"rel": "05_tripo/outfit_segmented/body.glb", "t": self.token})
        code, raw = self._req("GET", "/api/workspace_file?" + q_ok)
        self.assertEqual(code, 200)
        self.assertEqual(raw, glb_bytes)

        q_trav = urllib.parse.urlencode({"rel": "../data/settings.json", "t": self.token})
        code, _ = self._req("GET", "/api/workspace_file?" + q_trav)
        self.assertEqual(code, 404)

        # /api/motions + /api/motion (valid + invalid ID rejection)
        mdir = Path(self._tmpdir.name) / "motions_lib"
        mdir.mkdir(parents=True, exist_ok=True)
        (mdir / "index.json").write_text(
            json.dumps({"motions": [{"id": "K001", "name": "回し蹴り", "fps": 30, "frames": 10}]}),
            encoding="utf-8",
        )
        (mdir / "K001.json").write_text(
            json.dumps({"id": "K001", "fps": 30, "frames": 1, "hips_pos": [[0, 0, 0]], "rot": {"hips": [[0, 0, 0, 1]]}}),
            encoding="utf-8",
        )
        chara_bridge.write_json(chara_bridge.SETTINGS, {"workspace_dir": str(ws), "motion_library_dir": str(mdir)})
        code, mlist = self._req("GET", "/api/motions", headers=auth)
        self.assertEqual(code, 200)
        self.assertTrue(mlist["ok"])
        self.assertEqual(mlist["motions"][0]["id"], "K001")

        code, mitem = self._req("GET", "/api/motion?id=K001", headers=auth)
        self.assertEqual(code, 200)
        self.assertEqual(mitem["id"], "K001")

        code, _ = self._req("GET", "/api/motion?id=../secret", headers=auth)
        self.assertEqual(code, 400)
        code, _ = self._req("GET", "/api/motion?id=MISSING", headers=auth)
        self.assertEqual(code, 404)


class TestMCPTools(_IsolatedDataMixin, unittest.TestCase):
    def setUp(self):
        self._isolate_data()

    def test_mcp_tool_lifecycle(self):
        # t_guide
        guide = chara_bridge.t_guide({})
        self.assertIn("Detected 3DCharaMakeSkills-Lida:", guide)
        self.assertIn("SKILL.md", guide)

        # Create request
        req = chara_bridge.create_request(
            {
                "step": 3,
                "type": "step",
                "title": "メッシュ診断",
                "character_name": "Kitsune",
                "credit_limit": 100,
                "credit_limit_infheart": 50,
                "credit_limit_mcp": 120,
                "estimated_mcp_credits": 160,
                "plan": {"goal": "VRM", "step_checklist": ["a", "b", "c"]},
                "design_config": {
                    "model": "外部MCPサービス（Higgsfield等）",
                    "mcp_service": "Higgsfield",
                    "mcp_note": "アニメ調立ち絵",
                    "api_key": "should-be-stripped",
                },
            }
        )
        rid = req["id"]

        # t_list
        items = chara_bridge.t_list({})
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["id"], rid)

        # t_get
        detail = chara_bridge.t_get({"id": rid, "include_plan": True})
        self.assertEqual(detail["id"], rid)
        self.assertEqual(detail["plan"]["goal"], "VRM")
        self.assertEqual(detail["credit_limit_infheart"], 50.0)
        self.assertEqual(detail["credit_limit_mcp"], 120.0)
        self.assertEqual(detail["estimated_mcp_credits"], 160.0)
        self.assertIn("checklist_rule", detail)
        self.assertIn("update_project_progress", detail["checklist_rule"])
        self.assertIn("parts_policy", detail)
        self.assertIn("request_user_confirmation", detail["parts_policy"])
        self.assertIn("instruction_review_policy", detail)
        self.assertIn("request_user_confirmation", detail["instruction_review_policy"])
        self.assertIn("image_audit_policy", detail)
        self.assertIn("キャラクターデザインシート", detail["image_audit_policy"])
        self.assertIn("request_user_confirmation", detail["image_audit_policy"])
        self.assertIn("workspace_root", detail)
        self.assertIn("folder_rule", detail)
        self.assertNotIn("cleanup_rule", detail)

        # cleanup request gets cleanup_rule
        creq = chara_bridge.create_request({"step": 3, "type": "cleanup", "title": "不要データ整理診断"})
        cdetail = chara_bridge.t_get({"id": creq["id"], "include_plan": False})
        self.assertIn("cleanup_rule", cdetail)
        self.assertIn("lida_reference_check.py", cdetail["cleanup_rule"])
        self.assertIn("request_user_confirmation", cdetail["cleanup_rule"])
        chara_bridge.t_complete({"id": creq["id"], "summary": "cleanup test done"})
        self.assertEqual(detail["design_config"]["mcp_service"], "Higgsfield")
        self.assertNotIn("api_key", detail["design_config"])
        self.assertIn("external_auth", detail)
        self.assertIn("secrets_status", detail["external_auth"])
        self.assertIn("secrets_file", detail["external_auth"])
        self.assertTrue(detail["skills"]["found"])
        self.assertIn("InfHeartOS", detail["tripo_rule"])
        self.assertIn("TripoMCP", detail["tripo_rule"])
        self.assertIn("画像生成", detail["tripo_rule"])
        self.assertIn("Smartmesh P2.0", detail["tripo_rule"])
        self.assertIn("T-pose", detail["tripo_rule"])
        self.assertIn("Codex（画像生成）", detail["tripo_rule"])
        self.assertIn("infheart_cli", detail)
        self.assertIn("TripoMCP", chara_bridge.INSTRUCTIONS)
        self.assertIn("Smartmesh P2.0", chara_bridge.INSTRUCTIONS)
        self.assertIn("credit_rule", detail)

        # t_progress & request_user_confirmation (waiting_user <-> working)
        pr = chara_bridge.t_progress({"id": rid, "message": "診断を実行中"})
        self.assertTrue(pr["ok"])
        self.assertEqual(chara_bridge.load_req(rid)["status"], "working")

        tool_map_early = {n: fn for n, _, _, fn in chara_bridge.TOOLS}
        self.assertIn("request_user_confirmation", tool_map_early)
        uc = tool_map_early["request_user_confirmation"]({"id": rid, "message": "クレジット確認をお願いします"})
        self.assertTrue(uc["ok"])
        self.assertEqual(uc["status"], "waiting_user")
        self.assertEqual(chara_bridge.load_req(rid)["status"], "waiting_user")
        self.assertTrue(chara_bridge.load_connection_state()["agent_connected"])
        self.assertTrue(chara_bridge.load_connection_state()["agent_working"])

        pr_resume = chara_bridge.t_progress({"id": rid, "message": "再開します", "waiting_user": False})
        self.assertTrue(pr_resume["ok"])
        self.assertEqual(chara_bridge.load_req(rid)["status"], "working")

        # t_result (image + non-image file)
        img_src = Path(self._tmpdir.name) / "preview.png"
        img_src.write_bytes(PNG_1X1_BYTES)
        r_img = chara_bridge.t_result({"id": rid, "path": str(img_src), "label": "正面プレビュー"})
        self.assertTrue(r_img["ok"])
        self.assertTrue(r_img["shown_in_app"])

        glb_src = Path(self._tmpdir.name) / "model.glb"
        glb_src.write_bytes(b"glTF\x02\x00\x00\x00")
        r_glb = chara_bridge.t_result({"id": rid, "path": str(glb_src), "label": "出力GLB"})
        self.assertTrue(r_glb["ok"])
        self.assertTrue(r_glb["shown_in_app"])

        vrm_src = Path(self._tmpdir.name) / "avatar.vrm"
        vrm_src.write_bytes(b"glTF\x02\x00\x00\x00")
        r_vrm = chara_bridge.t_result({"id": rid, "path": str(vrm_src), "label": "出力VRM"})
        self.assertTrue(r_vrm["ok"])
        self.assertTrue(r_vrm["shown_in_app"])

        blend_src = Path(self._tmpdir.name) / "work.blend"
        blend_src.write_bytes(b"BLENDER")
        r_blend = chara_bridge.t_result({"id": rid, "path": str(blend_src), "label": "作業Blend"})
        self.assertTrue(r_blend["ok"])
        self.assertFalse(r_blend["shown_in_app"])

        # t_credits (backend split: mcp + infheart + auto-decrement mcp_balance)
        cr = chara_bridge.t_credits(
            {"id": rid, "balance": 500, "used": 40, "kind": "model", "count": 1, "model": "P2.0", "backend": "mcp"}
        )
        self.assertTrue(cr["ok"])
        self.assertEqual(cr["credits"]["mcp_balance"], 500.0)
        self.assertEqual(chara_bridge.load_req(rid)["credits_used_mcp"], 40.0)

        cr_dec = chara_bridge.t_credits(
            {"id": rid, "used": 130, "kind": "model", "count": 1, "backend": "mcp"}
        )
        self.assertTrue(cr_dec["ok"])
        self.assertEqual(cr_dec["credits"]["mcp_balance"], 370.0)

        cr_ih = chara_bridge.t_credits(
            {"id": rid, "balance": 2300, "used": 15, "kind": "image", "count": 1, "backend": "infheart"}
        )
        self.assertTrue(cr_ih["ok"])
        self.assertEqual(cr_ih["credits"]["balance"], 2300.0)
        self.assertEqual(chara_bridge.load_req(rid)["credits_used_infheart"], 15.0)

        # update_project_progress & t_complete auto-check
        tool_map_upd = {n: fn for n, _, _, fn in chara_bridge.TOOLS}
        self.assertIn("update_project_progress", tool_map_upd)
        up_res = tool_map_upd["update_project_progress"](
            {
                "step": 3,
                "checked_indices": [0, 2],
                "diag_updates": {
                    "mesh": {"status": "済", "note": "OK"},
                    "chin": {"status": "済", "note": "H/W OK"},
                },
            }
        )
        self.assertTrue(up_res["ok"])
        proj = json.loads(chara_bridge.PROJECT.read_text(encoding="utf-8"))
        self.assertTrue(proj["checks"]["3"][0])
        self.assertTrue(proj["checks"]["3"][2])
        self.assertEqual(proj["diag"]["mesh"]["status"], "済")
        self.assertEqual(proj["diag"]["chin"]["status"], "済")
        self.assertEqual(proj["diag"]["chin"]["note"], "H/W OK")

        # t_complete with check_all
        comp = chara_bridge.t_complete(
            {"id": rid, "summary": "5項目診断完了", "check_all": True, "diag_updates": {"eye": {"status": "済"}}}
        )
        self.assertTrue(comp["ok"])
        self.assertEqual(chara_bridge.load_req(rid)["status"], "done")
        proj2 = json.loads(chara_bridge.PROJECT.read_text(encoding="utf-8"))
        self.assertTrue(all(proj2["checks"]["3"]))
        self.assertEqual(proj2["diag"]["eye"]["status"], "済")

        # t_fail on second request
        req2 = chara_bridge.create_request({"step": 4, "title": "失敗ケース"})
        fl = chara_bridge.t_fail({"id": req2["id"], "reason": "テスト失敗"})
        self.assertTrue(fl["ok"])
        self.assertEqual(chara_bridge.load_req(req2["id"])["status"], "error")

        # report_connection_status + t_wait tripo_check_needed
        w1 = chara_bridge.t_wait({"timeout_seconds": 0})
        self.assertTrue(w1.get("tripo_check_needed"))

        tool_map = {n: fn for n, _, _, fn in chara_bridge.TOOLS}
        self.assertIn("report_connection_status", tool_map)
        rc = tool_map["report_connection_status"](
            {"agent_name": "Antigravity", "tripo_state": "ready", "tripo_note": "OK", "credits": 777}
        )
        self.assertTrue(rc.get("ok"))
        cs = chara_bridge.load_connection_state()
        self.assertFalse(cs["agent_connected"])
        self.assertEqual(cs["agent_state"], "stopped")
        self.assertEqual(cs["tripo_state"], "ready")
        self.assertEqual(cs["agent_name"], "Antigravity")
        self.assertEqual(chara_bridge.load_credits()["balance"], 777.0)

        # Fresh WAIT_HB -> listening
        chara_bridge.write_json(chara_bridge.WAIT_HB, {"t": 1e12, "pid": 12345})
        cs_listen = chara_bridge.load_connection_state()
        self.assertTrue(cs_listen["wait_active"])
        self.assertTrue(cs_listen["agent_connected"])
        self.assertEqual(cs_listen["agent_state"], "listening")
        chara_bridge.WAIT_HB.unlink()

        # Codex detection via agent_name
        tool_map["report_connection_status"]({"agent_name": "Codex", "tripo_state": "ready"})
        cs_codex = chara_bridge.load_connection_state()
        self.assertTrue(cs_codex["is_codex"])

        w2 = chara_bridge.t_wait({"timeout_seconds": 0})
        self.assertFalse(w2.get("tripo_check_needed"))

    def test_step4_substep_and_full_check_counts(self):
        # 4-3 sub-step request with check_all=True marks only index 6 out of 7
        req_sub = chara_bridge.create_request(
            {
                "step": 4,
                "type": "step",
                "title": "Step 4-3",
                "plan": {"step4_sub_check_indices": [6]},
            }
        )
        comp_sub = chara_bridge.t_complete({"id": req_sub["id"], "summary": "4-3 done", "check_all": True})
        self.assertTrue(comp_sub["ok"])
        proj_sub = json.loads(chara_bridge.PROJECT.read_text(encoding="utf-8"))
        checks4_sub = proj_sub["checks"]["4"]
        self.assertEqual(len(checks4_sub), 7)
        self.assertEqual(checks4_sub, [False, False, False, False, False, False, True])

        # Full Step 4 request (no step4_sub_check_indices) with check_all=True marks all 7
        req_full = chara_bridge.create_request(
            {
                "step": 4,
                "type": "step",
                "title": "Step 4 Full",
                "plan": {"goal": "Complete Step 4"},
            }
        )
        comp_full = chara_bridge.t_complete({"id": req_full["id"], "summary": "Step 4 done", "check_all": True})
        self.assertTrue(comp_full["ok"])
        proj_full = json.loads(chara_bridge.PROJECT.read_text(encoding="utf-8"))
        self.assertEqual(proj_full["checks"]["4"], [True] * 7)


class TestInfHeartConnection(_IsolatedDataMixin, unittest.TestCase):
    def setUp(self):
        self._isolate_data()
        self.state = {
            "token": "test-ih-token",
            "init_count": 0,
            "tool_count": 0,
            "sessions": set(),
            "used_sids": [],
            "force_fail": False,
        }
        st = self.state

        class MockMCPHandler(BaseHTTPRequestHandler):
            def log_message(self, _fmt, *_args):
                return

            def _send_json(self, code, payload, extra_headers=None):
                body = json.dumps(payload).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                for k, v in (extra_headers or {}).items():
                    self.send_header(k, v)
                self.end_headers()
                self.wfile.write(body)

            def do_POST(self):
                if self.headers.get("Authorization") != f"Bearer {st['token']}":
                    self._send_json(401, {"error": "Unauthorized"})
                    return
                n = int(self.headers.get("Content-Length", "0"))
                req = json.loads(self.rfile.read(n).decode("utf-8"))
                method = req.get("method")
                rid = req.get("id")
                if method == "initialize":
                    st["init_count"] += 1
                    sid = f"sess-{st['init_count']}"
                    st["sessions"].add(sid)
                    self._send_json(
                        200,
                        {"jsonrpc": "2.0", "id": rid, "result": {"protocolVersion": "2025-06-18"}},
                        {"Mcp-Session-Id": sid},
                    )
                    return
                if method == "notifications/initialized":
                    sid = self.headers.get("Mcp-Session-Id", "")
                    if sid not in st["sessions"]:
                        self._send_json(404, {"error": "Unknown session"})
                        return
                    self.send_response(202)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                if method == "tools/call":
                    if st["force_fail"]:
                        self._send_json(503, {"error": "Blender busy"})
                        return
                    sid = self.headers.get("Mcp-Session-Id", "")
                    if sid not in st["sessions"]:
                        self._send_json(404, {"error": "Unknown session"})
                        return
                    st["tool_count"] += 1
                    st["used_sids"].append(sid)
                    text = json.dumps({"account": {"logged_in": True, "credits": 123.0}})
                    self._send_json(
                        200,
                        {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": text}]}},
                    )
                    return
                self._send_json(404, {"error": "Unknown method"})

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), MockMCPHandler)
        self.thread = threading.Thread(target=self.srv.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self._stop_srv)

        self.port = self.srv.server_address[1]
        chara_bridge.IH_CONN.write_text(
            json.dumps({"endpoint": f"http://127.0.0.1:{self.port}/mcp", "token": st["token"]}),
            encoding="utf-8",
        )

    def _stop_srv(self):
        self.srv.shutdown()
        self.srv.server_close()
        self.thread.join(timeout=2)

    def test_session_reuse_and_auto_reinit_on_404(self):
        for _ in range(3):
            out = chara_bridge.infheart_call("get_infheartos_capabilities")
            self.assertEqual(out["account"]["credits"], 123.0)
        self.assertEqual(self.state["init_count"], 1)
        self.assertEqual(self.state["tool_count"], 3)
        self.assertEqual(self.state["used_sids"], ["sess-1", "sess-1", "sess-1"])

        # Drop session on server -> automatic 404 recovery with single re-initialize
        self.state["sessions"].clear()
        out2 = chara_bridge.infheart_call("get_infheartos_capabilities")
        self.assertEqual(out2["account"]["credits"], 123.0)
        self.assertEqual(self.state["init_count"], 2)
        self.assertEqual(self.state["tool_count"], 4)
        self.assertEqual(self.state["used_sids"][-1], "sess-2")

    def test_status_cache_ttl_and_grace_hysteresis(self):
        orig_addon = chara_bridge.infheart_addon
        orig_blender = chara_bridge.find_blender
        chara_bridge.infheart_addon = lambda: Path("C:/Fake/InfHeartOS")
        chara_bridge.find_blender = lambda: Path("C:/Fake/blender.exe")
        self.addCleanup(lambda: setattr(chara_bridge, "infheart_addon", orig_addon))
        self.addCleanup(lambda: setattr(chara_bridge, "find_blender", orig_blender))

        st1 = chara_bridge.infheart_status()
        self.assertEqual(st1["state"], "ready")
        self.assertEqual(st1["credits"], 123.0)
        self.assertEqual(self.state["tool_count"], 1)

        # Cached within 15s TTL
        st2 = chara_bridge.infheart_status()
        self.assertEqual(st2["state"], "ready")
        self.assertEqual(self.state["tool_count"], 1)

        # force=True bypasses cache
        st3 = chara_bridge.infheart_status(force=True)
        self.assertEqual(st3["state"], "ready")
        self.assertEqual(self.state["tool_count"], 2)

        # Temporary failure stays ready (reconnecting=True) for 1st & 2nd failure, then stopped on 3rd
        self.state["force_fail"] = True
        chara_bridge.IH["cache_at"] = time.time() - 20.0
        f1 = chara_bridge.infheart_status()
        self.assertEqual(f1["state"], "ready")
        self.assertTrue(f1.get("reconnecting"))

        chara_bridge.IH["cache_at"] = time.time() - 10.0
        f2 = chara_bridge.infheart_status()
        self.assertEqual(f2["state"], "ready")
        self.assertTrue(f2.get("reconnecting"))

        chara_bridge.IH["cache_at"] = time.time() - 10.0
        f3 = chara_bridge.infheart_status()
        self.assertEqual(f3["state"], "stopped")
        self.assertTrue(f3.get("reason"))


class TestAuditGatesAndRefactoring(_IsolatedDataMixin, unittest.TestCase):
    def setUp(self):
        self._isolate_data()

    def test_quality_audit_gates_and_8_point_diagnostics(self):
        req = chara_bridge.create_request({"step": 8, "title": "表情監査"})
        fa = chara_bridge.for_agent(req)
        gates = fa.get("quality_audit_gates", "")
        self.assertIn("真横90°", gates)
        self.assertIn("顎段差", gates)
        self.assertIn("1:1等倍・非クロップ", gates)
        self.assertIn("両目端〜端", gates)
        self.assertIn("パック済みテクスチャ先祖返り", gates)
        self.assertIn("極小UV三角形", gates)
        self.assertIn("WebGL", gates)
        self.assertIn("視線追従", gates)

        expected_keys = ("mesh", "chin", "penetration", "material", "bone", "hand", "eye", "expression")
        self.assertEqual(chara_bridge.DIAG_KEYS, expected_keys)
        upd_tool = next(d for n, d, _, _ in chara_bridge.TOOLS if n == "update_project_progress")
        self.assertIn("8-point", upd_tool)

        diag_payload = {k: {"status": "ok", "note": f"{k}-ok"} for k in expected_keys}
        diag_payload["unknown_key"] = {"status": "ng", "note": "ignored"}
        res = chara_bridge.t_update_progress({"step": 8, "diag_updates": diag_payload})
        for k in expected_keys:
            self.assertEqual(res["diag"][k]["status"], "ok")
        self.assertNotIn("unknown_key", res["diag"])

    def test_dynamic_checklist_length_bool_exclusion_and_step4_guard(self):
        # bool must not be coerced to int index 1
        res = chara_bridge.t_update_progress({"step": 2, "checked_indices": [True, False, 0]})
        self.assertEqual(res["checks"]["2"], [True])

        # plan.step_checklist length takes precedence over static STEP_CHECK_COUNTS
        custom_list = [f"item-{i}" for i in range(9)]
        req_s5 = chara_bridge.create_request({
            "step": 5,
            "title": "リグ検証",
            "plan": {
                "step_checklist": custom_list,
                # Even if leftover step4_sub_check_indices exists, step != 4 must ignore it
                "step4_sub_check_indices": [0, 1],
            },
        })
        comp = chara_bridge.t_complete({"id": req_s5["id"], "summary": "done", "check_all": True})
        self.assertEqual(comp["project_updated"]["checks"]["5"], [True] * 9)

    def test_no_private_absolute_paths_in_bridge_modules(self):
        import re

        bridge_dir = Path(chara_bridge.__file__).resolve().parent
        pattern = re.compile(r"[C-Z]:\\【|Users\\Lida", re.IGNORECASE)
        checked = 0
        for py in sorted(bridge_dir.glob("*.py")):
            checked += 1
            text = py.read_text(encoding="utf-8")
            self.assertIsNone(pattern.search(text), f"Private absolute path found in {py.name}")
        self.assertGreaterEqual(checked, 5)

    def test_step8_substeps_and_facial_staged_policy(self):
        self.assertEqual(chara_bridge.STEP_CHECK_COUNTS[8], 11)
        req81 = chara_bridge.create_request({
            "step": 8,
            "title": "8-1 基本表情",
            "plan": {
                "step8_sub": "8-1",
                "step8_sub_check_indices": [0, 1, 2, 3, 4, 5, 6],
                "step_checklist": [f"s8-{i}" for i in range(11)],
            },
        })
        fa = chara_bridge.for_agent(req81)
        pol = fa.get("facial_staged_policy", "")
        self.assertIn("8-1", pol)
        self.assertIn("8-2", pol)
        self.assertIn("①4層ボーン基盤", pol)
        self.assertIn("②目・眉系", pol)
        self.assertIn("③頬・鼻・顎系", pol)
        self.assertIn("④口・唇・舌系", pol)

        # 8-1 completion marks only 0..6 and leaves 7..10 unchecked
        comp1 = chara_bridge.t_complete({"id": req81["id"], "summary": "8-1 done", "check_all": True})
        self.assertEqual(comp1["project_updated"]["checks"]["8"], [True] * 7)

        # 8-2 completion merges 7..10 without clearing 0..6
        req82 = chara_bridge.create_request({
            "step": 8,
            "title": "8-2 ARKit 52種 / フェイシャルリグ",
            "plan": {
                "step8_sub": "8-2",
                "step8_sub_check_indices": [7, 8, 9, 10],
                "step_checklist": [f"s8-{i}" for i in range(11)],
            },
        })
        comp2 = chara_bridge.t_complete({"id": req82["id"], "summary": "8-2 done", "check_all": True})
        self.assertEqual(comp2["project_updated"]["checks"]["8"], [True] * 11)


class TestStandaloneBundle(_IsolatedDataMixin, unittest.TestCase):
    """The repository alone (no adjacent Skills, no motion library elsewhere) must work."""

    def setUp(self):
        self._isolate_data()
        self._orig_root = chara_bridge.ROOT
        self.addCleanup(lambda: setattr(chara_bridge, "ROOT", self._orig_root))

    def test_repository_ships_skills_model_and_motions(self):
        sk = ROOT / "skills" / "lida-avatar-workflow"
        self.assertTrue((sk / "SKILL.md").is_file())
        self.assertTrue(list((sk / "scripts").glob("lida_*.py")))
        self.assertTrue((sk / "assets" / "model-reference" / "fighter" / "Fighter-Reference-r1.vrm").is_file())
        idx = json.loads((ROOT / "motions" / "index.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(idx["motions"]), 28)
        for m in idx["motions"]:
            self.assertTrue((ROOT / "motions" / (m["id"] + ".json")).is_file(), m["id"])
        self.assertTrue((ROOT / "motions" / "PROP_sword.json").is_file())
        self.assertTrue((sk / "assets" / "model-reference" / "elyse" / "Elyse-Reference-r1.blend").is_file())
        kz = ROOT / "addons" / "kanzashi"
        self.assertTrue(list(kz.glob("Kanzashi-addon-*.zip")))
        self.assertTrue((kz / "scripts" / "kanzashi_run.py").is_file())
        self.assertTrue((kz / "scripts" / "kanzashi_guard.py").is_file())
        self.assertTrue((kz / "scripts" / "LICENSE").is_file())

    def test_bundled_references_and_kanzashi_are_detected(self):
        refs = chara_bridge.detect_skills()["reference_models"]
        self.assertIn("Fighter-Reference-r1.vrm", refs)
        self.assertIn("Elyse-Reference-r1.blend", refs)
        kz = chara_bridge.detect_kanzashi()
        self.assertTrue(kz["found"] and kz["bundled"])
        self.assertEqual(kz["version"], "0.4.2")
        self.assertTrue(Path(kz["addon_zip"]).is_file())

    def test_bundled_motions_are_found_without_settings(self):
        self.assertEqual(chara_bridge._workspace.find_motion_dir().resolve(), (ROOT / "motions").resolve())
        self.assertGreaterEqual(len(chara_bridge.list_motions()["motions"]), 28)

    def test_standalone_app_uses_bundled_skills_and_seeds_sample(self):
        tmp = Path(self._tmpdir.name)
        app = tmp / "Downloads" / "3DCharaMakeStudio"  # no adjacent Skills, no work folders next to it
        sk = app / "skills" / "lida-avatar-workflow"
        (sk / "scripts").mkdir(parents=True)
        (sk / "SKILL.md").write_text("# skill", encoding="utf-8")
        (sk / "scripts" / "lida_model_tools.py").write_text("", encoding="utf-8")
        ref = sk / "assets" / "model-reference" / "fighter"
        ref.mkdir(parents=True)
        (ref / "Fighter-Reference-r1.vrm").write_bytes(b"glTF-dummy")
        (tmp / "Downloads" / "other.vrm").write_bytes(b"not mine")
        chara_bridge.ROOT = app

        det = chara_bridge.detect_skills()
        self.assertTrue(det["found"])
        self.assertTrue(det["bundled"])
        self.assertTrue(det["has_reference_vrm"])
        self.assertEqual(chara_bridge.workspace_root().resolve(), (chara_bridge.DATA / "workspace").resolve())

        self.assertEqual(chara_bridge._workspace.seed_sample_models(), ["Fighter-Reference-r1.vrm"])
        self.assertEqual(chara_bridge._workspace.seed_sample_models(), [])  # only once
        names = [m["name"] for m in chara_bridge.list_workspace_models()["models"]]
        self.assertEqual(names, ["Fighter-Reference-r1.vrm"])  # the Downloads folder is not scanned

    def test_neighbouring_work_folder_is_kept_and_not_seeded(self):
        tmp = Path(self._tmpdir.name)
        app = tmp / "chara" / "3DCharaMakeStudio"
        app.mkdir(parents=True)
        (tmp / "chara" / "02_model_final").mkdir()
        chara_bridge.ROOT = app
        self.assertEqual(chara_bridge.workspace_root().resolve(), (tmp / "chara").resolve())
        self.assertEqual(chara_bridge._workspace.seed_sample_models(), [])


if __name__ == "__main__":
    unittest.main()
