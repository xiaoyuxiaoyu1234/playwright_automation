<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import { queueAPI, browserAPI, settingsAPI } from '../api'
import { ElMessage, ElNotification } from 'element-plus'

const loading = ref(false)
const queueRunning = ref(false)
const isStopping = ref(false)
const queue = ref([])
const logs = ref([])
const wsConnected = ref(false)
let ws = null

// 选择性导入相关
const showImportDialog = ref(false)
const allDramas = ref([])
const selectedDramas = ref([])

// 统计数据
const queueStats = ref({ total: 0, pending: 0, running: 0, completed: 0, failed: 0 })

const activeTab = ref('queue')

// 详情弹窗
const showDetailDialog = ref(false)
const selectedTask = ref(null)

// 执行配置
const executionConfig = ref({
  concurrent_limit: 3,
  accounts_per_channel: 5
})

// 系统设置
const settings = ref({
  platform: 'chuangling',
  browser: { debug_port: 9222, headless: false, timeout: 30 },
  task: { max_retries: 2, step_timeout: 60, auto_skip_failed: true }
})
const browserStatus = ref(null)

// 加载执行配置
const loadExecutionConfig = async () => {
  try {
    const config = await queueAPI.getConfig()
    if (config) {
      executionConfig.value.concurrent_limit = config.concurrent_limit || 3
      executionConfig.value.accounts_per_channel = config.accounts_per_channel || 5
    }
  } catch (e) {
    console.error('Load config error:', e)
  }
}

// 保存执行配置
const saveExecutionConfig = async () => {
  try {
    await queueAPI.setConcurrentLimit(executionConfig.value.concurrent_limit)
    await queueAPI.setAccountsPerChannel(executionConfig.value.accounts_per_channel)
    ElMessage.success('配置已保存')
  } catch (e) {
    console.error('Save config error:', e)
    ElMessage.error('保存配置失败')
  }
}

// 加载系统设置
const loadSettings = async () => {
  try {
    const data = await settingsAPI.getSettings()
    if (data) settings.value = data
  } catch (e) {
    console.error('Load settings error:', e)
  }
}

const saveSettings = async () => {
  try {
    await settingsAPI.saveSettings(settings.value)
    ElMessage.success('系统设置已保存')
  } catch (e) {
    console.error('Save settings error:', e)
    ElMessage.error('保存设置失败')
  }
}

const checkBrowserStatus = async () => {
  try {
    const data = await browserAPI.checkStatus()
    browserStatus.value = data
  } catch (e) {
    browserStatus.value = { running: false }
  }
}

const startBrowser = async () => {
  try {
    const data = await browserAPI.startBrowser()
    if (data.success) {
      ElMessage.success(data.message || '浏览器已启动')
      checkBrowserStatus()
    } else {
      ElMessage.error(data.error || '启动失败')
    }
  } catch (e) {
    ElMessage.error('启动浏览器失败')
  }
}

let dragIndex = null

const loadQueue = async () => {
  loading.value = true
  try {
    console.log('Loading queue...')
    const data = await queueAPI.getQueue()
    console.log('Queue data:', data)
    queue.value = Array.isArray(data) ? data : []
  } catch (e) {
    console.error('加载队列失败:', e)
  } finally {
    loading.value = false
  }
}

const loadQueueStats = async () => {
  try {
    const stats = await queueAPI.getQueueStats()
    queueStats.value = stats || { total: 0, pending: 0, running: 0, completed: 0, failed: 0 }
  } catch (e) {
    console.error('Load stats error:', e)
  }
}

const startQueue = async () => {
  try {
    const browserRes = await browserAPI.startBrowser()
    if (!browserRes.success) {
      ElMessage.error('启动浏览器失败: ' + browserRes.error)
      return
    }
    if (browserRes.message === '浏览器已经运行') {
      console.log('浏览器已就绪')
    } else {
      ElMessage.success('浏览器已启动')
    }
  } catch (e) {
    console.error('启动浏览器失败:', e)
  }

  try {
    await queueAPI.startQueue()
    queueRunning.value = true
    connectWebSocket()
    loadQueue()
    loadQueueStats()
  } catch (e) {
    ElMessage.error('启动队列失败')
  }
}

const stopQueue = async () => {
  try {
    isStopping.value = true
    await queueAPI.stopQueue()
    queueRunning.value = false
    disconnectWebSocket()
  } catch (e) {
    ElMessage.error('停止队列失败')
  } finally {
    isStopping.value = false
  }
}

const removeFromQueue = async (id) => {
  try {
    await queueAPI.removeFromQueue(id)
    loadQueue()
    loadQueueStats()
  } catch (e) {
    ElMessage.error('移除失败')
  }
}

