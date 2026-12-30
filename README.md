# noca-windows-preflight

Windows 11 + WSL2 + Docker Desktop 上の **NVIDIA NOCA Lite（`v0.0.1` / OpenShell `v0.1.4`）** 環境を、**100% ReadOnly（変更ゼロ）・15 秒・単一ファイル（標準ライブラリのみ）** で事前診断する MIT ライセンスの CLI ツールです。

![noca-windows-preflight 15 秒 ReadOnly 事前診断 --demo 出力イメージ](docs/images/demo_cli_preview.png)

## 診断できる 3 つの典型トラブル

1. **PC / Docker 再起動後の環境・所有権ラベルドリフト**
   - Docker Desktop 応答、`noca sandbox info` の状態、および必須の完全修飾ラベル（`noca.nvidia.com/managed-by` / `noca.nvidia.com/installation-id`）の欠損・短縮キー残存を検出します。
2. **WorkSpaces / VDI 独自カーソルによる `ERROR_INVALID_CURSOR_HANDLE (1402)`**
   - Win32 `GetCursorInfo` / `GetIconInfo` を読み取り専用で検査し、撮影 HTTP 500 につながるカーソルハンドル状態を事前検知します。
3. **マルチモニタ全デスクトップ 4 MiB 画像上限（HTTP 500 / `409`）**
   - 仮想デスクトップ解像度から PNG サイズを見積もり、`kind="display"` の単一モニタ `root_id` 撮影が必要かどうかを判定します。

## クイックスタート

```bash
git clone https://github.com/toshi19731229/noca-windows-preflight.git
cd noca-windows-preflight

# デモ実行（環境不要・JSON / テキスト出力確認）
python noca_windows_preflight.py --demo
python noca_windows_preflight.py --demo --json

# 実環境 ReadOnly 診断（Windows 11 上）
python noca_windows_preflight.py --mode all
python noca_windows_preflight.py --mode cursor --json
```

## 単体テスト

```bash
python -m unittest discover -s tests -v
```

## 無料 Lite 版と上位ガイド・実行キットの違い

| 項目 | 本ツール（MIT・無料） | Zenn Book（全 8 章） | BOOTH 実行スターターキット |
| :--- | :---: | :---: | :---: |
| 3 点 ReadOnly 診断（環境/カーソル/モニタ） | ◎ | 理論・手順解説 | ◎ |
| 5 大地雷・VDI 3 大壁の完全設計解説 | 簡易 README | ◎ | Runbook 3 点 |
| 認証除外 HUD レコーダー完成品 | × | 抜粋解説 | ◎ |
| `POST /actions` 6 倍速リプレイヤー・HTML レポート | × | 抜粋解説 | ◎ |
| 再起動ワンコマンド自動復旧（`.ps1` + `.sh`） | ×（診断のみ） | 解説掲載 | ◎（3 モード統合） |
| AWS 不要ローカルダミー VDI デモ・テスト 20+ 件 | × | × | ◎ |

### BOOTH 実行スターターキット（完成版 ZIP・テスト 22 件・ダミー VDI デモ同梱）全体像

![NVIDIA NOCA Lite WorkSpaces/VDI 安全自動化スターターキット全体構成](docs/images/starter_kit_overview.png)

## 関連リンク

- 無料解説記事（Zenn）: https://zenn.dev/cerezohack/articles/c8bf786b434441
- 教科書ガイド（Zenn Book・¥2,000）: https://zenn.dev/cerezohack/books/4a0ff7909d3890
- 実行スターターキット完成版（BOOTH・初回モニター価格 ¥4,800）: https://crzhck.booth.pm/items/9544634
- CloudInfra Kit Lab（BOOTH ショップ）: https://crzhck.booth.pm/

## ライセンス

MIT License — 詳細は `LICENSE` をご覧ください。
