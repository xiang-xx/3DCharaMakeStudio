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
   - 本アプリはこれら GPL コードを直接同梱せず、隣接フォルダまたは `data/settings.json` で指定された `3DCharaMakeSkills-Lida` から検出・参照する構成です。該当スクリプトを利用・改変・再配布する場合は、元リポジトリ同梱の `LICENSE-GPL-3.0-or-later.txt` および各ファイルの条件に従ってください。GPL コードへ独自条件を上乗せしません。

2. **参照モデル（チャイナ和服新キャラ r35・ファイター r1 等）について**
   - 本アプリのリポジトリには参照モデル本体（`ChinaWafuku-Reference-r35.vrm`、`Fighter-Reference-r1.vrm` 等）を含めません。
   - 動作確認用の既定サンプルとして、ローカルの `data/workspace/02_model_final/Fighter-Reference-r1.vrm`（git 管理対象外）に `3DCharaMakeSkills-Lida` のファイター参照モデル（VRM 1.0）を配置して 3D ビューアー上で参照できます。
   - 参照モデル本体には各モデル専用条件が適用され、モデル本体の再配布・改変による販売、およびモデルを含む一式 ZIP の利用者再配布は禁止されています。詳細は元リポジトリの各 `MODEL-TERMS.md` を確認してください。
     - チャイナ和服新キャラ r35：https://github.com/Lida-V/3DCharaMakeSkills-Lida/blob/main/model-reference/china-wafuku/MODEL-TERMS.md
     - ファイター r1（`Fighter-Reference-r1.vrm`）：https://github.com/Lida-V/3DCharaMakeSkills-Lida/blob/main/model-reference/fighter/MODEL-TERMS.md

3. **シェーダーについて**
   - LidaAngelToon を別途利用・組み込む場合は、別途出典（LidaAngelToon / Lida / https://github.com/Lida-V/LidaAngelToon）と適用ライセンスを引き継いでください。本アプリの利用に LidaAngelToon は必須ではありません。

## 制作成果物と利用範囲について

- 本アプリおよび手順を使って 3D モデル・画像・動画等を制作するだけの場合、その制作成果物へ Lida や `3DCharaMakeSkills-Lida` のクレジットを表示する必要はありません（使用する生成サービス・入力素材・第三者モデルの利用条件は別途確認してください）。
- 本アプリを改変・再配布する場合や、本アプリ・`3DCharaMakeSkills-Lida` を参考にして新たなアプリ・派生 Skills を公開する場合は、本 `NOTICE.md` の出典情報を保持してください。
- 本アプリ自体の利用条件は [LICENSE](LICENSE)（Lida3DCharaMakeStudio License 1.0）です。基本は Lida Attribution License 1.0 と同じですが、**本アプリのコード・UI・機能等を他のアプリ・サービス・ツール・Skills・製品へ組み込む場合、または改変・流用したアプリ等を公開・配布・販売する場合は、事前に著作者へ相談して許可を得てください**（相談先：https://github.com/Lida-V/3DCharaMakeStudio/issues ）。
- 本表記は一般的な手法・事実・アイデアへの独占権や、利用先に対する Lida の推奨・公認を意味するものではありません。

## 商標について

Tripo、InfHeartOS、Blender、Unity、Unreal Engine、Claude、Codex は各社の商標または登録商標です。
