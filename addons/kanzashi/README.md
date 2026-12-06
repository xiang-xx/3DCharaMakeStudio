# Kanzashi（同梱版 0.4.2）

日本語 · [English](#english)

生成した髪のメッシュを毛束に分け、ワイヤーで曲げ、毛束ごとの UV を作る Blender アドオンです（作者：Lida）。
本アプリの Step 4-2「髪の毛束分け・曲げ調整」（任意）で使います。公式の配布元は <https://github.com/Lida-V/Kanzashi> です。

| ファイル | 用途 |
| --- | --- |
| `Kanzashi-addon-0.4.2.zip` | Blender 5.3 の拡張機能。「編集 > プリファレンス > アドオン > ディスクからインストール」で入れます。SHA-256 は `.sha256` |
| `scripts/` | パネルなしで動かすスクリプト（`kanzashi_run.py`：検出 → UV → 検査、`kanzashi_guard.py`：毛束 UV の保護確認）と、アドオンの中身・README |

コマンドで入れる場合：

```
blender --command extension install-file -r user_default -e addons/kanzashi/Kanzashi-addon-0.4.2.zip
```

ライセンスは **GPL-3.0**（`scripts/LICENSE`）です。本アプリの LICENSE（組み込みの事前相談など）は Kanzashi には上乗せしません。使い方の詳細は `scripts/README.md` をご覧ください。

## English

Kanzashi 0.4.2, Lida's Blender add-on that splits a generated hair mesh into strands, bends them with wires and gives each strand its own UV. The app uses it in the optional Step 4-2 hair pass. Official source: <https://github.com/Lida-V/Kanzashi>.

- `Kanzashi-addon-0.4.2.zip`: Blender 5.3 extension (Edit > Preferences > Add-ons > Install from Disk); checksum in `.sha256`.
- `scripts/`: headless scripts (`kanzashi_run.py`, `kanzashi_guard.py`), the add-on source and its README.

Licensed under **GPL-3.0** (`scripts/LICENSE`); the app's own LICENSE does not apply on top of it.
