"""
padding.py — False Sharing 防止パディング
==========================================

■ 責務
  マルチスレッド環境で複数コアが同一キャッシュラインの異なるフィールドを
  更新する際の false sharing を防止する。

■ 設計上の不変条件
  - 各 PaddedField のサイズは CACHE_LINE の倍数
  - フィールド間のギャップは最小 CACHE_LINE バイト
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from typing import Any

from cache_sculptor.layout import CACHE_LINE, _align_up, FieldSpec

HARD_LIMIT_BYTES = 10 * 1024 * 1024 * 1024


def false_sharing_gap(field_size: int) -> int:
    """
    フィールドのパディング後のサイズを計算

    複数のコアが同一キャッシュラインの異なるデータにアクセスすると
    false sharing が発生する。次のキャッシュラインの先頭まで
    パディングして回避する。

    Args:
        field_size: フィールドの元々のサイズ

    Returns:
        CACHE_LINE の倍数にパディングされたサイズ
    """
    return _align_up(field_size, CACHE_LINE)


@dataclass(frozen=True)
class PaddedField:
    """
    False Sharing 防止済みフィールド定義

    元々のサイズから CACHE_LINE 倍数へ拡張される。
    """
    name: str
    fmt: str
    default: Any = 0

    @property
    def original_size(self) -> int:
        """パディング前のサイズ"""
        from cache_sculptor.layout import _FMT_META
        return _FMT_META.get(self.fmt, (0,))[0]

    @property
    def padded_size(self) -> int:
        """パディング後のサイズ（CACHE_LINE の倍数）"""
        return false_sharing_gap(self.original_size)

    @property
    def padding_bytes(self) -> int:
        """実際のパディング量"""
        return self.padded_size - self.original_size

    def to_field_spec(self) -> FieldSpec:
        """FieldSpec へ変換"""
        return FieldSpec(name=self.name, fmt=self.fmt, default=self.default)


def pad_struct(fields: list[tuple[str, str, Any]]) -> dict[str, PaddedField]:
    """
    フィールド定義をパディング適用で構成

    Args:
        fields: [(名前, フォーマット, デフォルト値), ...] のリスト

    Returns:
        {名前: PaddedField} の辞書

    Example:
        >>> padded = pad_struct([
        ...     ("x", "i", 0),
        ...     ("y", "i", 0),
        ...     ("z", "d", 0.0),
        ... ])
        >>> padded["x"].padded_size
        64
    """
    result: dict[str, PaddedField] = {}
    total_bytes = 0

    for name, fmt, default in fields:
        pf = PaddedField(name=name, fmt=fmt, default=default)
        result[name] = pf
        total_bytes += pf.padded_size

        if total_bytes > HARD_LIMIT_BYTES:
            raise ValueError(
                f"Total padded size {total_bytes} exceeds limit {HARD_LIMIT_BYTES}"
            )

    return result
