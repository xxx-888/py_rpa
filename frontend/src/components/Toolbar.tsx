import React from 'react'
import { useStore } from '../store/useStore'

interface ToolbarProps {
  flowName: string
  onFlowNameChange: (name: string) => void
  onSave: () => void
  onExecute: () => void
  onValidate: () => void
  isExecuting: boolean
}

const Toolbar: React.FC<ToolbarProps> = ({
  flowName,
  onFlowNameChange,
  onSave,
  onExecute,
  onValidate,
  isExecuting,
}) => {
  const nodeCount = useStore((state) => state.nodes.length)
  const edgeCount = useStore((state) => state.edges.length)

  return (
    <div className="h-14 bg-white border-b border-gray-200 flex items-center justify-between px-6 shadow-sm">
      {/* 左侧 Logo 和标题 */}
      <div className="flex items-center gap-4">
        <div className="flex items-center gap-2">
          <span className="text-2xl">🤖</span>
          <div>
            <h1 className="font-bold text-gray-800 text-sm">RPA 智能自动化工具</h1>
            <p className="text-xs text-gray-500">Flow Editor v1.0</p>
          </div>
        </div>

        {/* 流程名称编辑 */}
        <div className="flex items-center gap-2 ml-4 px-3 py-1 bg-gray-50 rounded-lg border border-gray-200">
          <span className="text-xs text-gray-400">流程名：</span>
          <input
            type="text"
            value={flowName}
            onChange={(e) => onFlowNameChange(e.target.value)}
            className="text-sm text-gray-700 bg-transparent border-none outline-none w-32"
            placeholder="输入流程名称"
          />
        </div>

        {/* 统计信息 */}
        <div className="hidden md:flex items-center gap-3 ml-4 text-xs text-gray-500">
          <span className="flex items-center gap-1">
            <span>📊</span>
            <span>{nodeCount} 节点</span>
          </span>
          <span className="flex items-center gap-1">
            <span>📎</span>
            <span>{edgeCount} 连线</span>
          </span>
        </div>
      </div>

      {/* 右侧操作按钮 */}
      <div className="flex items-center gap-2">
        <button
          onClick={onValidate}
          className="px-4 py-2 text-sm border border-gray-300 text-gray-700 rounded-lg hover:bg-gray-50 transition-colors flex items-center gap-1"
        >
          <span>✓</span>
          <span>验证</span>
        </button>

        <button
          onClick={onSave}
          className="px-4 py-2 text-sm bg-blue-500 text-white rounded-lg hover:bg-blue-600 transition-colors flex items-center gap-1 shadow-sm"
        >
          <span>💾</span>
          <span>保存</span>
        </button>

        <button
          onClick={onExecute}
          disabled={isExecuting}
          className={`px-4 py-2 text-sm rounded-lg transition-colors flex items-center gap-1
            ${isExecuting
              ? 'bg-gray-300 text-gray-500 cursor-not-allowed'
              : 'bg-green-500 text-white hover:bg-green-600'
            }`}
        >
          {isExecuting ? (
            <>
              <span className="animate-pulse">⏳</span>
              <span>执行中...</span>
            </>
          ) : (
            <>
              <span>▶️</span>
              <span>执行流程</span>
            </>
          )}
        </button>
      </div>
    </div>
  )
}

export default Toolbar
