import React, { useState, useEffect, useCallback } from 'react'
import { useStore } from '../store/useStore'
import { apiClient } from '../api/client'

interface ConfigPanelProps {
  node: any
  onClose: () => void
}

const ConfigPanel: React.FC<ConfigPanelProps> = ({ node, onClose }) => {
  const updateNodeData = useStore((s) => s.updateNodeData)
  const deleteNode = useStore((s) => s.deleteNode)
  const saveToLocal = useStore((s) => s.saveToLocal)
  const flowName = useStore((s) => s.flowName)

  const [nodeTypeInfo, setNodeTypeInfo] = useState<any>(null)
  const [params, setParams] = useState<any>(node.data.params || {})
  const [outputVar, setOutputVar] = useState(node.data.output_var || '')
  const [onError, setOnError] = useState(node.data.on_error || 'stop')
  const [printResult, setPrintResult] = useState(node.data.print_result || false)

  // 标记是否有修改
  const [hasChanges, setHasChanges] = useState(false)

  // 同步 node prop 变化到本地状态（修复：props 变化时状态不同步的问题）
  useEffect(() => {
    setParams(node.data.params || {})
    setOutputVar(node.data.output_var || '')
    setOnError(node.data.on_error || 'stop')
    setPrintResult(node.data.print_result || false)
    setHasChanges(false)
  }, [node])

  // 加载节点类型信息
  useEffect(() => {
    let cancelled = false
    const loadNodeTypeInfo = async () => {
      try {
        const types = await apiClient.getNodeTypes()
        if (!cancelled) {
          const info = types.find((t: any) => t.type === node.type)
          setNodeTypeInfo(info)
        }
      } catch (error) {
        console.error('加载节点类型信息失败:', error)
      }
    }
    loadNodeTypeInfo()
    return () => { cancelled = true }
  }, [node.type])

  // 参数变化时标记
  const handleParamChange = useCallback((key: string, value: any) => {
    setParams((prev: any) => ({
      ...prev,
      [key]: value,
    }))
    setHasChanges(true)
  }, [])

  // 保存配置到 store 和 localStorage
  const handleSave = () => {
    // 更新节点 data（只更新 data 字段，不替换整个节点）
    updateNodeData(node.id, {
      params,
      output_var: outputVar,
      on_error: onError,
      print_result: printResult,
    })
    // 同时持久化整个流程
    // 需要在下一个事件循环，等 store 更新完毕
    setTimeout(() => {
      saveToLocal()
    }, 0)
    setHasChanges(false)
    onClose()
  }

  // 渲染参数输入
  const renderParamInput = (key: string, schema: any) => {
    const value = params[key] ?? schema?.default ?? ''

    if (schema?.enum) {
      return (
        <select
          value={value}
          onChange={(e) => handleParamChange(key, e.target.value)}
          className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:outline-none bg-white"
        >
          {schema.enum.map((opt: string) => (
            <option key={opt} value={opt}>
              {opt}
            </option>
          ))}
        </select>
      )
    }

    if (schema?.type === 'boolean') {
      return (
        <label className="flex items-center gap-2 cursor-pointer">
          <input
            type="checkbox"
            checked={!!value}
            onChange={(e) => handleParamChange(key, e.target.checked)}
            className="w-4 h-4 text-blue-600 rounded focus:ring-blue-500"
          />
          <span className="text-sm text-gray-700">{value ? '是' : '否'}</span>
        </label>
      )
    }

    if (schema?.type === 'integer' || schema?.type === 'number') {
      return (
        <input
          type="number"
          value={value}
          onChange={(e) => handleParamChange(key, Number(e.target.value))}
          min={schema.minimum}
          max={schema.maximum}
          className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:outline-none"
        />
      )
    }

    // 默认文本输入
    return (
      <input
        type="text"
        value={value}
        onChange={(e) => handleParamChange(key, e.target.value)}
        placeholder={schema?.description || ''}
        className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:outline-none"
      />
    )
  }

  return (
    <div className="w-80 bg-white border-l border-gray-200 flex flex-col h-full shadow-lg">
      {/* 标题栏 */}
      <div className="p-4 border-b border-gray-200 bg-gradient-to-r from-blue-50 to-indigo-50">
        <div className="flex items-center justify-between mb-2">
          <h3 className="font-bold text-lg text-gray-800">
            ⚙️ 节点配置
          </h3>
          <div className="flex items-center gap-2">
            {/* 删除节点按钮 */}
            <button
              onClick={() => {
                deleteNode(node.id)
                onClose()
              }}
              title="删除此节点"
              className="text-red-400 hover:text-red-600 transition-colors text-lg leading-none"
            >
              🗑️
            </button>
            <button
              onClick={onClose}
              className="text-gray-400 hover:text-gray-600 transition-colors text-lg leading-none"
            >
              ✕
            </button>
          </div>
        </div>
        <div className="text-sm text-gray-600">
          <div className="font-medium">{node.data.label || node.type}</div>
          <div className="text-xs text-gray-400 mt-1">ID: {node.id}</div>
        </div>
      </div>

      {/* 配置内容 */}
      <div className="flex-1 overflow-y-auto p-4 space-y-5">
        {/* 节点类型说明 */}
        {nodeTypeInfo && (
          <div className="p-3 bg-blue-50 rounded-lg border border-blue-100">
            <div className="text-sm font-medium text-blue-800 mb-1">
              📋 {nodeTypeInfo.description}
            </div>
          </div>
        )}

        {/* 参数配置 */}
        <div>
          <h4 className="font-bold text-sm text-gray-700 mb-3 flex items-center gap-2">
            <span>⚙️</span>
            <span>参数配置</span>
          </h4>

          {nodeTypeInfo?.params_schema?.properties ? (
            Object.entries(nodeTypeInfo.params_schema.properties).map(
              ([key, schema]: [string, any]) => (
                <div key={key} className="mb-4">
                  <label className="flex items-center justify-between mb-1">
                    <span className="text-sm font-medium text-gray-700">
                      {key}
                      {nodeTypeInfo.params_schema.required?.includes(key) && (
                        <span className="text-red-500 ml-1">*</span>
                      )}
                    </span>
                    {schema.description && (
                      <span className="text-xs text-gray-400" title={schema.description}>
                        ℹ️
                      </span>
                    )}
                  </label>
                  {renderParamInput(key, schema)}
                  {schema.description && (
                    <p className="text-xs text-gray-400 mt-1">{schema.description}</p>
                  )}
                </div>
              )
            )
          ) : (
            <div className="text-sm text-gray-400 italic bg-gray-50 p-3 rounded-lg">
              此节点无需配置参数
            </div>
          )}
        </div>

        {/* 分隔线 */}
        <hr className="border-gray-200" />

        {/* 输出变量 */}
        <div>
          <h4 className="font-bold text-sm text-gray-700 mb-3 flex items-center gap-2">
            <span>📤</span>
            <span>输出变量</span>
          </h4>
          <input
            type="text"
            value={outputVar}
            onChange={(e) => { setOutputVar(e.target.value); setHasChanges(true) }}
            placeholder="输入变量名，用于存储输出"
            className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:outline-none"
          />
          <p className="text-xs text-gray-400 mt-1">💡 留空则不保存输出</p>
        </div>

        {/* 打印执行结果 */}
        <div className="mb-5">
          <h4 className="font-bold text-sm text-gray-700 mb-3 flex items-center gap-2">
            <span>🖨️</span>
            <span>打印执行结果</span>
          </h4>
          <label className="flex items-center gap-2 cursor-pointer">
            <input
              type="checkbox"
              checked={printResult}
              onChange={(e) => { setPrintResult(e.target.checked); setHasChanges(true) }}
              className="w-4 h-4 text-blue-600 rounded focus:ring-blue-500"
            />
            <span className="text-sm text-gray-700">
              {printResult ? '✅ 已启用' : '❌ 未启用'}
            </span>
          </label>
          {printResult && (
            <p className="text-xs text-blue-500 mt-1">💡 节点执行后自动打印结果到日志</p>
          )}
        </div>

        {/* 错误处理策略 */}
        <div>
          <h4 className="font-bold text-sm text-gray-700 mb-3 flex items-center gap-2">
            <span>⚠️</span>
            <span>错误处理</span>
          </h4>
          <select
            value={onError}
            onChange={(e) => { setOnError(e.target.value); setHasChanges(true) }}
            className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:outline-none bg-white"
          >
            <option value="stop">🛑 停止执行</option>
            <option value="skip">⏭ 跳过节点</option>
            <option value="retry">🔄 重试</option>
          </select>
        </div>
      </div>

      {/* 底部操作栏 */}
      <div className="p-4 border-t border-gray-200 bg-gray-50">
        <div className="flex gap-2">
          <button
            onClick={handleSave}
            className="flex-1 px-4 py-2 bg-blue-500 text-white rounded-lg hover:bg-blue-600 transition-colors font-medium shadow-sm"
          >
            ✅ 保存配置
          </button>
          <button
            onClick={onClose}
            className="px-4 py-2 bg-gray-200 text-gray-700 rounded-lg hover:bg-gray-300 transition-colors"
          >
            取消
          </button>
        </div>
        {hasChanges && (
          <p className="text-xs text-amber-600 mt-2 text-center">⚠️ 有未保存的修改</p>
        )}
      </div>
    </div>
  )
}

export default ConfigPanel
