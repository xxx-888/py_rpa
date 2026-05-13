"""
通用 AI 服务 - 支持多家大模型厂商和本地 Ollama

支持的厂商:
1. OpenAI (GPT-3.5, GPT-4, etc.)
2. DeepSeek
3. 智谱 AI (ChatGLM) - 使用官方 zai-sdk
4. 文心一言 (百度)
5. 通义千问 (阿里)
6. 本地 Ollama
"""

import os
import json
import logging
import base64
from typing import Dict, Any, Optional, List

logger = logging.getLogger(__name__)


class AIService:
    """
    通用 AI 服务类
    
    支持多种 AI 厂商和本地 Ollama。
    优先使用 API 密钥配置，如果没有则使用 Ollama。
    """
    
    def __init__(
        self,
        provider: str = "ollama",
        model: str = "llama2",
        api_key: str = "",
        api_base: str = "",
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ):
        """
        初始化 AI 服务
        
        Args:
            provider: 厂商名称 (openai, deepseek, zhipu, wenxin, qwen, ollama)
            model: 模型名称
            api_key: API 密钥 (Ollama 不需要)
            api_base: API 基础 URL (可选，某些厂商需要)
            temperature: 温度参数
            max_tokens: 最大生成 token 数
        """
        self.provider = provider.lower()
        self.model = model
        self.api_key = api_key or self._get_api_key_from_env()
        self.api_base = api_base or self._get_api_base_from_env()
        self.temperature = temperature
        self.max_tokens = max_tokens
        
        # 验证配置
        self._validate_config()
    
    def _get_api_key_from_env(self) -> str:
        """从环境变量读取 API 密钥"""
        env_map = {
            "openai": "OPENAI_API_KEY",
            "deepseek": "DEEPSEEK_API_KEY",
            "zhipu": "ZHIPU_API_KEY",
            "wenxin": "WENXIN_API_KEY",
            "qwen": "QWEN_API_KEY",
        }
        env_var = env_map.get(self.provider, "")
        return os.getenv(env_var, "")
    
    def _get_api_base_from_env(self) -> str:
        """从环境变量读取 API 基础 URL"""
        env_map = {
            "deepseek": "DEEPSEEK_API_BASE",
            "zhipu": "ZHIPU_API_BASE",
            "wenxin": "WENXIN_API_BASE",
            "qwen": "QWEN_API_BASE",
        }
        env_var = env_map.get(self.provider, "")
        return os.getenv(env_var, "")
    
    def _validate_config(self):
        """验证配置"""
        if self.provider == "ollama":
            # Ollama 不需要 API 密钥
            return
        
        if not self.api_key:
            logger.warning(f"⚠️ {self.provider} 未配置 API 密钥")
    
    async def generate(
        self,
        prompt: str,
        system: str = "",
        images: Optional[List[str]] = None,
        messages: Optional[List[Dict]] = None,
    ) -> Dict[str, Any]:
        """
        生成文本/图像理解
        
        Args:
            prompt: 提示词
            system: 系统提示词 (可选)
            images: 图片列表 (base64 或 URL，可选)
            messages: 完整消息列表 (可选，如果提供则直接使用，不再构建)
            
        Returns:
            {
                "status": "success",
                "text": "生成的文本",
                "raw": {...}  # 原始响应
            }
        """
        if self.provider == "ollama":
            return await self._generate_ollama(prompt, system, images)
        elif self.provider == "zhipu":
            return await self._generate_zhipu(prompt, system, images, messages)
        else:
            return await self._generate_openai_compatible(prompt, system, images)
    
    async def _generate_zhipu(
        self,
        prompt: str = "",
        system: str = "",
        images: Optional[List[str]] = None,
        messages: Optional[List[Dict]] = None,
    ) -> Dict[str, Any]:
        """使用智谱 AI SDK 生成（支持多模态）"""
        try:
            from zai import ZhipuAiClient
            
            # 创建客户端
            client = ZhipuAiClient(api_key=self.api_key)
            
            # 如果提供了 messages，直接使用
            if messages:
                final_messages = messages
            else:
                # 构建消息
                final_messages = []
                if system:
                    final_messages.append({"role": "system", "content": system})
                
                # 构建用户消息内容
                user_content = []
                
                # 添加图片（如果有）
                if images:
                    for img in images:
                        # 判断是 base64 还是 URL
                        if img.startswith("http"):
                            # 在线 URL
                            user_content.append({
                                "type": "image_url",
                                "image_url": {"url": img}
                            })
                        else:
                            # Base64 图片 - 智谱支持直接传入 base64
                            user_content.append({
                                "type": "image_url",
                                "image_url": {"url": f"data:image/png;base64,{img}"}
                            })
                
                # 添加文本
                user_content.append({"type": "text", "text": prompt})
                
                final_messages.append({"role": "user", "content": user_content})
            
            # 打印调用详情
            logger.info("=" * 60)
            logger.info("📡 智谱 AI API 调用详情：")
            logger.info(f"   模型: {self.model}")
            logger.info(f"   温度: {self.temperature}")
            logger.info(f"   最大 Token: {self.max_tokens}")
            logger.info(f"   消息数: {len(final_messages)}")
            for i, msg in enumerate(final_messages):
                content = msg.get("content", "")
                if isinstance(content, list):
                    content_summary = f"[混合内容: {len(content)} 项]"
                    for item in content:
                        if item.get("type") == "text":
                            content_summary += f"\n    - 文本: {item.get('text', '')[:50]}..."
                        elif item.get("type") == "image_url":
                            url = item.get("image_url", {}).get("url", "")
                            if len(url) > 100:
                                url = url[:100] + "..."
                            content_summary += f"\n    - 图片: {url}"
                        elif item.get("type") == "video_url":
                            url = item.get("video_url", {}).get("url", "")
                            content_summary += f"\n    - 视频: {url[:100]}..."
                        elif item.get("type") == "file_url":
                            url = item.get("file_url", {}).get("url", "")
                            content_summary += f"\n    - 文件: {url[:100]}..."
                else:
                    content_summary = content[:100] + "..." if len(content) > 100 else content
                logger.info(f"   消息[{i}] ({msg['role']}): {content_summary}")
            logger.info("=" * 60)
            
            # 自动纠错：GLM-OCR 不支持 base64 内嵌图片，自动切换到视觉模型
            model_to_use = self.model
            if "ocr" in self.model.lower():
                # 检查消息中是否有 base64 图片（非 http URL / file_url）
                _has_base64_image = False
                for msg in final_messages:
                    content = msg.get("content", "")
                    if isinstance(content, list):
                        for item in content:
                            if item.get("type") == "image_url":
                                url = item.get("image_url", {}).get("url", "")
                                if url and not url.startswith("http"):
                                    _has_base64_image = True
                                    break
                    if _has_base64_image:
                        break
                if _has_base64_image:
                    model_to_use = "glm-5v-turbo"
                    logger.warning(
                        f"⚠️ 模型 {self.model} 不支持 base64 图片，自动切换为 {model_to_use}"
                    )
            
            # 调用 API
            response = client.chat.completions.create(
                model=model_to_use,
                messages=final_messages,
                temperature=self.temperature,
                max_tokens=self.max_tokens,
                # thinking={"type": "enabled"}  # 思考模式（OCR/视觉模型不需要，已关闭）
            )
            
            # 提取响应文本
            message = response.choices[0].message
            text = message.content if message.content else ""
            
            # 打印响应详情
            logger.info("=" * 60)
            logger.info("📨 智谱 AI API 响应详情：")
            logger.info(f"   模型: {response.model}")
            logger.info(f"   使用 Token: {response.usage}")
            logger.info(f"   响应内容: {text[:200]}..." if len(text) > 200 else f"   响应内容: {text}")
            if hasattr(message, 'reasoning_content') and message.reasoning_content:
                logger.info(f"   思考过程: {message.reasoning_content[:200]}...")
            logger.info("=" * 60)
            
            return {
                "status": "success",
                "text": text,
                "model": response.model,
                "provider": "zhipu",
                "raw": {
                    "response": response,
                    "usage": response.usage,
                },
            }
            
        except ImportError:
            logger.error("❌ 智谱 AI SDK 未安装")
            return {
                "status": "error",
                "error": "智谱 AI SDK 未安装，请运行: pip install zai-sdk",
            }
        except Exception as e:
            error_str = str(e)
            # 针对智谱 OCR 模型不支持 base64 内嵌的友好提示
            if "1214" in error_str or "OCR仅支持" in error_str:
                friendly_msg = (
                    "智谱 OCR 模型（GLM-OCR）不支持内嵌 base64 图片，"
                    "请将节点输入类型改为 image_path 并提供公网可访问的图片 URL，"
                    "或改用视觉理解模型（如 glm-5v-turbo）来完成 OCR 任务。"
                )
                logger.error(f"❌ 智谱 AI 生成失败: {friendly_msg}")
                return {
                    "status": "error",
                    "error": friendly_msg,
                }
            logger.error(f"❌ 智谱 AI 生成失败: {e}", exc_info=True)
            return {
                "status": "error",
                "error": str(e),
            }
    
    async def _generate_ollama(
        self,
        prompt: str,
        system: str = "",
        images: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """使用 Ollama 生成"""
        try:
            import ollama
            
            kwargs = {
                "model": self.model,
                "prompt": prompt,
                "options": {
                    "temperature": self.temperature,
                    "num_predict": self.max_tokens,
                }
            }
            
            if system:
                kwargs["system"] = system
            
            if images:
                kwargs["images"] = images
            
            response = ollama.generate(**kwargs)
            
            return {
                "status": "success",
                "text": response["response"],
                "model": self.model,
                "provider": "ollama",
                "raw": response,
            }
            
        except ImportError:
            logger.error("❌ Ollama 未安装")
            return {
                "status": "error",
                "error": "Ollama 未安装，请运行: pip install ollama",
            }
        except Exception as e:
            logger.error(f"❌ Ollama 生成失败: {e}")
            return {
                "status": "error",
                "error": str(e),
            }
    
    async def _generate_openai_compatible(
        self,
        prompt: str,
        system: str = "",
        images: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """使用 OpenAI 兼容 API 生成（OpenAI、DeepSeek 等）"""
        try:
            import aiohttp
            
            # 构建请求
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            }
            
            # 构建消息
            messages = []
            if system:
                messages.append({"role": "system", "content": system})
            
            # 构建用户消息内容
            user_content = []
            
            # 如果有图片
            if images:
                for img in images:
                    user_content.append({
                        "type": "image_url",
                        "image_url": {"url": f"data:image/png;base64,{img}"}
                    })
                user_content.append({"type": "text", "text": prompt})
            else:
                user_content = prompt
            
            messages.append({"role": "user", "content": user_content})
            
            # 构建请求数据
            data = {
                "model": self.model,
                "messages": messages,
                "temperature": self.temperature,
                "max_tokens": self.max_tokens,
            }
            
            # 确定 API 端点
            if self.provider == "openai":
                url = "https://api.openai.com/v1/chat/completions"
            elif self.provider == "deepseek":
                url = self.api_base or "https://api.deepseek.com/v1/chat/completions"
            else:
                url = self.api_base
            
            # 打印调用详情
            logger.info("=" * 60)
            logger.info("📡 AI API 调用详情：")
            logger.info(f"   URL: {url}")
            logger.info(f"   厂商: {self.provider}")
            logger.info(f"   模型: {self.model}")
            logger.info(f"   温度: {self.temperature}")
            logger.info(f"   最大 Token: {self.max_tokens}")
            logger.info(f"   消息数: {len(messages)}")
            logger.info("=" * 60)
            
            # 发送请求
            async with aiohttp.ClientSession() as session:
                async with session.post(url, headers=headers, json=data) as resp:
                    if resp.status != 200:
                        error_text = await resp.text()
                        logger.error(f"❌ API 请求失败 ({resp.status}): {error_text}")
                        return {
                            "status": "error",
                            "error": f"API 请求失败 ({resp.status}): {error_text}",
                        }
                    
                    result = await resp.json()
                    
                    # 打印响应详情
                    logger.info("=" * 60)
                    logger.info("📨 AI API 响应详情：")
                    logger.info(f"   模型: {result.get('model', 'unknown')}")
                    logger.info(f"   使用 Token: {result.get('usage', {})}")
                    response_text = result["choices"][0]["message"]["content"]
                    logger.info(f"   响应内容: {response_text[:200]}..." if len(response_text) > 200 else f"   响应内容: {response_text}")
                    logger.info("=" * 60)
                    
                    return {
                        "status": "success",
                        "text": response_text,
                        "model": self.model,
                        "provider": self.provider,
                        "raw": result,
                    }
                    
        except ImportError:
            logger.error("❌ aiohttp 未安装")
            return {
                "status": "error",
                "error": "aiohttp 未安装，请运行: pip install aiohttp",
            }
        except Exception as e:
            logger.error(f"❌ API 生成失败: {e}", exc_info=True)
            return {
                "status": "error",
                "error": str(e),
            }
    
    async def ocr(
        self,
        image: str,
        language: List[str] = None,
    ) -> Dict[str, Any]:
        """
        OCR 文字识别 (使用 AI 视觉模型)
        
        Args:
            image: 图片路径或 base64
            language: 语言列表 (可选)
            
        Returns:
            {
                "status": "success",
                "text": "识别的文本内容",
            }
        """
        prompt = "请识别图片中的文字，只输出识别结果，不要输出其他内容。"
        
        if language:
            prompt += f"\n\n图片中的文字可能是: {', '.join(language)}"
        
        # 判断 image 是路径还是 base64
        if os.path.isfile(image):
            with open(image, "rb") as f:
                image_data = base64.b64encode(f.read()).decode('utf-8')
            images = [image_data]
        else:
            # 假设是 base64
            images = [image]
        
        return await self.generate(prompt, images=images)
    
    @staticmethod
    def list_providers() -> List[str]:
        """列出所有支持的厂商"""
        return ["ollama", "openai", "deepseek", "zhipu", "wenxin", "qwen"]
    
    @staticmethod
    def get_provider_info(provider: str) -> Dict[str, Any]:
        """获取厂商信息"""
        info = {
            "ollama": {
                "name": "Ollama (本地)",
                "api_key_required": False,
                "base_url_required": False,
                "supports_images": True,
                "default_model": "llama2",
            },
            "openai": {
                "name": "OpenAI",
                "api_key_required": True,
                "base_url_required": False,
                "supports_images": True,
                "default_model": "gpt-3.5-turbo",
            },
            "deepseek": {
                "name": "DeepSeek",
                "api_key_required": True,
                "base_url_required": False,
                "supports_images": False,
                "default_model": "deepseek-chat",
            },
            "zhipu": {
                "name": "智谱 AI (ChatGLM)",
                "api_key_required": True,
                "base_url_required": False,
                "supports_images": True,
                "supports_video": True,
                "supports_file": True,
                "default_model": "glm-5v-turbo",  # 使用视觉模型作为默认
            },
            "wenxin": {
                "name": "文心一言 (百度)",
                "api_key_required": True,
                "base_url_required": False,
                "supports_images": True,
                "default_model": "ernie-bot",
            },
            "qwen": {
                "name": "通义千问 (阿里)",
                "api_key_required": True,
                "base_url_required": False,
                "supports_images": True,
                "default_model": "qwen-max",
            },
        }
        return info.get(provider, {})