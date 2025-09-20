from dataclasses import dataclass, field
from functools import lru_cache  # 优化: 使用lru_cache替代cache，限制内存占用
from typing import Any

import tiktoken

from ModuleFolders.Cache.BaseCache import ExtraMixin, ThreadSafeCache


class TranslationStatus:
    UNTRANSLATED = 0  # 待翻译
    TRANSLATED = 1  # 已翻译
    POLISHED = 2  # 已润色
    EXCLUDED = 7  # 已排除


@dataclass(repr=False)
class CacheItem(ThreadSafeCache, ExtraMixin):
    text_index: int = 0
    translation_status: int = 0
    model: str = ''
    source_text: str = ''
    translated_text: str = None
    polished_text: str = None
    text_to_detect: str = None
    """处理后的待（语言）检测文本"""
    lang_code: tuple[str, float, list[str]] | None = None
    """当前行的语言代码 格式: [语言代码, 置信度, 除最高置信度外的语言代码列表]"""
    extra: dict[str, Any] = field(default_factory=dict)
    """额外属性，用于存储特定reader产生的原文片段的额外属性，共用属性请加到CacheItem中"""

    # 这里的赋值操作会自动调用下面的setter方法，行为保持不变
    def __post_init__(self):
        if self.source_text is None:
            self.source_text = ""

        if self.translated_text is None:
            self.translated_text = ""

        if self.polished_text is None:
            self.polished_text = ""


    @property
    def final_text(self) -> str:
        """
        获取最终文本。
        按以下优先级返回：
        1. 润色后的文本 (polished_text)
        2. 翻译后的文本 (translated_text)
        3. 原文 (source_text)
        """
        return self.polished_text or self.translated_text or self.source_text
    
    @property
    def token_count(self):
        return self.get_token_count(self.source_text)

    @classmethod
    @lru_cache(maxsize=10000)  # 优化: 限制缓存大小为10000个条目，防止内存无限增长
    def get_token_count(cls, text) -> int:
        """计算文本的token数量，使用LRU缓存优化性能"""
        if not text or not text.strip():
            return 0
        try:
            return len(tiktoken.get_encoding("cl100k_base").encode(text))
        except Exception:
            # 降级处理：如果tiktoken失败，使用简单估算
            return len(text) // 4  # 粗略估算：每4个字符约等于1个token

    def get_lang_code(self, default_lang=None):
        """获取语言代码，可选择使用默认值"""
        if self.lang_code is None and default_lang is not None:
            return (default_lang, 1.0, [])
        return self.lang_code

    def _extra(self) -> dict[str, Any]:
        return self.extra
    
    @classmethod
    def clear_token_cache(cls) -> None:
        """清空token计算缓存，释放内存"""
        if hasattr(cls.get_token_count, 'cache_clear'):
            cls.get_token_count.cache_clear()
    
    @classmethod
    def get_token_cache_info(cls) -> dict:
        """获取token缓存统计信息"""
        if hasattr(cls.get_token_count, 'cache_info'):
            cache_info = cls.get_token_count.cache_info()
            return {
                'hits': cache_info.hits,
                'misses': cache_info.misses,
                'maxsize': cache_info.maxsize,
                'currsize': cache_info.currsize,
                'hit_rate': cache_info.hits / (cache_info.hits + cache_info.misses) if cache_info.hits + cache_info.misses > 0 else 0.0
            }
        return {'error': 'Cache info not available'}