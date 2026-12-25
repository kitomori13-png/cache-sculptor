"""
cache-sculptor v0.1.0
~~~~~~~~~~~~~~~~~~~~~
64B キャッシュライン整列 SoA 変換ツール。
Python 標準ライブラリのみ使用。

哲学:
  1. 自ら操作する安全ブレーキ  — safety.MemoryGuard が自律制御
  2. AI の統合性               — llms.txt でオープン共有
  3. ABE（1人×AI群）           — 既存 HW から ≥20% を引き出す
"""

from __future__ import annotations

__version__ = "0.1.0"
__all__ = [
    "CACHE_LINE",
    "FieldSpec",
    "CacheLineLayout",
    "soa_transform",
    "PaddedField",
    "pad_struct",
    "false_sharing_gap",
    "MemoryGuard",
    "BoundaryError",
    "EmergencyReleaseError",
]

from cache_sculptor.layout import CACHE_LINE, FieldSpec, CacheLineLayout, soa_transform
from cache_sculptor.padding import PaddedField, pad_struct, false_sharing_gap
from cache_sculptor.safety import MemoryGuard, BoundaryError, EmergencyReleaseError
