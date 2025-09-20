#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""使用 AiNiee 测试数据集对缓存与 EPUB 访问器进行压力测试"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import time
import zipfile
from pathlib import Path
from typing import Iterable

# 项目与数据集路径
REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATASET_ROOT = (REPO_ROOT.parent / "AiNiee-Test-Dataset").resolve()
DATASET_ROOT = Path(os.getenv("AINIEE_DATASET_ROOT", DEFAULT_DATASET_ROOT))
OUTPUT_ROOT = REPO_ROOT / "cache_stress_output"

# 允许的纯文本后缀
TEXT_SUFFIXES = {
    ".txt", ".md", ".json", ".srt", ".vtt", ".lrc", ".yaml", ".yml", ".csv"
}

# 将项目根目录加入路径，便于直接导入模块
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from ModuleFolders.Cache.CacheManager import CacheManager
from ModuleFolders.Cache.CacheProject import CacheProject, CacheProjectStatistics, ProjectType
from ModuleFolders.Cache.CacheFile import CacheFile
from ModuleFolders.Cache.CacheItem import CacheItem, TranslationStatus
from ModuleFolders.FileAccessor.EpubAccessor import EpubAccessor


def iter_text_files(root: Path) -> Iterable[Path]:
    """枚举数据集中可用于缓存测试的纯文本文件"""
    for path in root.rglob("*"):
        if path.is_file() and path.suffix.lower() in TEXT_SUFFIXES:
            yield path


def build_project(category_dir: Path) -> tuple[CacheProject, list[str]]:
    """根据测试数据构造 CacheProject"""
    stats = CacheProjectStatistics()
    project = CacheProject(
        project_id=category_dir.name,
        project_type=ProjectType.TXT,
        project_name=category_dir.name,
        stats_data=stats,
    )
    skipped: list[str] = []
    text_index = 1

    for file_path in iter_text_files(category_dir):
        try:
            text = file_path.read_text(encoding="utf-8", errors="ignore")
        except Exception as exc:
            skipped.append(f"{file_path.name}({exc})")
            continue

        segments = [seg.strip() for seg in text.replace("\r\n", "\n").split("\n") if seg.strip()]
        if not segments:
            continue

        cache_items: list[CacheItem] = []
        for seg in segments:
            cache_items.append(CacheItem(
                text_index=text_index,
                translation_status=TranslationStatus.UNTRANSLATED,
                source_text=seg,
            ))
            text_index += 1

        storage_path = str(file_path.relative_to(DATASET_ROOT)).replace("\\", "/")
        cache_file = CacheFile(
            storage_path=storage_path,
            file_project_type=ProjectType.TXT,
            items=cache_items,
        )
        project.add_file(cache_file)
        stats.total_line += len(cache_items)

    return project, skipped


def run_cache_cycle(project: CacheProject, output_dir: Path) -> dict:
    """执行保存、读取与性能评估流程"""
    manager = CacheManager()
    manager.load_from_project(project)

    output_dir.mkdir(parents=True, exist_ok=True)
    manager.require_save_to_file(str(output_dir))
    manager.save_to_file()

    performance = manager.get_comprehensive_performance_report()
    memory_cleanup = manager.optimize_memory_usage()

    reloaded = CacheManager()
    reloaded.load_from_file(str(output_dir))
    reloaded_count = reloaded.get_item_count() if hasattr(reloaded, "project") else 0

    return {
        "performance": performance,
        "memory_cleanup": memory_cleanup,
        "reloaded_items": reloaded_count,
    }


def run_epub_fallback_test() -> dict:
    """构造非标准 EPUB 验证回退逻辑"""
    with tempfile.TemporaryDirectory() as tmpdir:
        epub_path = Path(tmpdir) / "non_standard.epub"
        with zipfile.ZipFile(epub_path, "w") as zf:
            zf.writestr("content/chapter1.html", "<html><body><p>章节一 " + "测试内容" * 30 + "</p></body></html>")
            zf.writestr("content/chapter2.xhtml", "<html><body><p>章节二 " + "更多内容" * 30 + "</p></body></html>")
        accessor = EpubAccessor()
        entries = accessor.read_content(epub_path)
        return {
            "status": "ok" if entries else "empty",
            "entries": len(entries),
        }


def main() -> int:
    if not DATASET_ROOT.exists():
        print(json.dumps({"error": f"数据集未找到: {DATASET_ROOT}"}, ensure_ascii=False))
        return 1

    OUTPUT_ROOT.mkdir(exist_ok=True)
    results: list[dict] = []

    category_dirs = sorted([p for p in DATASET_ROOT.iterdir() if p.is_dir()])
    for category_dir in category_dirs:
        project, skipped = build_project(category_dir)
        if not project.files:
            results.append({
                "category": category_dir.name,
                "status": "skipped",
                "reason": "无可处理文本文件",
                "skipped_files": skipped,
            })
            continue

        cycle_result = run_cache_cycle(project, OUTPUT_ROOT / category_dir.name)
        performance = cycle_result["performance"].get("cache_manager_stats", {})
        token_stats = cycle_result["performance"].get("token_cache_stats", {})

        results.append({
            "category": category_dir.name,
            "status": "ok",
            "files": len(project.files),
            "items": project.stats_data.total_line,
            "reloaded_items": cycle_result["reloaded_items"],
            "avg_save_time_ms": performance.get("avg_save_time_ms"),
            "last_save_time_ms": performance.get("last_save_time_ms"),
            "cache_size_history": performance.get("cache_size_history", [])[-1:] if performance.get("cache_size_history") else [],
            "token_cache": token_stats,
            "memory_cleanup": cycle_result["memory_cleanup"],
            "skipped_files": skipped,
        })

    results.append({"category": "epub_fallback", **run_epub_fallback_test()})

    print(json.dumps(results, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
