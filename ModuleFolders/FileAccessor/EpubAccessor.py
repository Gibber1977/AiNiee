import logging
import os
import posixpath
import zipfile
from pathlib import Path
from typing import List, Tuple

from bs4 import BeautifulSoup

from ModuleFolders.FileAccessor import ZipUtil


logger = logging.getLogger(__name__)


class EpubAccessor:
    """
    增强版EPUB访问器，提供更好的兼容性和错误处理
    集成多种回退策略处理非标准EPUB格式
    """

    def read_content(self, source_file_path: Path):
        """
        读取EPUB内容，使用多种回退策略确保兼容性
        """
        try:
            with zipfile.ZipFile(source_file_path, 'r') as zipf:
                # 策略1: 标准EPUB格式
                try:
                    return self._read_standard_epub(zipf)
                except Exception:
                    pass
                
                # 策略2: 查找OPF文件的非标准位置
                try:
                    return self._read_epub_find_opf(zipf)
                except Exception:
                    pass
                
                # 策略3: 直接扫描HTML文件
                try:
                    return self._read_epub_scan_html(zipf)
                except Exception:
                    pass
            
            return []
            
        except Exception:
            logger.exception("EPUB读取失败")
            return []

    def _read_standard_epub(self, zipf: zipfile.ZipFile):
        """标准EPUB格式读取"""
        meta_content = zipf.read("META-INF/container.xml")
        meta_soup = BeautifulSoup(meta_content, "xml")
        opf_file = None

        for root_file in meta_soup.select('container rootfiles rootfile'):
            if root_file.get("media-type") == "application/oebps-package+xml":
                opf_file = root_file.get("full-path")
                break
        
        if opf_file is None:
            raise ValueError("未找到OPF文件路径")
            
        return self._extract_content_from_opf(zipf, opf_file)

    def _read_epub_find_opf(self, zipf: zipfile.ZipFile):
        """搜索OPF文件"""
        opf_files = [name for name in zipf.namelist() 
                    if name.endswith('.opf') or 'content.opf' in name.lower()]
        
        if not opf_files:
            raise ValueError("未找到OPF文件")
        
        # 尝试每个找到的OPF文件
        for opf_file in opf_files:
            try:
                return self._extract_content_from_opf(zipf, opf_file)
            except Exception:
                continue
        
        raise ValueError("所有OPF文件都无法解析")

    def _read_epub_scan_html(self, zipf: zipfile.ZipFile):
        """直接扫描HTML文件"""
        html_files = []
        
        for name in zipf.namelist():
            if (name.endswith('.html') or name.endswith('.xhtml') or 
                name.endswith('.htm')):
                # 跳过目录、导航等非内容文件
                if not any(skip in name.lower() for skip in ['toc', 'nav', 'cover', 'title']):
                    html_files.append(name)
        
        if not html_files:
            raise ValueError("未找到HTML内容文件")
        
        items = []
        for i, filename in enumerate(sorted(html_files)):
            try:
                content = zipf.read(filename).decode("utf-8", errors='ignore')
                # 验证是否包含有效文本内容
                soup = BeautifulSoup(content, "html.parser")
                text_content = soup.get_text().strip()
                
                if len(text_content) > 50:  # 至少50个字符
                    items.append((f"chapter_{i+1}", filename, content))
            except Exception:
                continue
        
        if not items:
            raise ValueError("未找到有效的文本内容")
        
        return items

    def _extract_content_from_opf(self, zipf: zipfile.ZipFile, opf_file: str):
        """从OPF文件提取内容"""
        opf_soup = BeautifulSoup(zipf.read(opf_file), "xml")
        files = {x.filename: x for x in zipf.infolist()}
        items = []
        
        for item in opf_soup.select("manifest item"):
            filename = posixpath.join(posixpath.dirname(opf_file), item["href"])
            
            # 更宽松的媒体类型检查
            media_type = item.get("media-type", "").lower()
            if ("xhtml" in media_type or "html" in media_type or 
                filename.endswith(('.html', '.xhtml', '.htm'))):
                
                if filename in files:
                    try:
                        content = zipf.read(files[filename]).decode("utf-8", errors='ignore')
                        items.append((item.get("id", f"item_{len(items)}"), filename, content))
                    except Exception:
                        continue
        
        return items

    def write_content(
        self, content: dict[str, str], write_file_path: Path,
        source_file_path: Path,
    ):
        """写入内容，保持原有接口"""
        ZipUtil.replace_in_zip_file(source_file_path, write_file_path, content)
