/**
 * API 客户端 - 前端与后端通信
 */
import axios, { AxiosInstance, AxiosResponse } from 'axios'
import { Node, Edge } from 'reactflow'

// ==================== 配置 ====================
const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

// 创建 axios 实例
const api: AxiosInstance = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json',
  },
})

// 请求拦截器
api.interceptors.request.use(
  (config) => {
    console.log(`[API] ${config.method?.toUpperCase()} ${config.url}`)
    return config
  },
  (error) => Promise.reject(error)
)

// 响应拦截器
api.interceptors.response.use(
  (response: AxiosResponse) => response,
  (error) => {
    console.error('[API Error]', error.response?.data || error.message)
    return Promise.reject(error)
  }
)

// ==================== 类型定义 ====================
export interface NodeType {
  type: string
  description: string
  params_schema: any
  class_name: string
}

export interface FlowData {
  nodes: Partial<Node>[]
  edges: Partial<Edge>[]
  name?: string
  description?: string
}

export interface ExecuteResult {
  status: string
  message: string
  task_id?: string
  execution_id?: string
  logs?: any[]
  variables?: Record<string, any>
  error?: string
}

// ==================== API 方法 ====================

export const getNodeTypes = async (): Promise<NodeType[]> => {
  const response = await api.get('/api/nodes')
  return response.data.nodes
}

export const validateFlow = async (
  flow: FlowData
): Promise<{ valid: boolean; message: string; errors?: string[] }> => {
  const response = await api.post('/api/flow/validate', flow)
  return response.data
}

export const executeFlow = async (
  flow: FlowData,
  initialVars?: Record<string, any>
): Promise<ExecuteResult> => {
  const response = await api.post('/api/flow/execute', {
    flow,
    initial_vars: initialVars || {},
  })
  return response.data
}

export const saveFlow = async (
  flow: FlowData
): Promise<{ status: string; message: string; filename?: string }> => {
  const response = await api.post('/api/flow/save', flow)
  return response.data
}

export const loadFlow = async (name: string): Promise<FlowData> => {
  const response = await api.get(`/api/flow/load/${name}`)
  return response.data
}

export const listFlows = async (): Promise<string[]> => {
  const response = await api.get('/api/flows')
  return response.data.flows.map((f: any) => f.name)
}

export const deleteFlow = async (name: string): Promise<{ status: string; message: string }> => {
  const response = await api.delete(`/api/flow/${name}`)
  return response.data
}

export const exportFlow = async (name: string): Promise<FlowData> => {
  const response = await api.post(`/api/flow/export/${name}`)
  return response.data
}

export const importFlow = async (flowData: FlowData): Promise<{ status: string; message: string }> => {
  const response = await api.post('/api/flow/import', flowData)
  return response.data
}

export const healthCheck = async (): Promise<{ status: string }> => {
  const response = await api.get('/health')
  return response.data
}

// ==================== 便捷对象 ====================
export const apiClient = {
  getNodeTypes,
  validateFlow,
  executeFlow,
  saveFlow,
  loadFlow,
  listFlows,
  deleteFlow,
  exportFlow,
  importFlow,
  healthCheck,
}

// ==================== WebSocket 客户端 ====================
export class WebSocketClient {
  private ws: WebSocket | null = null
  private onMessageHandler: (data: any) => void = () => {}
  private onErrorHandler: (error: Event) => void = () => {}
  private onOpenHandler: () => void = () => {}
  private onCloseHandler: () => void = () => {}

  connect(taskId: string): Promise<void> {
    return new Promise((resolve, reject) => {
      // 构建 WebSocket URL：ws://host:port/api/ws/{taskId}
      // API_BASE_URL 是 http://localhost:8000，需要转换成 ws://localhost:8000/api/ws/{taskId}
      const base = API_BASE_URL.replace('http', 'ws')
      const wsUrl = `${base}/api/ws/${taskId}`
      console.log(`[WebSocket] 正在连接: ${wsUrl}`)
      this.ws = new WebSocket(wsUrl)

      this.ws.onopen = () => {
        console.log('[WebSocket] 连接已建立')
        this.onOpenHandler()
        resolve()
      }

      this.ws.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data)
          this.onMessageHandler(data)
        } catch (error) {
          console.error('[WebSocket] 消息解析失败:', error)
        }
      }

      this.ws.onerror = (error) => {
        console.error('[WebSocket] 错误:', error)
        this.onErrorHandler(error)
        reject(error)
      }

      this.ws.onclose = (event) => {
        console.log('[WebSocket] 连接已关闭', event.code, event.reason)
        this.onCloseHandler()
      }
    })
  }

  send(data: any) {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(data))
    }
  }

  setOnMessage(handler: (data: any) => void) {
    this.onMessageHandler = handler
  }

  setOnError(handler: (error: Event) => void) {
    this.onErrorHandler = handler
  }

  setOnClose(handler: () => void) {
    this.onCloseHandler = handler
  }

  close() {
    if (this.ws) {
      this.ws.close()
      this.ws = null
    }
  }
}

export default api
