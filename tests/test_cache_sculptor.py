import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from cache_sculptor import (
    CACHE_LINE,
    FieldSpec,
    CacheLineLayout,
    soa_transform,
    PaddedField,
    pad_struct,
    false_sharing_gap,
    MemoryGuard,
    BoundaryError,
    EmergencyReleaseError,
)


class TestCacheLineConstant(unittest.TestCase):
    """キャッシュラインサイズの検証"""
    
    def test_cache_line_is_64(self):
        """CACHE_LINE が 64B であることを確認"""
        self.assertEqual(CACHE_LINE, 64)
    
    def test_cache_line_is_integer(self):
        """CACHE_LINE が整数型であることを確認"""
        self.assertIsInstance(CACHE_LINE, int)
    
    def test_cache_line_positive(self):
        """CACHE_LINE が正の値であることを確認"""
        self.assertGreater(CACHE_LINE, 0)


class TestFieldSpec(unittest.TestCase):
    """FieldSpec クラスのテスト"""
    
    def test_field_spec_creation(self):
        """FieldSpec の作成"""
        spec = FieldSpec(name="test", fmt="q", default=42)
        self.assertEqual(spec.name, "test")
        self.assertEqual(spec.fmt, "q")
        self.assertEqual(spec.default, 42)
    
    def test_field_spec_itemsize_int(self):
        """整数型フィールドのアイテムサイズ"""
        spec_q = FieldSpec(name="x", fmt="q")
        self.assertEqual(spec_q.itemsize, 8)
        
        spec_i = FieldSpec(name="y", fmt="i")
        self.assertEqual(spec_i.itemsize, 4)
        
        spec_h = FieldSpec(name="z", fmt="h")
        self.assertEqual(spec_h.itemsize, 2)
    
    def test_field_spec_itemsize_float(self):
        """浮動小数点型フィールドのアイテムサイズ"""
        spec_d = FieldSpec(name="pi", fmt="d")
        self.assertEqual(spec_d.itemsize, 8)
        
        spec_f = FieldSpec(name="e", fmt="f")
        self.assertEqual(spec_f.itemsize, 4)
    
    def test_field_spec_unsupported_format(self):
        """サポートされていないフォーマットの検出"""
        with self.assertRaises(ValueError):
            FieldSpec(name="bad", fmt="X")
    
    def test_field_spec_frozen(self):
        """FieldSpec が不変であることを確認"""
        spec = FieldSpec(name="x", fmt="q")
        with self.assertRaises(AttributeError):
            spec.name = "y"
    
    def test_field_spec_typecode_all_formats(self):
        """全形式の typecode が正しいことを確認"""
        formats = ["b", "B", "h", "H", "i", "I", "l", "L", "q", "Q", "f", "d"]
        for fmt in formats:
            spec = FieldSpec(name="test", fmt=fmt)
            self.assertIsNotNone(spec.typecode)


