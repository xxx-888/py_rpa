/**
 * Electron 主进程
 * 
 * 职责:
 * 1. 创建应用窗口
 * 2. 处理应用生命周期
 * 3. 启动后端服务（可选）
 * 4. 处理 IPC 通信
 */

const { app, BrowserWindow, ipcMain, Notification } = require('electron')
const path = require('path')
const { spawn } = require('child_process')

let mainWindow
let backendProcess = null

// 判断是否为开发环境
const isDev = process.env.NODE_ENV === 'development'

/**
 * 启动后端服务
 */
function startBackend() {
  if (isDev) {
    // 开发环境：不自动启动，假设手动启动
    console.log('开发模式：请手动启动后端服务')
    return
  }

  // 生产环境：启动后端
  const backendPath = path.join(process.resourcesPath, 'backend')
  const pythonExe = process.platform === 'win32' 
    ? 'python.exe' 
    : 'python3'

  backendProcess = spawn(pythonExe, ['main.py'], {
    cwd: backendPath,
    shell: true
  })

  backendProcess.stdout.on('data', (data) => {
    console.log(`后端: ${data}`)
  })

  backendProcess.stderr.on('data', (data) => {
    console.error(`后端错误: ${data}`)
  })

  console.log('✓ 后端服务已启动')
}

/**
 * 创建主窗口
 */
function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1600,
    height: 1000,
    minwidth: 1200,
    minHeight: 700,
    icon: path.join(__dirname, 'icon.png'),
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      nodeIntegration: false,
      contextIsolation: true,
      webSecurity: true,
    },
    show: false,
    titleBarStyle: 'default',
  })

  // 窗口准备好后显示（避免白屏）
  mainWindow.once('ready-to-show', () => {
    mainWindow.show()
  })

  // 开发环境：加载 Vite 开发服务器
  if (isDev) {
    mainWindow.loadURL('http://localhost:5173')
    mainWindow.webContents.openDevTools()
  } else {
    // 生产环境：加载构建后的文件
    mainWindow.loadFile(path.join(__dirname, '../dist/index.html'))
  }

  // 窗口关闭事件
  mainWindow.on('closed', () => {
    mainWindow = null
  })
}

/**
 * 应用生命周期
 */

// 应用就绪
app.whenReady().then(() => {
  console.log('✓ RPA 流程编辑器启动')
  
  // 启动后端服务
  startBackend()
  
  // 创建窗口
  createWindow()

  // macOS：点击 dock 图标时重新创建窗口
  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) {
      createWindow()
    }
  })
})

// 所有窗口关闭时退出（Windows & Linux）
app.on('window-all-closed', () => {
  // 关闭后端进程
  if (backendProcess) {
    backendProcess.kill()
    backendProcess = null
  }

  if (process.platform !== 'darwin') {
    app.quit()
  }
})

// 前置所有窗口请求
ipcMain.handle('window:focus', () => {
  if (mainWindow) {
    mainWindow.focus()
  }
})

// 显示通知
ipcMain.handle('notification:show', (event, { title, body }) => {
  new Notification({ title, body }).show()
})

// 获取应用版本
ipcMain.handle('app:getVersion', () => {
  return app.getVersion()
})

console.log('✓ Electron 主进程已加载')
