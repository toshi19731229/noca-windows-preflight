# -*- coding: utf-8 -*-
"""Windows 11 + WSL2 + Docker Desktop 上の NVIDIA NOCA Lite 環境を 15 秒で ReadOnly 診断する単一ファイル CLI。"""

from __future__ import annotations

import argparse
import ctypes
import json
import subprocess
import sys
from ctypes import wintypes
from typing import Any, Callable

# NOCA Lite 所有権ラベルの完全修飾必須キー
LABEL_MANAGED_BY = "noca.nvidia.com/managed-by"
LABEL_INSTALLATION_ID = "noca.nvidia.com/installation-id"

# NOCA のインライン画像上限（4 MiB）
MAX_INLINE_IMAGE_BYTES = 4 * 1024 * 1024

# 関連リソース（公開案内用）
ZENN_ARTICLE_URL = "https://zenn.dev/cerezohack/articles/c8bf786b434441"
ZENN_BOOK_URL = "https://zenn.dev/cerezohack/books/4a0ff7909d3890"
BOOTH_SHOP_URL = "https://crzhck.booth.pm/"


def evaluate_ownership_labels(labels: dict[str, str] | None) -> dict[str, Any]:
    """OpenShell コンテナ／サンドボックスの所有権ラベル整合性を判定する。"""
    raw = labels or {}
    managed_by = str(raw.get(LABEL_MANAGED_BY, "")).strip()
    install_id = str(raw.get(LABEL_INSTALLATION_ID, "")).strip()

    missing: list[str] = []
    if not managed_by:
        missing.append(LABEL_MANAGED_BY)
    if not install_id:
        missing.append(LABEL_INSTALLATION_ID)

    # 短縮キーのみが付与されているドリフトを検出する
    short_key_drift = [k for k in ("managed_by", "managed-by", "installation_id", "installation-id") if k in raw]

    if missing:
        return {
            "state": "missing",
            "missing_keys": missing,
            "short_key_drift": short_key_drift,
            "message": f"必須所有権ラベルが不足しています（{', '.join(missing)}）。",
        }
    return {
        "state": "ok",
        "missing_keys": [],
        "short_key_drift": short_key_drift,
        "message": "完全修飾の所有権ラベル 2 キーが正常に確認できました。",
    }


def estimate_png_bytes(width: int, height: int, bpp: int = 3) -> int:
    """解像度から非圧縮相当のワーストケース PNG 上限見積もり（保守的に 0.45 倍係数）を返す。"""
    if width <= 0 or height <= 0:
        return 0
    raw_bytes = width * height * bpp
    return int(raw_bytes * 0.45)


def evaluate_monitors(monitors: list[dict[str, Any]]) -> dict[str, Any]:
    """マルチモニタ構成と 4 MiB 画像上限（display-root 単一モニタ撮影要否）を判定する。"""
    if not monitors:
        return {
            "state": "unknown",
            "monitor_count": 0,
            "virtual_width": 0,
            "virtual_height": 0,
            "estimated_virtual_bytes": 0,
            "requires_display_root": False,
            "message": "モニタ情報が取得できませんでした。",
        }

    min_x = min(int(m["left"]) for m in monitors)
    min_y = min(int(m["top"]) for m in monitors)
    max_x = max(int(m["right"]) for m in monitors)
    max_y = max(int(m["bottom"]) for m in monitors)
    vw = max(0, max_x - min_x)
    vh = max(0, max_y - min_y)
    est_bytes = estimate_png_bytes(vw, vh)
    requires_single = est_bytes >= MAX_INLINE_IMAGE_BYTES or len(monitors) > 1

    if est_bytes >= MAX_INLINE_IMAGE_BYTES:
        state = "warning"
        msg = (
            f"全仮想デスクトップ（{vw}x{vh}）の推定画像サイズが約 {est_bytes / (1024 * 1024):.2f} MiB のため、"
            "4 MiB 上限 HTTP 500 回避として kind='display' の単一モニタ root_id 撮影を強く推奨します。"
        )
    elif len(monitors) > 1:
        state = "info"
        msg = (
            f"マルチモニタ構成（{len(monitors)} 枚 / {vw}x{vh}）を検出しました。"
            "409 visual_geometry_changed 回避のため display-root 撮影を推奨します。"
        )
    else:
        state = "ok"
        msg = f"単一モニタ構成（{vw}x{vh} / 推定 {est_bytes / (1024 * 1024):.2f} MiB）です。"

    return {
        "state": state,
        "monitor_count": len(monitors),
        "virtual_width": vw,
        "virtual_height": vh,
        "estimated_virtual_bytes": est_bytes,
        "requires_display_root": requires_single,
        "message": msg,
    }


