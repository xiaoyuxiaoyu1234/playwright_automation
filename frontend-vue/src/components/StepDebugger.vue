<template>
  <el-drawer v-model="visible" title="步骤调试" size="550px" direction="rtl">
    <div class="debug-panel">
      <!-- 基本信息 -->
      <div class="section">
        <div class="section-title">基本信息</div>

        <div class="form-item">
          <label>选择渠道</label>
          <el-select v-model="selectedChannel" placeholder="选择渠道" size="large" filterable @change="onChannelChange">
            <el-option v-for="c in channels" :key="c.id" :label="`${c.id} - ${c.name}`" :value="c.id">
              <span>{{ c.id }}</span>
              <span style="color: #909399; margin-left: 10px;">{{ c.name }}</span>
              <el-tag size="small" style="margin-left: 5px;">{{ c.flow_type === 'native_app' ? '端原生' : '常规' }}</el-tag>
            </el-option>
          </el-select>
        </div>

        <div class="form-item">
          <label>选择短剧</label>
          <el-select v-model="selectedDrama" placeholder="选择短剧" size="large" filterable>
            <el-option v-for="d in dramas" :key="d.id" :label="d.name" :value="d.name" />
          </el-select>
        </div>

        <div class="form-item">
          <label>账户ID（可选，英文逗号分隔）</label>
          <el-input v-model="accountsInput" placeholder="留空则不执行账户输入步骤" size="large" />
        </div>
        <div class="form-item">
          <label>抖音号名称（逗号分隔）</label>
          <el-input v-model="douyinAccountsInput" placeholder="如：爱看看漫剧,摘星动漫剧场,123动漫剧场" size="large" />
        </div>
      </div>

      <!-- 流程步骤（分组） -->
      <div class="section">
        <div class="section-title">
          <el-tag type="success" size="small" effect="dark">正式</el-tag>
          流程步骤
          <el-button size="small" text @click="selectAll">全选</el-button>
          <el-button size="small" text @click="selectNone">清空</el-button>
        </div>

        <div class="groups-list">
          <div v-for="step in flowSteps" :key="step.id" class="step-group">
            <div class="group-header" :class="{ 'group-expanded': expandedGroups.has(step.id) }">
              <el-checkbox
                :model-value="isGroupFullySelected(step)"
                :indeterminate="isGroupPartiallySelected(step)"
                @change="(val) => toggleGroupSelection(step, val)"
              >
                <span class="group-name">{{ step.name }}</span>
                <el-tag size="small" effect="plain" style="margin-left: 6px;">{{ step.sub_steps?.length || 0 }} 步</el-tag>
              </el-checkbox>
              <el-button size="small" text @click="toggleExpand(step.id)" class="expand-btn">
                {{ expandedGroups.has(step.id) ? '收起' : '展开' }}
              </el-button>
            </div>
            <div v-show="expandedGroups.has(step.id)" class="sub-steps-list">
              <div v-for="sub in step.sub_steps" :key="sub.id" class="sub-step-item" :class="{ selected: selectedMethods.includes(sub.method) }">
                <el-checkbox
                  v-model="selectedMethods"
                  :label="sub.method"
                  :disabled="!sub.method || sub.method === '组合'"
                  :value="sub.method"
                >
                  <div class="sub-step-content">
                    <span class="sub-step-id">{{ sub.id }}</span>
                    <span class="sub-step-name">{{ sub.name }}</span>
                  </div>
                </el-checkbox>
                <el-button v-if="!isInAnyGroup(sub.method)" size="small" type="primary" plain @click="openPromoteDialog(sub)">加入流程</el-button>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- 调试步骤 -->
      <div class="section" v-if="debugSteps.length">
        <div class="section-title">
          <el-tag type="warning" size="small" effect="dark">调试</el-tag>
          待测试步骤
        </div>
        <div class="groups-list">
          <div v-for="step in debugSteps" :key="step.id" class="step-group">
            <div class="group-header" :class="{ 'group-expanded': expandedGroups.has(step.id) }">
              <el-checkbox
                :model-value="isGroupFullySelected(step)"
                :indeterminate="isGroupPartiallySelected(step)"
                @change="(val) => toggleGroupSelection(step, val)"
              >
                <span class="group-name">{{ step.name }}</span>
                <el-tag size="small" effect="plain" style="margin-left: 6px;">{{ step.sub_steps?.length || 0 }} 步</el-tag>
                <el-tag type="warning" size="small" effect="dark" style="margin-left: 4px;">调试</el-tag>
              </el-checkbox>
              <el-button size="small" text @click="toggleExpand(step.id)" class="expand-btn">
                {{ expandedGroups.has(step.id) ? '收起' : '展开' }}
              </el-button>
            </div>
            <div v-show="expandedGroups.has(step.id)" class="sub-steps-list">
              <div v-for="sub in step.sub_steps" :key="sub.id" class="sub-step-item" :class="{ selected: selectedMethods.includes(sub.method) }">
                <el-checkbox
                  v-model="selectedMethods"
                  :label="sub.method"
                  :disabled="!sub.method || sub.method === '组合'"
                  :value="sub.method"
                >
                  <div class="sub-step-content">
                    <span class="sub-step-id">{{ sub.id }}</span>
                    <span class="sub-step-name">{{ sub.name }}</span>
                  </div>
                </el-checkbox>
                <el-button v-if="!isInAnyGroup(sub.method)" size="small" type="primary" plain @click="openPromoteDialog(sub)">加入流程</el-button>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- 执行按钮 -->
      <div class="actions">
        <el-button type="primary" size="large" @click="executeSteps" :loading="executing" :disabled="!canExecute">
          执行选中的步骤
        </el-button>
      </div>

      <!-- 执行日志 -->
      <div class="section logs-section" v-if="executionLogs.length">
        <div class="section-title">
          执行日志
          <el-button size="small" text @click="clearLogs">清空</el-button>
        </div>
        <div class="logs-list">
          <div v-for="(log, idx) in executionLogs" :key="idx" class="log-item" :class="log.level">
            <span class="log-time">{{ log.time }}</span>
            <span class="log-message">{{ log.message }}</span>
          </div>
        </div>
      </div>

      <!-- 执行结果 -->
      <div class="section" v-if="executionResults.length">
        <div class="section-title">执行结果</div>
        <div class="results-list">
          <div v-for="(r, idx) in executionResults" :key="idx" class="result-item" :class="r.success ? 'success' : 'error'">
            <span class="result-icon">{{ r.success ? '✅' : '❌' }}</span>
            <span class="result-step">{{ r.step }}</span>
            <span class="result-message">{{ r.message }}</span>
          </div>
        </div>
      </div>
    </div>

    <!-- 加入流程对话框 -->
    <el-dialog v-model="promoteDialog.visible" title="将步骤加入流程" width="400px">
      <el-form label-width="100px">
        <el-form-item label="步骤方法">
          <el-input :model-value="promoteDialog.step?.method" disabled size="large" />
        </el-form-item>
        <el-form-item label="步骤名称">
          <el-input v-model="promoteDialog.stepName" size="large" />
        </el-form-item>
        <el-form-item label="目标流程">
          <el-select v-model="promoteDialog.flowType" size="large">
            <el-option label="标准流程 (standard)" value="standard" />
            <el-option label="端原生流程 (native_app)" value="native_app" />
          </el-select>
        </el-form-item>
        <el-form-item label="插入位置">
          <el-select v-model="promoteDialog.afterStepId" size="large" placeholder="插入到哪个步骤之后">
            <el-option label="插入到最前面" :value="0" />
            <el-option v-for="s in promoteDialogFlowSteps" :key="s.id" :label="`步骤${s.id}: ${s.name}`" :value="s.id" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="promoteDialog.visible = false">取消</el-button>
        <el-button type="primary" @click="confirmPromote" :loading="promoteDialog.loading">确认加入</el-button>
      </template>
    </el-dialog>
  </el-drawer>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { debugAPI } from '../api'