const importAllDramas = async () => {
  try {
    const res = await queueAPI.importAll()
    ElNotification.success(`成功导入 ${res.imported} 个短剧`)
    loadQueue()
  } catch (e) {
    ElNotification.error('导入失败')
  }
}

const openImportDialog = async () => {
  try {
    const res = await queueAPI.getAllDramas()
    allDramas.value = res || []
    selectedDramas.value = []
    showImportDialog.value = true
  } catch (e) {
    ElMessage.error('获取短剧列表失败')
  }
}

const importSelectedDramas = async () => {
  if (selectedDramas.value.length === 0) {
    ElMessage.warning('请先选择短剧')
    return
  }
  try {
    const res = await queueAPI.importD(selectedDramas.value)
    ElNotification.success(res.message || `成功导入 ${res.imported} 个短剧`)
    showImportDialog.value = false
    loadQueue()
  } catch (e) {
    ElMessage.error('导入失败')
  }
}

const clearAllQueue = async () => {
  try {
    await queueAPI.clearQueue()
    ElMessage.success('队列已清空')
    loadQueue()
    loadQueueStats()
  } catch (e) {
    ElMessage.error('清空失败')
  }
}

const viewTaskDetail = (task) => {
  selectedTask.value = task
  showDetailDialog.value = true
}

// 拖拽排序
const onDragStart = (event, index) => {
  dragIndex = index
  event.dataTransfer.effectAllowed = 'move'
}

const onDragOver = (event, index) => {
  event.preventDefault()
}

const onDrop = async (event, targetIndex) => {
  event.preventDefault()
  if (dragIndex === null || dragIndex === targetIndex) return

  const item = queue.value.splice(dragIndex, 1)[0]
  queue.value.splice(targetIndex, 0, item)

  const orderedIds = queue.value.map(t => t.id)
  try {
    await queueAPI.reorder(orderedIds)
  } catch (e) {
    console.error('Reorder error:', e)
  }

  dragIndex = null
}

const onDragEnd = () => {
  dragIndex = null
}

const moveTaskUp = async (index) => {
  if (index === 0) return
  const item = queue.value[index]
  queue.value.splice(index, 1)
  queue.value.splice(index - 1, 0, item)

  const orderedIds = queue.value.map(t => t.id)
  try {
    await queueAPI.reorder(orderedIds)
  } catch (e) {
    console.error('Reorder error:', e)
  }
}

const moveTaskDown = async (index) => {
  if (index === queue.value.length - 1) return
  const item = queue.value[index]
  queue.value.splice(index, 1)
  queue.value.splice(index + 1, 0, item)

  const orderedIds = queue.value.map(t => t.id)
  try {
    await queueAPI.reorder(orderedIds)
  } catch (e) {
    console.error('Reorder error:', e)
  }
}

const connectWebSocket = () => {
  if (ws) return

  // 通过Vite代理连接WebSocket
  const WS_URL = import.meta.env.DEV ? 'ws://127.0.0.1:5173/ws/logs' : 'ws://127.0.0.1:8003/ws/logs'
  ws = new WebSocket(WS_URL)

  ws.onopen = () => {
    wsConnected.value = true
    console.log('WebSocket connected')
  }

  ws.onmessage = (event) => {
    try {
      const data = JSON.parse(event.data)
      logs.value.push(data)
      if (logs.value.length > 100) {
        logs.value = logs.value.slice(-100)
      }
    } catch (e) {
      console.log('WS message:', event.data)
    }
  }

  ws.onclose = () => {
    wsConnected.value = false
    ws = null
    setTimeout(connectWebSocket, 3000)
  }

  ws.onerror = (err) => {
    console.error('WebSocket error:', err)
  }
}

const disconnectWebSocket = () => {
  if (ws) {
    ws.close()
    ws = null
    wsConnected.value = false
  }
}

const getStatusText = (status) => {
  const texts = { pending: '待执行', running: '执行中', completed: '已完成', failed: '失败' }
  return texts[status] || status || '未知'
}

const formatTime = (timeStr) => {
  if (!timeStr) return '-'
  try {
    return timeStr.slice(0, 19).replace('T', ' ')
  } catch {
    return timeStr
  }
}

onMounted(() => {
  loadQueue()
  loadQueueStats()
  loadExecutionConfig()
  loadSettings()
  checkBrowserStatus()
  // 立即连接WebSocket，接收所有来源的执行日志
  connectWebSocket()
})

onUnmounted(() => {
  disconnectWebSocket()
})
</script>

