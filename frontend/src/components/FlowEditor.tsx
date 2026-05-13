import React, { useState, useCallback, useRef } from 'react'
import {
  ReactFlow,
  ReactFlowProvider,
  addEdge,
  Controls,
  Background,
  Handle,
  Position,
  Node,
  Edge,
  Connection,
  BackgroundVariant,
  EdgeLabelRenderer,
  BaseEdge,
  getSmoothStepPath,
} from 'reactflow'
import 'reactflow/dist/style.css'
import { useStore } from '../store/useStore'
import { nanoid } from 'nanoid'

// ==================== 通用节点样式基础 ====================
const NODE_CLS = 'px-4 py-3 rounded-lg border-2 min-w-[140px] shadow-lg'

// ==================== 自定义节点组件 ====================

// START
const StartNode = ({ data }: { data: any }) => (
  <div className={`${NODE_CLS} bg-gradient-to-r from-green-400 to-green-500 border-green-600`}>
    <Handle type="source" position={Position.Bottom} className="!w-3 !h-3 !bg-white" />
    <div className="font-bold text-white text-center">🟢 START</div>
    <div className="text-xs text-green-100 text-center mt-1">
      {data.label || '流程开始'}
    </div>
  </div>
)

// END
const EndNode = ({ data }: { data: any }) => (
  <div className={`${NODE_CLS} bg-gradient-to-r from-red-400 to-red-500 border-red-600`}>
    <Handle type="target" position={Position.Top} className="!w-3 !h-3 !bg-white" />
    <div className="font-bold text-white text-center">🔴 END</div>
    <div className="text-xs text-red-100 text-center mt-1">
      {data.label || '流程结束'}
    </div>
  </div>
)

// 浏览器：打开网页
const BrowserNavigateNode = ({ data }: { data: any }) => (
  <div className={`${NODE_CLS} bg-gradient-to-r from-blue-400 to-blue-500 border-blue-600`}>
    <Handle type="target" position={Position.Top} className="!w-3 !h-3" />
    <div className="font-bold text-white mb-2">🌐 浏览器打开</div>
    <div className="text-xs text-blue-100 bg-blue-600/50 p-2 rounded">
      {data.params?.url
        ? `打开: ${String(data.params.url).slice(0, 28)}`
        : '点击配置...'}
    </div>
    <Handle type="source" position={Position.Bottom} className="!w-3 !h-3" />
  </div>
)

// 浏览器：截图
const BrowserScreenshotNode = ({ data }: { data: any }) => (
  <div className={`${NODE_CLS} bg-gradient-to-r from-teal-400 to-teal-500 border-teal-600`}>
    <Handle type="target" position={Position.Top} className="!w-3 !h-3" />
    <div className="font-bold text-white mb-2">📷 浏览器截图</div>
    <div className="text-xs text-teal-100 bg-teal-600/50 p-2 rounded">
      {data.params?.path ? `保存: ${String(data.params.path).slice(-24)}` : '截图当前页面'}
    </div>
    <Handle type="source" position={Position.Bottom} className="!w-3 !h-3" />
  </div>
)

// 浏览器：输入文字
const BrowserTypeNode = ({ data }: { data: any }) => (
  <div className={`${NODE_CLS} bg-gradient-to-r from-sky-400 to-sky-500 border-sky-600`}>
    <Handle type="target" position={Position.Top} className="!w-3 !h-3" />
    <div className="font-bold text-white mb-2">⌨️ 浏览器输入</div>
    <div className="text-xs text-sky-100 bg-sky-600/50 p-2 rounded">
      {data.params?.selector ? `输入到: ${String(data.params.selector).slice(0, 20)}` : '输入文字...'}
    </div>
    <Handle type="source" position={Position.Bottom} className="!w-3 !h-3" />
  </div>
)

// 浏览器：执行 JS
const BrowserExecuteJSNode = ({ data }: { data: any }) => (
  <div className={`${NODE_CLS} bg-gradient-to-r from-indigo-400 to-indigo-500 border-indigo-600`}>
    <Handle type="target" position={Position.Top} className="!w-3 !h-3" />
    <div className="font-bold text-white mb-2">⚡ 执行 JS</div>
    <div className="text-xs text-indigo-100 bg-indigo-600/50 p-2 rounded">
      {data.params?.code ? `代码: ${String(data.params.code).slice(0, 22)}...` : '输入 JS 代码...'}
    </div>
    <Handle type="source" position={Position.Bottom} className="!w-3 !h-3" />
  </div>
)

