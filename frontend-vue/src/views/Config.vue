<script setup>
import { ref, onMounted, nextTick } from 'vue'
import { configAPI, douyinAPI } from '../api'
import { ElMessage, ElMessageBox } from 'element-plus'
import Sortable from 'sortablejs'

const loading = ref(false)
const channels = ref([])
const dramas = ref([])
const activeCollapse = ref(['channels', 'dramas', 'douyin'])

// 渠道相关
const showChannelDialog = ref(false)
const channelForm = ref({ id: '', name: '', flow_type: 'native_app', mode: 'add' })
const selectedChannel = ref(null)
const selectedChannelAccounts = ref([])
const accountsLoading = ref(false)

// 账户相关
const showAccountDialog = ref(false)
const showBatchImportDialog = ref(false)
const accountForm = ref({ account_id: '', account_name: '', db_id: null })
const batchImportText = ref('')
const parsedAccounts = ref([])

// 短剧相关
const showDramaDialog = ref(false)
const showDramaDetailDialog = ref(false)
const dramaForm = ref({ id: '', name: '', links: {}, douyin_accounts: [] })
const selectedDrama = ref(null)
const channelLinks = ref({})
const douyinAccountsInput = ref([])

// 抖音号全局管理
const douyinAccounts = ref([])
const showDouyinDialog = ref(false)
const douyinNewName = ref('')
const douyinEditIndex = ref(-1)

const loadDouyinAccounts = async () => {
  try {
    const res = await douyinAPI.getAccounts()
    douyinAccounts.value = res.accounts || []
  } catch (e) {
    console.error('Load douyin accounts error:', e)
  }
}

const openAddDouyin = () => {
  douyinNewName.value = ''
  douyinEditIndex.value = -1
  showDouyinDialog.value = true
}

const saveDouyinAccount = async () => {
  const name = douyinNewName.value.trim()
  if (!name) {
    ElMessage.warning('请输入抖音号名称')
    return
  }
  if (douyinEditIndex.value >= 0) {
    douyinAccounts.value[douyinEditIndex.value] = name
  } else {
    if (douyinAccounts.value.includes(name)) {
      ElMessage.warning('抖音号已存在')
      return
    }
    douyinAccounts.value.push(name)
  }
  try {
    await douyinAPI.saveAccounts(douyinAccounts.value)
    ElMessage.success('保存成功')
    showDouyinDialog.value = false
  } catch (e) {
    ElMessage.error('保存失败')
  }
}

const editDouyinAccount = (index) => {
  douyinNewName.value = douyinAccounts.value[index]
  douyinEditIndex.value = index
  showDouyinDialog.value = true
}

const deleteDouyinAccount = async (index) => {
  try {
    await ElMessageBox.confirm('确定要删除这个抖音号吗？', '提示', { type: 'warning' })
    douyinAccounts.value.splice(index, 1)
    await douyinAPI.saveAccounts(douyinAccounts.value)
    ElMessage.success('删除成功')
  } catch (e) {
    if (e !== 'cancel') ElMessage.error('删除失败')
  }
}

const flowTypeOptions = [
  { value: 'standard', label: '常规流程' },
  { value: 'native_app', label: '端原生' }
]

// 加载数据
const loadData = async () => {
  loading.value = true
  try {
    console.log('Loading config data...')
    const [chData, drData] = await Promise.all([
      configAPI.getChannels(),
      configAPI.getDramas()
    ])
    console.log('Channels:', chData)
    console.log('Dramas:', drData)
    channels.value = Array.isArray(chData) ? chData : []
    dramas.value = Array.isArray(drData) ? drData : []
  } catch (e) {
    console.error('Load config error:', e)
    ElMessage.error('加载数据失败: ' + (e.message || ''))
  } finally {
    loading.value = false
  }
  await initChannelSortable()
}

