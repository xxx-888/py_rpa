"""
AI 智能体节点 - 调用 Ollama 本地 LLM

包含节点:
1. ai_text_inference - 文本推理
2. ai_image_understanding - 图像理解
3. ai_structured_output - 结构化输出（JSON）
4. ai_ocr - OCR 文字识别
"""
from typing import Dict, Any
from nodes.base import BaseNode
from nodes.registry import NodeRegistry
import logging
import json

logger = logging.getLogger(__name__)

# ==================== AI 文本推理节点 ====================
@NodeRegistry.register(
    "ai_text_inference",
    description="AI 文本推理（调用 Ollama）",
    params_schema={
        "type": "object",
        "properties": {
            "model": {"type": "string", "description": "模型名称", "default": "llama2"},
            "prompt": {"type": "string", "description": "Prompt 文本"},
            "system": {"type": "string", "description": "系统提示词（可选）"},
            "temperature": {"type": "number", "default": 0.7, "minimum": 0, "maximum": 2},
            "max_tokens": {"type": "integer", "default": 2048}
        },
        "required": ["prompt"]
    }
)
class AITextInferenceNode(BaseNode):
    """AI 文本推理节点"""
    
    async def execute(self, params: Dict[str, Any], context) -> Dict[str, Any]:
        """
        AI 文本推理
        
        Args:
            params: {
                "model": "llama2",
                "prompt": "请总结以下内容：{{input_text}}",
                "system": "你是一个有帮助的助手",
                "temperature": 0.7
            }
            
        Returns:
            {"status": "success", "output": "AI 生成的文本"}
        """
        model = params.get("model", "llama2")
        prompt = params.get("prompt", "")
        system = params.get("system", "")
        temperature = params.get("temperature", 0.7)
        max_tokens = params.get("max_tokens", 2048)
        
        if not prompt:
            return {"status": "error", "error": "缺少 prompt 参数"}
        
        await context.log(f"  AI 推理 (模型: {model})", "INFO")
        
        try:
            import ollama
            
            # 构建请求
            options = {
                "temperature": temperature,
                "num_predict": max_tokens
            }
            
            if system:
                response = ollama.generate(
                    model=model,
                    prompt=prompt,
                    system=system,
                    options=options
                )
            else:
                response = ollama.generate(
                    model=model,
                    prompt=prompt,
                    options=options
                )
            
            result_text = response["response"]
            
            await context.log(f"  ✓ AI 推理完成 ({len(result_text)} 字符)", "INFO")
            
            return {
                "status": "success",
                "output": result_text,
                "model": model,
                "eval_count": response.get("eval_count", 0)
            }
            
        except ImportError:
            # Ollama 未安装，返回模拟结果
            await context.log("  ⚠️ Ollama 未安装，使用模拟模式", "WARNING")
            return {
                "status": "success",
                "output": f"[模拟 AI 输出] 根据 Prompt: {prompt[:50]}...",
                "model": model,
                "simulated": True
            }
            
        except Exception as e:
            return {"status": "error", "error": f"AI 推理失败: {str(e)}"}


# ==================== AI 图像理解节点 ====================
@NodeRegistry.register(
    "ai_image_understanding",
    description="AI 图像理解（传入图片 URL 或路径）",
    params_schema={
        "type": "object",
        "properties": {
            "model": {"type": "string", "default": "llava"},
            "image": {"type": "string", "description": "图片 URL 或本地路径"},
            "prompt": {"type": "string", "default": "请描述这张图片"}
        },
        "required": ["image"]
    }
)
class AIImageUnderstandingNode(BaseNode):
    """AI 图像理解节点"""
    
    async def execute(self, params: Dict[str, Any], context) -> Dict[str, Any]:
        """
        图像理解
        
        Args:
            params: {
                "model": "llava",
                "image": "https://example.com/image.jpg",
                "prompt": "图片里有什么？"
            }
            
        Returns:
            {"status": "success", "output": "图片描述"}
        """
        model = params.get("model", "llava")
        image = params.get("image", "")
        prompt = params.get("prompt", "请描述这张图片")
        
        if not image:
            return {"status": "error", "error": "缺少 image 参数"}
        
        await context.log(f"  AI 图像理解 (模型: {model})", "INFO")
        
        try:
            import ollama
            
            response = ollama.generate(
                model=model,
                prompt=prompt,
                images=[image]
            )
            
            result_text = response["response"]
            
            await context.log(f"  ✓ 图像理解完成", "INFO")
            
            return {
                "status": "success",
                "output": result_text,
                "model": model
            }
            
        except Exception as e:
            return {"status": "error", "error": f"图像理解失败: {str(e)}"}