def _check_cursor_win32_native() -> dict[str, Any]:
    """Win32 GetCursorInfo / GetIconInfo を用いて ERROR_INVALID_CURSOR_HANDLE (1402) を検査する。"""
    if sys.platform != "win32":
        return {
            "state": "skipped",
            "winerror": 0,
            "message": "Windows 以外の環境のため Win32 カーソル診断をスキップしました。",
        }

    class _CURSORINFO(ctypes.Structure):
        _fields_ = [
            ("cbSize", wintypes.DWORD),
            ("flags", wintypes.DWORD),
            ("hCursor", wintypes.HANDLE),
            ("ptScreenPos", wintypes.POINT),
        ]

    class _ICONINFO(ctypes.Structure):
        _fields_ = [
            ("fIcon", wintypes.BOOL),
            ("xHotspot", wintypes.DWORD),
            ("yHotspot", wintypes.DWORD),
            ("hbmMask", wintypes.HBITMAP),
            ("hbmColor", wintypes.HBITMAP),
        ]

    user32 = ctypes.windll.user32
    gdi32 = ctypes.windll.gdi32
    kernel32 = ctypes.windll.kernel32
    user32.GetCursorInfo.argtypes = [ctypes.POINTER(_CURSORINFO)]
    user32.GetCursorInfo.restype = wintypes.BOOL
    user32.GetIconInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(_ICONINFO)]
    user32.GetIconInfo.restype = wintypes.BOOL
    gdi32.DeleteObject.argtypes = [wintypes.HANDLE]
    gdi32.DeleteObject.restype = wintypes.BOOL

    ci = _CURSORINFO()
    ci.cbSize = ctypes.sizeof(ci)
    if not user32.GetCursorInfo(ctypes.byref(ci)) or not ci.hCursor:
        return {
            "state": "info",
            "winerror": 0,
            "message": "カーソルハンドルが非表示または未取得です。",
        }

    ii = _ICONINFO()
    if user32.GetIconInfo(ci.hCursor, ctypes.byref(ii)):
        if ii.hbmMask:
            gdi32.DeleteObject(ii.hbmMask)
        if ii.hbmColor:
            gdi32.DeleteObject(ii.hbmColor)
        return {
            "state": "ok",
            "winerror": 0,
            "cursor_pos": [int(ci.ptScreenPos.x), int(ci.ptScreenPos.y)],
            "message": "現在のカーソルハンドルは有効です（ERROR 1402 リスクなし）。",
        }

    err_code = int(kernel32.GetLastError())
    return {
        "state": "warning" if err_code == 1402 else "error",
        "winerror": err_code,
        "cursor_pos": [int(ci.ptScreenPos.x), int(ci.ptScreenPos.y)],
        "message": (
            "独自カーソルによる ERROR_INVALID_CURSOR_HANDLE (1402) を検出しました。"
            "撮影前にタイトルバー領域へクリックなしでカーソル退避してください。"
            if err_code == 1402
            else f"GetIconInfo が失敗しました（Win32 error={err_code}）。"
        ),
    }


