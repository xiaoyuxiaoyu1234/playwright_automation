<script setup>
import { ref, onMounted } from 'vue'
import { settingsAPI, browserAPI } from '../api'
import { ElMessage } from 'element-plus'

const loading = ref(false)
const settings = ref({
  platform: 'chuangling',
  browser: {
    debug_port: 9222,
    headless: false,
    timeout: 30
  },
  task: {
    max_retries: 2,
    step_timeout: 60,
    auto_skip_failed: true
  }
})

const browserStatus = ref(null)

const loadSettings = async () => {
  loading.value = true
  try {
    const data = await settingsAPI.getSettings()
    if (data) {
      settings.value = data
    }
  } catch (e) {
    console.error('Load settings error:', e)
    ElMessage.error('加载设置失败')
  } finally {
    loading.value = false
  }
}

const saveSettings = async () => {
  try {
    await settingsAPI.saveSettings(settings.value)
    ElMessage.success('保存成功')
  } catch (e) {
    console.error('Save settings error:', e)
    ElMessage.error('保存失败')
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

const platformOptions = [
  { value: 'chuangling', label: '创联平台' },
  { value: 'chuangling_short', label: '创联短剧' },
  { value: 'kuaishou', label: '快手' },
  { value: 'douyin', label: '抖音' }
]

onMounted(() => {
  loadSettings()
  checkBrowserStatus()
})
</script>

<template>
  <div v-loading="loading">
    <el-row :gutter="20">
      <!-- 浏览器设置 -->
      <el-col :span="12">
        <el-card>
          <template #header>
            <span>浏览器设置</span>
          </template>
          <el-form label-width="100px">
            <el-form-item label="调试端口">
              <el-input-number v-model="settings.browser.debug_port" :min="1" :max="65535" size="small" />
              <span style="margin-left: 10px; color: #909399; font-size: 12px;">Chrome调试端口</span>
            </el-form-item>
            <el-form-item label="无头模式">
              <el-switch v-model="settings.browser.headless" />
              <span style="margin-left: 10px; color: #909399; font-size: 12px;">运行时不显示浏览器窗口</span>
            </el-form-item>
            <el-form-item label="超时时间">
              <el-input-number v-model="settings.browser.timeout" :min="10" :max="300" :step="10" size="small" />
              <span style="margin-left: 10px; color: #909399; font-size: 12px;">秒</span>
            </el-form-item>
          </el-form>

          <el-divider />

          <!-- 浏览器状态 -->
          <div style="margin-bottom: 15px;">
            <strong>浏览器状态: </strong>
            <el-tag :type="browserStatus?.running ? 'success' : 'info'">
              {{ browserStatus?.running ? '运行中' : '未运行' }}
            </el-tag>
          </div>
          <el-button type="primary" @click="startBrowser">启动浏览器</el-button>
          <el-button @click="checkBrowserStatus">刷新状态</el-button>
        </el-card>
      </el-col>

      <!-- 任务设置 -->
      <el-col :span="12">
        <el-card>
          <template #header>
            <span>任务设置</span>
          </template>
          <el-form label-width="100px">
            <el-form-item label="最大重试">
              <el-input-number v-model="settings.task.max_retries" :min="0" :max="10" size="small" />
              <span style="margin-left: 10px; color: #909399; font-size: 12px;">失败任务重试次数</span>
            </el-form-item>
            <el-form-item label="步骤超时">
              <el-input-number v-model="settings.task.step_timeout" :min="10" :max="300" :step="10" size="small" />
              <span style="margin-left: 10px; color: #909399; font-size: 12px;">秒</span>
            </el-form-item>
            <el-form-item label="自动跳过">
              <el-switch v-model="settings.task.auto_skip_failed" />
              <span style="margin-left: 10px; color: #909399; font-size: 12px;">失败后自动跳过继续执行</span>
            </el-form-item>
          </el-form>
        </el-card>

        <el-card style="margin-top: 20px;">
          <template #header>
            <span>平台设置</span>
          </template>
          <el-form label-width="100px">
            <el-form-item label="默认平台">
              <el-select v-model="settings.platform" style="width: 100%;">
                <el-option v-for="opt in platformOptions" :key="opt.value" :label="opt.label" :value="opt.value" />
              </el-select>
            </el-form-item>
          </el-form>
        </el-card>
      </el-col>
    </el-row>

    <div style="margin-top: 20px; text-align: center;">
      <el-button type="primary" @click="saveSettings" :loading="loading">保存设置</el-button>
    </div>
  </div>
</template>