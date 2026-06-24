<template>
  <div class="scheduler-container">
    <div class="header">
      <h2>定时任务管理</h2>
      <div class="header-actions">
        <el-button type="primary" @click="showCreateDialog = true">
          创建定时任务
        </el-button>
      </div>
    </div>

    <!-- 统计卡片 -->
    <div class="stats-cards">
      <el-card class="stat-card">
        <div class="stat-value">{{ tasks.length }}</div>
        <div class="stat-label">总任务数</div>
      </el-card>
      <el-card class="stat-card">
        <div class="stat-value">{{ enabledCount }}</div>
        <div class="stat-label">已启用</div>
      </el-card>
      <el-card class="stat-card">
        <div class="stat-value">{{ todayRunCount }}</div>
        <div class="stat-label">今日已执行</div>
      </el-card>
    </div>

    <!-- 任务列表 -->
    <el-table :data="tasks" stripe style="width: 100%">
      <el-table-column prop="name" label="任务名称" width="150" />
      <el-table-column prop="schedule_type" label="执行类型" width="100">
        <template #default="{ row }">
          <el-tag v-if="row.schedule_type === 'daily'" type="success">每日</el-tag>
          <el-tag v-else-if="row.schedule_type === 'weekly'" type="warning">每周</el-tag>
          <el-tag v-else-if="row.schedule_type === 'once'" type="info">一次性</el-tag>
          <el-tag v-else type="info">{{ row.schedule_type }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="execute_time" label="执行时间" width="100">
        <template #default="{ row }">
          <span v-if="row.execute_time">{{ row.execute_time }}</span>
          <span v-else-if="row.schedule_type === 'once' && row.execute_at">{{ row.execute_at.slice(11, 16) }}</span>
          <span v-else>-</span>
        </template>
      </el-table-column>
      <el-table-column label="关联短剧" min-width="150">
        <template #default="{ row }">
          <span v-if="row.drama_names && row.drama_names.length">
            {{ row.drama_names.join(', ') }}
          </span>
          <span v-else class="text-muted">未配置</span>
        </template>
      </el-table-column>
      <el-table-column prop="status" label="状态" width="80">
        <template #default="{ row }">
          <el-tag v-if="row.status === 'running'" type="warning">执行中</el-tag>
          <el-tag v-else-if="row.enabled" type="success">启用</el-tag>
          <el-tag v-else type="info">禁用</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="next_run_at" label="下次执行" width="150">
        <template #default="{ row }">
          {{ formatTime(row.next_run_at) }}
        </template>
      </el-table-column>
      <el-table-column label="统计" width="120">
        <template #default="{ row }">
          <span class="text-small">
            成功: {{ row.success_runs }} / 失败: {{ row.failed_runs }}
          </span>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="200" fixed="right">
        <template #default="{ row }">
          <el-button size="small" link type="primary" @click="runNow(row)">立即执行</el-button>
          <el-button v-if="row.enabled" size="small" link type="warning" @click="pauseTask(row)">暂停</el-button>
          <el-button v-else size="small" link type="success" @click="resumeTask(row)">恢复</el-button>
          <el-button size="small" link type="danger" @click="deleteTask(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <!-- 创建/编辑对话框 -->
    <el-dialog v-model="showCreateDialog" :title="editingTask ? '编辑定时任务' : '创建定时任务'" width="600px">
      <el-form :model="form" label-width="100px">
        <el-form-item label="任务名称" required>
          <el-input v-model="form.name" placeholder="例如：每日执行短剧" />
        </el-form-item>

        <el-form-item label="执行类型" required>
          <el-radio-group v-model="form.schedule_type">
            <el-radio value="daily">每日执行</el-radio>
            <el-radio value="weekly">每周执行</el-radio>
            <el-radio value="once">一次性</el-radio>
          </el-radio-group>
        </el-form-item>

        <el-form-item v-if="form.schedule_type === 'weekly'" label="执行星期">
          <el-checkbox-group v-model="selectedWeekdays">
            <el-checkbox :value="0">周日</el-checkbox>
            <el-checkbox :value="1">周一</el-checkbox>
            <el-checkbox :value="2">周二</el-checkbox>
            <el-checkbox :value="3">周三</el-checkbox>
            <el-checkbox :value="4">周四</el-checkbox>
            <el-checkbox :value="5">周五</el-checkbox>
            <el-checkbox :value="6">周六</el-checkbox>
          </el-checkbox-group>
        </el-form-item>

        <el-form-item v-if="form.schedule_type === 'once'" label="执行时间">
          <el-date-picker v-model="form.execute_at" type="datetime" placeholder="选择执行时间" />
        </el-form-item>

        <el-form-item v-else label="执行时间">
          <el-time-picker v-model="form.execute_time" format="HH:mm" value-format="HH:mm" placeholder="选择时间" />
        </el-form-item>

        <el-form-item label="关联短剧">
          <el-select v-model="form.drama_names" multiple placeholder="选择短剧" style="width: 100%">
            <el-option v-for="drama in availableDramas" :key="drama.id" :label="drama.name" :value="drama.name" />
          </el-select>
        </el-form-item>

        <el-form-item label="描述">
          <el-input v-model="form.description" type="textarea" :rows="2" placeholder="任务描述（可选）" />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="showCreateDialog = false">取消</el-button>
        <el-button type="primary" @click="submitForm">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { schedulerAPI } from '../api'
import { configAPI } from '../api'

const tasks = ref([])
const showCreateDialog = ref(false)
const editingTask = ref(null)
const availableDramas = ref([])

const form = ref({
  name: '',
  schedule_type: 'daily',
  execute_time: '09:00',
  execute_at: null,
  drama_names: [],
  description: ''
})

const selectedWeekdays = ref([0, 1, 2, 3, 4, 5, 6])

const enabledCount = computed(() => tasks.value.filter(t => t.enabled).length)
const todayRunCount = computed(() => {
  const today = new Date().toDateString()
  return tasks.value.filter(t => {
    if (!t.last_run_at) return false
    return new Date(t.last_run_at).toDateString() === today
  }).length
})

const formatTime = (timeStr) => {
  if (!timeStr) return '-'
  const date = new Date(timeStr)
  return date.toLocaleString('zh-CN', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' })
}

const loadTasks = async () => {
  try {
    tasks.value = await schedulerAPI.getTasks()
  } catch (error) {
    ElMessage.error('加载任务失败')
  }
}

const loadDramas = async () => {
  try {
    const dramas = await configAPI.getDramas()
    availableDramas.value = dramas.filter(d => d.is_active !== false)
  } catch (error) {
    console.error('加载短剧失败', error)
  }
}

const submitForm = async () => {
  if (!form.value.name) {
    ElMessage.warning('请输入任务名称')
    return
  }

  try {
    // 处理 execute_at 时间（el-date-picker 返回的是本地时间，需要手动转 ISO 格式）
    let executeAt = null
    if (form.value.execute_at) {
      const date = new Date(form.value.execute_at)
      executeAt = date.getFullYear() + '-' +
        String(date.getMonth() + 1).padStart(2, '0') + '-' +
        String(date.getDate()).padStart(2, '0') + 'T' +
        String(date.getHours()).padStart(2, '0') + ':' +
        String(date.getMinutes()).padStart(2, '0') + ':' +
        String(date.getSeconds()).padStart(2, '0')
    }

    const data = {
      name: form.value.name,
      schedule_type: form.value.schedule_type,
      execute_time: form.value.execute_time,
      description: form.value.description,
      drama_names: form.value.drama_names,
      weekly_days: selectedWeekdays.value.join(','),
      execute_at: executeAt
    }

    if (editingTask.value) {
      await schedulerAPI.updateTask(editingTask.value.id, data)
      ElMessage.success('更新成功')
    } else {
      await schedulerAPI.createTask(data)
      ElMessage.success('创建成功')
    }

    showCreateDialog.value = false
    resetForm()
    loadTasks()
  } catch (error) {
    ElMessage.error(editingTask.value ? '更新失败' : '创建失败')
  }
}

const resetForm = () => {
  form.value = {
    name: '',
    schedule_type: 'daily',
    execute_time: '09:00',
    execute_at: null,
    drama_names: [],
    description: ''
  }
  selectedWeekdays.value = [0, 1, 2, 3, 4, 5, 6]
  editingTask.value = null
}

const runNow = async (task) => {
  try {
    await ElMessageBox.confirm(`确定立即执行任务「${task.name}」？`, '确认', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    })
    await schedulerAPI.runTask(task.id)
    ElMessage.success('任务已触发执行')
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('执行失败')
    }
  }
}

