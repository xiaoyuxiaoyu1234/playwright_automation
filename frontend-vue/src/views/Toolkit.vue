<script setup>
import { ref, onMounted } from 'vue'
import { toolkitAPI } from '../api'
import { ElMessage } from 'element-plus'

const loading = ref(false)
const tools = ref([])
const showDialog = ref(false)
const selectedTool = ref(null)
const toolParams = ref('')
const toolResult = ref('')
const executing = ref(false)

const loadTools = async () => {
  loading.value = true
  try {
    const data = await toolkitAPI.getTools()
    tools.value = data.tools || []
  } catch (e) {
    ElMessage.error('加载工具列表失败')
  } finally {
    loading.value = false
  }
}

const openTool = (tool) => {
  selectedTool.value = tool
  toolParams.value = ''
  toolResult.value = ''
  showDialog.value = true
}

const executeTool = async () => {
  if (!selectedTool.value) return
  executing.value = true
  toolResult.value = ''
  try {
    let params = {}
    if (toolParams.value) {
      try {
        params = JSON.parse(toolParams.value)
      } catch {
        ElMessage.error('参数格式错误，请输入有效JSON')
        executing.value = false
        return
      }
    }
    const data = await toolkitAPI.executeTool(selectedTool.value.name, params)
    toolResult.value = JSON.stringify(data, null, 2)
    ElMessage.success('执行成功')
  } catch (e) {
    toolResult.value = 'Error: ' + (e.response?.data?.detail || e.message)
    ElMessage.error('执行失败')
  } finally {
    executing.value = false
  }
}

onMounted(() => {
  loadTools()
})
</script>

<template>
  <div>
    <el-card>
      <template #header>
        <div style="display: flex; justify-content: space-between; align-items: center;">
          <span>数据处理工具</span>
          <el-button type="primary" @click="loadTools" :loading="loading">刷新</el-button>
        </div>
      </template>

      <el-row :gutter="15">
        <el-col :span="6" v-for="(tool, idx) in tools" :key="tool?.name || idx">
          <el-card
            shadow="hover"
            style="cursor: pointer; margin-bottom: 15px;"
            @click="openTool(tool)"
          >
            <div style="text-align: center; padding: 10px;">
              <el-icon size="40" color="#409EFF"><Document /></el-icon>
              <div style="margin-top: 10px; font-weight: 500;">{{ tool?.name }}</div>
              <div style="margin-top: 5px; color: #909399; font-size: 12px;">{{ tool?.description }}</div>
            </div>
          </el-card>
        </el-col>
      </el-row>
    </el-card>

    <!-- 工具执行弹窗 -->
    <el-dialog
      v-model="showDialog"
      :title="selectedTool?.name + ' - 执行'"
      width="600px"
    >
      <el-form label-width="100px">
        <el-form-item label="工具名称">
          <el-input v-model="selectedTool.name" disabled />
        </el-form-item>
        <el-form-item label="参数">
          <el-input
            v-model="toolParams"
            type="textarea"
            :rows="5"
            placeholder='{"key": "value"}'
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showDialog = false">取消</el-button>
        <el-button type="primary" @click="executeTool" :loading="executing">执行</el-button>
      </template>
    </el-dialog>

    <!-- 执行结果 -->
    <el-card v-if="toolResult" style="margin-top: 20px;">
      <template #header>执行结果</template>
      <pre style="background: #1e1e1e; color: #d4d4d4; padding: 15px; border-radius: 4px; overflow: auto; max-height: 400px;">{{ toolResult }}</pre>
    </el-card>
  </div>
</template>