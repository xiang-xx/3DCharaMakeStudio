# Lida3DCharaMakeStudio

[日本語](README.md) · English

![Lida3DCharaMakeStudio](docs/ogp.png)

An app that guides 3D character production through **10 steps**, from settling the character design to the final inspection.
Based on the production procedures of [3DCharaMakeSkills-Lida](https://github.com/Lida-V/3DCharaMakeSkills-Lida), it sends each step to an AI agent (Claude Code, Codex, and others) and drives work in **Tripo InfHeartOS (images), TripoMCP (3D), and Blender**.

> The app's screens and the agent guide are in Japanese.

## How-to video (about 1 minute, Japanese narration)

<a href="docs/howto.mp4"><img src="docs/howto_thumb.jpg" alt="Watch the how-to video" width="560"></a>

Starting the app, the 10 steps and sending requests to an agent, hair fixes with Kanzashi, 3D eyeballs, nail modeling, facial rigs, the 3D view, and export — in one minute ([docs/howto.mp4](docs/howto.mp4)).

## Features

- **Everything in one download**: bundles the skill from [3DCharaMakeSkills-Lida](https://github.com/Lida-V/3DCharaMakeSkills-Lida) 1.16.0, two reference models (Fighter VRM 1.0 and an Elyse Blend with a facial rig), the Kanzashi 0.4.2 hair-strand add-on, and 28 motions plus a sword for preview playback. Agent connection and the 3D view work right after downloading.
- **Runs from a single HTML file**: double-click `3DCharaMakeStudio.html`. Planning, checklists, and request text need no installation.
- **A guide for all 10 steps**: each step has its tasks, inspection checklist, and request text. Steps can be worked on independently, one inspection unit at a time.
- **Send requests with a button**: with the local bridge / MCP connected, the "send this step to the agent" button sends the request directly, and progress, inspection images, and models come back to the app.
- **Automatic settings from motion and quality**: choose a motion level and a quality target at the start, and the plan, diagnostics, and depth of rig and penetration fixes for each step are adjusted.
- **3D view**: rotate the models you made (`.glb` / `.vrm`) and check toon shading, expressions, hand poses, and motions on the spot.
- **An 8-item diagnostic board**: tracks mesh, chin, penetration, material, bones, hands, eyes, and expressions as unchecked / needed / not needed / on hold / done, updated automatically from the agent's reports.
- **Safe by default**: extra instructions are not run as-is; the agent first assesses their effect on later steps and confirms your intent. Credit limits and cleanup of unused data also wait for your approval.

## Getting started

### Option 1: open the HTML file (no setup)

1. Double-click `3DCharaMakeStudio.html` to open it in a browser.
2. Enter the character name, motion level, and quality at the top, then go through Steps 1–10.
3. Press "📋 依頼文をコピー" (copy request text) and paste it into your agent.

### Option 2: connect an agent with the local bridge (recommended)

1. Open `start-bridge.cmd` (or run `python bridge/chara_bridge.py serve --open`). The browser opens `http://127.0.0.1:8766/`.
2. Register the MCP server `3d-chara-make-studio` once.

   **Claude Code:**
   ```sh
   claude mcp add 3d-chara-make-studio -- python "<this folder>/bridge/chara_bridge.py" mcp
   ```

   **JSON settings (common to MCP clients):**
   ```json
   {
     "mcpServers": {
       "3d-chara-make-studio": {
         "command": "python",
         "args": ["<this folder>/bridge/chara_bridge.py", "mcp"]
       }
     }
   }
   ```

3. Tell your agent once: "**3Dキャラメイクスタジオを待ち受けて**" (wait for requests from 3D Chara Make Studio). After that, press the "🚀 この工程をエージェントへ依頼する" button in the app to proceed.

Agents without MCP can use the same features with `python bridge/chara_bridge.py wait` and `python bridge/chara_bridge.py tool <tool name> <JSON | @file>`. For details, see the [agent guide](docs/AGENT_GUIDE.ja.md) (Japanese).

## Requirements

| Purpose | Requirements |
|---|---|
| Planning, checklists, copying request text | A recent web browser |
| Agent connection (bridge / MCP) | Python 3.9 or later (standard library only) and an agent such as Claude Code or Codex |
| Image and 3D generation, fixes in Blender | [Blender](https://www.blender.org/), TripoMCP (3D), the [Tripo InfHeartOS](https://infheart.tripo3d.ai/en/index.html) add-on (images), a Tripo account and credits |
| Hair strand splitting (optional) | [Kanzashi](https://github.com/Lida-V/Kanzashi) 0.4.2, bundled in [addons/kanzashi/](addons/kanzashi/README.md) (just install it in Blender) |

## The 10 steps

| Step | Step name | Main work |
|---|---|---|
| 1 | Character design | Make design proposals from notes or your own illustrations and choose one (default: Midjourney via Tripo InfHeartOS) |
| 2 | Production plan and quality target | Decide the plan and the required diagnostics from use, motion, and quality |
| 3 | Turnarounds and splitting → rough 3D in one pass | Make the design sheet and turnarounds, then generate 3D for the full body, the head with hair, and accessories |
| 4-1 | Assembly and rough 3D inspection | Assemble the parts and inspect the received 3D |
| 4-2 | Shape fixes, eyeballs / clothing, hair strands | Chin and outline fixes, **rebuilding flat eyes as 3D eyeballs**, optional clothing fitted to the skin, **splitting and bending hair strands with Kanzashi** |
| 4-3 | Base retexture (before rigging) | Retexture the hair, face, eyes, upper body, lower body, and so on |
| 5 | Auto-rig, skeleton, weights | Receive Tripo's auto-rig and adjust joints and weights |
| 6 | Hand and finger rig, grip fixes | Make the hand close naturally from open to fist; optional **nail modeling and nail design** |
| 7 | Accessories, costume, penetration fixes | Fix secondary motion, accessories, and costume penetration |
| 8-1 | Expressions, mouth, eyelashes (basic) | Finish vowel, blink, and emotion expressions plus the mouth, teeth, and eyelashes |
| 8-2 | Expression expansion (optional) | Extend to **Perfect Sync (52 ARKit shapes)** or a **facial rig with full expressions** |
| 9 | Targeted retexture, materials, finish | Retexture only the changed parts and finish the materials |
| 10 | Merge, export, final inspection | Choose **VRM 1.0 / Unity / Unreal Engine / Blender**, export, and do the final check |

The expression level (standard / Perfect Sync / facial rig with full expressions / neutral face only) is chosen in Step 8, and the export targets (multiple allowed) in Step 10. Both can be changed by hand from the automatic settings.

## 3D view

The "🧊 3Dビュー（現在時点）" (3D view) tab lists `.glb` / `.vrm` files from the workspace (`02_model_final`, `05_tripo`, and others) and recent request results; click one to open it.

- **Display**: the default is **AngelToon (toon) shading on a crystal background**. You can switch to normal, gray, matte, normals, or wireframe, and adjust AngelToon's outline and two-step shading with sliders.
- **Expressions and hands**: try expressions (smile, anger, sadness, surprise, blink, a/i/u) and hand poses (open, fist, peace, point, pinch).
- **Look at the camera**: "🧭 首をカメラへ" and "👁 視線をカメラへ" turn the neck, head, and eyes (on models with eye bones) toward the camera, also during motion playback.
- **Motions and poses**: walk, stand, gestures, dance, jumps, sword dance, martial arts, and five signature poses. Feet are pinned to the floor during contact, and the legs are re-solved so they do not slide on models with different proportions.
- **Sword**: the sword-dance clips (guard, vertical cut, double diagonal cut, horizontal sweep, thrust) play with a sword in hand, with the left hand on the hilt during two-handed grips. The "⚔ 剣" button at the top right adds or removes the sword in other motions.
- **Bundled sample**: the first time the bridge starts, it places the bundled Fighter reference model (`Fighter-Reference-r1.vrm`, VRM 1.0) in the workspace (`data/workspace/02_model_final/`) so you can try things right away. It does not do this when the workspace already has a model or when you set your own workspace (redistribution and sale of modified versions of the model are prohibited; see [MODEL-TERMS](skills/lida-avatar-workflow/assets/model-reference/fighter/MODEL-TERMS.en.md)).
- **Reference models for the agent**: besides the Fighter VRM, the editable Elyse Blend (`skills/lida-avatar-workflow/assets/model-reference/elyse/Elyse-Reference-r1.blend`, Blender 5.3, 109 bones, 138 face shape keys, 1,334 drivers) is bundled so the agent can study how the facial rig and expressions are built. It does not appear in the 3D view ([README](skills/lida-avatar-workflow/assets/model-reference/elyse/README.en.md)).

The 28 motions and the sword shape are bundled in [motions/](motions/README.md) (`motion_library_dir` in `data/settings.json` takes precedence if set). **The 14 motions whose IDs start with M are non-commercial only** because of the terms of the tools used to extract them (the 14 K/P/S motions and the sword may be used commercially). They are rebuilt with `bridge/convert_motions.py` (source data → JSON), `bridge/pose_motions.py` (signature poses), and `bridge/sword_motions.py` (sword motions and shape).

## Roles of image and 3D generation

<details>
<summary>Images = Tripo InfHeartOS / 3D = TripoMCP, in detail</summary>

- **Images (Steps 1 and 3)**: Step 1 defaults to `Midjourney（Tripo InfHeartOS）`. Step 3 defaults to `GPT-Image 2.6（APIキー）` and can be switched to `Codex（画像生成）`, `GPT-Image 2.6 / 2.5（Tripo InfHeartOS）`, `NanoBanana Pro（Tripo InfHeartOS）`, or an external MCP service (Higgsfield and others). When the connected agent is Codex, `Codex（画像生成）` is chosen automatically for Steps 1 and 3.
- **Step 3 flow**: from the chosen concept, make a formal character design sheet (plain background, front/back/side, costume structure, accessory breakdown, palette), then generate 3D in this order: (1) full body (T-pose front plus turnarounds), (2) the head with hair (down to a short neck) to replace the head, (3) accessories one at a time from single images. Images that pass inspection go to 3D one after another, and each result is returned to the app as it is ready. Images below the bar are regenerated up to twice per target before the app waits for your confirmation. Tripo part splitting is off by default (to avoid unneeded cut surfaces).
- **3D (Steps 3–5 and 9)**: TripoMCP by default (switchable to Tripo InfHeartOS in the detailed settings). New 3D uses **Smartmesh P2.0 (T-pose) → smart UV → 2K texture**, followed by a base retexture before rigging, auto-rig, a stretch check in poses, the finger rig, and secondary motion; Step 9 retextures only the changed parts.
- **Credit limits**: set separately for Tripo InfHeartOS and TripoMCP. New TripoMCP 3D is estimated at about 130 credits per part (Smartmesh 100 + UV 20 + texture 10), and the screen warns when the limit or balance may not be enough.

</details>

## Workspace housekeeping

- **📁 Folder setup**: creates the six standard folders `01_design` / `02_model_final` / `03_blender` / `04_renders` / `05_tripo` (retexture and rig round trips) / `99_work` without touching existing files.
- **🧹 Cleanup**: protects files that are still referenced, then shows cleanup candidates and the space they would free. Nothing is deleted until you approve.
- **Automatic reference registration**: design sheets, turnarounds, and head and accessory images in `01_design/` and similar folders are registered without duplicates; just drop in any extra images you want to add.

## Connection to 3DCharaMakeSkills-Lida

The skill from `3DCharaMakeSkills-Lida` 1.16.0 is bundled in `skills/lida-avatar-workflow/`, so nothing else needs to be downloaded (the bundled version is in `skills/SKILLS_VERSION`). At startup, the bridge looks for the skill (`SKILL.md`) in this order (read-only); to use a newer Skills release, put it in place 1 or 2:

1. The folder given as `"skills_dir"` in `data/settings.json`
2. The adjacent folder `../3DCharaMakeSkills-Lida/skills/lida-avatar-workflow`
3. Bundled: `./skills/lida-avatar-workflow`

Without settings, the workspace is the app's `data/workspace/` (if `01_design`, `02_model_final`, or `05_tripo` sits next to the app, that parent folder is used instead). To set the Skills, Blender, or workspace locations, create `data/settings.json`:

```json
{
  "skills_dir": "<3DCharaMakeSkills-Lida folder>/skills/lida-avatar-workflow",
  "blender": "<Blender install folder>/blender.exe",
  "workspace_dir": "<folder for character production data>"
}
```

## Privacy and safety

- The bridge listens on `127.0.0.1:8766` (this PC only). Project autosaves, connection status, request history, inspection images, and settings are stored in `data/` (not tracked by git). At startup, MCP settings are checked only for the presence of a server named `tripo`; tokens and secrets are not read.
- External API keys (for GPT-Image 2.6 and others) are never stored in the browser's `localStorage`, in request text, or in `request.json`; they are kept only in the local `data/secrets.json` (not tracked by git). The screen and `/api/state` show only the last four characters.
- Folder registration only counts files with supported extensions. Requests include the folder path so the agent can read it.
- Opening the HTML directly (`file://`) and through the bridge (`http://127.0.0.1:8766/`) use separate browser autosave storage. When switching between them, carry the JSON over with "💾 保存" (save) and "📂 開く" (open) in the header.
- Credit limits are guides that the agent uses to decide when to stop. Check the actual balance on the Tripo side as well.

## Referral links and Tripo setup

The Tripo sign-up and API credit links in the app are **referral (affiliate) links**. Signing up or purchasing through them may give the author a bonus. Bonus terms can change, so check Tripo's official pages for the current conditions.

- [Sign up for Tripo (500 credits)](https://tripo.pxf.io/c/7830352/3975844/55781?p.invite_code=VQRZ86)
- [Tripo API credits](https://developers.tripo3d.ai/?invite=U2UHUNVKWZ)
- [Tripo InfHeartOS official setup page](https://infheart.tripo3d.ai/en/index.html) (the official Blender add-on page)

## License

The terms of use for this app are in [LICENSE](LICENSE) (Lida3DCharaMakeStudio License 1.0; the Japanese text is authoritative, see the [informational English translation](LICENSE.en.md)). They are basically the same as the "Lida Attribution License 1.0" of [3DCharaMakeSkills-Lida](https://github.com/Lida-V/3DCharaMakeSkills-Lida), except that **integrating the app into other apps or products requires prior consultation**.

| Use | Condition |
|---|---|
| Use the app to make models, images, and videos (commercial use allowed) | No credit needed on the outputs |
| Modify it locally for your own production work | No consultation needed |
| Redistribute it unmodified | Keep LICENSE and NOTICE |
| Integrate it into other apps, web services, tools, plug-ins, skills, or products, or publish, distribute, or sell an app made by modifying or reusing it | **Consult the author and get permission first** (contact: [GitHub Issues](https://github.com/Lida-V/3DCharaMakeStudio/issues)). With permission, still credit the name, Lida, the URL, and your changes in a README or similar |

These terms do not grant permission for character designs, 3D models, third-party assets, trademarks, and the like. The following bundled items follow their own terms:

| Bundled item | Terms |
|---|---|
| `skills/lida-avatar-workflow/` (3DCharaMakeSkills-Lida 1.16.0) | The Skills [LICENSE](skills/lida-avatar-workflow/LICENSE.en.md) (Lida Attribution License 1.0); some helper scripts inside are GPL-3.0-or-later ([NOTICE](skills/lida-avatar-workflow/NOTICE.en.md)) |
| Fighter reference model (`Fighter-Reference-r1.vrm`) | [Model-specific terms](skills/lida-avatar-workflow/assets/model-reference/fighter/MODEL-TERMS.en.md); redistribution of the model itself and sale of modified versions are prohibited |
| Elyse reference model (`Elyse-Reference-r1.blend`) | [Model-specific terms](skills/lida-avatar-workflow/assets/model-reference/elyse/MODEL-TERMS.en.md); redistribution of the model itself and sale of modified versions are prohibited |
| `addons/kanzashi/` (Kanzashi 0.4.2) | **GPL-3.0** ([LICENSE](addons/kanzashi/scripts/LICENSE)); the app's LICENSE does not apply on top of it |
| The 14 motions in `motions/` whose IDs start with M | **Non-commercial only** ([motions/README.md](motions/README.md)) |

## Credits

The production procedures, step guide, diagnostics, and AI instruction design of this app reference and incorporate Lida's **3DCharaMakeSkills-Lida**.

- **Name**: 3DCharaMakeSkills-Lida
- **Author**: Lida
- **Source**: <https://github.com/Lida-V/3DCharaMakeSkills-Lida>
- **What is used**: the workflow (`SKILL.md` / `references/process-index.md`), the production plan and required diagnostics (`references/production-plan.md`), the TripoMCP conditions for new 3D (Smartmesh P2.0 with a T-pose) and the auto-rig procedure, the separation of machine checks from visual and motion checks, and the guidance to the helper scripts — built into the UI, bridge, and agent guide (extended in this app to 10 steps and 8 diagnostics)

The "AngelToon" display of the built-in WebGL2 3D view and the real-time calculation of its outline and two-step shading are ported from Lida's **LidaAngelToon**.

- **Name**: LidaAngelToon (`core/LidaAngelToonCore.hlsl` / `presets.py`)
- **Author**: Lida
- **Source**: <https://github.com/Lida-V/LidaAngelToon> (`LicenseRef-Lida-Attribution-1.1`)

For detailed credits and the terms of the helper scripts (GPL-3.0-or-later) and reference models (including the Fighter reference VRM `Fighter-Reference-r1.vrm`), see [NOTICE.md](NOTICE.md) (Japanese) and [model-reference/fighter/MODEL-TERMS.md](https://github.com/Lida-V/3DCharaMakeSkills-Lida/blob/main/model-reference/fighter/MODEL-TERMS.md).

Tripo, InfHeartOS, Blender, Unity, Unreal Engine, Claude, and Codex are trademarks or registered trademarks of their respective owners.
