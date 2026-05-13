import { useEffect, useState, useRef } from 'react'
import FlowEditor from './components/FlowEditor'
import NodePanel from './components/NodePanel'
import ConfigPanel from './components/ConfigPanel'
import FlowList from './components/FlowList'
import Toolbar from './components/Toolbar'
import { useStore } from './store/useStore'
import { apiClient, WebSocketClient } from './api/client'
import './App.css'

function App() {
  const nodes = useStore((s) => s.nodes)
  const edges = useStore((s) => s.edges)
  const selectedNodeId = useStore((s) => s.selectedNodeId)
  const selectedNode = useStore((s) => s.selectedNode)
  const setSelectedNodeId = useStore((s) => s.setSelectedNodeId)
  const flowName = useStore((s) => s.flowName)
  const setFlowName = useStore((s) => s.setFlowName)
  const saveToLocal = useStore((s) => s.saveToLocal)
  const loadFromLocal = useStore((s) => s.loadFromLocal)
  const flowList = useStore((s) => s.flowList)
  const clearFlow = useStore((s) => s.clearFlow)
  const [importFile, setImportFile] = useState<File | null>(null)

  const [executionStatus, setExecutionStatus] = useState<'idle' | 'running' | 'done'>('idle')
  const [executionLogs, setExecutionLogs] = useState<any[]>([])
  const [executionResult, setExecutionResult] = useState<any>(null)
  const [isExecuting, setIsExecuting] = useState(false)
  const [notification, setNotification] = useState<{
    type: 'success' | 'error' | 'info'
    message: string
  } | null>(null)

  const wsClientRef = useRef<WebSocketClient | null>(null)

  // 加载节点类型
  useEffect(() => {
    const loadNodeTypes = async () => {
      try {
        const types = await apiClient.getNodeTypes()
        console.log('可用节点类型:', types)
      } catch {
        showNotification('error', '无法连接到后端服务，请检查后端是否启动（localhost:8000）')
      }
    }
    loadNodeTypes()
  }, [])

  // 自动加载最近一次保存的流程
  useEffect(() => {
    if (flowList.length > 0 && nodes.length <= 1) {
      const lastFlow = localStorage.getItem('rpa-last-flow')
      if (lastFlow && flowList.includes(lastFlow)) {
        loadFromLocal(lastFlow)
        setFlowName(lastFlow)
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  // 每次节点/边变化时自动保存到 localStorage
  useEffect(() => {
    if (nodes.length > 1 || edges.length > 0) {
      saveToLocal()
      localStorage.setItem('rpa-last-flow', flowName)
    }
  }, [nodes, edges, flowName, saveToLocal])

  // 显示通知
  const showNotification = (type: 'success' | 'error' | 'info', message: string) => {
    setNotification({ type, message })
    setTimeout(() => setNotification(null), 5000)
  }

  // 启动 WebSocket 实时日志
  const startWebSocket = (taskId: string): Promise<WebSocketClient> => {
    return new Promise((resolve, reject) => {
      const client = new WebSocketClient()
      wsClientRef.current = client

      client.setOnMessage((data) => {
        // 后端推送的消息格式：{ type, data }
        if (data.type === 'log') {
          // 日志消息：{ timestamp, level, message, data }
          const logEntry = data.data
          if (logEntry && (logEntry.message || logEntry.level)) {
            // 新日志添加到开头，这样最新的日志显示在最上面
            setExecutionLogs((prev) => [logEntry, ...prev])
          }
        } else if (data.type === 'status') {
          // 状态更新：{ status: "running" | "completed" | "failed" }
          const status = data.data?.status
          console.log(`[WebSocket] 状态更新: ${status}`)
          if (status === 'completed') {
            setExecutionStatus('done')
          } else if (status === 'failed') {
            setExecutionStatus('done')
          } else if (status === 'running') {
            setExecutionStatus('running')
          }
        } else if (data.type === 'complete') {
          // 执行完成
          console.log('[WebSocket] 执行完成:', data.data)
          setExecutionResult(data.data)
          setExecutionStatus('done')
          setIsExecuting(false)  // 执行完成，重置按钮状态
          showNotification('success', `执行完成！状态: ${data.data?.status || 'success'}`)
          // 延迟关闭 WebSocket，确保最后几条日志收到
          setTimeout(() => stopWebSocket(), 1000)
        } else if (data.type === 'error') {
          // 执行错误
          console.error('[WebSocket] 执行错误:', data.data)
          setExecutionStatus('done')
          setIsExecuting(false)  // 执行失败，重置按钮状态
          showNotification('error', '执行失败：' + (data.data?.error || '未知错误'))
          // 延迟关闭 WebSocket
          setTimeout(() => stopWebSocket(), 1000)
        } else if (data.type === 'history') {
          // 历史日志（如果任务已经开始）
          const logs = data.data?.logs || []
          setExecutionLogs((prev) => [...logs.reverse(), ...prev])
        }
      })

      client.setOnError((_error) => {
        console.warn('[WebSocket] 连接失败，将使用普通模式执行')
      })

      client.setOnClose(() => {
        console.log('[WebSocket] 连接已关闭，重置执行状态')
        // 如果执行还未完成，重置状态
        setIsExecuting(false)
      })

      client.connect(taskId).then(() => {
        resolve(client)
      }).catch((err) => {
        reject(err)
      })
    })
  }

  // 停止 WebSocket
  const stopWebSocket = () => {
    if (wsClientRef.current) {
      wsClientRef.current.close()
      wsClientRef.current = null
    }
  }

  // 保存流程
  const handleSave = async () => {
    const name = flowName.trim() || 'untitled'
    setFlowName(name)

    saveToLocal()

    const flow = {
      nodes: nodes.map((node) => ({
        id: node.id,
        type: node.type,
        position: node.position,
        data: node.data,
      })),
      edges: edges.map((edge) => ({
        id: edge.id,
        source: edge.source,
        target: edge.target,
        sourceHandle: edge.sourceHandle,
        targetHandle: edge.targetHandle,
      })),
      name,
    }

    try {
      await apiClient.saveFlow(flow)
      showNotification('success', `流程「${name}」保存成功！`)
    } catch (error) {
      console.warn('后端保存失败，但本地已保存:', error)
      showNotification('info', `流程「${name}」已保存到本地（后端未连接）`)
    }
  }

  // 加载流程
  const handleLoad = (name: string) => {
    loadFromLocal(name)
    setFlowName(name)
    setSelectedNodeId(null)
    showNotification('success', `已加载流程「${name}」`)
  }

  // 执行流程
  const handleExecute = async () => {
    const flow = {
      nodes: nodes.map((node) => ({
        id: node.id,
        type: node.type,
        data: node.data,
      })),
      edges: edges,
      name: flowName.trim() || 'untitled',
    }

    setIsExecuting(true)
    setExecutionStatus('running')
    setExecutionLogs([])
    setExecutionResult(null)
    showNotification('info', '正在提交执行任务...')

    try {
      // 1. 调用异步执行接口（立即返回 task_id）
      const response = await apiClient.executeFlow(flow)
      
      if (response.status !== 'pending') {
        throw new Error('执行接口返回异常：' + JSON.stringify(response))
      }
      
      const taskId = response.task_id
      if (!taskId) {
        throw new Error('后端未返回 task_id，无法建立 WebSocket 连接')
      }
      console.log(`[App] 任务已提交，task_id: ${taskId}`)
      showNotification('info', `任务已提交，task_id: ${taskId}`)
      
      // 2. 连接 WebSocket 接收实时日志和状态更新
      try {
        await startWebSocket(taskId)
        console.log(`[App] WebSocket 已连接，等待执行结果...`)
      } catch (wsError) {
        console.warn('[App] WebSocket 连接失败，将通过轮询获取状态')
        setIsExecuting(false)
        setExecutionStatus('idle')
        // TODO: 实现轮询逻辑作为备用方案
      }
      
      // 注意：不在这里等待执行结果！
      // 执行结果会通过 WebSocket 推送（{"type": "complete", ...} 或 {"type": "error", ...}）
      // WebSocket 消息处理器会自动更新 executionStatus 和 executionResult
      
    } catch (error) {
      setExecutionStatus('done')
      setIsExecuting(false)
      showNotification('error', '提交执行失败：' + (error as Error).message)
    }
  }

  // 验证流程
  const handleValidate = async () => {
    const flow = {
      nodes: nodes.map((node) => ({
        id: node.id,
        type: node.type,
        data: node.data,
      })),
      edges: edges,
    }

    try {
      const result = await apiClient.validateFlow(flow)
      if (result.valid) {
        showNotification('success', '流程验证通过！')
      } else {
        showNotification('error', '验证失败：' + (result.errors || []).join(', '))
      }
    } catch (error) {
      showNotification('error', '验证失败：' + (error as Error).message)
    }
  }

  // 新建流程
  const handleNewFlow = () => {
    if (nodes.length > 1 || edges.length > 0) {
      if (!window.confirm('确定要新建流程吗？当前未保存的更改会丢失。')) {
        return
      }
    }
    clearFlow()
    setFlowName('untitled')
    setExecutionLogs([])
    setExecutionResult(null)
    showNotification('info', '已新建流程')
  }

  // 导出流程
  const handleExport = async () => {
    const name = flowName.trim() || 'untitled'
    try {
      const flowData = await apiClient.exportFlow(name)
      const blob = new Blob([JSON.stringify(flowData, null, 2)], { type: 'application/json' })
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `${name}.json`
      a.click()
      URL.revokeObjectURL(url)
      showNotification('success', `流程「${name}」已导出`)
    } catch (error) {
      showNotification('error', '导出失败：' + (error as Error).message)
    }
  }

  // 触发导入文件选择
  const handleImportClick = () => {
    const input = document.createElement('input')
    input.type = 'file'
    input.accept = '.json'
    input.onchange = (e: any) => {
      const file = e.target.files[0]
      if (file) {
        setImportFile(file)
        handleImport(file)
      }
    }
    input.click()
  }

  // 导入流程
  const handleImport = async (file: File) => {
    try {
      const text = await file.text()
      const flowData = JSON.parse(text)
      
      // 保存到后端
      await apiClient.importFlow(flowData)
      
      // 加载到画布
      const edgesWithType = (flowData.edges || []).map((e: any) => ({
        ...e,
        type: 'custom',
        reconnectable: true,
      }))
      useStore.setState({
        nodes: flowData.nodes || [],
        edges: edgesWithType,
        flowName: flowData.name || 'imported',
        selectedNodeId: null,
        selectedNode: null,
      })
      setFlowName(flowData.name || 'imported')
      
      showNotification('success', `流程已导入：${file.name}`)
      setImportFile(null)
    } catch (error) {
      showNotification('error', '导入失败：' + (error as Error).message)
    }
  }

  // 日志级别对应的颜色（适配深色背景）
  const getLogColor = (level: string) => {
    switch (level) {
      case 'ERROR': return 'text-red-400 bg-red-900/30'
      case 'WARNING': return 'text-yellow-300 bg-yellow-900/30'
      case 'DEBUG': return 'text-gray-400 bg-gray-800'
      case 'INFO':
      default: return 'text-green-300 bg-green-900/20'
    }
  }

  const getLogPrefix = (level: string) => {
    switch (level) {
      case 'ERROR': return '✗'
      case 'WARNING': return '⚠'
      case 'DEBUG': return '···'
      case 'INFO':
      default: return '✓'
    }
  }

  return (
    <div className="h-screen flex flex-col bg-gray-50">
      {/* 顶部工具栏 */}
      <Toolbar
        flowName={flowName}
        onFlowNameChange={setFlowName}
        onSave={handleSave}
        onExecute={handleExecute}
        onValidate={handleValidate}
        isExecuting={isExecuting}
      />

      {/* 主内容区 */}
      <div className="flex flex-1 overflow-hidden">
        {/* 左侧：节点面板 + 历史流程 */}
        <div className="w-64 bg-white border-r border-gray-200 flex flex-col h-full overflow-hidden">
          <NodePanel />
          <FlowList 
            onLoad={handleLoad}
            onNew={handleNewFlow}
            onImport={handleImportClick}
            onExport={handleExport}
          />
        </div>

        {/* 中间流程编辑器 */}
        <div className="flex-1 h-full bg-gray-100">
          <FlowEditor />
        </div>

        {/* 右侧配置面板 */}
        {selectedNode && (
          <ConfigPanel
            key={selectedNode.id}
            node={selectedNode}
            onClose={() => setSelectedNodeId(null)}
          />
        )}
      </div>

      {/* 底部执行日志面板 */}
      {(executionLogs.length > 0 || executionResult) && (
        <div className="h-64 border-t bg-gray-900 text-white flex flex-col overflow-hidden shadow-inner">
          {/* 日志面板头部 */}
          <div className="flex items-center justify-between px-4 py-2 bg-gray-800 border-b border-gray-700 flex-shrink-0">
            <div className="flex items-center gap-2">
              <h3 className="font-bold text-sm">
                {executionStatus === 'running' && (
                  <span className="inline-flex items-center gap-1">
                    <span className="animate-pulse text-green-400">●</span>
                    执行中
                  </span>
                )}
                {executionStatus === 'done' && '执行结果'}
                {executionStatus === 'idle' && '执行日志'}
              </h3>
              {executionLogs.length > 0 && (
                <span className="text-xs text-gray-400">
                  {executionLogs.length} 条日志
                </span>
              )}
            </div>
            <button
              onClick={() => {
                setExecutionLogs([])
                setExecutionResult(null)
                setExecutionStatus('idle')
              }}
              className="text-gray-400 hover:text-white text-lg leading-none"
            >
              ✕
            </button>
          </div>

          {/* 日志内容区域 */}
          <div className="flex-1 overflow-auto px-2 py-1 font-mono text-xs">
            {executionLogs.length > 0 ? (
              <div className="space-y-0.5">
                {executionLogs.map((log, index) => (
                  <div
                    key={index}
                    className={`flex items-start gap-2 px-2 py-0.5 rounded ${getLogColor(log.level)}`}
                  >
                    <span className="text-gray-400 shrink-0 w-20 text-right">
                      {log.timestamp
                        ? new Date(log.timestamp).toLocaleTimeString('zh-CN', {
                            hour: '2-digit',
                            minute: '2-digit',
                            second: '2-digit',
                          })
                        : ''}
                    </span>
                    <span className="shrink-0">{getLogPrefix(log.level)}</span>
                    <span className="text-white break-all">{log.message}</span>
                  </div>
                ))}
              </div>
            ) : executionResult ? (
              <div className="p-2">
                <div className="mb-2">
                  <span className={`font-bold ${executionResult.status === 'success' ? 'text-green-400' : 'text-red-400'}`}>
                    {executionResult.status === 'success' ? '✓ 执行成功' : '✗ 执行失败'}
                  </span>
                  {executionResult.error && (
                    <span className="text-red-400 ml-2">{executionResult.error}</span>
                  )}
                </div>
                {executionResult.logs && executionResult.logs.length > 0 && (
                  <div className="space-y-0.5">
                    {executionResult.logs.map((log: any, index: number) => (
                      <div
                        key={index}
                        className={`flex items-start gap-2 px-2 py-0.5 rounded ${getLogColor(log.level || 'INFO')}`}
                      >
                        <span className="text-gray-400 shrink-0 w-20 text-right">
                          {log.timestamp
                            ? new Date(log.timestamp).toLocaleTimeString('zh-CN', {
                                hour: '2-digit',
                                minute: '2-digit',
                                second: '2-digit',
                              })
                            : ''}
                        </span>
                        <span className="shrink-0">{getLogPrefix(log.level || 'INFO')}</span>
                        <span className="text-white break-all">{log.message}</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            ) : null}
          </div>
        </div>
      )}

      {/* 通知提示 */}
      {notification && (
        <div
          className={`fixed top-4 right-4 px-4 py-3 rounded-lg shadow-lg z-50 animate-slide-in ${
            notification.type === 'success'
              ? 'bg-green-500 text-white'
              : notification.type === 'error'
              ? 'bg-red-500 text-white'
              : 'bg-blue-500 text-white'
          }`}
        >
          {notification.message}
        </div>
      )}
    </div>
  )
}

export default App
