import React, { useState, useEffect } from 'react'
import { apiClient } from '../api/client'

// 节点分类
const NODE_CATEGORIES = {
  '控制流': ['control_start', 'control_end', 'control_condition', 'control_loop_for_each', 'control_loop_repeat', 'control_wait', 'control_log'],
  '浏览器': ['browser_navigate', 'browser_click', 'browser_type', 'browser_screenshot', 'browser_execute_js', 'browser_get_value', 'browser_close', 'browser_wait'],
  'AI 智能': ['ai_universal_chat', 'ai_universal_vision', 'ai_universal_ocr'],
  '文档处理': ['excel_read', 'excel_write', 'word_read', 'pdf_extract_text'],
  '系统操作': ['system_file_read', 'system_file_write', 'system_http_request', 'system_run_command'],
}

// 节点图标映射
const NODE_ICONS: Record<string, string> = {
  control_start: '🟢',
  control_end: '🔴',
  control_condition: '🔀',
  control_loop_for_each: '🔁',
  control_loop_repeat: '🔄',
  control_wait: '⏰',
  control_log: '📝',
  browser_navigate: '🌐',
  browser_click: '🖱️',
  browser_type: '⌨️',
  browser_screenshot: '📷',
  browser_execute_js: '⚡',
  browser_get_value: '📋',
  browser_close: '🚪',
  browser_wait: '⏳',
  ai_universal_chat: '🤖',
  ai_universal_vision: '👁️',
  ai_universal_ocr: '📝',
  excel_read: '📊',
  excel_write: '📝',
  word_read: '📄',
  pdf_extract_text: '📋',
  system_file_read: '📂',
  system_file_write: '💾',
  system_http_request: '🌍',
  system_run_command: '⚙️',
}

interface NodePanelProps {
  // 可以添加 props
}

const NodePanel: React.FC<NodePanelProps> = () => {
  const [nodeTypes, setNodeTypes] = useState<Record<string, any>>({})
  const [expandedCategory, setExpandedCategory] = useState<string | null>('控制流')
  
  const onDragStart = (event: React.DragEvent, nodeType: string) => {
    event.dataTransfer.setData('application/reactflow', nodeType)
    event.dataTransfer.effectAllowed = 'move'
  }

  // 加载节点类型
  useEffect(() => {
    const loadNodeTypes = async () => {
      try {
        const types = await apiClient.getNodeTypes()
        const typesMap: Record<string, any> = {}
        types.forEach((t: any) => {
          typesMap[t.type] = t
        })
        setNodeTypes(typesMap)
      } catch (error) {
        console.error('加载节点类型失败:', error)
      }
    }

    loadNodeTypes()
  }, [])

  return (
    <div className="w-64 bg-white border-r border-gray-200 flex flex-col h-full">
      <div className="p-4 border-b border-gray-200">
        <h2 className="text-lg font-bold text-gray-800">📦 节点库</h2>
        <p className="text-xs text-gray-500 mt-1">拖拽节点到画布</p>
      </div>

      <div className="flex-1 overflow-y-auto">
        {Object.entries(NODE_CATEGORIES).map(([category, nodeTypesList]) => (
          <div key={category} className="border-b border-gray-100">
            <button
              className="w-full px-4 py-3 text-left flex items-center justify-between hover:bg-gray-50 transition-colors"
              onClick={() =>
                setExpandedCategory(expandedCategory === category ? null : category)
              }
            >
              <span className="font-medium text-sm text-gray-700">{category}</span>
              <span className="text-gray-400 text-xs">
                {expandedCategory === category ? '▼' : '▶'}
              </span>
            </button>

            {expandedCategory === category && (
              <div className="px-2 pb-2">
                {nodeTypesList.map((nodeType) => {
                  const nodeInfo = nodeTypes[nodeType]
                  const label = nodeInfo?.description || nodeType
                  const icon = NODE_ICONS[nodeType] || '📌'

                  return (
                    <div
                      key={nodeType}
                      className="px-3 py-2 mb-1 bg-gray-50 rounded-lg cursor-move hover:shadow-md hover:bg-blue-50 transition-all duration-200 border border-transparent hover:border-blue-300"
                      draggable
                      onDragStart={(e) => onDragStart(e, nodeType)}
                    >
                      <div className="flex items-center gap-2">
                        <span className="text-lg">{icon}</span>
                        <div className="flex-1 min-w-0">
                          <div className="text-sm font-medium text-gray-700 truncate">
                            {label}
                          </div>
                          <div className="text-xs text-gray-400 truncate">
                            {nodeType}
                          </div>
                        </div>
                      </div>
                    </div>
                  )
                })}
              </div>
            )}
          </div>
        ))}
      </div>

      {/* 底部信息 */}
      <div className="p-4 border-t border-gray-200 bg-gray-50">
        <div className="text-xs text-gray-500">
          <div className="flex items-center gap-1 mb-1">
            <span>📊</span>
            <span>拖拽到画布开始编排</span>
          </div>
          <div className="flex items-center gap-1">
            <span>💡</span>
            <span>点击节点进行配置</span>
          </div>
        </div>
      </div>
    </div>
  )
}

export default NodePanel
