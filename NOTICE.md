# 出典およびライセンス情報（NOTICE）

本アプリ「Lida3DCharaMakeStudio（3Dキャラメイクスタジオ）」は、以下の資料・手順を参照および組込みして作成しています。

## 参照・組込み元

- **名称**：3DCharaMakeSkills-Lida
- **著作者**：Lida
- **配布元**：https://github.com/Lida-V/3DCharaMakeSkills-Lida
- **利用条件**：Lida Attribution License 1.0（`LicenseRef-Lida-Attribution-1.0`）

> 本アプリの制作手順・AIへの指示は、Lidaの「3DCharaMakeSkills-Lida」を参考にしています。
> https://github.com/Lida-V/3DCharaMakeSkills-Lida
> 利用・改変箇所：`SKILL.md`、`references/process-index.md`、`references/production-plan.md` 等の 7 工程ワークフロー、5 項目必須診断（メッシュ・貫通・マテリアル・手指・眼球）、TripoMCP 新規 3D 生成条件（Smartmesh P2.0 かつ Tポーズ）とオートリグ手順、機械検査と目視・動作確認の分離方針、および制作補助ツール群の案内導線を、本アプリの UI（`3DCharaMakeStudio.html`）、ローカルブリッジ（`bridge/chara_bridge.py`）、エージェント手順書（`docs/AGENT_GUIDE.ja.md`）へ参照・組込みしています。

## 同梱・非同梱の区分と個別条件

1. **制作補助スクリプト（Blender 用 `scripts/lida_*.py`）について**
   - `3DCharaMakeSkills-Lida` に含まれる Blender 用補助スクリプト群（`lida_model_tools.py`、`lida_accessory_fit.py`、`lida_accessory_fit_panel.py`、`lida_penetration_check.py`、`lida_vrm_check.py`、`lida_rigid_group_check.py`、`lida_shape_key_sweep.py`、`lida_evidence_manifest.py`、`lida_reference_check.py`、`lida_hand_rig.py`、`lida_joint_check.py`、`lida_spring_check.py` 等）は **GPL-3.0-or-later**（著作者：Lida）です。
   - 本アプリは、単体で動くように `3DCharaMakeSkills-Lida` 1.16.0 のスキル本体を `skills/lida-avatar-workflow/` に**そのまま同梱**しています（著作者 Lida 自身による同梱）。同梱したスキルの文書・図解・手順は Skills の `LICENSE`（Lida Attribution License 1.0）、上記の補助スクリプトは同じフォルダの `scripts/LICENSE-GPL-3.0-or-later.txt` と各ファイルの条件に従います。GPL コードへ本アプリの LICENSE（組み込みの事前相談を含む）を上乗せしません。
   - `data/settings.json` の `skills_dir` や隣接フォルダに別の版の Skills があれば、そちらを優先して読みます。

2. **参照モデル（ファイター r1）について**
   - 動作確認用のサンプルとして、ファイター参照モデル本体 `skills/lida-avatar-workflow/assets/model-reference/fighter/Fighter-Reference-r1.vrm`（VRM 1.0）を同梱しています。ブリッジは初回起動時、作業フォルダ（`data/workspace/`）が空のときだけ、これを `02_model_final/` へ写します。
   - 参照モデル本体には専用条件（同じフォルダの `MODEL-TERMS.md`）が適用され、本アプリの LICENSE の再配布許諾には含みません。モデル本体の再配布・改変による販売、およびモデルを含む一式 ZIP の利用者による再配布は禁止です。
   - エリースの参照モデル（`assets/model-reference/elyse/Elyse-Reference-r1.blend`、フェイシャルリグ付きの Blend、Skills のリリース `model-reference-elyse-r1` と同じファイル）も同梱しています。条件は同じフォルダの `MODEL-TERMS.md` です。
   - チャイナ和服新キャラ r35 の参照モデルは同梱していません（必要なら `3DCharaMakeSkills-Lida` のリリースから取得）。

2 の 3. **Kanzashi（`addons/kanzashi/`）について**
   - Lida 作の Blender アドオン Kanzashi 0.4.2（配布元 https://github.com/Lida-V/Kanzashi ）のアドオン ZIP とスクリプトを、著作者 Lida 自身が同梱しています。**GPL-3.0**（`addons/kanzashi/scripts/LICENSE`）に従い、本アプリの LICENSE は上乗せしません。

2 の 2. **同梱モーション（`motions/`）について**
   - K001〜K004（NVIDIA Kimodo で生成、モデルは NVIDIA Open Model License）、P001〜P005・S001〜S005・剣の形（本アプリ用に作成）は、本アプリの LICENSE に従います。
   - **M で始まる 14 本は非商用のみ**です。生成動画から GVHMR（LICENSE は "educational, research and non-profit purposes only"）、または SAM 3D Body と MotionBricks（条件は未確認）で取り出したため、本アプリの LICENSE はこれらの商用利用を許可しません。詳細は `motions/README.md`。

3. **シェーダーについて**
   - LidaAngelToon を別途利用・組み込む場合は、別途出典（LidaAngelToon / Lida / https://github.com/Lida-V/LidaAngelToon）と適用ライセンスを引き継いでください。本アプリの利用に LidaAngelToon は必須ではありません。

## 制作成果物と利用範囲について

- 本アプリおよび手順を使って 3D モデル・画像・動画等を制作するだけの場合、その制作成果物へ Lida や `3DCharaMakeSkills-Lida` のクレジットを表示する必要はありません（使用する生成サービス・入力素材・第三者モデルの利用条件は別途確認してください）。
- 本アプリを改変・再配布する場合や、本アプリ・`3DCharaMakeSkills-Lida` を参考にして新たなアプリ・派生 Skills を公開する場合は、本 `NOTICE.md` の出典情報を保持してください。
- 本アプリ自体の利用条件は [LICENSE](LICENSE)（Lida3DCharaMakeStudio License 1.0）です。基本は Lida Attribution License 1.0 と同じですが、**本アプリのコード・UI・機能等を他のアプリ・サービス・ツール・Skills・製品へ組み込む場合、または改変・流用したアプリ等を公開・配布・販売する場合は、事前に著作者へ相談して許可を得てください**（相談先：https://github.com/Lida-V/3DCharaMakeStudio/issues ）。
- 本表記は一般的な手法・事実・アイデアへの独占権や、利用先に対する Lida の推奨・公認を意味するものではありません。

## 商標について

Tripo、InfHeartOS、Blender、Unity、Unreal Engine、Claude、Codex は各社の商標または登録商標です。