import { ElMessage } from 'element-plus'

const visible = defineModel({ default: false })

const channels = ref([])
const dramas = ref([])
const selectedChannel = ref('')
const selectedDrama = ref('')
const accountsInput = ref('')
const douyinAccountsInput = ref('')
const executing = ref(false)
const executionLogs = ref([])
const executionResults = ref([])

// API 驱动的流程步骤（含 sub_steps）
const flowSteps = ref([])
const expandedGroups = ref(new Set())
const selectedMethods = ref([])  // 选中的方法名列表

// 调试步骤（组合步骤，用于测试新功能）
const debugSteps = ref([])

const canExecute = computed(() => {
  return selectedChannel.value && selectedDrama.value && selectedMethods.value.length > 0
})

// 加入流程对话框状态
const promoteDialog = ref({
  visible: false,
  step: null,
  stepName: '',
  flowType: 'standard',
  afterStepId: 0,
  loading: false
})

// 当前选中渠道的 flow_type
const currentFlowType = computed(() => {
  if (!selectedChannel.value) return 'standard'
  const ch = channels.value.find(c => c.id === selectedChannel.value)
  return ch?.flow_type || 'standard'
})

// 对话框中的插入位置（从 API 数据获取）
const promoteDialogFlowSteps = computed(() => {
  if (!flowSteps.value.length) return []
  return flowSteps.value.map(s => ({ id: s.id, name: s.name }))
})

