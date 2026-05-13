# 通用 AI 组件使用指南

## 📋 概述

已创建通用 AI 组件，支持多家大模型厂商和本地 Ollama，一个节点就能切换不同 AI 服务！

---

## 🆕 新增节点类型

### 1. `ai_universal_chat` - 通用 AI 对话

**功能**：支持 OpenAI、DeepSeek、智谱、文心一言、通义千问、本地 Ollama

**参数**：
- `provider`：厂商名称
  - `ollama` - 本地 Ollama（默认）
  - `openai` - OpenAI (GPT-3.5, GPT-4)
  - `deepseek` - DeepSeek
  - `zhipu` - 智谱 AI (ChatGLM)
  - `wenxin` - 文心一言 (百度)
  - `qwen` - 通义千问 (阿里)
- `model`：模型名称（留空则使用默认模型）
- `prompt`：**提示词（支持变量，如 `{{input_text}}`）**
- `system`：系统提示词（可选）
- `api_key`：API 密钥（可选，优先使用环境变量）
- `api_base`：API 基础 URL（可选，用于自定义端点）
- `temperature`：温度参数（0-2，默认 0.7）
- `max_tokens`：最大生成 token 数（默认 2048）

**输出**：AI 生成的文本

---

### 2. `ai_universal_vision` - 通用 AI 视觉理解

**功能**：支持图片理解（需要支持视觉的模型）

**参数**：
- `provider`：厂商名称（需支持视觉）
  - `ollama` - 本地 Ollama（需 llava 模型）
  - `openai` - OpenAI (GPT-4 Vision)
  - `zhipu` - 智谱 AI
  - `wenxin` - 文心一言
  - `qwen` - 通义千问
- `model`：模型名称
- `image`：**图片 base64 编码（支持变量，如 `{{img_flag.base64}}`）**
- `image_path`：图片路径（与 `image` 二选一）
- `prompt`：提示词（默认"请描述这张图片"）
- `api_key`：API 密钥（可选）

**输出**：图片理解文本

---

### 3. `ai_universal_ocr` - 通用 OCR 文字识别

**功能**：自动选择最佳 OCR 方式

**参数**：
- `method`：识别方法
  - `auto` - 自动选择（默认，优先使用 AI 视觉模型）
  - `ai` - 使用 AI 视觉模型
  - `easyocr` - 使用 EasyOCR（需安装）
- `provider`：AI 厂商（method=ai 时有效）
- `model`：模型名称
- `image`：**图片 base64 编码（支持变量）**
- `image_path`：图片路径（与 `image` 二选一）
- `language`：语言列表（EasyOCR 用，默认 `["ch_sim", "en"]`）
- `api_key`：API 密钥（可选）

**输出**：识别的文本内容

---

## 🔑 API 密钥配置

### 方法 1：环境变量（推荐）

在后端环境中设置环境变量：

```bash
# OpenAI
export OPENAI_API_KEY="sk-..."

# DeepSeek
export DEEPSEEK_API_KEY="sk-..."
export DEEPSEEK_API_BASE="https://api.deepseek.com/v1"

# 智谱 AI
export ZHIPU_API_KEY="..."
export ZHIPU_API_BASE="https://open.bigmodel.cn/api/paas/v4"

# 文心一言
export WENXIN_API_KEY="..."
export WENXIN_API_BASE="..."

# 通义千问
export QWEN_API_KEY="..."
export QWEN_API_BASE="..."
```

### 方法 2：节点参数

在每个节点的 `api_key` 参数中直接填写 API 密钥（不推荐，因为会保存在流程文件中）。

---

## 📋 使用示例

### 示例 1：使用 DeepSeek 进行文本生成

```
[浏览器-截图] selector=#article
  └─ output_var: article_img

      ↓

[通用 AI-视觉理解] 
  └─ provider: deepseek
  └─ model: deepseek-chat
  └─ image: {{article_img.base64}}
  └─ prompt: 请提取图片中的文章标题和摘要
  └─ output_var: article_info

      ↓

[AI-文本推理] (旧节点，也可用通用对话节点)
  └─ prompt: 根据以下信息生成摘要：{{article_info}}
```

---

### 示例 2：OCR 识别验证码

```
[浏览器-截图] selector=#captcha-img
  └─ output_var: captcha_img

      ↓

[通用 AI-OCR] 
  └─ method: ai
  └─ provider: openai
  └─ model: gpt-4-vision-preview
  └─ image: {{captcha_img.base64}}
  └─ output_var: captcha_text

      ↓

[浏览器-输入]
  └─ selector: "#captcha-input"
  └─ text: {{captcha_text}}
```

---

### 示例 3：本地 Ollama（无需 API 密钥）

```
[通用 AI-对话] 
  └─ provider: ollama
  └─ model: llama2
  └─ prompt: {{user_input}}
  └─ output_var: ai_response
```

---

## 🔄 迁移指南

### 从旧节点迁移

| 旧节点 | 新节点 | 说明 |
|---------|--------|------|
| `ai_text_inference` | `ai_universal_chat` | 功能更强，支持多家厂商 |
| `ai_image_understanding` | `ai_universal_vision` | 支持更多厂商 |
| `ai_ocr` | `ai_universal_ocr` | 自动选择最佳方式 |

**迁移步骤**：
1. 在流程中删除旧节点
2. 添加对应的新节点
3. 配置 `provider` 和 `model`
4. 测试流程

---

## 🛠️ 安装依赖

### 必需
```bash
pip install aiohttp  # 用于 API 调用
```

### 可选
```bash
pip install ollama    # 本地 Ollama 支持
pip install easyocr  # EasyOCR 支持
```

---

## 📋 默认模型

| 厂商 | 默认模型 | 说明 |
|--------|----------|------|
| Ollama | `llama2` | 需本地安装模型 |
| OpenAI | `gpt-3.5-turbo` | 需 API 密钥 |
| DeepSeek | `deepseek-chat` | 需 API 密钥 |
| 智谱 AI | `glm-4` | 需 API 密钥 |
| 文心一言 | `ernie-bot` | 需 API 密钥 |
| 通义千问 | `qwen-max` | 需 API 密钥 |

---

## 🔍 故障排查

### 问题 1：`API 密钥未配置`

**解决**：
1. 检查环境变量是否设置正确
2. 或在节点参数中填写 `api_key`

### 问题 2：`模型不存在`

**解决**：
1. 检查模型名称是否正确
2. 确认你有访问该模型的权限

### 问题 3：`Ollama 未安装`

**解决**：
```bash
pip install ollama
ollama pull llama2  # 下载默认模型
```

---

## 📞 技术支持

如有问题，请查看后端日志获取详细错误信息。

---

**🎉 现在你可以自由切换不同 AI 厂商了！**
