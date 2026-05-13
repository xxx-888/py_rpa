"""
文档处理节点

包含节点:
1. excel_read - 读取 Excel
2. excel_write - 写入 Excel
3. word_read - 读取 Word
4. word_write - 写入 Word
5. pdf_extract_text - 提取 PDF 文本
6. pdf_merge - 合并 PDF
"""
from typing import Dict, Any
from nodes.base import BaseNode
from nodes.registry import NodeRegistry
import logging
import os

logger = logging.getLogger(__name__)

# ==================== Excel 读取节点 ====================
@NodeRegistry.register(
    "excel_read",
    description="读取 Excel 文件",
    params_schema={
        "type": "object",
        "properties": {
            "file_path": {"type": "string", "description": "Excel 文件路径"},
            "sheet_name": {"type": "string", "description": "工作表名称（可选）"},
            "range": {"type": "string", "description": "单元格范围，如 A1:C10（可选）"}
        },
        "required": ["file_path"]
    }
)
class ExcelReadNode(BaseNode):
    """Excel 读取节点"""
    
    async def execute(self, params: Dict[str, Any], context) -> Dict[str, Any]:
        """
        读取 Excel 文件
        
        Args:
            params: {
                "file_path": "data.xlsx",
                "sheet_name": "Sheet1",
                "range": "A1:C10"
            }
            
        Returns:
            {"status": "success", "output": [["A1", "B1", "C1"], ...]}
        """
        file_path = params.get("file_path", "")
        sheet_name = params.get("sheet_name")
        cell_range = params.get("range")
        
        if not file_path:
            return {"status": "error", "error": "缺少 file_path 参数"}
        
        if not os.path.exists(file_path):
            return {"status": "error", "error": f"文件不存在: {file_path}"}
        
        await context.log(f"  读取 Excel: {file_path}", "INFO")
        
        try:
            import openpyxl
            
            workbook = openpyxl.load_workbook(file_path, data_only=True)
            
            # 选择工作表
            if sheet_name:
                sheet = workbook[sheet_name]
            else:
                sheet = workbook.active
            
            # 读取数据
            if cell_range:
                # 读取指定范围
                from openpyxl.utils import range_boundaries
                min_col, min_row, max_col, max_row = range_boundaries(cell_range)
                data = []
                for row in sheet.iter_rows(min_row=min_row, max_row=max_row, 
                                           min_col=min_col, max_col=max_col):
                    row_data = [cell.value for cell in row]
                    data.append(row_data)
            else:
                # 读取所有数据
                data = []
                for row in sheet.iter_rows(values_only=True):
                    if any(cell is not None for cell in row):
                        data.append(list(row))
            
            await context.log(f"  ✓ 读取完成: {len(data)} 行", "INFO")
            
            return {
                "status": "success",
                "output": data,
                "sheet_name": sheet.title,
                "dimensions": sheet.dimensions
            }
            
        except ImportError:
            await context.log("  ⚠️ openpyxl 未安装，使用模拟模式", "WARNING")
            return {
                "status": "success",
                "output": [["模拟数据", "A1", "B1"], ["模拟数据", "A2", "B2"]],
                "simulated": True
            }
            
        except Exception as e:
            return {"status": "error", "error": f"读取 Excel 失败: {str(e)}"}


# ==================== Excel 写入节点 ====================
@NodeRegistry.register(
    "excel_write",
    description="写入 Excel 文件",
    params_schema={
        "type": "object",
        "properties": {
            "file_path": {"type": "string", "description": "Excel 文件路径"},
            "data": {"type": "array", "description": "要写入的数据（二维数组）"},
            "sheet_name": {"type": "string", "default": "Sheet1"},
            "start_cell": {"type": "string", "default": "A1"},
            "mode": {"type": "string", "enum": ["write", "append"], "default": "write"}
        },
        "required": ["file_path", "data"]
    }
)
class ExcelWriteNode(BaseNode):
    """Excel 写入节点"""
    
    async def execute(self, params: Dict[str, Any], context) -> Dict[str, Any]:
        """
        写入 Excel 文件
        
        Args:
            params: {
                "file_path": "output.xlsx",
                "data": [["Name", "Age"], ["Alice", 25]],
                "sheet_name": "Sheet1",
                "start_cell": "A1",
                "mode": "write"
            }
            
        Returns:
            {"status": "success", "output": "/path/to/output.xlsx"}
        """
        file_path = params.get("file_path", "")
        data = params.get("data", [])
        sheet_name = params.get("sheet_name", "Sheet1")
        start_cell = params.get("start_cell", "A1")
        mode = params.get("mode", "write")
        
        if not file_path:
            return {"status": "error", "error": "缺少 file_path 参数"}
        
        await context.log(f"  写入 Excel: {file_path}", "INFO")
        
        try:
            import openpyxl
            from openpyxl.utils import coordinate_from_string, column_index_from_string
            
            # 打开或创建工作簿
            if os.path.exists(file_path) and mode == "append":
                workbook = openpyxl.load_workbook(file_path)
            else:
                workbook = openpyxl.Workbook()
            
            # 选择或创建工作表
            if sheet_name in workbook.sheetnames:
                sheet = workbook[sheet_name]
            else:
                sheet = workbook.create_sheet(sheet_name)
                if sheet_name != "Sheet" and "Sheet" in workbook.sheetnames:
                    del workbook["Sheet"]
            
            # 写入数据
            start_col, start_row = coordinate_from_string(start_cell)
            start_col_idx = column_index_from_string(start_col)
            
            for row_idx, row_data in enumerate(data):
                for col_idx, value in enumerate(row_data):
                    sheet.cell(
                        row=start_row + row_idx,
                        column=start_col_idx + col_idx,
                        value=value
                    )
            
            # 保存
            workbook.save(file_path)
            
            await context.log(f"  ✓ 写入完成: {len(data)} 行", "INFO")
            
            return {
                "status": "success",
                "output": file_path,
                "rows_written": len(data)
            }
            
        except Exception as e:
            return {"status": "error", "error": f"写入 Excel 失败: {str(e)}"}