// 检查组是否完全选中
const isGroupFullySelected = (step) => {
  const validSubs = (step.sub_steps || []).filter(s => s.method && s.method !== '组合')
  return validSubs.length > 0 && validSubs.every(s => selectedMethods.value.includes(s.method))
}

// 检查组是否部分选中
const isGroupPartiallySelected = (step) => {
  const validSubs = (step.sub_steps || []).filter(s => s.method && s.method !== '组合')
  if (!validSubs.length) return false
  const selected = validSubs.some(s => selectedMethods.value.includes(s.method))
  return selected && !isGroupFullySelected(step)
}

// 切换组的全选/取消
const toggleGroupSelection = (step, val) => {
  const validSubs = (step.sub_steps || []).filter(s => s.method && s.method !== '组合')
  if (val) {
    for (const sub of validSubs) {
      if (!selectedMethods.value.includes(sub.method)) {
        selectedMethods.value.push(sub.method)
      }
    }
  } else {
    selectedMethods.value = selectedMethods.value.filter(m => !validSubs.some(s => s.method === m))
  }
}

// 展开/收起
const toggleExpand = (id) => {
  const newSet = new Set(expandedGroups.value)
  if (newSet.has(id)) {
    newSet.delete(id)
  } else {
    newSet.add(id)
  }
  expandedGroups.value = newSet
}

// 判断某个方法是否已存在于任意组的 sub_steps 中
const isInAnyGroup = (method) => {
  if (!method) return true
  return flowSteps.value.some(step =>
    (step.sub_steps || []).some(sub => sub.method === method)
  )
}

const onChannelChange = () => {
  selectedMethods.value = []
  loadFlowSteps()
}

const selectAll = () => {
  const allMethods = []
  for (const step of flowSteps.value) {
    for (const sub of (step.sub_steps || [])) {
      if (sub.method && sub.method !== '组合') {
        allMethods.push(sub.method)
      }
    }
  }
  selectedMethods.value = allMethods
}

const selectNone = () => {
  selectedMethods.value = []
}

const clearLogs = () => {
  executionLogs.value = []
  executionResults.value = []
}

const loadFlowSteps = async () => {
  try {
    // 如果已选渠道则用其 flow_type，否则默认端原生
    const flowType = selectedChannel.value
      ? (channels.value.find(c => c.id === selectedChannel.value)?.flow_type || 'native_app')
      : 'native_app'
    const res = await debugAPI.getFlowSteps(flowType)
    flowSteps.value = res.steps || []
    // 默认全部展开（含调试步骤）
    const allIds = [...(res.steps?.map(s => s.id) || []), ...debugSteps.value.map(s => s.id)]
    expandedGroups.value = new Set(allIds)
  } catch (e) {
    console.error('加载流程步骤失败:', e)
  }
}

