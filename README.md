# Lida3DCharaMakeStudio（3Dキャラメイクスタジオ）

日本語 · [English](README.en.md)

![Lida3DCharaMakeStudio](docs/ogp.png)

キャラデザイン決めから最終検品まで、3D キャラクター制作を **全 10 工程**でガイドするアプリです。
[3DCharaMakeSkills-Lida](https://github.com/Lida-V/3DCharaMakeSkills-Lida) の制作手順をもとに、AI エージェント（Claude Code・Codex など）へ工程ごとに依頼し、**Tripo InfHeartOS（画像）・TripoMCP（3D）・Blender** の作業を進めます。

## 使い方動画（約 1 分）

<a href="docs/howto.mp4"><img src="docs/howto_thumb.jpg" alt="使い方動画を見る" width="560"></a>

起動、10 の工程とエージェントへの依頼、Kanzashi での髪の補正、立体の眼球、爪のモデリング、フェイシャルリグ、3D ビュー、書き出しまでを 1 分で紹介しています（[docs/howto.mp4](docs/howto.mp4)）。

## できること

- **これ 1 つで全部そろう**：[3DCharaMakeSkills-Lida](https://github.com/Lida-V/3DCharaMakeSkills-Lida) 1.16.0 のスキル本体、参照モデル 2 体（ファイター VRM 1.0、フェイシャルリグ付きのエリース Blend）、髪の毛束分けアドオン Kanzashi 0.4.2、試し再生用のモーション 28 本と剣を同梱しています。ダウンロードしてすぐ、エージェント連携と 3D ビューまで使えます。
- **HTML ファイル 1 つで動く**：`3DCharaMakeStudio.html` をダブルクリックするだけで開けます。計画づくり・チェックリスト・依頼文の作成はインストール不要です。
- **10 工程のステップガイド**：工程ごとに、やること・確認チェック・依頼文がそろっています。検品単位ごとに独立して進められます。
- **エージェントへボタンで依頼**：ローカルブリッジ／MCP でつなぐと、「この工程をエージェントへ依頼する」ボタンから直接依頼でき、進み具合・検品画像・モデルがアプリに返ってきます。
- **動き・品質を選ぶだけで自動設定**：入口で「動きのレベル」と「品質」を選ぶと、各工程の計画・診断・リグや貫通補正の深さが自動で調整されます。
- **3D ビュー**：作ったモデル（`.glb` / `.vrm`）をその場で回して、トゥーン表示・表情・手の形・モーションまで確認できます。
- **8 項目の必須診断ボード**：メッシュ・顎・貫通・材質・ボーン・手指・眼球・表情を「未確認／必要／不要／保留／済」で管理し、エージェントの報告で自動更新されます。
- **安全な進め方**：追加の指示はそのまま実行せず、後工程への影響を診断して「確認待ち」で意図を確かめてから着手します。クレジットの上限確認、不要データの整理も承認を得てから行います。

## はじめかた

### 方法 1：HTML をそのまま開く（準備不要）

1. `3DCharaMakeStudio.html` をダブルクリックしてブラウザで開きます。
2. 上の欄でキャラ名・動きのレベル・品質を選び、Step 1〜10 を順に進めます。
3. 「📋 依頼文をコピー（手動貼付用）」を押して、お使いのエージェントへ貼り付けます。

### 方法 2：ローカルブリッジでエージェントと直接つなぐ（おすすめ）

1. `start-bridge.cmd` を開きます（またはコマンドで `python bridge/chara_bridge.py serve --open`）。ブラウザで `http://127.0.0.1:8766/` が開きます。
2. MCP サーバー `3d-chara-make-studio` を 1 回だけ登録します。

   **Claude Code の登録例：**
   ```sh
   claude mcp add 3d-chara-make-studio -- python "<このフォルダ>/bridge/chara_bridge.py" mcp
   ```

   **JSON 設定（MCP クライアント共通）の例：**
   ```json
   {
     "mcpServers": {
       "3d-chara-make-studio": {
         "command": "python",
         "args": ["<このフォルダ>/bridge/chara_bridge.py", "mcp"]
       }
     }
   }
   ```

3. エージェントに「**3Dキャラメイクスタジオを待ち受けて**」と 1 回伝えます。以後はアプリの「🚀 この工程をエージェントへ依頼する」ボタンを押すだけで進みます。

MCP に対応していないエージェントでも、`python bridge/chara_bridge.py wait` や `python bridge/chara_bridge.py tool <ツール名> <JSON | @file>` で同じ機能を使えます。運用の詳細は [エージェント手順書](docs/AGENT_GUIDE.ja.md) を参照してください。

## 必要なもの

| 用途 | 必要なもの |
|---|---|
| 計画づくり・チェックリスト・依頼文コピー | 新しめの Web ブラウザ |
| エージェント連携（ブリッジ／MCP） | Python 3.9 以降（標準ライブラリのみ）と、Claude Code・Codex などのエージェント |
| 画像・3D 生成・Blender での修正 | [Blender](https://www.blender.org/)、TripoMCP（3D）、[Tripo InfHeartOS](https://infheart.tripo3d.ai/en/index.html) アドオン（画像）、Tripo アカウントとクレジット |
| 髪の毛束分け（任意） | [Kanzashi](https://github.com/Lida-V/Kanzashi) 0.4.2 を [addons/kanzashi/](addons/kanzashi/README.md) に同梱（Blender に入れるだけ） |

## 制作の 10 工程

| Step | 工程 | 主な内容 |
|---|---|---|
| 1 | キャラデザイン決め | メモか手元のイラストからデザイン案を作り、採用案を決める（既定：Midjourney／Tripo InfHeartOS） |
| 2 | 制作計画・品質目標 | 用途・動き・品質から計画と必須診断を決める |
| 3 | 三面図・分割 → 粗 3D 一括 | デザインシート・三面図を作り、全身・髪ありの頭・小物を 3D 生成する |
| 4-1 | 組み立て・粗 3D 検品 | パーツを組み、受け取った 3D を検品する |
| 4-2 | 形状補正・眼球／服モデリング・毛束 | 顎・輪郭の補正、**平らな目を立体の眼球に作り直す**、任意で服の肌沿わせ、**Kanzashi で髪を毛束ごとに分けて曲げる** |
| 4-3 | ベース再テクスチャ（リグ前） | 髪・顔・目・上半身・下半身などを再テクスチャする |
| 5 | オートリグ・骨格・ウェイト | Tripo のオートリグを受け取り、関節とウェイトを整える |
| 6 | 手指リグ・握り補正 | パーからグーまで自然に握れるよう整える。任意で**爪のモデリング・ネイルデザイン** |
| 7 | 飾り・衣装・貫通補正 | 揺れ物・飾り・衣装の貫通を直す |
| 8-1 | 表情・口・睫毛（基本） | 母音・瞬き・感情の表情と、口・歯・睫毛を仕上げる |
| 8-2 | 表情の拡張（任意） | **パーフェクトシンク（ARKit 52 種）**や**フェイシャルリグ＋フル表情**へ広げる |
| 9 | 必要再貼・材質・質感仕上げ | 変えた部位だけ再テクスチャし、材質を仕上げる |
| 10 | 合流・出力・最終検品 | **VRM 1.0 / Unity / Unreal Engine / Blender** を選んで書き出し、最終確認する |

表情レベル（標準表情／パーフェクトシンク／フェイシャルリグ＋フル表情／通常顔のみ）は Step 8 で、出力先（複数選択可）は Step 10 で選びます。どちらも動き・品質に合わせた自動設定から手で変えられます。

## 3D ビュー

上部のタブ「🧊 3Dビュー（現在時点）」で、ワークスペース（`02_model_final`・`05_tripo` など）と直近の依頼の成果物から `.glb` / `.vrm` を一覧し、クリックで開けます。

- **表示**：既定は **AngelToon（トゥーン）表示・クリスタル背景**。通常・グレー・マット・法線・ワイヤーにも切り替えられ、AngelToon の輪郭線・2 段影はスライダーで調整できます。
- **表情・手**：表情（笑顔・怒り・悲しみ・驚き・瞬き・あいう）と手の形（パー・グー・ピース・指さし・つまむ）を試せます。
- **カメラ目線**：「🧭 首をカメラへ」「👁 視線をカメラへ」で、首・頭と目（目のボーンがあるモデル）をカメラへ向けます。モーションの再生中も使えます。
- **モーション・ポーズ**：歩き・立ち・しぐさ・舞・跳び・剣舞・格闘と、決めポーズ 5 種（肩ごしに振り返る／しゃがんで両手を頬に／ピース／歩きかけて振り向く／猫の手にゃんにゃん）。足は接地中に床へ固定し、体格の違うモデルでも滑らないよう脚を解き直します。
- **剣**：剣舞の「構え・正面斬り・袈裟斬り 二連・横薙ぎ・突き」は剣を持って再生します（両手持ちの間は左手も柄に添えます）。右上の「⚔ 剣」で、ほかのモーションでも持たせたり外したりできます。
- **同梱のサンプル**：初めてブリッジを起動すると、同梱のファイター参照モデル（`Fighter-Reference-r1.vrm`、VRM 1.0）を作業フォルダ（`data/workspace/02_model_final/`）へ置くので、すぐに試せます。作業フォルダにモデルが 1 つでもあるときや、作業フォルダを自分で指定したときは置きません（モデル本体の再配布・改変販売は禁止。[MODEL-TERMS](skills/lida-avatar-workflow/assets/model-reference/fighter/MODEL-TERMS.md)）。
- **エージェント用の参照モデル**：ファイター（VRM）に加えて、エリースの編集用 Blend（`skills/lida-avatar-workflow/assets/model-reference/elyse/Elyse-Reference-r1.blend`、Blender 5.3、骨 109・顔のシェイプキー 138・ドライバー 1,334）を同梱しています。エージェントが顔のリグや表情の作りを観察するための物で、3D ビューには出ません（[README](skills/lida-avatar-workflow/assets/model-reference/elyse/README.md)）。

モーション 28 本と剣の形は [motions/](motions/README.md) に同梱しています（`data/settings.json` の `motion_library_dir` を書くと、そちらを優先）。**M で始まる 14 本は、取り出しに使ったツールの条件により非商用のみ**です（K・P・S の 14 本と剣は商用も可）。作り直しは `bridge/convert_motions.py`（元データ → JSON）・`bridge/pose_motions.py`（決めポーズ）・`bridge/sword_motions.py`（剣のモーションと形）です。

## 画像・3D 生成の役割分担

<details>
<summary>画像＝Tripo InfHeartOS／3D＝TripoMCP の詳細</summary>

- **画像（Step 1・3）**：Step 1 の既定は `Midjourney（Tripo InfHeartOS）`。Step 3 の既定は `GPT-Image 2.6（APIキー）`で、`Codex（画像生成）`・`GPT-Image 2.6 / 2.5（Tripo InfHeartOS）`・`NanoBanana Pro（Tripo InfHeartOS）`・外部 MCP サービス（Higgsfield 等）へも切り替えられます。接続しているエージェントが Codex のときは、Step 1・3 とも `Codex（画像生成）` が自動で選ばれます。
- **Step 3 の流れ**：採用したコンセプトから正式なキャラクターデザインシート（無地背景・正面／背面／側面・衣装構造・小物分解・配色）を作り、①全身（T ポーズ正面＋三面図）→ 3D、②髪ありの頭（短い首まで）→ 3D で頭を差し替え、③小物は 1 点ずつ単体画像から 3D、の順に進めます。監査に合格した画像から順に 3D へ投入し、できた物をその都度アプリへ返します。基準に届かない画像は 1 対象 2 回まで自動で作り直し、それを超えたら確認待ちにします。Tripo のパーツ分解は既定で OFF（不要な切断面を避けるため）。
- **3D（Step 3〜5・9）**：既定は TripoMCP（詳細設定で Tripo InfHeartOS へ切替可）。新規 3D は **Smartmesh P2.0（T ポーズ）→ スマート UV → 2K テクスチャ**。続けてリグ前のベース再テクスチャ、オートリグ、ポーズでの伸び検査、手指リグ、揺れ物を経て、Step 9 で変えた部位だけを部分的に再テクスチャします。
- **クレジット上限**：Tripo InfHeartOS 側と TripoMCP 側で分けて設定できます。TripoMCP の新規 3D は 1 パーツ約 130 cr（Smartmesh 100 ＋ UV 20 ＋ テクスチャ 10）を目安に見込みを出し、上限や残高が足りなさそうなら画面で警告します。

</details>

## ワークスペースの整理

- **📁 フォルダ整備**：`01_design` / `02_model_final` / `03_blender` / `04_renders` / `05_tripo`（再テクスチャ・リグの往復）/ `99_work` の標準 6 フォルダを、既存のファイルを壊さずに作ります。
- **🧹 不要データ整理**：参照中のファイルを保護したうえで、整理の候補と減らせる容量を示します。承認を得るまで削除しません。
- **参照素材の自動登録**：`01_design/` などにあるデザインシート・三面図・頭部や小物の画像を、重複なしで自動登録します。追加したい画像だけドロップすれば進められます。

## 3DCharaMakeSkills-Lida との連携

`3DCharaMakeSkills-Lida` 1.16.0 のスキル本体を `skills/lida-avatar-workflow/` に同梱しているので、追加の取得は要りません（同梱した版は `skills/SKILLS_VERSION`）。ブリッジは起動時に、次の順でスキル本体（`SKILL.md`）を探します（読み取りのみ）。新しい版の Skills を使いたいときは、1 か 2 に置きます。

1. `data/settings.json` の `"skills_dir"` に指定したフォルダ
2. 隣接フォルダ：`../3DCharaMakeSkills-Lida/skills/lida-avatar-workflow`
3. 同梱：`./skills/lida-avatar-workflow`

作業フォルダは、設定がなければアプリの `data/workspace/` です（アプリの隣に `01_design`・`02_model_final`・`05_tripo` のどれかがあれば、その親フォルダを使います）。Skills・Blender・作業フォルダの場所を指定したいときは、`data/settings.json` を作ります。

```json
{
  "skills_dir": "<3DCharaMakeSkills-Lida のフォルダ>/skills/lida-avatar-workflow",
  "blender": "<Blender のインストールフォルダ>/blender.exe",
  "workspace_dir": "<キャラクター制作データの保存先フォルダ>"
}
```

## プライバシーと安全

- ブリッジの待ち受けは `127.0.0.1:8766`（この PC 内のみ）です。プロジェクトの自動保存・接続状態・依頼履歴・検品画像・設定は `data/` に保存されます（git 管理対象外）。起動時の MCP 設定の検出は `tripo` サーバー名の有無だけを見て、トークンや秘密情報は読みません。
- 外部 API キー（GPT-Image 2.6 用など）は、ブラウザの `localStorage`・依頼文・`request.json` には保存せず、ローカルの `data/secrets.json`（git 管理対象外）にだけ保存します。画面や `/api/state` には末尾 4 文字だけを表示します。
- フォルダ登録では、対応する拡張子のファイル数だけを数えます。依頼には、エージェントが参照できるようそのパスが含まれます。
- HTML の直開き（`file://`）とブリッジ起動（`http://127.0.0.1:8766/`）では、ブラウザの自動保存の領域が別です。行き来するときはヘッダーの「💾 保存」「📂 開く」で JSON を引き継いでください。
- クレジット上限は、エージェントが止める判断に使う目安です。実際の残高は Tripo 側でも確認してください。

## 紹介リンク・Tripo の導入

アプリ内の Tripo 登録と API クレジット追加のリンクは**紹介（アフィリエイト）リンク**です。ここから登録・購入すると、作者に特典が入ることがあります。特典の内容は変わる場合があるので、最新の条件は Tripo の公式ページで確認してください。

- [Tripo に登録（500 クレジット）](https://tripo.pxf.io/c/7830352/3975844/55781?p.invite_code=VQRZ86)
- [Tripo API クレジット](https://developers.tripo3d.ai/?invite=U2UHUNVKWZ)
- [Tripo InfHeartOS 公式導入ページ](https://infheart.tripo3d.ai/en/index.html)（Blender アドオン公式ページ）

## ライセンス

本アプリの利用条件は [LICENSE](LICENSE)（Lida3DCharaMakeStudio License 1.0、[英語の参考訳](LICENSE.en.md)）です。基本は [3DCharaMakeSkills-Lida](https://github.com/Lida-V/3DCharaMakeSkills-Lida) と同じ「Lida Attribution License 1.0」で、**アプリ等への組み込みには事前の相談が必要**です。

| 使い方 | 条件 |
|---|---|
| アプリを使ってモデル・画像・動画を作る（商用も可） | 成果物へのクレジットは不要 |
| 自分の制作のために手元で改変して使う | 相談は不要 |
| 改変せずに再配布する | LICENSE と NOTICE を保持 |
| 他のアプリ・Web サービス・ツール・プラグイン・Skills・製品へ組み込む／改変・流用したアプリを公開・配布・販売する | **事前に相談して許可を得る**（相談先：[GitHub Issues](https://github.com/Lida-V/3DCharaMakeStudio/issues)）。許可後も README 等へ名称・Lida・URL・変更点を記載 |

キャラクターデザイン・3D モデル・第三者の素材・商標などの利用許可は含みません。同梱している物のうち、次はそれぞれの条件に従います。

| 同梱物 | 条件 |
|---|---|
| `skills/lida-avatar-workflow/`（3DCharaMakeSkills-Lida 1.16.0） | Skills の [LICENSE](skills/lida-avatar-workflow/LICENSE)（Lida Attribution License 1.0）。中の補助スクリプトの一部は GPL-3.0-or-later（[NOTICE](skills/lida-avatar-workflow/NOTICE.md)） |
| ファイター参照モデル（`Fighter-Reference-r1.vrm`） | [モデル専用条件](skills/lida-avatar-workflow/assets/model-reference/fighter/MODEL-TERMS.md)。モデル本体の再配布・改変による販売は禁止 |
| エリース参照モデル（`Elyse-Reference-r1.blend`） | [モデル専用条件](skills/lida-avatar-workflow/assets/model-reference/elyse/MODEL-TERMS.md)。モデル本体の再配布・改変による販売は禁止 |
| `addons/kanzashi/`（Kanzashi 0.4.2） | **GPL-3.0**（[LICENSE](addons/kanzashi/scripts/LICENSE)）。本アプリの LICENSE は上乗せしない |
| `motions/` の M で始まる 14 本 | **非商用のみ**（[motions/README.md](motions/README.md)） |

## 出典

本アプリの制作手順・工程ガイド・必須診断・AI への指示設計は、Lida の「**3DCharaMakeSkills-Lida**」を参照・組み込みしています。

- **名称**：3DCharaMakeSkills-Lida
- **著作者**：Lida
- **配布元**：<https://github.com/Lida-V/3DCharaMakeSkills-Lida>
- **利用・組み込み内容**：ワークフロー（`SKILL.md` / `references/process-index.md`）、制作計画と必須診断（`references/production-plan.md`）、TripoMCP の新規 3D 生成条件（Smartmesh P2.0 かつ T ポーズ）とオートリグ手順、機械検査と目視・動作確認の分離、制作補助スクリプト群の案内を、UI・ブリッジ・手順書へ組み込み（本アプリでは 10 工程・8 項目診断に拡張）

内蔵 WebGL2 3D ビューの「AngelToon」表示と、輪郭線・2 段影のリアルタイム調整の計算は、Lida の「**LidaAngelToon**」をもとに移植しています。

- **名称**：LidaAngelToon（`core/LidaAngelToonCore.hlsl` / `presets.py`）
- **著作者**：Lida
- **配布元**：<https://github.com/Lida-V/LidaAngelToon>（`LicenseRef-Lida-Attribution-1.1`）

詳しい出典、補助スクリプト（GPL-3.0-or-later）と参照モデル（ファイター参照 VRM `Fighter-Reference-r1.vrm` を含む）の利用条件は、[NOTICE.md](NOTICE.md) と [model-reference/fighter/MODEL-TERMS.md](https://github.com/Lida-V/3DCharaMakeSkills-Lida/blob/main/model-reference/fighter/MODEL-TERMS.md) を参照してください。
