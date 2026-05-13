"""
通用 AI 节点 - 支持多家大模型厂商

包含节点:
1. ai_universal_chat - 通用对话（支持 OpenAI, DeepSeek, 智谱,  etc.)
2. ai_universal_vision - 通用视觉理解（支持图片输入）
3. ai_universal_ocr - 通用 OCR（自动选择最佳方式）
"""

from typing import Dict, Any, List
from nodes.base import BaseNode
from nodes.registry import NodeRegistry
from services.ai_service import AIService
import logging

logger = logging.getLogger(__name__)


# ==================== 通用对话节点 ====================
@NodeRegistry.register(
    "ai_universal_chat",
    description="通用 AI 对话（支持 OpenAI/DeepSeek/智谱/本地 Ollama）",
    params_schema={
        "type": "object",
        "properties": {
            "provider": {
                "type": "string",
                "enum": ["ollama", "openai", "deepseek", "zhipu", "wenxin", "qwen"],
                "default": "ollama",
                "description": "AI 厂商"
            },
            "model": {"type": "string", "description": "模型名称（留空则使用默认模型）"},
            "prompt": {"type": "string", "description": "提示词"},
            "system": {"type": "string", "description": "系统提示词（可选）"},
            "api_key": {"type": "string", "description": "API 密钥（可选，优先使用环境变量）"},
            "api_base": {"type": "string", "description": "API 基础 URL（可选，用于自定义端点）"},
            "temperature": {"type": "number", "default": 0.7, "minimum": 0, "maximum": 2},
            "max_tokens": {"type": "integer", "default": 2048}
        },
        "required": ["prompt"]
    }
)
class AIUniversalChatNode(BaseNode):
    """通用 AI 对话节点"""
    
    async def execute(self, params: Dict[str, Any], context) -> Dict[str, Any]:
        """
        通用 AI 对话
        
        Args:
            params: {
                "provider": "deepseek",
                "model": "deepseek-chat",
                "prompt": "请总结以下内容：{{input_text}}",
                "system": "你是一个有帮助的助手",
                "api_key": "sk-...",  # 可选
                "temperature": 0.7,
                "max_tokens": 2048
            }
            
        Returns:
            {"status": "success", "output": "AI 生成的文本", "model": "...", "provider": "..."}
        """
        provider = params.get("provider", "ollama")
        model = params.get("model", "")
        prompt = params.get("prompt", "")
        system = params.get("system", "")
        api_key = params.get("api_key", "")
        api_base = params.get("api_base", "")
        temperature = params.get("temperature", 0.7)
        max_tokens = params.get("max_tokens", 2048)
        
        if not prompt:
            return {"status": "error", "error": "缺少 prompt 参数"}
        
        # 如果没有指定 model，使用默认模型
        if not model:
            provider_info = AIService.get_provider_info(provider)
            model = provider_info.get("default_model", "")
        
        await context.log(f"  AI 对话 (厂商: {provider}, 模型: {model})", "INFO")
        await context.log(f"  提示词长度: {len(prompt)} 字符", "INFO")
        if system:
            await context.log(f"  系统提示词长度: {len(system)} 字符", "INFO")
        await context.log(f"  温度: {temperature}, 最大Token: {max_tokens}", "INFO")
        
        # 检查 API 密钥（不输出完整密钥）
        if api_key:
            masked_key = api_key[:8] + "..." if len(api_key) > 8 else "***"
            await context.log(f"  API 密钥: {masked_key}", "INFO")
        else:
            await context.log("  API 密钥: 未提供（将使用环境变量）", "WARNING")
        
        try:
            # 创建 AI 服务
            ai = AIService(
                provider=provider,
                model=model,
                api_key=api_key,
                api_base=api_base,
                temperature=temperature,
                max_tokens=max_tokens,
            )
            
            # 生成
            await context.log("  🔄 正在调用 AI API...", "INFO")
            result = await ai.generate(prompt, system)
            await context.log(f"  API 返回状态: {result['status']}", "INFO")
            
            if result["status"] == "success":
                output_text = result["text"]
                await context.log(f"  ✓ AI 对话完成 ({len(output_text)} 字符)", "INFO")
                
                # 检查空响应
                if not output_text or output_text.strip() == "":
                    await context.log("  ⚠️ 警告：AI 返回了空内容！", "WARNING")
                    await context.log("  可能原因：1) API 密钥无效 2) 模型不支持该请求 3) 提示词有问题", "WARNING")
                
                # 把AI回复打到日志（推送到前端）
                if len(output_text) > 500:
                    await context.log("  AI 回复（前500字符）:\n" + output_text[:500], "INFO")
                else:
                    await context.log("  AI 回复:\n" + output_text, "INFO")
                
                return {
                    "status": "success",
                    "output": result["text"],
                    "model": model,
                    "provider": provider,
                    "raw": result.get("raw", {}),
                }
            else:
                return result
                
        except Exception as e:
            import traceback
            error_detail = traceback.format_exc()
            await context.log(f"  ❌ AI 对话失败: {str(e)}", "ERROR")
            await context.log(f"  错误详情:\n{error_detail}", "ERROR")
            return {"status": "error", "error": f"AI 对话失败: {str(e)}"}


