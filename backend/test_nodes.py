"""
测试脚本 - 验证节点是否正确注册
"""
import sys
import os

# 添加 backend 目录到 Python 路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from nodes.registry import autodiscover_nodes, NodeRegistry

print("=" * 60)
print("📦 开始自动发现节点...")
print("=" * 60)

# 自动发现节点
autodiscover_nodes("nodes")

print("\n" + "=" * 60)
print("📋 已注册的节点列表：")
print("=" * 60)

nodes = NodeRegistry.list_nodes()
print(f"\n✓ 共注册 {len(nodes)} 个节点类型\n")

for i, node in enumerate(nodes, 1):
    print(f"{i}. {node['type']}")
    print(f"   描述: {node['description']}")
    print(f"   类名: {node['class_name']}")
    print()

print("=" * 60)
print("✓ 节点注册测试完成")
print("=" * 60)
