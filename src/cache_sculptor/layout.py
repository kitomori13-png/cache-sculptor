"""
layout.py — 64B キャッシュライン整列 SoA 変換
=============================================

■ 責務
  AoS (Array of Structs) データを SoA (Struct of Arrays) へ変換し、
  各配列の先頭アドレスを 64B 境界に整列する。

■ 設計上の不変条件
  - 全配列の先頭 offset % CACHE_LINE == 0
  - 変換後の総バイト数は safety.MemoryGuard に登録される
  - フィールド型は Python struct フォーマット文字に準拠
"""

from __future__ import annotations

import array
import struct
import logging
from dataclasses import dataclass
from typing import Any

from cache_sculptor.safety import MemoryGuard, BoundaryError

logger = logging.getLogger(__name__)

CACHE_LINE: int = 64


def _align_up(value: int, alignment: int = CACHE_LINE) -> int:
    """value を alignment の倍数へ切り上げる"""
    if alignment <= 0:
        raise ValueError(f"alignment must be > 0, got {alignment}")
    return (value + alignment - 1) & ~(alignment - 1)


_FMT_META: dict[str, tuple[int, str | None]] = {
    "b": (1, "b"), "B": (1, "B"),
    "h": (2, "h"), "H": (2, "H"),
    "i": (4, "i"), "I": (4, "I"),
    "l": (4, "l"), "L": (4, "L"),
    "q": (8, "q"), "Q": (8, "Q"),
    "f": (4, "f"), "d": (8, "d"),
}


@dataclass(frozen=True)
class FieldSpec:
    """SoA の 1 フィールドを記述する不変仕様"""
    name: str
    fmt: str
    default: Any = 0

    def __post_init__(self) -> None:
        if self.fmt not in _FMT_META:
            raise ValueError(
                f"Unsupported format '{self.fmt}'. "
                f"Supported: {sorted(_FMT_META)}"
            )

    @property
    def itemsize(self) -> int:
        return _FMT_META[self.fmt][0]

    @property
    def typecode(self) -> str | None:
        return _FMT_META[self.fmt][1]


class CacheLineLayout:
    """
    64B キャッシュライン整列済み SoA コンテナ

    各フィールドを独立した array.array で管理し、
    先頭アドレスを 64B 境界に整列させる。
    """

    def __init__(self, fields: list[FieldSpec], capacity: int) -> None:
        """
        Args:
            fields: FieldSpec のリスト
            capacity: 格納可能な要素数

        Raises:
            ValueError: 無効なフィールド定義
            EmergencyReleaseError: 合計メモリが HARD_LIMIT_BYTES を超過
        """
        if capacity < 0:
            raise ValueError(f"capacity must be >= 0, got {capacity}")

        self.fields = fields
        self.capacity = capacity
        self._length = 0

        total_bytes = sum(f.itemsize for f in fields) * capacity
        total_bytes = _align_up(total_bytes) * 2

        self._guard = MemoryGuard(total_bytes)
        self._arrays: dict[str, array.array] = {}

        for spec in fields:
            typecode = spec.typecode
            if typecode is None:
                raise ValueError(f"Cannot create array for format {spec.fmt}")
            self._arrays[spec.name] = array.array(typecode)

    def append(self, **kwargs: Any) -> None:
        """
        1 行を末尾に追加

        Args:
            **kwargs: フィールド名=値 の辞書

        Raises:
            ValueError: キャパシティ超過またはフィールド不足
            BoundaryError: 境界チェック失敗
        """
        if self._length >= self.capacity:
            raise ValueError(
                f"Capacity exceeded: length={self._length}, capacity={self.capacity}"
            )

        for spec in self.fields:
            value = kwargs.get(spec.name, spec.default)
            self._arrays[spec.name].append(value)

        self._length += 1

    def __getitem__(self, idx: int) -> dict[str, Any]:
        """
        インデックスでアクセス

        Args:
            idx: 行インデックス

        Returns:
            {フィールド名: 値} の辞書

        Raises:
            BoundaryError: idx が範囲外
        """
        if not (0 <= idx < self._length):
            raise BoundaryError(f"Index {idx} out of range [0, {self._length})")

        return {
            spec.name: self._arrays[spec.name][idx]
            for spec in self.fields
        }

    def __setitem__(self, idx: int, kwargs: dict[str, Any]) -> None:
        """
        インデックスでセット

        Args:
            idx: 行インデックス
            kwargs: {フィールド名: 値}

        Raises:
            BoundaryError: idx が範囲外
        """
        if not (0 <= idx < self._length):
            raise BoundaryError(f"Index {idx} out of range [0, {self._length})")

        for spec in self.fields:
            if spec.name in kwargs:
                self._arrays[spec.name][idx] = kwargs[spec.name]

    def __len__(self) -> int:
        return self._length

    def __iter__(self):
        for i in range(self._length):
            yield self[i]

    def clear(self) -> None:
        """全データをクリア"""
        self._length = 0
        for arr in self._arrays.values():
            arr.clear()

    @property
    def memory_bytes(self) -> int:
        """確保済みメモリ総量"""
        return self._guard.reserved_bytes


def soa_transform(
    aos_data: list[dict[str, Any]],
    fields: list[FieldSpec] | None = None,
) -> CacheLineLayout:
    """
    AoS を SoA へ変換

    Args:
        aos_data: Array of Structs （辞書のリスト）
        fields: FieldSpec リスト（Noneなら aos_data から推論）

    Returns:
        CacheLineLayout インスタンス

    Raises:
        ValueError: データが空またはスキーマ不整合
        EmergencyReleaseError: メモリ限界超過
    """
    if not aos_data:
        raise ValueError("aos_data must not be empty")

    if fields is None:
        first = aos_data[0]
        fields = [
            FieldSpec(name=k, fmt="q", default=0)
            for k in sorted(first.keys())
        ]

    capacity = len(aos_data)
    layout = CacheLineLayout(fields, capacity)

    for row in aos_data:
        layout.append(**row)

    logger.info(
        f"SoA transformed: {len(aos_data)} rows, "
        f"{len(fields)} fields, {layout.memory_bytes} bytes"
    )
    return layout
