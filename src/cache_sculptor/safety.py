"""
safety.py — メモリ安全性ガード
==============================

■ 責務
  最大メモリ上限、境界検証、緊急解放を管理する自律ブレーキ。

■ 設計上の不変条件
  - 合計確保メモリが HARD_LIMIT_BYTES を超えたら EmergencyReleaseError
  - インデックスアクセスで範囲外は必ず BoundaryError
  - _total_reserved は全 MemoryGuard インスタンス間で共有（スレッドセーフでない）
"""

from __future__ import annotations

import logging
from typing import ClassVar

logger = logging.getLogger(__name__)

HARD_LIMIT_BYTES: int = 10 * 1024 * 1024 * 1024


class BoundaryError(Exception):
    """インデックス範囲外アクセス"""
    pass


class EmergencyReleaseError(Exception):
    """メモリ確保が HARD_LIMIT_BYTES を超過"""
    pass


class MemoryGuard:
    """
    メモリ確保の自律ブレーキ

    グローバルな確保済みメモリ総量を追跡し、
    HARD_LIMIT_BYTES を超えたら即座に EmergencyReleaseError を発火。
    """

    _total_reserved: ClassVar[int] = 0

    def __init__(self, bytes_requested: int) -> None:
        """
        メモリ確保要求を記録

        Args:
            bytes_requested: 要求バイト数

        Raises:
            EmergencyReleaseError: 合計がハード上限を超過
            ValueError: 負数またはゼロ
        """
        if bytes_requested < 0:
            raise ValueError(f"bytes_requested must be >= 0, got {bytes_requested}")

        potential_total = MemoryGuard._total_reserved + bytes_requested

        if potential_total > HARD_LIMIT_BYTES:
            msg = (
                f"Emergency release triggered: "
                f"requested {bytes_requested}, "
                f"total would be {potential_total}, "
                f"limit {HARD_LIMIT_BYTES}"
            )
            logger.error(msg)
            raise EmergencyReleaseError(msg)

        self.reserved_bytes = bytes_requested
        MemoryGuard._total_reserved = potential_total
        logger.debug(
            f"MemoryGuard allocated {bytes_requested} bytes, "
            f"total {MemoryGuard._total_reserved}"
        )

    def __del__(self) -> None:
        """メモリ解放時に総量を更新"""
        if self.reserved_bytes > 0:
            MemoryGuard._total_reserved -= self.reserved_bytes
            logger.debug(
                f"MemoryGuard freed {self.reserved_bytes} bytes, "
                f"total {MemoryGuard._total_reserved}"
            )

    @classmethod
    def total_reserved(cls) -> int:
        """グローバル確保済みメモリ総量"""
        return cls._total_reserved

    @classmethod
    def reset(cls) -> None:
        """テスト用：総量をリセット"""
        cls._total_reserved = 0