# ==================== 通用视觉理解节点 ====================
@NodeRegistry.register(
    "ai_universal_vision",
    description="通用 AI 视觉理解（支持图片/视频/文件理解，智谱 AI 最佳实践）",
    params_schema={
        "type": "object",
        "properties": {
            "provider": {
                "type": "string",
                "enum": ["ollama", "openai", "zhipu", "wenxin", "qwen"],
                "default": "zhipu",
                "description": "AI 厂商（zhipu 支持图片/视频/文件理解）"
            },
            "model": {"type": "string", "description": "模型名称（留空则使用默认模型）"},
            "input_type": {
                "type": "string",
                "enum": ["image", "video", "file", "image_path"],
                "default": "image",
                "description": "输入类型：image=Base64, video=视频 URL, file=文件 URL, image_path=本地图片路径"
            },
            "image": {"type": "string", "description": "图片 Base64 或 URL（input_type=image 时使用）"},
            "image_path": {"type": "string", "description": "本地图片路径（input_type=image_path 时使用）"},
            "video_url": {"type": "string", "description": "视频 URL（input_type=video 时使用，智谱 AI 支持）"},
            "file_url": {"type": "string", "description": "文件 URL（input_type=file 时使用，智谱 AI 支持）"},
            "prompt": {"type": "string", "default": "请描述这个内容"},
            "api_key": {"type": "string", "description": "API 密钥（可选）"},
            "api_base": {"type": "string", "description": "API 基础 URL（可选）"},
        },
        "required": []
    }
)
class AIUniversalVisionNode(BaseNode):
    """通用 AI 视觉理解节点"""
    
    async def execute(self, params: Dict[str, Any], context) -> Dict[str, Any]:
        """
        通用 AI 视觉理解
        
        Args:
            params: {
                "provider": "openai",
                "model": "gpt-4-vision-preview",
                "image": "{{img_flag.base64}}",  # 或
                "image_path": "screenshots/img.png",  # 二选一
                "prompt": "图片里有什么？",
                "api_key": "sk-..."  # 可选
            }
            
        Returns:
            {"status": "success", "output": "图片描述"}
        """
        provider = params.get("provider", "zhipu")
        model = params.get("model", "")
        input_type = params.get("input_type", "image")
        image = params.get("image", "")
        image_path = params.get("image_path", "")
        video_url = params.get("video_url", "")
        file_url = params.get("file_url", "")
        prompt = params.get("prompt", "请描述这个内容")
        api_key = params.get("api_key", "")
        api_base = params.get("api_base", "")
        
        # 构建输入内容
        content_parts = []
        
        try:
            if input_type == "image" and image:
                # Base64 图片
                content_parts.append({
                    "type": "image_url",
                    "image_url": {"url": f"data:image/png;base64,{image}"}
                })
            elif input_type == "image_path" and image_path:
                # 本地图片路径
                import os
                if os.path.isfile(image_path):
                    import base64
                    with open(image_path, "rb") as f:
                        img_base64 = base64.b64encode(f.read()).decode('utf-8')
                    content_parts.append({
                        "type": "image_url",
                        "image_url": {"url": f"data:image/png;base64,{img_base64}"}
                    })
                else:
                    return {"status": "error", "error": f"图片文件不存在: {image_path}"}
            elif input_type == "video" and video_url:
                # 视频理解（智谱 AI 支持）
                content_parts.append({
                    "type": "video_url",
                    "video_url": {"url": video_url}
                })
            elif input_type == "file" and file_url:
                # 文件理解（智谱 AI 支持）
                content_parts.append({
                    "type": "file_url",
                    "file_url": {"url": file_url}
                })
            else:
                return {"status": "error", "error": f"缺少有效的输入参数（input_type={input_type}）"}
            
            # 添加提示词
            content_parts.append({"type": "text", "text": prompt})
            
        except Exception as e:
            return {"status": "error", "error": f"处理输入失败: {str(e)}"}
        
        # 如果没有指定 model，使用默认模型
        if not model:
            provider_info = AIService.get_provider_info(provider)
            model = provider_info.get("default_model", "")
        
        await context.log(f"  AI 视觉理解 (厂商: {provider}, 模型: {model}, 类型: {input_type})", "INFO")
        
        # 检查：智谱 OCR 模型不支持内嵌 base64 图片，提前警告
        if provider == "zhipu" and "ocr" in model.lower():
            if input_type in ["image", "image_path"]:
                await context.log("  ⚠️ 警告：GLM-OCR 模型不支持内嵌 base64 图片！", "WARNING")
                await context.log("  建议方案：① 改用视觉模型 glm-5v-turbo；② 将图片上传至公网后使用 file_url 参数", "WARNING")
        
        # 检查输入内容
        if input_type == "image" and image:
            await context.log(f"  输入: Base64 图片 (长度: {len(image)} 字符)", "INFO")
        elif input_type == "image_path" and image_path:
            await context.log(f"  输入: 本地图片路径 ({image_path})", "INFO")
        elif input_type == "video" and video_url:
            await context.log(f"  输入: 视频 URL ({video_url[:100]}...)", "INFO")
        elif input_type == "file" and file_url:
            await context.log(f"  输入: 文件 URL ({file_url[:100]}...)", "INFO")
        
        await context.log(f"  提示词: {prompt[:100]}..." if len(prompt) > 100 else f"  提示词: {prompt}", "INFO")
        
        # 检查 API 密钥（不输出完整密钥）
        if api_key:
            masked_key = api_key[:8] + "..." if len(api_key) > 8 else "***"
            await context.log(f"  API 密钥: {masked_key}", "INFO")
        else:
            await context.log("  API 密钥: 未提供（将使用环境变量）", "WARNING")
        
        try:
            # 创建 AI 服务
            ai = AIService(
                provider=provider,
                model=model,
                api_key=api_key,
                api_base=api_base,
            )
            
            # 构建消息
            messages = [{"role": "user", "content": content_parts}]
            
            # 生成（直接调用 ai_service 的 _generate_zhipu 或 _generate_openai_compatible）
            # 我们需要直接调用，因为要传完整的 messages
            await context.log("  🔄 正在调用 AI API（视觉理解）...", "INFO")
            
            if provider == "zhipu":
                result = await ai._generate_zhipu(prompt, images=None, messages=messages)
            else:
                # 其他厂商只支持图片
                images = [image] if input_type == "image" and image else None
                result = await ai.generate(prompt, images=images)
            
            await context.log(f"  API 返回状态: {result['status']}", "INFO")
            
            if result["status"] == "success":
                output_text = result["text"]
                await context.log(f"  ✓ 视觉理解完成 ({len(output_text)} 字符)", "INFO")
                
                # 检查空响应
                if not output_text or output_text.strip() == "":
                    await context.log("  ⚠️ 警告：AI 返回了空内容！", "WARNING")
                    await context.log("  可能原因：1) API 密钥无效 2) 模型不支持该请求 3) 图片无法识别", "WARNING")
                
                # 把识别结果打到日志（推送到前端）
                if len(output_text) > 500:
                    await context.log("  识别结果（前500字符）:\n" + output_text[:500], "INFO")
                else:
                    await context.log("  识别结果:\n" + output_text, "INFO")
                
                return {
                    "status": "success",
                    "output": result["text"],
                    "model": model,
                    "provider": provider,
                }
            else:
                return result
                
        except Exception as e:
            import traceback
            error_detail = traceback.format_exc()
            await context.log(f"  ❌ 视觉理解失败: {str(e)}", "ERROR")
            await context.log(f"  错误详情:\n{error_detail}", "ERROR")
            return {"status": "error", "error": f"视觉理解失败: {str(e)}"}


