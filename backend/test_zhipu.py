#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
智谱 AI 测试脚本
用法:
  python test_zhipu.py <api_key> [image_path] [model]
  
示例:
  # 只测试对话
  python test_zhipu.py your-api-key
  
  # 测试本地图片识别
  python test_zhipu.py your-api-key C:/path/to/image.png
  
  # 测试本地图片识别（指定模型）
  python test_zhipu.py your-api-key C:/path/to/image.png glm-5v-turbo
"""

import sys
import os
import base64
import asyncio

# 添加 backend 到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from zai import ZhipuAiClient


def test_chat(client, model: str = "glm-5v-turbo"):
    """测试基础对话"""
    print("\n" + "="*60)
    print("📡 测试 1: 基础对话")
    print("="*60)
    
    prompt = "请用一句话介绍北京"
    print(f"📝 提示词: {prompt}")
    print(f"🤖 模型: {model}\n")
    
    try:
        response = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.7,
            max_tokens=512,
        )
        
        text = response.choices[0].message.content
        usage = response.usage
        
        print("✅ 调用成功！")
        print(f"📨 响应内容: {text}")
        print(f"📊 Token 使用: {usage}")
        
        if hasattr(response.choices[0].message, 'reasoning_content'):
            print(f"🤔 思考过程: {response.choices[0].message.reasoning_content[:200]}...")
        
        return True
        
    except Exception as e:
        print(f"❌ 调用失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_image_url(client, model: str = "glm-5v-turbo"):
    """测试 URL 图片识别"""
    print("\n" + "="*60)
    print("📡 测试 2: URL 图片识别")
    print("="*60)
    
    image_url = "https://cdn.bigmodel.cn/static/logo/register.png"
    prompt = "请描述这张图片"
    
    print(f"📝 提示词: {prompt}")
    print(f"🖼️ 图片 URL: {image_url}")
    print(f"🤖 模型: {model}\n")
    
    try:
        response = client.chat.completions.create(
            model=model,
            messages=[{
                "role": "user",
                "content": [
                    {"type": "image_url", "image_url": {"url": image_url}},
                    {"type": "text", "text": prompt}
                ]
            }],
            temperature=0.7,
            max_tokens=1024,
            thinking={"type": "enabled"}
        )
        
        text = response.choices[0].message.content
        usage = response.usage
        
        print("✅ 调用成功！")
        print(f"📨 响应内容: {text}")
        print(f"📊 Token 使用: {usage}")
        
        if hasattr(response.choices[0].message, 'reasoning_content'):
            print(f"🤔 思考过程: {response.choices[0].message.reasoning_content[:200]}...")
        
        return True
        
    except Exception as e:
        print(f"❌ 调用失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_image_local(client, image_path: str, model: str = "glm-5v-turbo"):
    """测试本地图片识别"""
    print("\n" + "="*60)
    print("📡 测试 3: 本地图片识别")
    print("="*60)
    
    if not os.path.isfile(image_path):
        print(f"❌ 图片文件不存在: {image_path}")
        return False
    
    # 读取图片并转换为 base64
    with open(image_path, "rb") as f:
        img_base64 = base64.b64encode(f.read()).decode("utf-8")
    
    prompt = "帮我识别出图片里面的字符串直接返回字符串即可"
    
    print(f"📝 提示词: {prompt}")
    print(f"🖼️ 图片路径: {image_path}")
    print(f"📦 Base64 长度: {len(img_base64)} 字符")
    print(f"🤖 模型: {model}\n")
    
    try:
        response = client.chat.completions.create(
            model=model,
            messages=[{
                "role": "user",
                "content": [
                    {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{img_base64}"}},
                    {"type": "text", "text": prompt}
                ]
            }],
            temperature=0.7,
            max_tokens=1024,
            thinking={"type": "enabled"}
        )
        
        text = response.choices[0].message.content
        usage = response.usage
        
        print("✅ 调用成功！")
        print(f"📨 响应内容: {text}")
        print(f"📊 Token 使用: {usage}")
        
        if hasattr(response.choices[0].message, 'reasoning_content'):
            print(f"🤔 思考过程: {response.choices[0].message.reasoning_content[:200]}...")
        
        return True
        
    except Exception as e:
        print(f"❌ 调用失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_ai_service(api_key: str, model: str = "glm-5v-turbo"):
    """测试 ai_service.py 封装"""
    print("\n" + "="*60)
    print("📡 测试 4: ai_service.py 封装")
    print("="*60)
    
    try:
        from services.ai_service import AIService
        
        print("📦 创建 AIService 实例...")
        ai = AIService(
            provider="zhipu",
            model=model,
            api_key=api_key,
            temperature=0.7,
            max_tokens=1024,
        )
        
        print(f"🤖 厂商: {ai.provider}")
        print(f"📛 模型: {ai.model}")
        print(f"🔑 API Key 已配置: {'是' if ai.api_key else '否'}\n")
        
        # 测试文本生成
        print("📝 测试文本生成...")
        
        async def run_test():
            return await ai.generate("请用一句话介绍上海")
        
        result = asyncio.run(run_test())
        
        if result["status"] == "success":
            print(f"✅ 文本生成成功！")
            print(f"📨 响应内容: {result['text']}")
            print(f"📊 模型: {result['model']}")
            return True
        else:
            print(f"❌ 文本生成失败: {result['error']}")
            return False
        
    except ImportError as e:
        print(f"❌ 导入失败: {e}")
        print("请确保 ai_service.py 存在且依赖已安装")
        return False
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    print("="*60)
    print("🧪 智谱 AI 测试脚本")
    print("="*60)
    
    # 解析命令行参数
    if len(sys.argv) < 2:
        print("\n❌ 缺少参数！")
        print("\n用法:")
        print("  python test_zhipu.py <api_key> [image_path] [model]")
        print("\n示例:")
        print("  # 只测试对话")
        print("  python test_zhipu.py your-api-key")
        print("\n  # 测试本地图片识别")
        print("  python test_zhipu.py your-api-key C:/path/to/image.png")
        print("\n  # 测试本地图片识别（指定模型）")
        print("  python test_zhipu.py your-api-key C:/path/to/image.png glm-5v-turbo")
        sys.exit(1)
    
    api_key = sys.argv[1]
    image_path = sys.argv[2] if len(sys.argv) > 2 else ""
    model = sys.argv[3] if len(sys.argv) > 3 else "glm-5v-turbo"
    
    print(f"\n✅ API Key 已提供")
    print(f"✅ 默认模型: {model}")
    if image_path:
        print(f"✅ 本地图片路径: {image_path}")
    print()
    
    # 创建客户端
    client = ZhipuAiClient(api_key=api_key)
    
    # 测试 1: 基础对话
    # test_chat(client, model)
    
    # 测试 2: URL 图片识别
    # test_image_url(client, model)
    
    # 测试 3: 本地图片识别（如果提供了路径）
    if image_path:
        test_image_local(client, image_path, model)
    
    # 测试 4: ai_service.py 封装
    test_ai_service(api_key, model)
    
    print("\n" + "="*60)
    print("✅ 测试完成")
    print("="*60)
