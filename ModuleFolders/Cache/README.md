# 缓存系统说明

## 模块概览
- `CacheProject` 负责存放项目级元数据（类型、统计信息、文件集合）。
- `CacheFile` 描述单个源文件的缓存快照（路径、编码、条目列表）。
- `CacheItem` 表示翻译条目，包含原文、译文、状态以及 `extra` 扩展字段。
- `CacheManager` 统一负责缓存读写、定时落盘、统计信息与内存维护。

## 缓存落盘
- 默认每 30 秒尝试写入一次缓存，可通过环境变量 `AINIEE_CACHE_SAVE_INTERVAL` 调整，最小值 5 秒。
  ```powershell
  set AINIEE_CACHE_SAVE_INTERVAL=15
  ```
- 写盘使用临时文件 + `os.replace` 原子替换，`ProjectStatistics.json` 同样采用原子写入，防止读取到半写内容。
- `save_to_file_require_path` 用于指定输出目录，调用 `require_save_to_file(output_path)` 后会在下一次计时器内触发保存。

## 缓存命中与 token 统计
- `CacheItem.get_token_count` 使用 `functools.lru_cache(maxsize=10000)` 缓存分词结果，减少重复计算。
- 通过 `CacheItem.get_token_cache_info()` 获取命中情况：
  ```python
  >>> CacheItem.get_token_cache_info()
  {
      'hits': 1200,
      'misses': 300,
      'maxsize': 10000,
      'currsize': 800,
      'hit_rate': 0.80
  }
  ```
- 如需释放内存，可调用 `CacheItem.clear_token_cache()`，或使用 `CacheManager.optimize_memory_usage()` 批量清理并触发垃圾回收。

## 性能统计
- `CacheManager` 在每次写盘后记录保存次数、最近一次耗时、序列化耗时、I/O 耗时以及缓存文件大小历史。
- `get_performance_stats()` 返回概览数据；`get_comprehensive_performance_report()` 则包含项目规模、token 缓存和推荐项，可用于诊断长任务性能。
- 建议在处理超大项目时定期打印统计数据，观察 `avg_save_time_ms` 和 `performance_trend_percent`，必要时调整保存间隔或引入懒加载策略。

## 维护建议
- 启动继续任务前若检测到 `ProjectStatistics.json` 缺失或为空，应提示用户清理输出目录后再重试。
- 压力测试可使用 `Tools/dataset_stress_test.py`：脚本会自动构造项目、保存缓存、重新加载并输出性能报告，帮助验证变更对稳定性的影响。
- 如果需要扩展缓存字段，优先放入 `extra` 字段，再统一由业务层解析，避免破坏现有结构。