# ==================== 通用 OCR 节点 ====================
@NodeRegistry.register(
    "ai_universal_ocr",
    description="通用 OCR 文字识别（自动选择 AI 视觉模型或 EasyOCR）",
    params_schema={
        "type": "object",
        "properties": {
            "method": {
                "type": "string",
                "enum": ["auto", "ai", "easyocr"],
                "default": "auto",
                "description": "识别方法：auto=自动选择, ai=使用 AI 视觉模型, easyocr=使用 EasyOCR"
            },
            "provider": {
                "type": "string",
                "enum": ["ollama", "openai", "zhipu", "wenxin", "qwen"],
                "default": "ollama",
                "description": "AI 厂商（method=ai 时有效）"
            },
            "model": {"type": "string", "description": "模型名称（留空则使用默认模型）"},
            "image": {"type": "string", "description": "图片路径或 base64 编码"},
            "image_path": {"type": "string", "description": "图片路径（与 image 二选一）"},
            "language": {"type": "array", "items": {"type": "string"}, "default": ["ch_sim", "en"], "description": "语言（EasyOCR 用）"},
            "api_key": {"type": "string", "description": "API 密钥（可选）"},
        },
        "required": ["image", "image_path"]
    }
)
class AIUniversalOCRNode(BaseNode):
    """通用 OCR 识别节点"""
    
    async def execute(self, params: Dict[str, Any], context) -> Dict[str, Any]:
        """
        通用 OCR 文字识别
        
        Args:
            params: {
                "method": "auto",  # auto, ai, easyocr
                "provider": "openai",
                "model": "gpt-4-vision-preview",
                "image": "{{img_flag.base64}}",
                "language": ["ch_sim", "en"],
                "api_key": "sk-..."  # 可选
            }
            
        Returns:
            {"status": "success", "output": "识别的文本内容"}
        """
        method = params.get("method", "auto")
        provider = params.get("provider", "ollama")
        model = params.get("model", "")
        image = params.get("image", "")
        image_path = params.get("image_path", "")
        language = params.get("language", ["ch_sim", "en"])
        api_key = params.get("api_key", "")
        
        # 获取图片路径（用于 EasyOCR）
        img_path_for_easyocr = ""
        if image_path:
            img_path_for_easyocr = image_path
        elif image and not image.startswith("iVBOR"):
            # 假设 image 是路径
            import os
            if os.path.isfile(image):
                img_path_for_easyocr = image
        
        # 自动选择方法
        if method == "auto":
            # 优先使用 AI 视觉模型（更准确）
            method = "ai"
            await context.log("  自动选择：使用 AI 视觉模型进行 OCR", "INFO")
        
        await context.log(f"  OCR 识别 (方法: {method})", "INFO")
        
        try:
            if method == "easyocr":
                # 使用 EasyOCR
                import easyocr
                
                if not img_path_for_easyocr:
                    return {"status": "error", "error": "EasyOCR 需要图片路径，请提供 image_path"}
                
                reader = easyocr.Reader(language)
                result = reader.readtext(img_path_for_easyocr, detail=0)
                text = "\n".join(result)
                
                await context.log(f"  ✓ EasyOCR 识别完成 ({len(text)} 字符)", "INFO")
                
                return {
                    "status": "success",
                    "output": text,
                    "method": "easyocr",
                }
                
            else:
                # 使用 AI 视觉模型
                if not model:
                    provider_info = AIService.get_provider_info(provider)
                    model = provider_info.get("default_model", "")
                
                # 获取图片数据
                image_data = None
                if image:
                    image_data = [image]
                elif image_path:
                    import os
                    if os.path.isfile(image_path):
                        import base64
                        with open(image_path, "rb") as f:
                            image_data = [base64.b64encode(f.read()).decode('utf-8')]
                
                if not image_data:
                    return {"status": "error", "error": "缺少有效的图片数据"}
                
                # 创建 AI 服务
                ai = AIService(
                    provider=provider,
                    model=model,
                    api_key=api_key,
                )
                
                # 优化的 prompt
                ocr_prompt = "请识别图片中的文字，只输出识别结果，不要输出其他内容。如果图片中有多行文字，请按原格式输出。"
                
                await context.log(f"  🔄 正在调用 AI API（OCR）...", "INFO")
                await context.log(f"  厂商: {provider}, 模型: {model}", "INFO")
                if image_data:
                    await context.log(f"  图片数据长度: {len(image_data[0])} 字符", "INFO")
                
                # 生成
                result = await ai.generate(ocr_prompt, images=image_data)
                
                await context.log(f"  API 返回状态: {result['status']}", "INFO")
                
                if result["status"] == "success":
                    text = result["text"]
                    
                    # 检查空响应
                    if not text or text.strip() == "":
                        await context.log("  ⚠️ 警告：AI OCR 返回了空内容！", "WARNING")
                        await context.log("  可能原因：1) API 密钥无效 2) 图片清晰度不够 3) 模型不支持", "WARNING")
                    
                    await context.log(f"  ✓ AI OCR 识别完成 ({len(text)} 字符)", "INFO")
                    
                    return {
                        "status": "success",
                        "output": text,
                        "method": "ai",
                        "model": model,
                        "provider": provider,
                    }
                else:
                    return result
                    
        except ImportError:
            await context.log("  ⚠️ EasyOCR 未安装，回退到 AI 方法", "WARNING")
            # 回退到 AI 方法
            params["method"] = "ai"
            return await self.execute(params, context)
            
        except Exception as e:
            import traceback
            error_detail = traceback.format_exc()
            await context.log(f"  ❌ OCR 识别失败: {str(e)}", "ERROR")
            await context.log(f"  错误详情:\n{error_detail}", "ERROR")
            return {"status": "error", "error": f"OCR 识别失败: {str(e)}"}


# 导出所有节点类
__all__ = [
    "AIUniversalChatNode",
    "AIUniversalVisionNode",
    "AIUniversalOCRNode",
]