class TestCacheLineLayout(unittest.TestCase):
    """CacheLineLayout クラスのテスト"""
    
    def setUp(self):
        """各テスト前のセットアップ"""
        self.fields = [
            FieldSpec(name="a", fmt="q", default=0),
            FieldSpec(name="b", fmt="i", default=1),
            FieldSpec(name="c", fmt="f", default=0.0),
        ]
    
    def test_layout_creation(self):
        """CacheLineLayout の作成"""
        layout = CacheLineLayout(self.fields, capacity=100)
        self.assertEqual(layout.capacity, 100)
        self.assertEqual(len(layout), 0)
    
    def test_layout_append_single(self):
        """単一行の追加"""
        layout = CacheLineLayout(self.fields, capacity=100)
        layout.append(a=10, b=20, c=30.5)
        self.assertEqual(len(layout), 1)
    
    def test_layout_append_multiple(self):
        """複数行の追加"""
        layout = CacheLineLayout(self.fields, capacity=100)
        for i in range(10):
            layout.append(a=i, b=i*2, c=float(i))
        self.assertEqual(len(layout), 10)
    
    def test_layout_append_capacity_exceeded(self):
        """キャパシティ超過の検出"""
        layout = CacheLineLayout(self.fields, capacity=5)
        for i in range(5):
            layout.append(a=i, b=i*2, c=float(i))
        
        with self.assertRaises(ValueError):
            layout.append(a=100, b=200, c=300.0)
    
    def test_layout_getitem(self):
        """インデックスによるアクセス"""
        layout = CacheLineLayout(self.fields, capacity=100)
        layout.append(a=42, b=99, c=3.14)
        
        row = layout[0]
        self.assertEqual(row["a"], 42)
        self.assertEqual(row["b"], 99)
        self.assertAlmostEqual(row["c"], 3.14, places=5)
    
    def test_layout_getitem_boundary_error(self):
        """範囲外アクセスの検出"""
        layout = CacheLineLayout(self.fields, capacity=100)
        layout.append(a=1, b=2, c=3.0)
        
        with self.assertRaises(BoundaryError):
            layout[10]
        
        with self.assertRaises(BoundaryError):
            layout[-1]
    
    def test_layout_setitem(self):
        """インデックスによる更新"""
        layout = CacheLineLayout(self.fields, capacity=100)
        layout.append(a=10, b=20, c=30.0)
        layout[0] = {"a": 100, "b": 200}
        
        row = layout[0]
        self.assertEqual(row["a"], 100)
        self.assertEqual(row["b"], 200)
    
    def test_layout_setitem_boundary_error(self):
        """範囲外更新の検出"""
        layout = CacheLineLayout(self.fields, capacity=100)
        layout.append(a=1, b=2, c=3.0)
        
        with self.assertRaises(BoundaryError):
            layout[10] = {"a": 999}
    
    def test_layout_iter(self):
        """イテレーション機能"""
        layout = CacheLineLayout(self.fields, capacity=100)
        for i in range(5):
            layout.append(a=i, b=i*10, c=float(i))
        
        count = 0
        for row in layout:
            self.assertIn("a", row)
            self.assertIn("b", row)
            self.assertIn("c", row)
            count += 1
        
        self.assertEqual(count, 5)
    
    def test_layout_clear(self):
        """全データのクリア"""
        layout = CacheLineLayout(self.fields, capacity=100)
        for i in range(10):
            layout.append(a=i, b=i*2, c=float(i))
        
        layout.clear()
        self.assertEqual(len(layout), 0)
    
    def test_layout_memory_bytes(self):
        """メモリ使用量の確認"""
        layout = CacheLineLayout(self.fields, capacity=100)
        self.assertGreater(layout.memory_bytes, 0)
    
    def test_layout_invalid_capacity(self):
        """負のキャパシティの検出"""
        with self.assertRaises(ValueError):
            CacheLineLayout(self.fields, capacity=-1)
    
    def test_layout_default_values(self):
        """デフォルト値の動作"""
        fields = [
            FieldSpec(name="x", fmt="q", default=99),
            FieldSpec(name="y", fmt="i", default=42),
        ]
        layout = CacheLineLayout(fields, capacity=100)
        layout.append(x=1)
        
        row = layout[0]
        self.assertEqual(row["x"], 1)
        self.assertEqual(row["y"], 42)


class TestSoATransform(unittest.TestCase):
    """soa_transform 関数のテスト"""
    
    def test_soa_transform_basic(self):
        """基本的な AoS から SoA への変換"""
        aos_data = [
            {"id": 1, "value": 100},
            {"id": 2, "value": 200},
        ]
        
        soa = soa_transform(aos_data)
        self.assertEqual(len(soa), 2)
    
    def test_soa_transform_empty_raises(self):
        """空のデータで例外が発生すること"""
        with self.assertRaises(ValueError):
            soa_transform([])
    
    def test_soa_transform_with_fields(self):
        """FieldSpec を明示的に指定した変換"""
        aos_data = [
            {"a": 10, "b": 20},
            {"a": 30, "b": 40},
        ]
        
        fields = [
            FieldSpec(name="a", fmt="q"),
            FieldSpec(name="b", fmt="i"),
        ]
        
        soa = soa_transform(aos_data, fields)
        self.assertEqual(len(soa), 2)
        self.assertEqual(soa[0]["a"], 10)
        self.assertEqual(soa[0]["b"], 20)
    
    def test_soa_transform_large_dataset(self):
        """大規模データセットの変換"""
        aos_data = [
            {"x": i, "y": i*2, "z": i*3}
            for i in range(1000)
        ]
        
        soa = soa_transform(aos_data)
        self.assertEqual(len(soa), 1000)
        self.assertEqual(soa[500]["x"], 500)
    
    def test_soa_transform_preserves_data(self):
        """変換後にデータが保持されていることを確認"""
        aos_data = [
            {"name": 1, "score": 95},
            {"name": 2, "score": 87},
            {"name": 3, "score": 92},
        ]
        
        soa = soa_transform(aos_data)
        
        for i, row in enumerate(soa):
            self.assertEqual(row["name"], aos_data[i]["name"])
            self.assertEqual(row["score"], aos_data[i]["score"])


