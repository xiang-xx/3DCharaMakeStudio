#!/usr/bin/env python3
"""Generate an image with a free backend.

Providers:
  cloudflare  Workers AI FLUX.1 [schnell] (free daily neurons; needs account id + token)
  pollinations  Pollinations.ai (no key; rate-limited/watermarked fallback)

Config for Cloudflare (optional):
  ~/.config/free-image/cloudflare.json  {"account_id":"...","api_token":"..."}  (mode 600)
  or env CF_ACCOUNT_ID / CF_API_TOKEN

Usage:
  python3 tools/free_image.py --prompt "..." --out image.png [--width 1024 --height 1024]
  python3 tools/free_image.py --prompt "..." --out image.png --provider pollinations
"""
import argparse
import base64
import json
import os
import random
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/158 Safari/537.36"


def _cf_config():
    env_id = os.environ.get("CF_ACCOUNT_ID", "").strip()
    env_tok = os.environ.get("CF_API_TOKEN", "").strip()
    if env_id and env_tok:
        return env_id, env_tok
    p = Path.home() / ".config" / "free-image" / "cloudflare.json"
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        return str(d.get("account_id", "")).strip(), str(d.get("api_token", "")).strip()
    except Exception:
        return "", ""


def cloudflare(prompt, width, height, steps, seed, timeout):
    account_id, token = _cf_config()
    if not account_id or not token:
        raise RuntimeError("cloudflare not configured")
    model = os.environ.get("CF_IMAGE_MODEL", "@cf/black-forest-labs/flux-1-schnell")
    url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/{model}"
    # FLUX.1 [schnell] on Workers AI accepts only prompt/steps; seed/width/height
    # are rejected by its input schema (HTTP 400).
    body = {"prompt": prompt, "steps": max(1, min(8, steps))}
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={"Authorization": "Bearer " + token, "Content-Type": "application/json", "User-Agent": UA},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read()
    try:
        data = json.loads(raw)
    except Exception:
        raise RuntimeError("cloudflare returned non-JSON")
    if not data.get("success"):
        errs = data.get("errors") or []
        raise RuntimeError("cloudflare error: " + (json.dumps(errs)[:300] if errs else "unknown"))
    img = (data.get("result") or {}).get("image") or ""
    if isinstance(img, str) and img.startswith("data:"):
        img = img.split(",", 1)[-1]
    if not img:
        raise RuntimeError("cloudflare returned no image")
    return base64.b64decode(img), "cloudflare"


def pollinations(prompt, width, height, seed, timeout):
    q = urllib.parse.quote(prompt, safe="")
    params = {
        "width": str(width),
        "height": str(height),
        "model": os.environ.get("POLLINATIONS_MODEL", "flux"),
        "nologo": "true",
    }
    if seed is not None:
        params["seed"] = str(seed)
    url = f"https://image.pollinations.ai/prompt/{q}?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "image/*"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        ctype = r.headers.get("Content-Type", "")
        raw = r.read()
    if not ctype.startswith("image/") or len(raw) < 1000:
        raise RuntimeError("pollinations returned no image (HTTP content-type=%s, bytes=%d)" % (ctype, len(raw)))
    return raw, "pollinations"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prompt", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--width", type=int, default=1024)
    ap.add_argument("--height", type=int, default=1024)
    ap.add_argument("--steps", type=int, default=4)
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--provider", choices=["auto", "cloudflare", "pollinations"], default="auto")
    ap.add_argument("--timeout", type=int, default=180)
    args = ap.parse_args()

    out = Path(args.out).expanduser()
    out.parent.mkdir(parents=True, exist_ok=True)
    if args.seed is None:
        args.seed = random.randint(1, 2**31 - 1)

    attempts = []
    data = None
    provider = None
    if args.provider in ("auto", "cloudflare"):
        attempts.append(("cloudflare", lambda: cloudflare(args.prompt, args.width, args.height, args.steps, args.seed, args.timeout)))
    if args.provider in ("auto", "pollinations"):
        attempts.append(("pollinations", lambda: pollinations(args.prompt, args.width, args.height, args.seed, args.timeout)))

    last = None
    for name, fn in attempts:
        for i in range(2):
            try:
                data, provider = fn()
                break
            except Exception as e:  # noqa: BLE001
                last = e
                if isinstance(e, urllib.error.HTTPError) and e.code == 402:
                    retry = e.headers.get("Retry-After", "") if e.headers else ""
                    msg = "HTTP 402 (free-tier rate limit"
                    msg += (", retry after %ss" % retry) if retry else ""
                    msg += ")"
                    print(f"[free_image] {name} attempt {i+1} failed: {msg}", file=sys.stderr)
                else:
                    print(f"[free_image] {name} attempt {i+1} failed: {e}", file=sys.stderr)
                time.sleep(1.5 * (i + 1))
        if data:
            break
    if not data:
        print(json.dumps({"ok": False, "error": str(last or "no provider configured")}, ensure_ascii=False))
        return 1

    if data[:8] == b"\x89PNG\r\n\x1a\n":
        actual = ".png"
    elif data[:2] == b"\xff\xd8":
        actual = ".jpg"
    elif data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        actual = ".webp"
    else:
        actual = ".png"
    if out.suffix.lower() not in (actual, ".jpeg" if actual == ".jpg" else actual):
        out = out.with_suffix(actual)
    out.write_bytes(data)
    print(json.dumps({"ok": True, "provider": provider, "path": str(out), "bytes": len(data), "seed": args.seed}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