def _enumerate_monitors_win32() -> list[dict[str, Any]]:
    """Windows 環境の全モニタ矩形を列挙する。"""
    if sys.platform != "win32":
        return []

    class _RECT(ctypes.Structure):
        _fields_ = [
            ("left", wintypes.LONG),
            ("top", wintypes.LONG),
            ("right", wintypes.LONG),
            ("bottom", wintypes.LONG),
        ]

    monitors: list[dict[str, Any]] = []
    callback_type = ctypes.WINFUNCTYPE(
        wintypes.BOOL,
        wintypes.HMONITOR,
        wintypes.HDC,
        ctypes.POINTER(_RECT),
        wintypes.LPARAM,
    )

    def _cb(_hmon: Any, _hdc: Any, lprc: Any, _data: Any) -> bool:
        r = lprc.contents
        monitors.append(
            {
                "left": int(r.left),
                "top": int(r.top),
                "right": int(r.right),
                "bottom": int(r.bottom),
            }
        )
        return True

    user32 = ctypes.windll.user32
    user32.EnumDisplayMonitors(0, 0, callback_type(_cb), 0)
    return monitors


def _run_cmd_readonly(cmd: list[str], timeout: int = 12) -> tuple[int, str]:
    """ReadOnly コマンドを安全に実行し (returncode, stdout+stderr) を返す。"""
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
        output = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
        return proc.returncode, output
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError) as exc:
        return 127, str(exc)


def check_environment_live(
    wsl_distro: str = "",
    sandbox_name: str = "noca-lite",
    runner: Callable[[list[str]], tuple[int, str]] | None = None,
) -> dict[str, Any]:
    """WSL2 / Docker / NOCA / OpenShell 所有権ラベルを読み取り専用で診断する。"""
    exec_fn = runner or _run_cmd_readonly
    if sys.platform != "win32" and runner is None:
        return {
            "state": "skipped",
            "docker_running": None,
            "noca_state": "skipped",
            "ownership": evaluate_ownership_labels(None),
            "message": "Windows 以外の環境のため WSL2 / Docker Desktop 診断をスキップしました。",
        }

    wsl_prefix = ["wsl"]
    if wsl_distro.strip():
        wsl_prefix.extend(["-d", wsl_distro.strip()])

    rc_docker, out_docker = exec_fn(wsl_prefix + ["docker", "info", "--format", "{{.ServerVersion}}"])
    docker_running = rc_docker == 0 and bool(out_docker.strip())
    if not docker_running:
        return {
            "state": "error",
            "docker_running": False,
            "noca_state": "unreachable",
            "ownership": {
                "state": "unknown",
                "missing_keys": [],
                "short_key_drift": [],
                "message": "Docker Desktop 未起動のためラベル未検査です。",
            },
            "message": "Docker Desktop が起動していないか、WSL2 から応答がありません。手動で起動後に再診断してください。",
        }

    rc_sb, out_sb = exec_fn(wsl_prefix + ["noca", "sandbox", "info", sandbox_name])
    lower_sb = out_sb.lower()
    if rc_sb != 0 or "error" in lower_sb:
        noca_state = "error"
    elif "drifted" in lower_sb or "missing" in lower_sb:
        noca_state = "missing"
    else:
        noca_state = "ok"

    rc_lbl, out_lbl = exec_fn(
        wsl_prefix
        + [
            "docker",
            "inspect",
            "--format",
            "{{json .Config.Labels}}",
            sandbox_name,
        ]
    )
    labels: dict[str, str] = {}
    if rc_lbl == 0 and out_lbl.strip().startswith("{"):
        try:
            parsed = json.loads(out_lbl.splitlines()[0])
            if isinstance(parsed, dict):
                labels = {str(k): str(v) for k, v in parsed.items()}
        except json.JSONDecodeError:
            labels = {}

    ownership = evaluate_ownership_labels(labels)
    overall = "ok" if (noca_state == "ok" and ownership["state"] == "ok") else (
        "error" if noca_state == "error" else "missing"
    )
    msg = (
        "WSL2 / Docker / NOCA サンドボックスおよび所有権ラベルはすべて正常です。"
        if overall == "ok"
        else f"要確認状態を検出しました（noca_state={noca_state}, ownership={ownership['state']}）。"
    )
    return {
        "state": overall,
        "docker_running": True,
        "noca_state": noca_state,
        "ownership": ownership,
        "message": msg,
    }


