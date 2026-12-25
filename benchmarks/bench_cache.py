import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from cache_sculptor import FieldSpec, CacheLineLayout, soa_transform


def benchmark_aos_access(aos_data: list[dict[str, int]], iterations: int = 1000) -> float:
    """
    AoS (Array of Structs) アクセスパターンのベンチマーク
    
    Args:
        aos_data: Array of Structs データ
        iterations: 反復回数
    
    Returns:
        経過時間（秒）
    """
    start = time.perf_counter()
    
    accumulator = 0
    for _ in range(iterations):
        for row in aos_data:
            accumulator += row["field_a"]
            accumulator += row["field_b"]
            accumulator += row["field_c"]
            accumulator += row["field_d"]
    
    end = time.perf_counter()
    return end - start


def benchmark_soa_access(soa_layout: CacheLineLayout, iterations: int = 1000) -> float:
    """
    SoA (Struct of Arrays) アクセスパターンのベンチマーク
    キャッシュライン整列により局所性が向上
    
    Args:
        soa_layout: CacheLineLayout インスタンス
        iterations: 反復回数
    
    Returns:
        経過時間（秒）
    """
    start = time.perf_counter()
    
    accumulator = 0
    for _ in range(iterations):
        for row in soa_layout:
            accumulator += row["field_a"]
            accumulator += row["field_b"]
            accumulator += row["field_c"]
            accumulator += row["field_d"]
    
    end = time.perf_counter()
    return end - start


def generate_test_data(num_rows: int) -> list[dict[str, int]]:
    """
    テストデータを生成
    
    Args:
        num_rows: 生成する行数
    
    Returns:
        AoS フォーマットのデータ
    """
    return [
        {
            "field_a": i % 1000,
            "field_b": (i + 1) % 1000,
            "field_c": (i + 2) % 1000,
            "field_d": (i + 3) % 1000,
        }
        for i in range(num_rows)
    ]


def run_benchmark():
    """ベンチマークを実行してパフォーマンス比較"""
    print("=" * 70)
    print("cache-sculptor: AoS vs SoA キャッシュ整列性能比較")
    print("=" * 70)
    
    test_sizes = [100, 500, 1000, 5000]
    iterations_map = {100: 10000, 500: 2000, 1000: 1000, 5000: 200}
    
    for size in test_sizes:
        print(f"\n【テストサイズ: {size} 行】")
        
        aos_data = generate_test_data(size)
        iterations = iterations_map[size]
        
        aos_time = benchmark_aos_access(aos_data, iterations)
        print(f"  AoS アクセス:  {aos_time:.4f} 秒 ({iterations} 回反復)")
        
        fields = [
            FieldSpec(name="field_a", fmt="q", default=0),
            FieldSpec(name="field_b", fmt="q", default=0),
            FieldSpec(name="field_c", fmt="q", default=0),
            FieldSpec(name="field_d", fmt="q", default=0),
        ]
        soa_layout = soa_transform(aos_data, fields)
        
        soa_time = benchmark_soa_access(soa_layout, iterations)
        print(f"  SoA アクセス:  {soa_time:.4f} 秒 ({iterations} 回反復)")
        
        if aos_time > 0:
            improvement = (aos_time - soa_time) / aos_time * 100
            speedup = aos_time / soa_time
            print(f"  改善率:       {improvement:+.2f}% (速度向上率: {speedup:.2f}x)")
        
        memory_mb = soa_layout.memory_bytes / (1024 * 1024)
        print(f"  確保メモリ:   {memory_mb:.2f} MB")
        print(f"  キャッシュライン: 64 B（整列済み）")
    
    print("\n" + "=" * 70)
    print("ベンチマーク完了")
    print("=" * 70)


if __name__ == "__main__":
    run_benchmark()
