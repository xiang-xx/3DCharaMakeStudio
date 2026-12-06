# 同梱モーション（motions/）

3D ビューで試し再生するモーション 28 本と、剣の形（`PROP_sword.json`）です。ブリッジは設定がなくてもこのフォルダを読みます（`data/settings.json` の `motion_library_dir` を書くと、そちらを優先します）。書式は `index.json`（一覧）と、1 本 1 ファイルの JSON です。

## 出どころと利用条件

| ID | 本数 | 内容 | 作り方 | 利用条件 |
|---|---|---|---|---|
| K001〜K004 | 4 | 格闘（回し蹴り・パンチ連撃・前蹴り・構え） | NVIDIA Kimodo で生成し、Lida の骨へ移して清書 | アプリの [LICENSE](../LICENSE) に従う（Kimodo のモデルは NVIDIA Open Model License） |
| P001〜P005 | 5 | 決めポーズ（振り返り・頬に両手・ピース・振り向き・猫の手） | 本アプリ用に作成（`bridge/pose_motions.py`） | アプリの [LICENSE](../LICENSE) に従う |
| S001〜S005・PROP_sword | 6 | 剣の構え・斬り・突きと、剣の形 | 本アプリ用に作成（`bridge/sword_motions.py`）。剣の形は Lida のキャラクター「エリース」の剣から | アプリの [LICENSE](../LICENSE) に従う |
| M002〜M041 | 6 | 歩き・立ち・手の芝居・踊り | 生成動画（MiniMax H3）から **GVHMR** で取り出し、清書 | **非商用のみ**（下記） |
| M060〜M100 | 8 | 踊り・跳び・剣舞 | 生成動画（MiniMax H3）から **SAM 3D Body** で取り出し、隠れた所を **MotionBricks** で補って清書 | **非商用のみ**（下記） |

### M で始まる 14 本は非商用のみ

M の 14 本は、取り出しに使ったツールの利用条件が商用に対応していません（GVHMR の LICENSE は "educational, research and non-profit purposes only"。SAM 3D Body と MotionBricks の条件は確認できていません）。

- 3D ビューでの確認や、個人・非営利の制作には使えます。
- **商用の作品・製品に使う前に、各ツールの利用条件を自分で確認してください。** アプリの LICENSE は、この 14 本を商用に使う許可を与えるものではありません。
- K・P・S の 14 本と剣の形は、アプリの LICENSE のとおり商用にも使えます。

---

# Bundled motions (motions/) — English summary

28 motions and the sword shape (`PROP_sword.json`) for the 3D view. The bridge reads this folder without any settings (`motion_library_dir` in `data/settings.json` takes precedence if set).

- **K001–K004** (martial arts, generated with NVIDIA Kimodo), **P001–P005** (signature poses), **S001–S005 and PROP_sword** (sword motions and shape, made for this app): follow the app's [LICENSE](../LICENSE); commercial use is allowed.
- **M002–M041** (extracted with GVHMR) and **M060–M100** (extracted with SAM 3D Body, gaps filled with MotionBricks), 14 in total: **non-commercial only.** GVHMR's license states "educational, research and non-profit purposes only", and the terms of SAM 3D Body and MotionBricks have not been confirmed. Check each tool's terms yourself before any commercial use; the app's LICENSE does not grant commercial use of these 14 motions.
