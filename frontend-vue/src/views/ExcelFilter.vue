<script setup>
import { ref, computed } from 'vue'
import { ElMessage } from 'element-plus'

// 开发模式使用相对路径让Vite代理
const API_BASE = import.meta.env.DEV ? '/api' : 'http://127.0.0.1:8003/api'

// 文件数据
const excelFilterFiles = ref([])
const excelFilterColumns = ref([])
const excelFilterConditions = ref([])
const excelFilterResults = ref([])
const excelFilterTotal = ref(0)
const excelFilterLoading = ref(false)
const uploadedFileIds = ref([])

// 处理文件变化
const handleExcelFileChange = async (file, fileList) => {
  excelFilterFiles.value = fileList
  if (fileList.length > 0) {
    const formData = new FormData()
    fileList.forEach(f => {
      formData.append('files', f.raw)
    })
    try {
      const res = await fetch(`${API_BASE}/toolkit/excel-filter/upload`, {
        method: 'POST',
        body: formData
      })
      if (res.ok) {
        const data = await res.json()
        const allColumns = new Set()
        data.files.forEach(f => {
          f.headers.forEach(col => allColumns.add(col))
        })
        excelFilterColumns.value = Array.from(allColumns)
        uploadedFileIds.value = data.files.map(f => ({ id: f.id, name: f.name }))
        ElMessage.success(`已上传 ${data.files.length} 个文件`)
      } else {
        ElMessage.error('文件上传失败')
      }
    } catch (e) {
      console.error('上传文件失败:', e)
      ElMessage.error('上传文件失败')
    }
  } else {
    excelFilterColumns.value = []
    uploadedFileIds.value = []
  }
}

// 移除文件
const removeExcelFile = (file) => {
  const index = excelFilterFiles.value.indexOf(file)
  if (index > -1) {
    excelFilterFiles.value.splice(index, 1)
    if (excelFilterFiles.value.length > 0) {
      handleExcelFileChange(null, excelFilterFiles.value)
    } else {
      excelFilterColumns.value = []
      uploadedFileIds.value = []
    }
  }
}

// 添加条件
const addFilterCondition = () => {
  excelFilterColumns.value.length > 0 && excelFilterConditions.value.push({
    column: '',
    operator: 'contains',
    value: ''
  })
}

// 移除条件
const removeFilterCondition = (index) => {
  excelFilterConditions.value.splice(index, 1)
}

// 执行筛选
const executeExcelFilter = async () => {
  if (excelFilterFiles.value.length === 0 || excelFilterConditions.value.length === 0) {
    ElMessage.warning('请选择文件并添加筛选条件')
    return
  }
  for (let i = 0; i < excelFilterConditions.value.length; i++) {
    const cond = excelFilterConditions.value[i]
    if (!cond.column || cond.value === '') {
      ElMessage.warning(`条件${i + 1} 的列或值不能为空`)
      return
    }
  }
  excelFilterLoading.value = true
  excelFilterResults.value = []
  excelFilterTotal.value = 0
  try {
    const res = await fetch(`${API_BASE}/toolkit/excel-filter/execute`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        files: uploadedFileIds.value,
        conditions: excelFilterConditions.value,
        match_all: true
      })
    })
    if (res.ok) {
      const data = await res.json()
      excelFilterResults.value = data.results || []
      excelFilterTotal.value = data.total_matches || 0
      ElMessage.success(`筛选完成，共 ${data.total_matches} 条结果`)
    } else {
      const err = await res.json()
      ElMessage.error('筛选失败: ' + (err.detail || '未知错误'))
    }
  } catch (e) {
    console.error('筛选失败:', e)
    ElMessage.error('筛选执行失败')
  } finally {
    excelFilterLoading.value = false
  }
}

// 结果列
const excelFilterResultColumns = computed(() => {
  if (excelFilterResults.value.length === 0) return []
  const cols = new Set()
  excelFilterResults.value.forEach(row => {
    Object.keys(row).forEach(key => {
      if (key !== '_source_file') cols.add(key)
    })
  })
  return Array.from(cols)
})

// 操作符选项
const operatorOptions = [
  { label: '等于', value: 'eq' },
  { label: '不等于', value: 'ne' },
  { label: '大于', value: 'gt' },
  { label: '大于等于', value: 'gte' },
  { label: '小于', value: 'lt' },
  { label: '小于等于', value: 'lte' },
  { label: '包含', value: 'contains' },
  { label: '不包含', value: 'not_contains' },
  { label: '开头是', value: 'starts_with' },
  { label: '结尾是', value: 'ends_with' }
]
</script>