// 浏览器：获取元素值
const BrowserGetValueNode = ({ data }: { data: any }) => (
  <div className={`${NODE_CLS} bg-gradient-to-r from-cyan-400 to-cyan-500 border-cyan-600`}>
    <Handle type="target" position={Position.Top} className="!w-3 !h-3" />
    <div className="font-bold text-white mb-2">📋 获取值</div>
    <div className="text-xs text-cyan-100 bg-cyan-600/50 p-2 rounded">
      {data.params?.selector ? `获取: ${String(data.params.selector).slice(0, 20)}` : '选择元素...'}
    </div>
    <Handle type="source" position={Position.Bottom} className="!w-3 !h-3" />
  </div>
)

// 浏览器：关闭
const BrowserCloseNode = ({ data }: { data: any }) => (
  <div className={`${NODE_CLS} bg-gradient-to-r from-gray-400 to-gray-500 border-gray-600`}>
    <Handle type="target" position={Position.Top} className="!w-3 !h-3" />
    <div className="font-bold text-white mb-2">🚪 关闭浏览器</div>
    <div className="text-xs text-gray-100 bg-gray-600/50 p-2 rounded text-center">
      ✕ 关闭
    </div>
    <Handle type="source" position={Position.Bottom} className="!w-3 !h-3" />
  </div>
)

// 浏览器：等待元素
const BrowserWaitNode = ({ data }: { data: any }) => (
  <div className={`${NODE_CLS} bg-gradient-to-r from-amber-400 to-amber-500 border-amber-600`}>
    <Handle type="target" position={Position.Top} className="!w-3 !h-3" />
    <div className="font-bold text-white mb-2">⏳ 等待元素</div>
    <div className="text-xs text-amber-100 bg-amber-600/50 p-2 rounded">
      {data.params?.selector ? `等待: ${String(data.params.selector).slice(0, 20)}` : '等待元素...'}
    </div>
    <Handle type="source" position={Position.Bottom} className="!w-3 !h-3" />
  </div>
)

// AI：文本推理
const AItextInferenceNode = ({ data }: { data: any }) => (
  <div className={`${NODE_CLS} bg-gradient-to-r from-purple-400 to-purple-500 border-purple-600`}>
    <Handle type="target" position={Position.Top} className="!w-3 !h-3" />
    <div className="font-bold text-white mb-2">🤖 AI 推理</div>
    <div className="text-xs text-purple-100 bg-purple-600/50 p-2 rounded">
      {data.params?.model || 'llama2'}
    </div>
    <Handle type="source" position={Position.Bottom} className="!w-3 !h-3" />
  </div>
)

// AI：通用视觉
const AIUniversalVisionNode = ({ data }: { data: any }) => (
  <div className={`${NODE_CLS} bg-gradient-to-r from-violet-400 to-violet-500 border-violet-600`}>
    <Handle type="target" position={Position.Top} className="!w-3 !h-3" />
    <div className="font-bold text-white mb-2">👁️ 视觉推理</div>
    <div className="text-xs text-violet-100 bg-violet-600/50 p-2 rounded">
      {data.params?.model || 'vision model'}
    </div>
    <Handle type="source" position={Position.Bottom} className="!w-3 !h-3" />
  </div>
)

// 控制：条件判断
const ConditionNode = ({ data }: { data: any }) => (
  <div className={`${NODE_CLS} bg-gradient-to-r from-yellow-400 to-orange-500 border-orange-600`}>
    <Handle type="target" position={Position.Top} className="!w-3 !h-3" />
    <div className="font-bold text-white mb-2">🔀 条件判断</div>
    <div className="text-xs text-orange-100 bg-orange-600/50 p-2 rounded">
      {data.params?.condition || '条件...'}
    </div>
    <div className="flex justify-between mt-2">
      <Handle type="source" position={Position.Bottom} id="true" className="!w-3 !h-3 !bg-green-300" />
      <span className="text-xs text-green-200">True</span>
      <Handle type="source" position={Position.Right} id="false" className="!w-3 !h-3 !bg-red-300" />
      <span className="text-xs text-red-200">False</span>
    </div>
  </div>
)

// 控制：延迟等待
const ControlWaitNode = ({ data }: { data: any }) => (
  <div className={`${NODE_CLS} bg-gradient-to-r from-slate-400 to-slate-500 border-slate-600`}>
    <Handle type="target" position={Position.Top} className="!w-3 !h-3" />
    <div className="font-bold text-white mb-2">⏰ 延迟等待</div>
    <div className="text-xs text-slate-100 bg-slate-600/50 p-2 rounded text-center">
      {data.params?.delay ? `${data.params.delay}ms` : '设置延迟...'}
    </div>
    <Handle type="source" position={Position.Bottom} className="!w-3 !h-3" />
  </div>
)