// 账户相关API
const accountAPI = {
  getAccounts: (channelId) => configAPI.getChannelAccounts(channelId),
  addAccount: (channelId, data) => configAPI.addAccount(channelId, data),
  deleteAccount: (channelId, dbId) => configAPI.deleteAccount(channelId, dbId),
  batchImport: (channelId, accounts) => configAPI.batchImportAccounts(channelId, accounts),
  clearAccounts: (channelId) => configAPI.clearAccounts(channelId)
}

// 渠道操作
const saveChannel = async () => {
  try {
    if (channelForm.value.mode === 'edit') {
      await configAPI.updateChannel(channelForm.value.id, {
        name: channelForm.value.name,
        flow_type: channelForm.value.flow_type
      })
    } else {
      await configAPI.saveChannel(channelForm.value)
    }
    ElMessage.success('保存成功')
    showChannelDialog.value = false
    loadData()
  } catch (e) {
    ElMessage.error('保存失败: ' + (e.response?.data?.detail || e.message))
  }
}

const deleteChannel = async (id) => {
  try {
    await ElMessageBox.confirm('确定要删除这个渠道吗？', '提示', {
      type: 'warning'
    })
    const res = await configAPI.deleteChannel(id)
    if (res.affected_dramas && res.affected_dramas.length > 0) {
      ElMessage.success(`删除成功，已从 ${res.affected_dramas.length} 个短剧中移除该渠道链接`)
    } else {
      ElMessage.success('删除成功')
    }
    loadData()
  } catch (e) {
    if (e !== 'cancel') {
      ElMessage.error('删除失败')
    }
  }
}

let sortableInstance = null

const initChannelSortable = async () => {
  await nextTick()
  const el = document.querySelector('.channel-table tbody')
  if (!el) return
  if (sortableInstance) sortableInstance.destroy()

  sortableInstance = new Sortable(el, {
    handle: '.drag-handle',
    animation: 200,
    onEnd: async (evt) => {
      if (evt.oldIndex === evt.newIndex) return
      // 同步更新 Vue 响应式数组
      const arr = [...channels.value]
      const [moved] = arr.splice(evt.oldIndex, 1)
      arr.splice(evt.newIndex, 0, moved)
      channels.value = arr
      // 调用 API 保存新顺序
      const orderedIds = channels.value.map(ch => ch.id)
      try {
        await configAPI.reorderChannels(orderedIds)
        ElMessage.success('排序已保存')
      } catch (e) {
        ElMessage.error('排序保存失败')
        loadData()
      }
    }
  })
}

const editChannel = (channel) => {
  channelForm.value = { ...channel, mode: 'edit' }
  showChannelDialog.value = true
}

const openAddChannel = () => {
  channelForm.value = { id: '', name: '', flow_type: 'native_app', mode: 'add' }
  showChannelDialog.value = true
}

// 账户管理
const manageChannelAccounts = async (channel) => {
  selectedChannel.value = channel
  accountsLoading.value = true
  try {
    const accounts = await accountAPI.getAccounts(channel.id)
    selectedChannelAccounts.value = accounts || []
  } catch (e) {
    console.error('Load accounts error:', e)
    ElMessage.error('加载账户失败')
  } finally {
    accountsLoading.value = false
  }
}

const closeAccountPanel = () => {
  selectedChannel.value = null
  selectedChannelAccounts.value = []
}

const addAccount = async () => {
  if (!accountForm.value.account_id.trim()) {
    ElMessage.warning('请输入账户ID')
    return
  }
  try {
    await accountAPI.addAccount(selectedChannel.value.id, {
      account_id: accountForm.value.account_id.trim(),
      account_name: accountForm.value.account_name.trim()
    })
    ElMessage.success('添加成功')
    showAccountDialog.value = false
    accountForm.value = { account_id: '', account_name: '', db_id: null }
    manageChannelAccounts(selectedChannel.value)
  } catch (e) {
    ElMessage.error('添加失败')
  }
}

