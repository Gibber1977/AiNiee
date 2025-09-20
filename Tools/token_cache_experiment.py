#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Token 缓存命中率实验脚本"""
from __future__ import annotations

import json
import random
import sys
import time
from pathlib import Path
from typing import Iterable

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from ModuleFolders.Cache.CacheItem import CacheItem
from Tools import dataset_stress_test as stress

RANDOM_SEED = 2025
FAILURE_RATE = 0.2
MAX_ITEMS = 5000  # 限制最大条目数，避免占用过多时间


def iter_cache_items(category_dirs: Iterable[Path]):
    """批量构造 CacheItem 列表"""
    collected: list[CacheItem] = []
    for category_dir in category_dirs:
        project, skipped = stress.build_project(category_dir)
        if skipped:
            print(json.dumps({"category": category_dir.name, "skipped": skipped}, ensure_ascii=False))
        for cache_file in project.files.values():
            collected.extend(cache_file.items)
            if len(collected) >= MAX_ITEMS:
                return collected[:MAX_ITEMS]
    return collected


def run_experiment(items: list[CacheItem]):
    random.Random(RANDOM_SEED).shuffle(items)

    # 初始清理缓存
    CacheItem.clear_token_cache()

    start = time.perf_counter()
    for item in items:
        CacheItem.get_token_count(item.source_text)
    first_pass_time = time.perf_counter() - start
    stats_after_first = CacheItem.get_token_cache_info()

    failure_count = max(1, int(len(items) * FAILURE_RATE))
    failure_items = items[:failure_count]

    start = time.perf_counter()
    for item in failure_items:
        CacheItem.get_token_count(item.source_text)
    second_pass_time = time.perf_counter() - start
    stats_after_second = CacheItem.get_token_cache_info()

    CacheItem.clear_token_cache()
    start = time.perf_counter()
    for item in failure_items:
        CacheItem.get_token_count(item.source_text)
    third_pass_time = time.perf_counter() - start
    stats_after_third = CacheItem.get_token_cache_info()

    result = {
        "total_items": len(items),
        "failure_items": failure_count,
        "failure_rate": FAILURE_RATE,
        "first_pass_time_sec": first_pass_time,
        "second_pass_time_sec": second_pass_time,
        "third_pass_time_sec": third_pass_time,
        "stats_after_first": stats_after_first,
        "stats_after_second": stats_after_second,
        "stats_after_third": stats_after_third,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    dataset_root = stress.DATASET_ROOT
    if not dataset_root.exists():
        raise SystemExit(f"数据集未找到: {dataset_root}")
    categories = sorted([p for p in dataset_root.iterdir() if p.is_dir()])
    items = iter_cache_items(categories)
    if not items:
        raise SystemExit("未收集到可用于实验的文本条目")
    run_experiment(items)
