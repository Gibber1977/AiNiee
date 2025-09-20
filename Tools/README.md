# Tools 目录

## dataset_stress_test.py

### 功能简介
- 构建基于测试数据集的 `CacheProject`，执行保存、重载与性能评估流程。
- 输出缓存性能统计、token 缓存命中率以及内存优化结果，验证长任务场景的稳定性。
- 生成临时 EPUB 用例，检验 `EpubAccessor` 的回退逻辑。

### 前置准备
- 项目根目录示例：`<repo_root>/AiNiee`
- 默认数据集路径示例：`<repo_root>/AiNiee-Test-Dataset`
  - 数据集来源：https://github.com/NEKOparapa/AiNiee-Test-Dataset
  - 可通过环境变量 `AINIEE_DATASET_ROOT` 指定其他路径：
    ```powershell
    set AINIEE_DATASET_ROOT=D:\Datasets\AiNiee-Test-Dataset
    ```

### 使用步骤
1. 激活 Python 虚拟环境。
2. 在项目根目录运行：
   ```bash
   python Tools/dataset_stress_test.py
   ```
3. 命令行会输出 JSON 结果，其中包含：
   - 每个分类的文件数、条目总数、重载校验结果。
   - `performance.cache_manager_stats` 中的保存次数、耗时、缓存大小历史。
   - `token_cache` 的命中情况（hits、misses、hit_rate）。
   - `memory_cleanup` 的缓存清理与垃圾回收统计。
   - `epub_fallback` 的章节条目数量，用于判断 EPUB 回退是否生效。

### 输出目录
- 所有保存的缓存文件与日志位于 `cache_stress_output/`。
- 该目录已在 `.gitignore` 中忽略，用后可视情况清理。

### 回归建议
- 每次调整缓存或文件访问逻辑后，建议结合 `pytest` 用例执行一次压力测试。
- 对于 CI 环境，可根据资源情况选择性集成；若未集成，请在发布前人工运行并记录结果。
