import React, { useState, useEffect } from 'react'
import { useStore } from '../store/useStore'
import { apiClient } from '../api/client'

interface FlowListProps {
  onLoad: (name: string) => void
  onNew: () => void
  onImport: () => void
  onExport: () => void
}

const FlowList: React.FC<FlowListProps> = ({ onLoad, onNew, onImport, onExport }) => {
  const flowList = useStore((s) => s.flowList)
  const deleteFlow = useStore((s) => s.deleteFlow)
  const [expanded, setExpanded] = useState(false)
  const [showDeleteConfirm, setShowDeleteConfirm] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)

  // 从后端加载流程列表
  useEffect(() => {
    const loadFromBackend = async () => {
      try {
        setLoading(true)
        const flows = await apiClient.listFlows()
        // 更新 localStorage 和 store
        flows.forEach((name: string) => {
          if (!flowList.includes(name)) {
            // 保存到 localStorage
            localStorage.setItem('rpa-flow-list', JSON.stringify([...flowList, name]))
          }
        })
        useStore.setState({ flowList: flows })
      } catch (error) {
        console.warn('从后端加载流程列表失败，使用本地数据:', error)
      } finally {
        setLoading(false)
      }
    }
    loadFromBackend()
  }, [])

  return (
    <div className="border-b border-gray-200">
      {/* 操作按钮 */}
      <div className="flex items-center gap-1 p-2 border-b border-gray-100">
        <button
          onClick={onNew}
          className="flex-1 px-2 py-1.5 text-xs bg-blue-500 text-white rounded hover:bg-blue-600 transition-colors"
          title="新建流程"
        >
          + 新建
        </button>
        <button
          onClick={onImport}
          className="flex-1 px-2 py-1.5 text-xs bg-green-500 text-white rounded hover:bg-green-600 transition-colors"
          title="导入流程"
        >
          📥 导入
        </button>
        <button
          onClick={onExport}
          className="flex-1 px-2 py-1.5 text-xs bg-purple-500 text-white rounded hover:bg-purple-600 transition-colors"
          title="导出当前流程"
        >
          📤 导出
        </button>
      </div>

      <button
        onClick={() => setExpanded(!expanded)}
        className="w-full px-4 py-3 flex items-center justify-between hover:bg-gray-50 transition-colors"
      >
        <span className="text-sm font-medium text-gray-700">
          📂 历史流程 ({flowList.length})
        </span>
        <span className="text-xs text-gray-400">{expanded ? '▼' : '▶'}</span>
      </button>

      {loading && (
        <div className="px-4 py-2 text-xs text-gray-400">加载中...</div>
      )}

      {expanded && (
        <div className="max-h-48 overflow-y-auto bg-gray-50 border-t border-gray-100">
          {flowList.length === 0 ? (
            <div className="p-3 text-sm text-gray-400 italic">暂无保存的流程</div>
          ) : (
            flowList.map((name) => (
              <div
                key={name}
                className="flex items-center justify-between px-4 py-2 hover:bg-blue-50 transition-colors group"
              >
                <button
                  onClick={() => onLoad(name)}
                  className="flex-1 text-left text-sm text-gray-600 truncate pr-2"
                  title={`加载流程: ${name}`}
                >
                  📄 {name}
                </button>
                <button
                  onClick={() => setShowDeleteConfirm(name)}
                  className="opacity-0 group-hover:opacity-100 text-red-400 hover:text-red-600 transition-all text-xs"
                  title="删除"
                >
                  🗑️
                </button>
              </div>
            ))
          )}
        </div>
      )}

      {/* 删除确认 */}
      {showDeleteConfirm && (
        <div className="p-3 bg-red-50 border-t border-red-100">
          <p className="text-xs text-red-700 mb-2">
            确定删除「{showDeleteConfirm}」？
          </p>
          <div className="flex gap-2">
            <button
              onClick={async () => {
                try {
                  await apiClient.deleteFlow(showDeleteConfirm)
                } catch (error) {
                  console.warn('后端删除失败:', error)
                }
                deleteFlow(showDeleteConfirm)
                setShowDeleteConfirm(null)
              }}
              className="px-3 py-1 bg-red-500 text-white text-xs rounded hover:bg-red-600"
            >
              删除
            </button>
            <button
              onClick={() => setShowDeleteConfirm(null)}
              className="px-3 py-1 bg-gray-200 text-gray-700 text-xs rounded hover:bg-gray-300"
            >
              取消
            </button>
          </div>
        </div>
      )}
    </div>
  )
}

export default FlowList