def build_demo_report() -> dict[str, Any]:
    """実環境なしで出力形式を体験できるデモ診断結果を返す。"""
    demo_monitors = [
        {"left": 0, "top": 0, "right": 3440, "bottom": 1440},
        {"left": 3440, "top": 0, "right": 5360, "bottom": 1080},
    ]
    ownership = evaluate_ownership_labels({"managed_by": "noca-cli"})
    return {
        "mode": "all",
        "source": "demo",
        "readonly": True,
        "checks": {
            "env": {
                "state": "missing",
                "docker_running": True,
                "noca_state": "missing",
                "ownership": ownership,
                "message": "【デモ】所有権ラベルのドリフト（短縮キーのみ）を検出しました。",
            },
            "cursor": {
                "state": "warning",
                "winerror": 1402,
                "cursor_pos": [1280, 720],
                "message": "【デモ】独自カーソルによる ERROR_INVALID_CURSOR_HANDLE (1402) を検出しました。",
            },
            "monitor": evaluate_monitors(demo_monitors),
        },
    }


def format_text_report(report: dict[str, Any]) -> str:
    """人間が読みやすいテキスト形式で診断結果を整形する。"""
    lines = [
        "=== noca-windows-preflight (100% ReadOnly 15秒事前診断) ===",
        f"実行元: {report.get('source', 'live')} / 対象モード: {report.get('mode', 'all')}",
        "",
    ]
    checks = report.get("checks", {})
    for key, label in (("env", "1. 環境・所有権ラベル"), ("cursor", "2. カーソル健全性 (ERROR 1402)"), ("monitor", "3. マルチモニタ・4 MiB 上限")):
        if key not in checks:
            continue
        item = checks[key]
        lines.append(f"[{str(item.get('state', 'unknown')).upper():7s}] {label}")
        lines.append(f"  -> {item.get('message', '')}")
        if key == "env" and isinstance(item.get("ownership"), dict):
            ow = item["ownership"]
            if ow.get("missing_keys"):
                lines.append(f"  -> 不足キー: {', '.join(ow['missing_keys'])}")
    lines.extend(
        [
            "",
            "--- 関連ドキュメント・完全版キット案内 ---",
            f"- 5大地雷と再起動復旧の無料解説 (Zenn): {ZENN_ARTICLE_URL}",
            f"- 全8章の教科書ガイド (Zenn Book): {ZENN_BOOK_URL}",
            f"- 実行キット・スターター一覧 (BOOTH): {BOOTH_SHOP_URL}",
        ]
    )
    return "\n".join(lines)


def main() -> int:
    """CLI エントリポイント。"""
    parser = argparse.ArgumentParser(
        description="Windows 11 + WSL2 上の NVIDIA NOCA Lite 15 秒 ReadOnly 事前診断"
    )
    parser.add_argument("--mode", choices=("all", "env", "cursor", "monitor"), default="all", help="診断対象")
    parser.add_argument("--json", action="store_true", help="JSON 形式で結果を出力")
    parser.add_argument("--demo", action="store_true", help="実環境へ接続せずデモ診断結果を出力")
    parser.add_argument("--wsl-distro", default="", help="WSL2 ディストリビューション名（任意）")
    parser.add_argument("--sandbox-name", default="noca-lite", help="対象 NOCA サンドボックス名")
    args = parser.parse_args()

    if args.demo:
        report = build_demo_report()
        if args.mode != "all":
            report["mode"] = args.mode
            report["checks"] = {args.mode: report["checks"][args.mode]}
    else:
        checks: dict[str, Any] = {}
        if args.mode in ("all", "env"):
            checks["env"] = check_environment_live(wsl_distro=args.wsl_distro, sandbox_name=args.sandbox_name)
        if args.mode in ("all", "cursor"):
            checks["cursor"] = _check_cursor_win32_native()
        if args.mode in ("all", "monitor"):
            checks["monitor"] = evaluate_monitors(_enumerate_monitors_win32())
        report = {
            "mode": args.mode,
            "source": "live-readonly",
            "readonly": True,
            "checks": checks,
        }

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(format_text_report(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