<template>
  <div style="padding: 20px; height: 100%; display: flex; flex-direction: column;">
    <el-card style="flex: 1; display: flex; flex-direction: column; overflow: hidden;">
      <template #header>
        <span>Excel 多文件批量筛选工具</span>
      </template>

      <div style="flex: 1; display: flex; flex-direction: column; gap: 15px; overflow: auto;">

        <!-- 文件上传区域 -->
        <el-card shadow="hover" style="flex-shrink: 0;">
          <template #header>📁 文件选择</template>
          <div style="display: flex; flex-direction: column; gap: 10px;">
            <el-upload
              ref="excelFilterUpload"
              :auto-upload="false"
              :multiple="true"
              :limit="100"
              accept=".xlsx,.xls"
              :on-change="handleExcelFileChange"
              :file-list="excelFilterFiles"
              drag
            >
              <el-icon class="el-icon--upload"><UploadFilled /></el-icon>
              <div class="el-upload__text">拖拽文件到此处，或 <em>点击选择文件</em></div>
            </el-upload>

            <!-- 已选文件列表 -->
            <div v-if="excelFilterFiles.length > 0" style="display: flex; flex-wrap: wrap; gap: 8px;">
              <el-tag v-for="file in excelFilterFiles" :key="file.name" closable @close="removeExcelFile(file)">
                {{ file.name }}
              </el-tag>
            </div>
            <div v-else style="color: #909399; text-align: center; padding: 10px;">
              暂未选择文件
            </div>
          </div>
        </el-card>

        <!-- 筛选条件配置 -->
        <el-card shadow="hover" style="flex-shrink: 0;">
          <template #header>🔍 筛选条件（所有文件统一条件，AND 匹配）</template>
          <div style="display: flex; flex-direction: column; gap: 10px;">
            <div v-for="(cond, index) in excelFilterConditions" :key="index" style="display: flex; gap: 10px; align-items: center;">
              <span style="width: 30px; color: #909399;">条件{{ index + 1 }}</span>

              <!-- 列选择 -->
              <el-select v-model="cond.column" placeholder="选择列" style="width: 150px;" filterable allow-create>
                <el-option v-for="col in excelFilterColumns" :key="col" :label="col" :value="col" />
              </el-select>

              <!-- 操作符选择 -->
              <el-select v-model="cond.operator" placeholder="操作符" style="width: 120px;">
                <el-option v-for="opt in operatorOptions" :key="opt.value" :label="opt.label" :value="opt.value" />
              </el-select>

              <!-- 值输入 -->
              <el-input v-model="cond.value" placeholder="输入值" style="flex: 1;" />

              <!-- 删除按钮 -->
              <el-button type="danger" :icon="Delete" circle @click="removeFilterCondition(index)" />
            </div>

            <!-- 添加条件按钮 -->
            <el-button type="primary" plain @click="addFilterCondition" :disabled="excelFilterFiles.length === 0">
              + 添加筛选条件
            </el-button>

            <div v-if="excelFilterFiles.length > 0 && excelFilterColumns.length > 0 && excelFilterConditions.length === 0" style="color: #E6A23C;">
              ⚠ 请添加至少一个筛选条件
            </div>
          </div>
        </el-card>

        <!-- 执行按钮 -->
        <div style="flex-shrink: 0; text-align: center;">
          <el-button type="primary" size="large" @click="executeExcelFilter" :loading="excelFilterLoading" :disabled="excelFilterFiles.length === 0 || excelFilterConditions.length === 0">
            执行筛选
          </el-button>
        </div>

        <!-- 筛选结果 -->
        <el-card v-if="excelFilterResults.length > 0 || excelFilterTotal > 0" shadow="hover" style="flex-shrink: 0;">
          <template #header>
            📊 筛选结果（共 {{ excelFilterTotal }} 条，来源 {{ excelFilterFiles.length }} 个文件）
          </template>
          <el-table :data="excelFilterResults" stripe style="width: 100%;" max-height="400">
            <el-table-column prop="_source_file" label="来源文件" width="150" fixed />
            <el-table-column v-for="col in excelFilterResultColumns" :key="col" :prop="col" :label="col" min-width="120" show-overflow-tooltip />
          </el-table>
        </el-card>

      </div>
    </el-card>
  </div>
</template>