<template>
<div>
<!-- 控制栏 -->
<div style="margin-bottom: 20px; display: flex; justify-content: space-between; align-items: center;">
  <div style="display: flex; align-items: center; gap: 20px;">
    <div style="display: flex; align-items: center; gap: 10px;">
      <span style="font-size: 13px; color: #606266;">并发:</span>
      <el-input-number v-model="executionConfig.concurrent_limit" :min="1" :max="10" :step="1" size="small" style="width: 80px;" @change="saveExecutionConfig" />
    </div>
    <div style="display: flex; align-items: center; gap: 10px;">
      <span style="font-size: 13px; color: #606266;">账户/渠道:</span>
      <el-input-number v-model="executionConfig.accounts_per_channel" :min="0" :max="100" :step="1" size="small" style="width: 80px;" @change="saveExecutionConfig" />
    </div>
    <el-divider direction="vertical" />
    <el-button type="primary" @click="importAllDramas">
      <el-icon><Upload /></el-icon> 一键导入全部短剧
    </el-button>
    <el-button type="primary" @click="openImportDialog" :disabled="queueRunning">
      <el-icon><Download /></el-icon> 选择性导入
    </el-button>
    <el-button type="success" @click="startQueue" :loading="queueRunning" :disabled="queueRunning">
      <el-icon><VideoPlay /></el-icon> 开始执行队列
    </el-button>
    <el-button type="danger" @click="stopQueue" :loading="isStopping" :disabled="!queue.length || isStopping">
      <el-icon><VideoPause /></el-icon> 停止
    </el-button>
    <el-button @click="loadQueue">刷新</el-button>
    <el-button type="danger" @click="clearAllQueue" :disabled="queue.length === 0 || queueRunning">
      清空队列
    </el-button>
  </div>
  <div>状态: {{ queueRunning ? '运行中' : '已停止' }}</div>
</div>

<!-- 选择性导入弹窗 -->
<el-dialog v-model="showImportDialog" title="选择短剧导入队列" width="500px">
  <el-checkbox-group v-model="selectedDramas" style="max-height: 400px; overflow-y: auto;">
    <el-checkbox v-for="drama in allDramas" :key="drama.id" :value="drama.name" style="display: block; margin-bottom: 8px;">
      {{ drama.name }}
    </el-checkbox>
  </el-checkbox-group>
  <template #footer>
    <el-button @click="showImportDialog = false">取消</el-button>
    <el-button type="primary" @click="importSelectedDramas" :disabled="selectedDramas.length === 0">
      导入 ({{ selectedDramas.length }})
    </el-button>
  </template>
</el-dialog>

<!-- 系统设置 (可折叠) -->
<el-collapse style="margin: 15px 0;">
  <el-collapse-item title="系统设置" name="settings">
    <el-row :gutter="20">
      <el-col :span="8">
        <el-form label-width="80px" size="small">
          <el-form-item label="调试端口">
            <el-input-number v-model="settings.browser.debug_port" :min="1" :max="65535" />
          </el-form-item>
          <el-form-item label="无头模式">
            <el-switch v-model="settings.browser.headless" />
          </el-form-item>
          <el-form-item label="超时时间">
            <el-input-number v-model="settings.browser.timeout" :min="10" :max="300" />秒
          </el-form-item>
        </el-form>
      </el-col>
      <el-col :span="8">
        <el-form label-width="80px" size="small">
          <el-form-item label="最大重试">
            <el-input-number v-model="settings.task.max_retries" :min="0" :max="10" />
          </el-form-item>
          <el-form-item label="步骤超时">
            <el-input-number v-model="settings.task.step_timeout" :min="10" :max="300" />秒
          </el-form-item>
          <el-form-item label="自动跳过">
            <el-switch v-model="settings.task.auto_skip_failed" />
          </el-form-item>
        </el-form>
      </el-col>
      <el-col :span="8">
        <el-form label-width="80px" size="small">
          <el-form-item label="默认平台">
            <el-select v-model="settings.platform" style="width: 100%;">
              <el-option value="chuangling" label="创联平台" />
              <el-option value="chuangling_short" label="创联短剧" />
              <el-option value="kuaishou" label="快手" />
              <el-option value="douyin" label="抖音" />
            </el-select>
          </el-form-item>
          <el-form-item label="浏览器">
            <el-tag :type="browserStatus?.running ? 'success' : 'info'">
              {{ browserStatus?.running ? '运行中' : '未运行' }}
            </el-tag>
            <el-button size="small" type="primary" @click="startBrowser" style="margin-left: 10px;">启动</el-button>
            <el-button size="small" @click="checkBrowserStatus">刷新</el-button>
          </el-form-item>
        </el-form>
        <el-button type="primary" size="small" @click="saveSettings" style="margin-left: 80px;">保存设置</el-button>
      </el-col>
    </el-row>
  </el-collapse-item>
</el-collapse>

