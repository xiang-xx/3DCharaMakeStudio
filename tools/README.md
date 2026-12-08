# Free image backends

## Quick start

```sh
cd /Users/xiang/apps/3DCharaMakeStudio
python3 tools/free_image.py \
  --prompt "anime character concept art, full body, front view, light background" \
  --out data/workspace/01_design/concept_v1.jpg \
  --width 1024 --height 1024
```

The script writes the image and prints JSON with the final path. If the requested
suffix does not match the returned bytes (JPEG/PNG/WebP), it corrects the extension.

## Providers

### Cloudflare Workers AI (recommended)

- Free tier: 10,000 Neurons/day; FLUX.1 [schnell] (~50–500 images/day depending on steps/size).
- Needs a free Cloudflare account, an Account ID, and an API token with Workers AI access.
- Store the token locally (never in the repo):

```sh
mkdir -p ~/.config/free-image
chmod 700 ~/.config/free-image
cat > ~/.config/free-image/cloudflare.json <<'EOF'
{"account_id":"YOUR_ACCOUNT_ID","api_token":"YOUR_API_TOKEN"}
EOF
chmod 600 ~/.config/free-image/cloudflare.json
```

Then:

```sh
python3 tools/free_image.py --provider cloudflare --prompt "..." --out /tmp/cf.jpg --steps 4
```

Cloudflare FLUX.1 [schnell] accepts only `prompt` and `steps`; it outputs a
1024×1024 JPEG. `--width` / `--height` / `--seed` apply to Pollinations only.

Alternatively set `CF_ACCOUNT_ID` / `CF_API_TOKEN`.

### Pollinations.ai (fallback, no key)

- No API key, but the free lane is heavily rate-limited (HTTP 402 / watermark).
- One image succeeded during testing; an immediate second request returned 402.
- Use for a quick draft, not batch production.

```sh
python3 tools/free_image.py --provider pollinations --prompt "..." --out /tmp/pollinations.jpg
```

`auto` (default) tries Cloudflare first when configured, then Pollinations.

## Google Nano Banana / Gemini

- **AI Studio web UI is free for interactive image generation**; download the PNG and
  drag it into 3DCharaMakeStudio.
- Gemini **API** image generation is billed, not a free API tier; there is no free
  automatic Google image backend here.

## Using the generated images with the app

1. Generate into `data/workspace/01_design/` (or drag into the app's reference area).
2. In Step 1/3 choose **外部MCPサービス（Higgsfield等）** as the model and write
   `Free image: Cloudflare/Pollinations` in the service/note fields.
3. The agent can call `tools/free_image.py` and attach the result with `add_result`.