const loadData = async () => {
  try {
    const [chData, drData] = await Promise.all([
      debugAPI.getChannels(),
      debugAPI.getDramas()
    ])
    channels.value = chData || []
    dramas.value = drData || []
  } catch (e) {
    console.error('加载数据失败:', e)
    ElMessage.error('加载数据失败: ' + e.message)
  }
}

const openPromoteDialog = (step) => {
  promoteDialog.value = {
    visible: true,
    step: { ...step },
    stepName: step.name.replace(/^测试/, ''),
    flowType: currentFlowType.value,
    afterStepId: 0,
    loading: false
  }
}

const confirmPromote = async () => {
  const d = promoteDialog.value
  if (!d.step || !d.stepName.trim()) {
    ElMessage.warning('请填写步骤名称')
    return
  }

  d.loading = true
  try {
    const res = await debugAPI.promoteStep(
      d.step.method,
      d.stepName.trim(),
      d.step.desc,
      d.flowType,
      d.afterStepId
    )
    ElMessage.success(`已加入 ${d.flowType} 流程，当前共 ${res.total_steps} 个步骤`)
    promoteDialog.value.visible = false
    // 刷新步骤列表
    loadFlowSteps()
  } catch (e) {
    ElMessage.error('加入流程失败: ' + (e.response?.data?.detail || e.message))
  } finally {
    d.loading = false
  }
}

const executeSteps = async () => {
  if (!canExecute.value) {
    ElMessage.warning('请选择渠道、短剧和至少一个步骤')
    return
  }

  executing.value = true
  executionLogs.value = []
  executionResults.value = []

  // 按 sub_steps 中的顺序排序选中的方法，确保执行顺序正确
  const allSubSteps = [
    ...flowSteps.value.flatMap(s => s.sub_steps || []),
    ...debugSteps.value.flatMap(s => s.sub_steps || [])
  ]
  const methodOrder = {}
  allSubSteps.forEach((sub, idx) => { methodOrder[sub.method] = idx })
  const orderedMethods = [...selectedMethods.value].sort((a, b) => {
    return (methodOrder[a] ?? 999) - (methodOrder[b] ?? 999)
  })

  // 解析账户列表
  let accounts = null
  if (accountsInput.value.trim()) {
    accounts = accountsInput.value.split(',').map(s => s.trim()).filter(s => s)
  }

  // 解析抖音号名称列表
  let douyinAccounts = null
  if (douyinAccountsInput.value.trim()) {
    douyinAccounts = douyinAccountsInput.value.split(',').map(s => s.trim()).filter(s => s)
  }

  try {
    const res = await debugAPI.executeSteps(
      selectedChannel.value,
      selectedDrama.value,
      accounts,
      orderedMethods,
      douyinAccounts
    )

    if (res.logs) {
      res.logs.forEach(log => {
        executionLogs.value.push({
          time: log.timestamp || new Date().toLocaleTimeString(),
          level: log.level,
          message: log.message
        })
      })
    }

    if (res.results) {
      executionResults.value = res.results
    }

    const successCount = res.results.filter(r => r.success).length
    const totalCount = res.results.length

    if (successCount === totalCount) {
      ElMessage.success(`执行完成：${successCount}/${totalCount} 个步骤成功`)
    } else {
      ElMessage.warning(`执行完成：${successCount}/${totalCount} 个步骤成功，部分失败`)
    }

  } catch (e) {
    console.error('执行失败:', e)
    ElMessage.error('执行失败: ' + e.message)
  } finally {
    executing.value = false
  }
}

// 监听 visible 变化
watch(visible, (val) => {
  if (val) {
    loadData()
    loadFlowSteps()
  }
})
</script>

<style scoped>
.debug-panel {
  padding: 0 15px;
  height: 100%;
  overflow-y: auto;
}

