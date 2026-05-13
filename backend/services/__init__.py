"""
服务模块 - 包含各种外部服务封装

包含:
- ai_service: 通用 AI 服务（支持多家厂商和 Ollama）
"""

from .ai_service import AIService

__all__ = ["AIService"]