const pauseTask = async (task) => {
  try {
    await schedulerAPI.pauseTask(task.id)
    ElMessage.success('任务已暂停')
    loadTasks()
  } catch (error) {
    ElMessage.error('操作失败')
  }
}

const resumeTask = async (task) => {
  try {
    await schedulerAPI.resumeTask(task.id)
    ElMessage.success('任务已恢复')
    loadTasks()
  } catch (error) {
    ElMessage.error('操作失败')
  }
}

const deleteTask = async (task) => {
  try {
    await ElMessageBox.confirm(`确定删除任务「${task.name}」？`, '确认删除', {
      confirmButtonText: '删除',
      cancelButtonText: '取消',
      type: 'warning'
    })
    await schedulerAPI.deleteTask(task.id)
    ElMessage.success('删除成功')
    loadTasks()
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('删除失败')
    }
  }
}

onMounted(() => {
  loadTasks()
  loadDramas()
})
</script>

<style scoped>
.scheduler-container {
  padding: 20px;
}

.header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}

.header h2 {
  margin: 0;
}

.stats-cards {
  display: flex;
  gap: 20px;
  margin-bottom: 20px;
}

.stat-card {
  flex: 1;
  text-align: center;
}

.stat-value {
  font-size: 32px;
  font-weight: bold;
  color: #409eff;
}

.stat-label {
  color: #909399;
  margin-top: 5px;
}

.text-muted {
  color: #909399;
}

.text-small {
  font-size: 12px;
  color: #909399;
}
</style>