// 控制：打印日志
const ControlLogNode = ({ data }: { data: any }) => (
  <div className={`${NODE_CLS} bg-gradient-to-r from-emerald-400 to-emerald-500 border-emerald-600`}>
    <Handle type="target" position={Position.Top} className="!w-3 !h-3" />
    <div className="font-bold text-white mb-2">📝 打印日志</div>
    <div className="text-xs text-emerald-100 bg-emerald-600/50 p-2 rounded">
      {data.params?.message ? `日志: ${String(data.params.message).slice(0, 20)}` : '输入日志消息...'}
    </div>
    <Handle type="source" position={Position.Bottom} className="!w-3 !h-3" />
  </div>
)

// 系统：文件读取
const SystemFileReadNode = ({ data }: { data: any }) => (
  <div className={`${NODE_CLS} bg-gradient-to-r from-emerald-400 to-emerald-500 border-emerald-600`}>
    <Handle type="target" position={Position.Top} className="!w-3 !h-3" />
    <div className="font-bold text-white mb-2">📄 读取文件</div>
    <div className="text-xs text-emerald-100 bg-emerald-600/50 p-2 rounded">
      {data.params?.path ? `文件: ${String(data.params.path).slice(0, 25)}` : '选择文件...'}
    </div>
    <Handle type="source" position={Position.Bottom} className="!w-3 !h-3" />
  </div>
)

// 通用默认节点（防止未知类型无样式）
const DefaultNode = ({ data, type }: { data: any; type?: string }) => (
  <div className={`${NODE_CLS} bg-gradient-to-r from-gray-400 to-gray-500 border-gray-600`}>
    <Handle type="target" position={Position.Top} className="!w-3 !h-3" />
    <div className="font-bold text-white text-center text-sm mb-1">
      {data?.label || type || '未知节点'}
    </div>
    <div className="text-xs text-gray-100 bg-gray-600/50 p-2 rounded text-center">
      {data?.params ? JSON.stringify(data.params).slice(0, 30) : '未配置'}
    </div>
    <Handle type="source" position={Position.Bottom} className="!w-3 !h-3" />
  </div>
)

// ==================== 节点类型注册 ====================
const nodeTypes: Record<string, React.FC<any>> = {
  control_start: StartNode,
  control_end: EndNode,
  browser_navigate: BrowserNavigateNode,
  browser_screenshot: BrowserScreenshotNode,
  browser_type: BrowserTypeNode,
  browser_execute_js: BrowserExecuteJSNode,
  browser_get_value: BrowserGetValueNode,
  browser_close: BrowserCloseNode,
  browser_wait: BrowserWaitNode,
  ai_text_inference: AItextInferenceNode,
  ai_universal_vision: AIUniversalVisionNode,
  control_condition: ConditionNode,
  control_wait: ControlWaitNode,
  control_log: ControlLogNode,
  system_file_read: SystemFileReadNode,
  default: DefaultNode,
}

// ==================== 自定义边组件（带删除按钮） ====================
const CustomEdge = ({
  id, sourceX, sourceY, targetX, targetY, selected,
}: any) => {
  const deleteEdge = useStore((s) => s.deleteEdge)

  const [edgePath] = getSmoothStepPath({
    sourceX, sourceY, targetX, targetY,
  })

  const midX = sourceX + (targetX - sourceX) / 2
  const midY = sourceY + (targetY - sourceY) / 2

  return (
    <>
      <BaseEdge
        id={id}
        path={edgePath}
        style={{
          stroke: selected ? '#3b82f6' : '#555',
          strokeWidth: selected ? 3 : 2,
          cursor: 'pointer',
        }}
      />
      {selected && (
        <EdgeLabelRenderer>
          <div
            style={{
              position: 'absolute',
              transform: `translate(-50%, -50%) translate(${midX}px,${midY}px)`,
              pointerEvents: 'all',
            }}
          >
            <button
              className="bg-red-500 hover:bg-red-600 text-white rounded-full w-5 h-5 flex items-center justify-center text-xs shadow-lg border-2 border-white"
              onClick={(e) => { e.stopPropagation(); deleteEdge(id) }}
              title="删除此连线"
            >
              ×
            </button>
          </div>
        </EdgeLabelRenderer>
      )}
    </>
  )
}

// ==================== 边类型注册 ====================
const edgeTypes: Record<string, React.FC<any>> = {
  custom: CustomEdge,
}