# ==================== AI 结构化输出节点 ====================
@NodeRegistry.register(
    "ai_structured_output",
    description="AI 结构化输出（强制 JSON 格式）",
    params_schema={
        "type": "object",
        "properties": {
            "model": {"type": "string", "default": "llama2"},
            "prompt": {"type": "string", "description": "Prompt（要求 JSON 输出）"},
            "schema": {"type": "object", "description": "期望的 JSON Schema"}
        },
        "required": ["prompt"]
    }
)
class AIStructuredOutputNode(BaseNode):
    """AI 结构化输出节点"""
    
    async def execute(self, params: Dict[str, Any], context) -> Dict[str, Any]:
        """
        结构化输出（JSON）
        
        Args:
            params: {
                "model": "llama2",
                "prompt": "提取以下文本中的姓名和年龄，返回 JSON",
                "schema": {"name": "string", "age": "integer"}
            }
            
        Returns:
            {"status": "success", "output": {"name": "张三", "age": 25}}
        """
        model = params.get("model", "llama2")
        prompt = params.get("prompt", "")
        schema = params.get("schema")
        
        if not prompt:
            return {"status": "error", "error": "缺少 prompt 参数"}
        
        # 增强 Prompt，要求 JSON 输出
        json_prompt = prompt + "\n\n请以纯 JSON 格式输出，不要包含其他文本。"
        if schema:
            json_prompt += f"\n\n期望的 JSON 格式：{json.dumps(schema, ensure_ascii=False)}"
        
        await context.log(f"  AI 结构化输出 (模型: {model})", "INFO")
        
        try:
            import ollama
            
            response = ollama.generate(
                model=model,
                prompt=json_prompt,
                options={"temperature": 0.1}  # 低温度，提高准确性
            )
            
            result_text = response["response"]
            
            # 尝试解析 JSON
            try:
                # 提取 JSON（可能包含在 markdown 代码块中）
                import re
                json_match = re.search(r'\{.*\}|\[.*\]', result_text, re.DOTALL)
                if json_match:
                    result_json = json.loads(json_match.group())
                else:
                    result_json = json.loads(result_text)
                
                await context.log(f"  ✓ 结构化输出解析成功", "INFO")
                
                return {
                    "status": "success",
                    "output": result_json,
                    "raw_text": result_text
                }
                
            except json.JSONDecodeError:
                # JSON 解析失败，返回原始文本
                await context.log(f"  ⚠️ JSON 解析失败，返回原始文本", "WARNING")
                return {
                    "status": "success",
                    "output": result_text,
                    "json_parse_failed": True
                }
            
        except Exception as e:
            return {"status": "error", "error": f"结构化输出失败: {str(e)}"}


# ==================== AI OCR 识别节点 ====================
@NodeRegistry.register(
    "ai_ocr",
    description="OCR 文字识别（使用 EasyOCR）",
    params_schema={
        "type": "object",
        "properties": {
            "image_path": {"type": "string", "description": "图片路径（与 image_base64 二选一）"},
            "image_base64": {"type": "string", "description": "图片 base64 编码（与 image_path 二选一）"},
            "lang": {"type": "array", "items": {"type": "string"}, "default": ["ch_sim", "en"]},
            "detail": {"type": "integer", "default": 0}
        },
    }
)
class AIOCRNode(BaseNode):
    """AI OCR 识别节点"""
    
    async def execute(self, params: Dict[str, Any], context) -> Dict[str, Any]:
        """
        OCR 文字识别
        
        Args:
            params: {
                "image_path": "screenshots/page.png",  # 或
                "image_base64": "iVBORw0KGgo...",  # 二选一
                "lang": ["ch_sim", "en"],
                "detail": 0
            }
            
        Returns:
            {"status": "success", "output": "识别的文本内容"}
        """
        image_path = params.get("image_path", "")
        image_base64 = params.get("image_base64", "")
        lang = params.get("lang", ["ch_sim", "en"])
        detail = params.get("detail", 0)
        
        if not image_path and not image_base64:
            return {"status": "error", "error": "缺少 image_path 或 image_base64 参数"}
        
        # 确定图片来源
        if image_path:
            await context.log(f"  OCR 识别: {image_path}", "INFO")
            image_to_ocr = image_path
        else:
            await context.log(f"  OCR 识别: base64 图片 ({len(image_base64)} 字符)", "INFO")
            image_to_ocr = image_base64
        
        try:
            import easyocr
            
            # 初始化 OCR 阅读器
            reader = easyocr.Reader(lang)
            
            # 执行 OCR
            result = reader.readtext(image_to_ocr, detail=detail)
            
            # 提取文本
            if detail == 0:
                text = "\n".join([item[1] for item in result]) if isinstance(result[0], (list, tuple)) else "\n".join(result)
            else:
                text = "\n".join([item[1] for item in result])
            
            await context.log(f"  ✓ OCR 识别完成 ({len(text)} 字符)", "INFO")
            
            return {
                "status": "success",
                "output": text,
                "raw_result": result
            }
            
        except ImportError:
            await context.log("  ⚠️ EasyOCR 未安装，使用模拟模式", "WARNING")
            
            # 模拟模式：根据图片路径或 base64 生成模拟结果
            if image_path:
                sim_text = f"[模拟 OCR 结果] 图片 {image_path} 的识别文本"
            else:
                sim_text = f"[模拟 OCR 结果] base64 图片的识别文本"
            
            return {
                "status": "success",
                "output": sim_text,
                "simulated": True
            }
            
        except Exception as e:
            return {"status": "error", "error": f"OCR 识别失败: {str(e)}"}


# 导出所有节点类
__all__ = [
    "AITextInferenceNode",
    "AIImageUnderstandingNode",
    "AIStructuredOutputNode",
    "AIOCRNode",
]