const deleteAccount = async (account) => {
  try {
    await ElMessageBox.confirm('确定要删除这个账户吗？', '提示', { type: 'warning' })
    await accountAPI.deleteAccount(selectedChannel.value.id, account.id)
    ElMessage.success('删除成功')
    manageChannelAccounts(selectedChannel.value)
  } catch (e) {
    if (e !== 'cancel') {
      ElMessage.error('删除失败')
    }
  }
}

const clearAllAccounts = async () => {
  if (!selectedChannel.value?.id) {
    ElMessage.error('未选择渠道')
    return
  }
  try {
    await ElMessageBox.confirm('确定要清空所有账户吗？', '提示', { type: 'warning' })
    console.log('Clearing accounts for channel:', selectedChannel.value.id)
    await accountAPI.clearAccounts(selectedChannel.value.id)
    ElMessage.success('已清空')
    manageChannelAccounts(selectedChannel.value)
  } catch (e) {
    console.error('Clear accounts error:', e)
    if (e !== 'cancel') {
      ElMessage.error('操作失败: ' + (e.message || e))
    }
  }
}

const openBatchImport = () => {
  batchImportText.value = ''
  parsedAccounts.value = []
  showBatchImportDialog.value = true
}

const parseBatchImport = () => {
  const lines = batchImportText.value.split('\n').filter(l => l.trim())
  const parsed = []
  for (const line of lines) {
    // 支持空格、逗号、制表符分隔
    const parts = line.split(/[,\t]+/).map(p => p.trim()).filter(p => p)
    if (parts.length > 0) {
      parsed.push({
        account_id: parts[0],
        account_name: parts.length > 1 ? parts.slice(1).join(' ') : ''
      })
    }
  }
  parsedAccounts.value = parsed
}

const saveBatchImport = async () => {
  if (parsedAccounts.value.length === 0) {
    ElMessage.warning('请输入有效的账户列表')
    return
  }
  try {
    await accountAPI.batchImport(selectedChannel.value.id, parsedAccounts.value)
    ElMessage.success(`成功导入 ${parsedAccounts.value.length} 个账户`)
    showBatchImportDialog.value = false
    batchImportText.value = ''
    parsedAccounts.value = []
    manageChannelAccounts(selectedChannel.value)
  } catch (e) {
    ElMessage.error('导入失败')
  }
}

const openAddAccount = () => {
  accountForm.value = { account_id: '', account_name: '', db_id: null }
  showAccountDialog.value = true
}

// 短剧操作
const saveDrama = async () => {
  try {
    const data = {
      name: dramaForm.value.name,
      links: {},
      douyin_accounts: Array.isArray(douyinAccountsInput.value) ? douyinAccountsInput.value : []
    }

    // 处理链接（以渠道 ID 为 key）
    for (const [id, value] of Object.entries(channelLinks.value)) {
      if (value) {
        data.links[id] = value
      }
    }

    if (dramaForm.value.id) {
      await configAPI.updateDrama(dramaForm.value.id, data)
    } else {
      await configAPI.saveDrama(data)
    }
    ElMessage.success('保存成功')
    showDramaDialog.value = false
    loadData()
  } catch (e) {
    ElMessage.error('保存失败: ' + (e.response?.data?.detail || e.message))
  }
}

const deleteDrama = async (id) => {
  try {
    await ElMessageBox.confirm('确定要删除这个短剧吗？', '提示', { type: 'warning' })
    await configAPI.deleteDrama(id)
    ElMessage.success('删除成功')
    loadData()
  } catch (e) {
    if (e !== 'cancel') {
      ElMessage.error('删除失败')
    }
  }
}