// ==================== 流程编辑器组件 ====================
const FlowEditorInner: React.FC = () => {
  const nodes = useStore((s) => s.nodes)
  const edges = useStore((s) => s.edges)
  const applyNodeChanges = useStore((s) => s.applyNodeChanges)
  const applyEdgeChanges = useStore((s) => s.applyEdgeChanges)
  const deleteNode = useStore((s) => s.deleteNode)
  const setSelectedNodeId = useStore((s) => s.setSelectedNodeId)
  const setNodes = useStore((s) => s.setNodes)
  const setEdges = useStore((s) => s.setEdges)

  const reactFlowWrapper = useRef<HTMLDivElement>(null)
  const [reactFlowInstance, setReactFlowInstance] = useState<any>(null)

  // 节点变化（位置拖动、选择等）
  const handleNodesChange = useCallback(
    (changes: any[]) => { applyNodeChanges(changes) },
    [applyNodeChanges]
  )

  // 边变化
  const handleEdgesChange = useCallback(
    (changes: any[]) => { applyEdgeChanges(changes) },
    [applyEdgeChanges]
  )

  // 节点被删除
  const handleNodesDelete = useCallback(
    (deleted: Node[]) => {
      deleted.forEach((node) => deleteNode(node.id))
      setSelectedNodeId(null)
    },
    [deleteNode, setSelectedNodeId]
  )

  // 边被删除
  const handleEdgesDelete = useCallback(
    (edgesToDelete: any[]) => {
      const idsToDelete = new Set(edgesToDelete.map(e => e.id))
      const currentEdges = useStore.getState().edges
      const newEdges = currentEdges.filter(e => !idsToDelete.has(e.id))
      setEdges(newEdges)
    },
    [setEdges]
  )

  // 连接线
  const onConnect = useCallback(
    (params: Connection) => {
      const newEdge = {
        ...params,
        id: `edge-${nanoid()}`,
        type: 'custom',
        animated: true,
        reconnectable: true,
        style: { stroke: '#555', strokeWidth: 2 } as React.CSSProperties,
      }
      const updatedEdges = addEdge(newEdge, edges)
      useStore.getState().setEdges(updatedEdges)
    },
    [edges]
  )

  // 重新连接线
  const onReconnect = useCallback(
    (oldEdge: any, newConnection: Connection) => {
      const currentEdges = useStore.getState().edges
      const newEdges = currentEdges.map((e) => {
        if (e.id === oldEdge.id) {
          return {
            ...e,
            source: newConnection.source,
            target: newConnection.target,
            sourceHandle: newConnection.sourceHandle,
            targetHandle: newConnection.targetHandle,
          } as Edge
        }
        return e
      })
      setEdges(newEdges as Edge[])
    },
    [setEdges]
  )

  // 拖拽悬停
  const onDragOver = useCallback((event: React.DragEvent) => {
    event.preventDefault()
    event.dataTransfer.dropEffect = 'move'
  }, [])

  // 放置节点
  const onDrop = useCallback(
    (event: React.DragEvent) => {
      event.preventDefault()
      const type = event.dataTransfer.getData('application/reactflow')
      if (!type || !reactFlowInstance) return

      const position = reactFlowInstance.screenToFlowPosition({
        x: event.clientX,
        y: event.clientY,
      })

      const newNode: Node = {
        id: `${type}_${nanoid(6)}`,
        type,
        position,
        data: { label: `${type}`, params: {} },
      }

      const newNodes = [...nodes, newNode]
      setNodes(newNodes)
      setSelectedNodeId(newNode.id)
    },
    [reactFlowInstance, nodes, setNodes, setSelectedNodeId]
  )

  // 节点点击 → 设置选中
  const onNodeClick = useCallback(
    (_event: React.MouseEvent, node: Node) => {
      setSelectedNodeId(node.id)
    },
    [setSelectedNodeId]
  )

  // 点击画布 → 取消选中
  const onPaneClick = useCallback(
    (_event: React.MouseEvent) => {
      if ((_event.target as HTMLElement).closest('.react-flow__node')) return
      setSelectedNodeId(null)
    },
    [setSelectedNodeId]
  )

  return (
    <div className="h-full w-full" ref={reactFlowWrapper}>
      <ReactFlow
        nodes={nodes}
        edges={edges}
        onNodesChange={handleNodesChange}
        onEdgesChange={handleEdgesChange}
        onNodesDelete={handleNodesDelete}
        onEdgesDelete={handleEdgesDelete}
        onConnect={onConnect}
        onReconnect={onReconnect}
        onInit={setReactFlowInstance}
        onDrop={onDrop}
        onDragOver={onDragOver}
        onNodeClick={onNodeClick}
        onClick={onPaneClick}
        nodeTypes={nodeTypes}
        edgeTypes={edgeTypes}
        fitView
        snapToGrid
        snapGrid={[15, 15]}
        deleteKeyCode={['Backspace', 'Delete']}
        multiSelectionKeyCode="Shift"
      >
        <Controls />
        <Background variant={BackgroundVariant.Dots} gap={12} size={1} color="#aaa" />
      </ReactFlow>
    </div>
  )
}

const FlowEditor: React.FC = () => (
  <ReactFlowProvider>
    <FlowEditorInner />
  </ReactFlowProvider>
)

export default FlowEditor