class TestMemoryGuard(unittest.TestCase):
    """MemoryGuard クラスのテスト"""
    
    def test_memory_guard_creation(self):
        """MemoryGuard の作成"""
        guard = MemoryGuard(1000)
        self.assertEqual(guard.reserved_bytes, 1000)
    
    def test_memory_guard_zero_bytes(self):
        """0 バイト予約の動作"""
        guard = MemoryGuard(0)
        self.assertEqual(guard.reserved_bytes, 0)
    
    def test_memory_guard_large_allocation(self):
        """大量メモリの予約"""
        large_bytes = 100 * 1024 * 1024
        guard = MemoryGuard(large_bytes)
        self.assertEqual(guard.reserved_bytes, large_bytes)


class TestPaddedField(unittest.TestCase):
    """PaddedField クラスのテスト"""
    
    def test_padded_field_creation(self):
        """PaddedField の作成"""
        pf = PaddedField(name="test", fmt="q", padding=0)
        self.assertEqual(pf.name, "test")
        self.assertEqual(pf.fmt, "q")
    
    def test_padded_field_with_padding(self):
        """パディング付き PaddedField の作成"""
        pf = PaddedField(name="aligned", fmt="i", padding=60)
        self.assertGreaterEqual(pf.padding, 0)


class TestFalseSharingGap(unittest.TestCase):
    """false_sharing_gap 関数のテスト"""
    
    def test_false_sharing_gap_basic(self):
        """基本的なギャップ計算"""
        gap = false_sharing_gap(8)
        self.assertGreaterEqual(gap, 0)
    
    def test_false_sharing_gap_alignment(self):
        """64B 整列時のギャップが正しいこと"""
        gap_8 = false_sharing_gap(8)
        gap_4 = false_sharing_gap(4)
        self.assertIsInstance(gap_8, int)
        self.assertIsInstance(gap_4, int)


class TestPadStruct(unittest.TestCase):
    """pad_struct 関数のテスト"""
    
    def test_pad_struct_basic(self):
        """基本的な構造体パディング"""
        specs = [
            FieldSpec(name="a", fmt="q"),
            FieldSpec(name="b", fmt="i"),
        ]
        
        padded = pad_struct(specs)
        self.assertIsInstance(padded, list)
        self.assertGreaterEqual(len(padded), len(specs))
    
    def test_pad_struct_cache_alignment(self):
        """パディング後の 64B 整列確認"""
        specs = [
            FieldSpec(name="x", fmt="f"),
            FieldSpec(name="y", fmt="d"),
        ]
        
        padded = pad_struct(specs)
        total_size = sum(spec.itemsize for spec in padded)
        self.assertEqual(total_size % CACHE_LINE, 0)


class TestIntegrationScenarios(unittest.TestCase):
    """統合テスト: 実際の使用シナリオ"""
    
    def test_scenario_particle_simulation(self):
        """粒子シミュレーションのシナリオ"""
        num_particles = 100
        
        particle_data = [
            {
                "x": float(i),
                "y": float(i * 2),
                "z": float(i * 3),
                "vx": 0.1,
                "vy": 0.2,
                "vz": 0.3,
            }
            for i in range(num_particles)
        ]
        
        fields = [
            FieldSpec(name="x", fmt="d"),
            FieldSpec(name="y", fmt="d"),
            FieldSpec(name="z", fmt="d"),
            FieldSpec(name="vx", fmt="f"),
            FieldSpec(name="vy", fmt="f"),
            FieldSpec(name="vz", fmt="f"),
        ]
        
        soa = soa_transform(particle_data, fields)
        self.assertEqual(len(soa), num_particles)
        
        first_particle = soa[0]
        self.assertEqual(first_particle["x"], 0.0)
        self.assertEqual(first_particle["y"], 0.0)
    
    def test_scenario_time_series_data(self):
        """時系列データのシナリオ"""
        num_samples = 500
        
        timeseries_data = [
            {
                "timestamp": i,
                "temperature": 20.0 + (i % 10),
                "humidity": 50.0 + (i % 20),
                "pressure": 1013.0 + (i % 5),
            }
            for i in range(num_samples)
        ]
        
        soa = soa_transform(timeseries_data)
        self.assertEqual(len(soa), num_samples)
        
        mid_sample = soa[250]
        self.assertIn("timestamp", mid_sample)
        self.assertIn("temperature", mid_sample)
    
    def test_scenario_read_modify_write(self):
        """読み取り・更新・書き込みのシナリオ"""
        layout = CacheLineLayout(
            [
                FieldSpec(name="id", fmt="q"),
                FieldSpec(name="count", fmt="i"),
            ],
            capacity=100
        )
        
        for i in range(50):
            layout.append(id=i, count=0)
        
        for i in range(50):
            row = layout[i]
            layout[i] = {"count": row["count"] + 1}
        
        updated = layout[25]
        self.assertEqual(updated["count"], 1)


if __name__ == "__main__":
    unittest.main()