.section {
  margin-bottom: 20px;
  background: #fff;
  border-radius: 4px;
  padding: 15px;
}

.section-title {
  font-weight: 500;
  font-size: 14px;
  color: #303133;
  margin-bottom: 12px;
  display: flex;
  align-items: center;
  gap: 10px;
}

.form-item {
  margin-bottom: 12px;
}

.form-item:last-child {
  margin-bottom: 0;
}

.form-item label {
  display: block;
  margin-bottom: 5px;
  font-size: 13px;
  color: #606266;
}

/* 分组列表 */
.groups-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.step-group {
  border: 1px solid #e8e8e8;
  border-radius: 6px;
  overflow: hidden;
  transition: all 0.2s;
}

.step-group:hover {
  border-color: #409eff;
}

.group-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 12px;
  background: #fafafa;
  border-bottom: 1px solid #e8e8e8;
}

.group-header.group-expanded {
  background: #ecf5ff;
  border-bottom-color: #409eff;
}

.group-header .el-checkbox {
  flex: 1;
}

.group-name {
  font-size: 13px;
  font-weight: 500;
  color: #303133;
}

.expand-btn {
  flex-shrink: 0;
}

/* 子步骤列表 */
.sub-steps-list {
  padding: 6px 12px 6px 28px;
  background: #fff;
}

.sub-step-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 6px 8px;
  border-radius: 4px;
  transition: all 0.15s;
}

.sub-step-item:hover {
  background: #f6faff;
}

.sub-step-item.selected {
  background: #ecf5ff;
}

.sub-step-item.disabled {
  opacity: 0.5;
}

.sub-step-content {
  display: flex;
  align-items: center;
  gap: 8px;
}

.sub-step-id {
  font-size: 11px;
  color: #909399;
  font-family: Consolas, Monaco, monospace;
  min-width: 28px;
}

.sub-step-name {
  font-size: 13px;
  color: #303133;
}

/* 调试步骤样式 */
.debug-step {
  border: 1px solid #e6a23c;
  border-radius: 6px;
  padding: 8px 12px;
  margin-bottom: 6px;
  background: #fdf6ec;
}

.debug-step.selected {
  background: #fdf0d9;
  border-color: #e6a23c;
}

.debug-id-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 24px;
  height: 20px;
  padding: 0 5px;
  background: #e6a23c;
  color: #fff;
  border-radius: 10px;
  font-size: 11px;
  font-weight: 500;
}

.actions {
  margin-bottom: 20px;
}

.actions .el-button {
  width: 100%;
}

.logs-section {
  max-height: 300px;
  overflow: hidden;
  display: flex;
  flex-direction: column;
}

.logs-section .section-title {
  flex-shrink: 0;
}

.logs-list {
  flex: 1;
  overflow-y: auto;
  font-family: Consolas, Monaco, monospace;
  font-size: 12px;
  background: #1e1e1e;
  color: #d4d4d4;
  padding: 10px;
  border-radius: 4px;
  max-height: 200px;
}

.log-item {
  padding: 2px 0;
}

.log-item.info .log-message {
  color: #d4d4d4;
}

.log-item.success .log-message {
  color: #4ec9b0;
}

.log-item.warning .log-message {
  color: #dcdcaa;
}

.log-item.error .log-message {
  color: #f48771;
}

.log-time {
  color: #858585;
  margin-right: 8px;
}

.results-list {
  font-size: 13px;
}

.result-item {
  padding: 8px 10px;
  border-radius: 4px;
  margin-bottom: 5px;
  display: flex;
  align-items: center;
  gap: 8px;
}

.result-item.success {
  background: #f0f9eb;
  color: #67c23a;
}

.result-item.error {
  background: #fef0f0;
  color: #f56c6c;
}

.result-icon {
  flex-shrink: 0;
}

.result-step {
  font-family: Consolas, Monaco, monospace;
  font-size: 12px;
  flex-shrink: 0;
}

.result-message {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
</style>
