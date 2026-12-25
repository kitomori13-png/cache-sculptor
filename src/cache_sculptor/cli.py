"""
cli.py — CLI エントリーポイント
===============================

■ 責務
  cache-sculptor コマンドラインツールの main() 関数を提供。
  SoA 変換のデモンストレーションと基本的なユーティリティ操作。
"""

from __future__ import annotations

import sys
import logging
from argparse import ArgumentParser, Namespace
from typing import NoReturn

from cache_sculptor import (
    CACHE_LINE,
    CacheLineLayout,
    soa_transform,
    FieldSpec,
    MemoryGuard,
    __version__,
)

logging.basicConfig(
    level=logging.INFO,
    format="[%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger(__name__)


def cmd_version(args: Namespace) -> int:
    """バージョン表示"""
    print(f"cache-sculptor v{__version__}")
    return 0


def cmd_info(args: Namespace) -> int:
    """システム情報表示"""
    print(f"CACHE_LINE: {CACHE_LINE} bytes")
    print(f"HARD_LIMIT_BYTES: {MemoryGuard.total_reserved()}")
    return 0


def cmd_demo(args: Namespace) -> int:
    """デモ実行：簡単な SoA 変換"""
    logger.info("Starting demo...")

    aos_data = [
        {"id": i, "value": i * 10, "flag": i % 2}
        for i in range(100)
    ]

    fields = [
        FieldSpec("id", "q", 0),
        FieldSpec("value", "q", 0),
        FieldSpec("flag", "b", 0),
    ]

    layout = soa_transform(aos_data, fields)

    print(f"\nDemo SoA Layout:")
    print(f"  Rows: {len(layout)}")
    print(f"  Fields: {[f.name for f in layout.fields]}")
    print(f"  Memory: {layout.memory_bytes} bytes")

    print(f"\nFirst 5 rows:")
    for i, row in enumerate(layout):
        if i >= 5:
            break
        print(f"  Row {i}: {row}")

    print(f"\nAccessing row[50]:")
    print(f"  {layout[50]}")

    logger.info("Demo completed successfully")
    return 0


def cmd_help(args: Namespace) -> int:
    """ヘルプ表示"""
    print("""
cache-sculptor v0.1.0
~~~~~~~~~~~~~~~~~~~~~
64B キャッシュライン整列 SoA 変換ツール

Usage:
  cache-sculptor [command] [options]

Commands:
  version         Show version
  info            Show system information
  demo            Run demonstration
  help            Show this help

Options:
  -h, --help      Show help message
  -v, --verbose   Enable verbose logging

Example:
  cache-sculptor demo
  cache-sculptor info
""")
    return 0


def main() -> NoReturn:
    """
    Main CLI entry point

    流れ:
      1. コマンドラインパースと初期化
      2. サブコマンド実行
      3. 終了コードで sys.exit()
    """
    parser = ArgumentParser(
        prog="cache-sculptor",
        description="64B キャッシュライン整列 SoA 変換ツール",
        add_help=False,
    )

    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Enable verbose logging"
    )

    parser.add_argument(
        "-h", "--help",
        action="store_true",
        help="Show help message"
    )

    subparsers = parser.add_subparsers(dest="command", help="Commands")
    subparsers.add_parser("version", help="Show version")
    subparsers.add_parser("info", help="Show system information")
    subparsers.add_parser("demo", help="Run demonstration")
    subparsers.add_parser("help", help="Show help")

    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    if args.help or not args.command:
        exit_code = cmd_help(args)
        sys.exit(exit_code)

    command_map = {
        "version": cmd_version,
        "info": cmd_info,
        "demo": cmd_demo,
        "help": cmd_help,
    }

    handler = command_map.get(args.command, cmd_help)

    try:
        exit_code = handler(args)
    except Exception as e:
        logger.error(f"Command failed: {e}", exc_info=True)
        exit_code = 1

    sys.exit(exit_code)


if __name__ == "__main__":
    main()
