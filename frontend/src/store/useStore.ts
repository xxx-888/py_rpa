import { create } from 'zustand'
import { Node, Edge, applyNodeChanges, applyEdgeChanges, EdgeChange, NodeChange } from 'reactflow'

const STORAGE_KEY = 'rpa-flow-store'

// 从 localStorage 加载已保存的流程列表
function loadFlowList(): string[] {
  try {
    const data = localStorage.getItem('rpa-flow-list')
    return data ? JSON.parse(data) : []
  } catch {
    return []
  }
}

// 保存流程列表到 localStorage
function saveFlowList(list: string[]) {
  localStorage.setItem('rpa-flow-list', JSON.stringify(list))
}

// 从 localStorage 加载指定流程
function loadFlowFromStorage(name: string): { nodes: Node[]; edges: Edge[] } | null {
  try {
    const data = localStorage.getItem(`rpa-flow-${name}`)
    return data ? JSON.parse(data) : null
  } catch {
    return null
  }
}

// 保存流程到 localStorage
function saveFlowToStorage(name: string, nodes: Node[], edges: Edge[]) {
  localStorage.setItem(`rpa-flow-${name}`, JSON.stringify({ nodes, edges }))
}

export interface FlowState {
  // 节点和边（唯一数据源）
  nodes: Node[]
  edges: Edge[]

  // 选中的节点
  selectedNodeId: string | null
  selectedNode: Node | null

  // 流程名称
  flowName: string

  // 历史流程列表
  flowList: string[]

  // Actions
  setNodes: (nodes: Node[]) => void
  setEdges: (edges: Edge[]) => void
  applyNodeChanges: (changes: NodeChange[]) => void
  applyEdgeChanges: (changes: EdgeChange[]) => void
  updateNodeData: (id: string, data: any) => void
  setSelectedNodeId: (id: string | null) => void
  setFlowName: (name: string) => void

  // 删除节点（同时清边）
  deleteNode: (id: string) => void

  // 删除边
  deleteEdge: (id: string) => void

  // 持久化
  saveToLocal: () => void
  loadFromLocal: (name: string) => void
  getFlowList: () => string[]
  deleteFlow: (name: string) => void
  clearFlow: () => void
}

export const useStore = create<FlowState>((set, get) => ({
  // 初始状态：只有一个开始节点
  nodes: [
    {
      id: 'control_start_1',
      type: 'control_start',
      position: { x: 100, y: 100 },
      data: { label: 'START', params: {} },
    },
  ],
  edges: [],
  selectedNodeId: null,
  selectedNode: null,
  flowName: 'untitled',
  flowList: loadFlowList(),

  // 完整替换节点
  setNodes: (nodes) => {
    set({ nodes })
    const selectedId = get().selectedNodeId
    if (selectedId) {
      const node = nodes.find((n) => n.id === selectedId)
      set({ selectedNode: node || null })
    }
  },

  // 完整替换边
  setEdges: (edges) => {
    set({ edges })
  },

  // 应用 React Flow 的节点变化（由 React Flow 的 onNodesChange 调用）
  applyNodeChanges: (changes) => {
    const nodes = applyNodeChanges(changes, get().nodes)
    set({ nodes })
    // 同步选中状态
    const selectedId = get().selectedNodeId
    if (selectedId) {
      const node = nodes.find((n) => n.id === selectedId)
      set({ selectedNode: node || null })
    }
  },

  // 应用 React Flow 的边变化
  applyEdgeChanges: (changes) => {
    const edges = applyEdgeChanges(changes, get().edges)
    set({ edges })
  },

  // 更新节点 data（只更新 data 字段，不替换整个节点）
  updateNodeData: (id, newData) => {
    set((state) => {
      const nodes = state.nodes.map((node) => {
        if (node.id !== id) return node
        return {
          ...node,
          data: { ...node.data, ...newData },
        }
      })
      const selectedNodeId = get().selectedNodeId
      const selectedNode =
        selectedNodeId ? nodes.find((n) => n.id === selectedNodeId) || null : null
      return { nodes, selectedNode }
    })
  },

  // 设置选中节点 ID（同时更新 selectedNode）
  setSelectedNodeId: (id) => {
    const nodes = get().nodes
    const node = id ? nodes.find((n) => n.id === id) || null : null
    set({ selectedNodeId: id, selectedNode: node })
  },

  // 设置流程名称
  setFlowName: (name) => {
    set({ flowName: name })
  },

  // 删除节点（同时删除关联的边）
  deleteNode: (id) => {
    set((state) => {
      const nodes = state.nodes.filter((n) => n.id !== id)
      const edges = state.edges.filter(
        (e) => e.source !== id && e.target !== id
      )
      const selectedNodeId =
        state.selectedNodeId === id ? null : state.selectedNodeId
      const selectedNode = selectedNodeId
        ? nodes.find((n) => n.id === selectedNodeId) || null
        : null
      return { nodes, edges, selectedNodeId, selectedNode }
    })
  },

  // 删除边
  deleteEdge: (id) => {
    set((state) => ({
      edges: state.edges.filter((e) => e.id !== id)
    }))
  },

  // 保存到 localStorage
  saveToLocal: () => {
    const { nodes, edges, flowName, flowList } = get()
    saveFlowToStorage(flowName, nodes, edges)
    if (!flowList.includes(flowName)) {
      const newList = [...flowList, flowName]
      saveFlowList(newList)
      set({ flowList: newList })
    }
  },

  // 从 localStorage 加载（会完整替换当前状态）
  loadFromLocal: (name) => {
    const data = loadFlowFromStorage(name)
    if (data) {
      // 检查数据格式
      if (!data.nodes || !Array.isArray(data.nodes)) {
        console.error(`[Store] 流程 ${name} 数据格式错误：缺少 nodes 字段`)
        return
      }
      
      // 为边添加自定义类型和重新连接功能
      // 确保 edges 存在且是数组
      const edgesWithType = (data.edges || []).map((e: any) => ({
        ...e,
        type: 'custom',
        reconnectable: true,
      }))
      
      set({
        nodes: data.nodes,
        edges: edgesWithType,
        flowName: name,
        selectedNodeId: null,
        selectedNode: null,
      })
    } else {
      console.warn(`[Store] 未找到流程：${name}`)
    }
  },

  // 获取流程列表
  getFlowList: () => {
    return get().flowList
  },

  // 删除已保存的流程
  deleteFlow: (name) => {
    localStorage.removeItem(`rpa-flow-${name}`)
    const newList = get().flowList.filter((n) => n !== name)
    saveFlowList(newList)
    set({ flowList: newList })
  },

  // 新建流程（清空当前画布，重置为只有一个开始节点）
  clearFlow: () => {
    set({
      nodes: [
        {
          id: 'control_start_' + Date.now(),
          type: 'control_start',
          position: { x: 100, y: 100 },
          data: { label: 'START', params: {} },
        },
      ],
      edges: [],
      flowName: 'untitled',
      selectedNodeId: null,
      selectedNode: null,
    })
  },
}))

// 便捷 hooks
export const useSelectedNode = () => useStore((state) => state.selectedNode)
export const useNodes = () => useStore((state) => state.nodes)
export const useEdges = () => useStore((state) => state.edges)