<!-- Tab面板 -->
<el-tabs v-model="activeTab" type="border-card">
  <!-- 任务队列 -->
  <el-tab-pane label="任务队列" name="queue" style="flex: 1;">
    <el-table :data="queue" style="width: 100%;" v-loading="loading" stripe row-key="id">
      <el-table-column label="拖拽" width="50" align="center">
        <template #default="{ row, $index }">
          <span v-if="row?.status !== 'running'" style="cursor: grab; font-size: 16px;"
            draggable="true"
            @dragstart="onDragStart($event, $index)"
            @dragover.prevent="onDragOver($event, $index)"
            @drop="onDrop($event, $index)"
            @dragend="onDragEnd">☰</span>
          <span v-else style="color: #409EFF; font-size: 16px;">▶</span>
        </template>
      </el-table-column>
      <el-table-column label="短剧名称" min-width="250">
        <template #default="{ row }">
          <span style="word-break: break-all;">{{ row?.name || '-' }}</span>
        </template>
      </el-table-column>
      <el-table-column label="状态" width="90" align="center">
        <template #default="{ row }">
          <span class="status-badge" :class="'status-' + row?.status">
            {{ getStatusText(row?.status) }}
          </span>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="200">
        <template #default="{ row, $index }">
          <el-button size="small" @click="viewTaskDetail(row)" :disabled="row?.status === 'running'">详情</el-button>
          <el-button size="small" type="primary" @click="moveTaskUp($index)"
            :disabled="$index === 0 || row?.status === 'running' || queueRunning" circle>
            <el-icon><Top /></el-icon>
          </el-button>
          <el-button size="small" type="primary" @click="moveTaskDown($index)"
            :disabled="$index === queue.length - 1 || row?.status === 'running' || queueRunning" circle>
            <el-icon><Bottom /></el-icon>
          </el-button>
          <el-button size="small" type="danger" @click="removeFromQueue(row?.id)"
            v-if="row?.status !== 'running'" circle>
            <el-icon><Delete /></el-icon>
          </el-button>
        </template>
      </el-table-column>
    </el-table>
    <div v-if="queue.length === 0" style="text-align: center; padding: 40px; color: #999;">
      队列为空，请在"短剧配置"中添加短剧
    </div>

    <!-- 实时日志 -->
    <el-card style="margin-top: 20px;">
      <template #header>
        <span>实时日志</span>
      </template>
      <div class="log-container" style="height: 180px;">
        <div v-for="(log, idx) in logs" :key="idx" class="log-item" :class="'log-' + log?.level">
          {{ log?.message }}
        </div>
        <div v-if="logs.length === 0" style="color: #666; text-align: center; padding: 20px;">
          暂无日志
        </div>
      </div>
    </el-card>
  </el-tab-pane>
</el-tabs>

<!-- 详情弹窗 -->
<el-dialog v-model="showDetailDialog" title="任务详情" width="700px">
  <div v-if="selectedTask">
    <el-descriptions :column="2" border>
      <el-descriptions-item label="ID">{{ selectedTask?.id?.substring(0, 8) }}</el-descriptions-item>
      <el-descriptions-item label="状态">{{ getStatusText(selectedTask?.status) }}</el-descriptions-item>
      <el-descriptions-item label="创建时间">{{ formatTime(selectedTask?.created_at) }}</el-descriptions-item>
      <el-descriptions-item label="完成时间">{{ formatTime(selectedTask?.completed_at) }}</el-descriptions-item>
    </el-descriptions>
  </div>
  <template #footer>
    <el-button @click="showDetailDialog = false">关闭</el-button>
  </template>
</el-dialog>
</div>
</template>

<style scoped>
.stat-card {
  text-align: center;
  padding: 15px;
}

.stat-card .value {
  font-size: 28px;
  font-weight: bold;
  color: #409EFF;
}

.stat-card .label {
  color: #909399;
  margin-top: 5px;
}

.log-container {
  background: #1e1e1e;
  color: #d4d4d4;
  padding: 10px;
  border-radius: 4px;
  overflow-y: auto;
  font-family: 'Consolas', monospace;
  font-size: 12px;
}

.log-item {
  margin: 2px 0;
}

.log-info { color: #4ec9b0; }
.log-success { color: #6a9955; }
.log-warning { color: #dcdcaa; }
.log-error { color: #f14c60; }

.status-badge {
  padding: 2px 8px;
  border-radius: 3px;
  font-size: 12px;
}

.status-pending { background: #e6a23c20; color: #E6A23C; }
.status-running { background: #409EFF20; color: #409EFF; }
.status-completed { background: #67C23A20; color: #67C23A; }
.status-failed { background: #F56C6C20; color: #F56C6C; }
</style>