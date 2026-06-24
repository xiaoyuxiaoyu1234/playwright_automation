<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import StepDebugger from './components/StepDebugger.vue'

const route = useRoute()
const router = useRouter()

const currentPage = computed(() => route.name?.toLowerCase() || 'dashboard')

const menuItems = [
  { name: 'Dashboard', path: '/dashboard', icon: 'DataBoard', label: '仪表盘' },
  { name: 'Config', path: '/config', icon: 'Setting', label: '配置管理' },
  { name: 'Tasks', path: '/tasks', icon: 'VideoPlay', label: '任务执行' },
  { name: 'Scheduler', path: '/scheduler', icon: 'Clock', label: '定时任务' },
  { name: 'Toolkit', path: '/toolkit', icon: 'FolderOpened', label: '工具集' }
]

// WebSocket connection status
const wsConnected = ref(false)
let ws = null

// Debug panels
const showElementDebugger = ref(false)
const showStepDebugger = ref(false)

const connectWebSocket = () => {
  if (ws) return

  // 通过代理连接 ws://127.0.0.1:5173/ws/logs -> ws://127.0.0.1:8003/ws/logs
  ws = new WebSocket('ws://127.0.0.1:5173/ws/logs')

  ws.onopen = () => {
    wsConnected.value = true
    console.log('WebSocket connected')
  }

  ws.onmessage = (event) => {
    try {
      const data = JSON.parse(event.data)
      console.log('WS message:', data)
    } catch (e) {
      console.log('WS message:', event.data)
    }
  }

  ws.onclose = () => {
    wsConnected.value = false
    ws = null
    // 3秒后重连
    setTimeout(connectWebSocket, 3000)
  }

  ws.onerror = (err) => {
    console.error('WebSocket error:', err)
  }
}

onMounted(() => {
  connectWebSocket()
})

onUnmounted(() => {
  if (ws) {
    ws.close()
    ws = null
  }
})
</script>

<template>
  <div class="app-layout">
    <!-- 侧边栏 -->
    <el-aside width="160px" style="background: #fff; border-right: 1px solid #e6e6e6; display: flex; flex-direction: column; flex-shrink: 0;">
      <div class="sidebar-header">
        <h2>短剧自动化工具</h2>
        <div class="ws-status">
          <span class="ws-dot" :class="wsConnected ? 'connected' : 'disconnected'"></span>
          <span>{{ wsConnected ? '实时连接' : '未连接' }}</span>
        </div>
      </div>
      <el-menu
        :default-active="currentPage"
        @select="(idx) => { if (idx === 'debug') { showStepDebugger = true; return; } router.push('/' + idx); }"
      >
        <el-menu-item
          v-for="item in menuItems"
          :key="item.name"
          :index="item.name.toLowerCase()"
        >
          <el-icon><component :is="item.icon" /></el-icon>
          <span>{{ item.label }}</span>
        </el-menu-item>
        <el-menu-item index="debug">
          <el-icon><component :is="'Tools'" /></el-icon>
          <span>步骤调试</span>
        </el-menu-item>
      </el-menu>
    </el-aside>

    <!-- 主内容区 -->
    <div class="main-content">
      <router-view />
    </div>
  </div>

  <StepDebugger v-model="showStepDebugger" />
</template>

<style scoped>
.app-layout {
  display: flex;
  height: 100vh;
  overflow: hidden;
}

.sidebar-header {
  padding: 12px 10px 8px;
  text-align: center;
  border-bottom: 1px solid #eee;
}

.sidebar-header h2 {
  color: #409EFF;
  font-size: 14px;
  margin: 0 0 4px;
}

.ws-status {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 4px;
  font-size: 11px;
  color: #909399;
}

.ws-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
}

.ws-dot.connected {
  background: #67c23a;
}

.ws-dot.disconnected {
  background: #f56c6c;
}

.main-content {
  flex: 1;
  padding: 12px;
  background: #f5f7fa;
  overflow-y: auto;
}

:deep(.el-menu-item) {
  height: 40px;
  line-height: 40px;
  font-size: 13px;
}

:deep(.el-menu-item .el-icon) {
  width: 16px;
  margin-right: 4px;
}

.ws-status {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 15px;
  background: #f0f9eb;
  border-radius: 4px;
}

.header-actions {
  display: flex;
  align-items: center;
  gap: 15px;
}

.ws-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
}

.ws-dot.connected {
  background: #67c23a;
}

.ws-dot.disconnected {
  background: #f56c6c;
}
</style>