const editDrama = async (drama) => {
  dramaForm.value = { ...drama, mode: 'edit' }
  // 初始化渠道链接，key 为渠道 ID（ID 不会变更）
  const links = {}
  for (const ch of channels.value) {
    links[ch.id] = (drama.links || {})[ch.id] || ''
  }
  channelLinks.value = links
  douyinAccountsInput.value = drama.douyin_accounts || []
  if (!douyinAccounts.value.length) await loadDouyinAccounts()
  showDramaDialog.value = true
}

const openAddDrama = async () => {
  dramaForm.value = { id: '', name: '', links: {}, douyin_accounts: [], mode: 'add' }
  // 初始化所有渠道的链接输入框，key 为渠道 ID
  const links = {}
  for (const ch of channels.value) {
    links[ch.id] = ''
  }
  channelLinks.value = links
  douyinAccountsInput.value = []
  if (!douyinAccounts.value.length) await loadDouyinAccounts()
  showDramaDialog.value = true
}

const viewDramaDetail = (drama) => {
  selectedDrama.value = drama
  showDramaDetailDialog.value = true
}

onMounted(() => {
  loadData()
  loadDouyinAccounts()
})
</script>

<template>
  <div v-loading="loading">
    <el-row :gutter="20">
      <!-- 左侧：渠道和短剧列表 -->
      <el-col :span="selectedChannel ? 12 : 24">
        <el-collapse v-model="activeCollapse">
          <!-- 渠道管理 -->
          <el-collapse-item title="渠道管理 & 账户配置" name="channels">
            <div style="margin-bottom: 15px;">
              <el-button type="primary" @click="openAddChannel">添加渠道</el-button>
            </div>
            <el-table :data="channels" stripe v-loading="loading" row-key="id" class="channel-table">
              <el-table-column width="36" class-name="drag-handle-col">
                <template #default>
                  <span class="drag-handle" style="cursor: grab; color: #bbb; font-size: 16px; user-select: none;">⠿</span>
                </template>
              </el-table-column>
              <el-table-column label="ID" width="150">
                <template #default="{ row }">
                  {{ row?.id || '-' }}
                </template>
              </el-table-column>
              <el-table-column label="名称">
                <template #default="{ row }">
                  {{ row?.name || '-' }}
                </template>
              </el-table-column>
              <el-table-column label="流程类型" width="100">
                <template #default="{ row }">
                  {{ row?.flow_type === 'native_app' ? '端原生' : '常规流程' }}
                </template>
              </el-table-column>
              <el-table-column label="账户数" width="70" align="center">
                <template #default="{ row }">
                  {{ row?.account_count || 0 }}
                </template>
              </el-table-column>
              <el-table-column label="操作" width="200">
                <template #default="{ row }">
                  <el-button size="small" type="primary" @click="manageChannelAccounts(row)">账户</el-button>
                  <el-button size="small" @click="editChannel(row)">编辑</el-button>
                  <el-button size="small" type="danger" @click="deleteChannel(row.id)">删除</el-button>
                </template>
              </el-table-column>
            </el-table>
          </el-collapse-item>

          <!-- 短剧管理 -->
          <el-collapse-item title="短剧管理" name="dramas">
            <div style="margin-bottom: 15px;">
              <el-button type="primary" @click="openAddDrama">添加短剧</el-button>
            </div>
            <el-table :data="dramas" stripe v-loading="loading">
              <el-table-column label="ID" width="60">
                <template #default="{ row }">
                  {{ row?.id || '-' }}
                </template>
              </el-table-column>
              <el-table-column label="标题" show-overflow-tooltip>
                <template #default="{ row }">
                  {{ row?.name || '-' }}
                </template>
              </el-table-column>
              <el-table-column label="链接数" width="70" align="center">
                <template #default="{ row }">
                  {{ row?.links ? Object.keys(row.links).length : 0 }}
                </template>
              </el-table-column>
              <el-table-column label="操作" width="150">
                <template #default="{ row }">
                  <el-button size="small" @click="viewDramaDetail(row)">详情</el-button>
                  <el-button size="small" @click="editDrama(row)">编辑</el-button>
                  <el-button size="small" type="danger" @click="deleteDrama(row.id)">删除</el-button>
                </template>
              </el-table-column>
            </el-table>
          </el-collapse-item>
          <!-- 抖音号管理 -->
          <el-collapse-item title="抖音号管理" name="douyin">
            <div style="margin-bottom: 15px;">
              <el-button type="primary" @click="openAddDouyin">添加抖音号</el-button>
            </div>
            <div v-if="douyinAccounts.length > 0" style="display: flex; flex-wrap: wrap; gap: 8px;">
              <el-tag
                v-for="(acc, idx) in douyinAccounts"
                :key="acc"
                closable
                type="warning"
                size="large"
                effect="plain"
                @close="deleteDouyinAccount(idx)"
                style="cursor: pointer;"
                @click="editDouyinAccount(idx)"
              >
                {{ acc }}
              </el-tag>
            </div>
            <div v-else style="color: #909399; font-size: 13px; padding: 10px 0;">暂无抖音号，点击添加</div>
          </el-collapse-item>
        </el-collapse>
      </el-col>

      <!-- 右侧：账户管理面板 -->
      <el-col :span="12" v-if="selectedChannel">
        <el-card>
          <template #header>
            <div style="display: flex; justify-content: space-between; align-items: center;">
              <span>{{ selectedChannel.name }} - 账户列表</span>
              <el-button size="small" @click="closeAccountPanel">关闭</el-button>
            </div>
          </template>
          <div style="margin-bottom: 15px;">
            <el-button size="small" type="primary" @click="openAddAccount">
              <el-icon><Plus /></el-icon> 添加账户
            </el-button>
            <el-button size="small" @click="openBatchImport">
              <el-icon><Upload /></el-icon> 批量导入
            </el-button>
            <el-button size="small" type="danger" @click="clearAllAccounts"
              v-if="selectedChannelAccounts.length > 0" plain>
              <el-icon><Delete /></el-icon> 清空全部
            </el-button>
          </div>
          <div style="margin-bottom: 8px; font-size: 12px; color: #909399;"
            v-if="selectedChannelAccounts.length > 0">
            当前共有 <strong>{{ selectedChannelAccounts.length }}</strong> 个账户
          </div>
          <el-table :data="selectedChannelAccounts" stripe :height="400" :max-height="600"
            size="small" v-loading="accountsLoading">
            <el-table-column label="账户ID" min-width="280">
              <template #default="{ row }">
                <span style="font-family: Consolas, Monaco, monospace; font-size: 13px; letter-spacing: 1px;">
                  {{ row?.account_id }}
                </span>
              </template>
            </el-table-column>
            <el-table-column label="关联短剧" min-width="150" :show-overflow-tooltip="true">
              <template #default="{ row }">
                <span style="user-select: none;" v-if="row?.drama_names?.length > 0">
                  <el-tag v-for="drama in row.drama_names" :key="drama" size="small" type="primary" style="margin-right: 4px;">
                    {{ drama }}
                  </el-tag>
                </span>
                <span v-else style="color: #909399; user-select: none;">-</span>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="80">
              <template #default="{ row }">
                <span style="user-select: none;">
                  <el-button size="small" type="danger" @click="deleteAccount(row)">删除</el-button>
                </span>
              </template>
            </el-table-column>
          </el-table>
          <div v-if="selectedChannelAccounts.length === 0" style="text-align: center; padding: 40px; color: #999;">
            暂无账户，点击"添加账户"或"批量导入"进行配置
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 添加渠道弹窗 -->
    <el-dialog v-model="showChannelDialog"
      :title="channelForm.mode === 'edit' ? '编辑渠道' : '添加渠道'" width="500px">
      <el-form :model="channelForm" label-width="100px">
        <el-form-item label="渠道ID">
          <el-input v-model="channelForm.id" placeholder="输入渠道ID"
            :disabled="channelForm.mode === 'edit'" />
        </el-form-item>
        <el-form-item label="渠道名称">
          <el-input v-model="channelForm.name" placeholder="输入渠道名称" />
        </el-form-item>
        <el-form-item label="流程类型">
          <el-select v-model="channelForm.flow_type" style="width: 100%;">
            <el-option v-for="opt in flowTypeOptions" :key="opt.value" :label="opt.label" :value="opt.value" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showChannelDialog = false">取消</el-button>
        <el-button type="primary" @click="saveChannel">保存</el-button>
      </template>
    </el-dialog>

    <!-- 添加账户弹窗 -->
    <el-dialog v-model="showAccountDialog" title="添加账户到渠道" width="500px">
      <el-tag type="primary">{{ selectedChannel?.name }}</el-tag>
      <el-form :model="accountForm" label-width="100px" style="margin-top: 15px;">
        <el-form-item label="账户ID">
          <el-input v-model="accountForm.account_id" placeholder="输入账户ID" />
        </el-form-item>
        <el-form-item label="账户名称">
          <el-input v-model="accountForm.account_name" placeholder="输入账户名称（可选）" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showAccountDialog = false">取消</el-button>
        <el-button type="primary" @click="addAccount">保存</el-button>
      </template>
    </el-dialog>

    <!-- 批量导入弹窗 -->
    <el-dialog v-model="showBatchImportDialog" title="批量导入账户" width="600px">
      <el-tag type="primary">{{ selectedChannel?.name }}</el-tag>
      <div style="margin: 15px 0; font-size: 13px; color: #606266;">
        每行一个账户ID，可选添加账户名称：<br>
        <code style="background: #f4f4f5; padding: 2px 6px; border-radius: 3px;">account_id_1</code><br>
        <code style="background: #f4f4f5; padding: 2px 6px; border-radius: 3px;">account_id_2 账户名称2</code><br>
        <code style="background: #f4f4f5; padding: 2px 6px; border-radius: 3px;">account_id_3, 账户名称3</code><br>
        <span style="color: #909399;">支持使用空格、逗号或制表符分隔账户ID和名称</span>
      </div>
      <el-form label-width="80px">
        <el-form-item label="账户列表">
          <el-input v-model="batchImportText" type="textarea" :rows="10" placeholder="粘贴账户列表，每行一个账户ID"
            @input="parseBatchImport" />
        </el-form-item>
      </el-form>
      <div v-if="parsedAccounts.length > 0" style="margin-bottom: 15px;">
        识别到 <strong>{{ parsedAccounts.length }}</strong> 个有效账户
      </div>
      <template #footer>
        <el-button @click="showBatchImportDialog = false">取消</el-button>
        <el-button type="primary" @click="saveBatchImport" :disabled="parsedAccounts.length === 0">导入</el-button>
      </template>
    </el-dialog>

    <!-- 抖音号管理弹窗 -->
    <el-dialog v-model="showDouyinDialog" :title="douyinEditIndex >= 0 ? '编辑抖音号' : '添加抖音号'" width="400px">
      <el-form label-width="80px">
        <el-form-item label="抖音号名称">
          <el-input v-model="douyinNewName" placeholder="输入抖音号名称" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showDouyinDialog = false">取消</el-button>
        <el-button type="primary" @click="saveDouyinAccount">保存</el-button>
      </template>
    </el-dialog>

    <!-- 添加短剧弹窗 -->
    <el-dialog v-model="showDramaDialog" :title="dramaForm.id ? '编辑短剧' : '添加短剧'" width="800px">
      <el-form :model="dramaForm" label-width="80px">
        <el-form-item label="ID">
          <el-input v-model="dramaForm.id" placeholder="短剧ID" :disabled="dramaForm.mode === 'edit'" />
        </el-form-item>
        <el-form-item label="标题" required>
          <el-input v-model="dramaForm.name" placeholder="短剧标题" />
        </el-form-item>
        <!-- 渠道链接 - 所有渠道直接显示输入框，key 为渠道 ID -->
        <el-form-item label="渠道链接">
          <div style="width: 100%;">
            <div v-for="ch in channels" :key="ch.id" style="display: flex; align-items: center; margin-bottom: 10px; gap: 10px;">
              <span style="width: 120px; font-size: 13px; color: #606266; white-space: nowrap;">{{ ch.name }}</span>
              <el-input v-model="channelLinks[ch.id]" placeholder="输入链接地址" style="flex: 1;" />
            </div>
            <div v-if="channels.length === 0" style="color: #999; font-size: 13px;">暂无渠道，请先添加渠道</div>
          </div>
        </el-form-item>
        <el-form-item label="抖音号">
          <el-select v-model="douyinAccountsInput" multiple filterable allow-create default-first-option placeholder="选择抖音号" style="width: 100%;">
            <el-option v-for="acc in douyinAccounts" :key="acc" :label="acc" :value="acc" />
          </el-select>
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="showDramaDialog = false">取消</el-button>
        <el-button type="primary" @click="saveDrama">保存</el-button>
      </template>
    </el-dialog>

    <!-- 短剧详情弹窗 -->
    <el-dialog v-model="showDramaDetailDialog" title="短剧详情" width="700px">
      <div v-if="selectedDrama">
        <el-descriptions :column="2" border>
          <el-descriptions-item label="ID">{{ selectedDrama.id }}</el-descriptions-item>
          <el-descriptions-item label="名称">{{ selectedDrama.name }}</el-descriptions-item>
          <el-descriptions-item label="抖音号" :span="2">
            {{ selectedDrama.douyin_accounts?.length ? selectedDrama.douyin_accounts.join(', ') : '无' }}
          </el-descriptions-item>
        </el-descriptions>

        <div v-if="selectedDrama.douyin_accounts?.length" style="margin-top: 15px;">
          <h4>抖音号</h4>
          <el-tag v-for="acc in selectedDrama.douyin_accounts" :key="acc" type="warning" style="margin-right: 6px;">{{ acc }}</el-tag>
        </div>

        <h4 style="margin-top: 20px;">链接列表</h4>
        <div v-if="selectedDrama.links && Object.keys(selectedDrama.links).length > 0">
          <el-table :data="Object.entries(selectedDrama.links).map(([name, value]) => ({ name, value }))" stripe size="small">
            <el-table-column label="渠道" width="150">
              <template #default="{ row }">
                <el-tag size="large" style="width: 140px; text-align: center;">{{ row.name }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="链接" min-width="300">
              <template #default="{ row }">
                <el-input v-model="row.value" type="textarea" :rows="2" readonly />
              </template>
            </el-table-column>
          </el-table>
        </div>
        <div v-else style="color: #999; text-align: center; padding: 20px;">暂无链接</div>

      </div>
      <template #footer>
        <el-button @click="showDramaDetailDialog = false">关闭</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
/* 紧凑表格 */
:deep(.el-table .el-table__cell) {
  padding: 6px 0;
}
:deep(.el-table .el-table__cell .cell) {
  padding-left: 8px;
  padding-right: 8px;
}
/* 操作按钮同行 */
:deep(.el-table .el-table__cell .cell .el-button) {
  padding: 5px 8px;
  margin: 0 2px 2px 0;
  font-size: 12px;
}
/* 减少空白间距 */
:deep(.el-collapse-item__content) {
  padding-bottom: 8px;
}
/* 拖拽手柄列 */
:deep(.drag-handle-col) {
  padding: 0 !important;
}
:deep(.drag-handle-col .cell) {
  padding: 0 !important;
  text-align: center;
}
/* 拖拽时行样式 */
:deep(.channel-table .sortable-ghost) {
  opacity: 0.5;
  background: #ecf5ff;
}
</style>