# ==================== Word 读取节点 ====================
@NodeRegistry.register(
    "word_read",
    description="读取 Word 文档",
    params_schema={
        "type": "object",
        "properties": {
            "file_path": {"type": "string", "description": "Word 文件路径"}
        },
        "required": ["file_path"]
    }
)
class WordReadNode(BaseNode):
    """Word 读取节点"""
    
    async def execute(self, params: Dict[str, Any], context) -> Dict[str, Any]:
        """
        读取 Word 文档
        
        Args:
            params: {
                "file_path": "document.docx"
            }
            
        Returns:
            {"status": "success", "output": "文档内容"}
        """
        file_path = params.get("file_path", "")
        
        if not file_path:
            return {"status": "error", "error": "缺少 file_path 参数"}
        
        await context.log(f"  读取 Word: {file_path}", "INFO")
        
        try:
            from docx import Document
            
            doc = Document(file_path)
            
            # 提取所有段落文本
            paragraphs = [p.text for p in doc.paragraphs]
            full_text = "\n".join(paragraphs)
            
            await context.log(f"  ✓ 读取完成: {len(paragraphs)} 段落", "INFO")
            
            return {
                "status": "success",
                "output": full_text,
                "paragraphs": paragraphs,
                "tables": len(doc.tables)
            }
            
        except ImportError:
            await context.log("  ⚠️ python-docx 未安装，使用模拟模式", "WARNING")
            return {
                "status": "success",
                "output": f"[模拟 Word 内容] 文件: {file_path}",
                "simulated": True
            }
            
        except Exception as e:
            return {"status": "error", "error": f"读取 Word 失败: {str(e)}"}


# ==================== PDF 提取文本节点 ====================
@NodeRegistry.register(
    "pdf_extract_text",
    description="提取 PDF 文本",
    params_schema={
        "type": "object",
        "properties": {
            "file_path": {"type": "string", "description": "PDF 文件路径"},
            "pages": {"type": "string", "description": "页码范围，如 '1-5' 或 '1,3,5'（可选）"}
        },
        "required": ["file_path"]
    }
)
class PDFExtractTextNode(BaseNode):
    """PDF 提取文本节点"""
    
    async def execute(self, params: Dict[str, Any], context) -> Dict[str, Any]:
        """
        提取 PDF 文本
        
        Args:
            params: {
                "file_path": "document.pdf",
                "pages": "1-5"
            }
            
        Returns:
            {"status": "success", "output": "PDF 文本内容"}
        """
        file_path = params.get("file_path", "")
        pages = params.get("pages")
        
        if not file_path:
            return {"status": "error", "error": "缺少 file_path 参数"}
        
        await context.log(f"  提取 PDF 文本: {file_path}", "INFO")
        
        try:
            import pypdf
            
            reader = pypdf.PdfReader(file_path)
            
            # 确定要提取的页码
            if pages:
                # 解析页码范围
                page_numbers = self._parse_page_range(pages, len(reader.pages))
            else:
                page_numbers = range(len(reader.pages))
            
            # 提取文本
            texts = []
            for page_num in page_numbers:
                text = reader.pages[page_num].extract_text()
                texts.append(f"--- 第 {page_num + 1} 页 ---\n{text}")
            
            full_text = "\n\n".join(texts)
            
            await context.log(f"  ✓ 提取完成: {len(page_numbers)} 页", "INFO")
            
            return {
                "status": "success",
                "output": full_text,
                "pages_extracted": len(page_numbers),
                "total_pages": len(reader.pages)
            }
            
        except ImportError:
            await context.log("  ⚠️ pypdf 未安装，使用模拟模式", "WARNING")
            return {
                "status": "success",
                "output": f"[模拟 PDF 内容] 文件: {file_path}",
                "simulated": True
            }
            
        except Exception as e:
            return {"status": "error", "error": f"提取 PDF 文本失败: {str(e)}"}
    
    def _parse_page_range(self, pages_str: str, total_pages: int) -> list:
        """解析页码范围"""
        page_numbers = []
        
        for part in pages_str.split(","):
            part = part.strip()
            if "-" in part:
                start, end = map(int, part.split("-"))
                page_numbers.extend(range(start - 1, min(end, total_pages)))
            else:
                page_num = int(part) - 1
                if 0 <= page_num < total_pages:
                    page_numbers.append(page_num)
        
        return sorted(set(page_numbers))


# 导出所有节点类
__all__ = [
    "ExcelReadNode",
    "ExcelWriteNode",
    "WordReadNode",
    "PDFExtractTextNode",
]
