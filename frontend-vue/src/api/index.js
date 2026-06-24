import axios from 'axios'

const api = axios.create({
  // 开发模式使用相对路径让Vite代理，生产模式使用完整URL
  baseURL: import.meta.env.DEV ? '/api' : (import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8003/api'),
  timeout: 30000
})

// Request interceptor
api.interceptors.request.use(
  config => config,
  error => Promise.reject(error)
)

// Response interceptor
api.interceptors.response.use(
  response => response.data,
  error => {
    const message = error.response?.data?.detail || error.message || '请求失败'
    console.error('API Error:', message)
    return Promise.reject(error)
  }
)

export default api

// Dashboard API
export const dashboardAPI = {
  getDashboard: () => api.get('/dashboard'),
  getQueueStats: () => api.get('/drama-queue/stats')
}

// Config API
export const configAPI = {
  getChannels: () => api.get('/config/channels'),
  saveChannel: (data) => api.post('/config/channels', data),
  updateChannel: (id, data) => api.put(`/config/channels/${id}`, data),
  deleteChannel: (id) => api.delete(`/config/channels/${id}`),
  moveChannelUp: (id) => api.post(`/config/channels/${id}/move-up`),
  moveChannelDown: (id) => api.post(`/config/channels/${id}/move-down`),
  reorderChannels: (orderedIds) => api.post('/config/channels/reorder', { ordered_ids: orderedIds }),
  getChannelAccounts: (channelId) => api.get(`/config/channels/${channelId}/accounts`),
  addAccount: (channelId, data) => api.post(`/config/channels/${channelId}/accounts`, data),
  deleteAccount: (channelId, dbId) => api.delete(`/config/channels/${channelId}/accounts/${dbId}`),
  batchImportAccounts: (channelId, accounts) => api.post(`/config/channels/${channelId}/accounts/batch`, { accounts }),
  clearAccounts: (channelId) => api.delete(`/config/channels/${channelId}/accounts/clear`),
  getDramas: () => api.get('/config/dramas'),
  saveDrama: (data) => api.post('/config/dramas', data),
  updateDrama: (id, data) => api.put(`/config/dramas/${id}`, data),
  deleteDrama: (id) => api.delete(`/config/dramas/${id}`),
  getDramaAccounts: (dramaName) => api.get(`/config/dramas/${encodeURIComponent(dramaName)}/accounts`),
  setDramaAccounts: (dramaName, accountIds) => api.post(`/config/dramas/${encodeURIComponent(dramaName)}/accounts`, { account_ids: accountIds }),
  removeDramaAccount: (dramaName, accountId) => api.delete(`/config/dramas/${encodeURIComponent(dramaName)}/accounts/${encodeURIComponent(accountId)}`),
  checkDramaAccounts: (dramaName, ids) => api.get(`/config/dramas/${encodeURIComponent(dramaName)}/check-accounts?ids=${ids}`)
}

// Queue API
export const queueAPI = {
  getQueue: () => api.get('/drama-queue'),
  addToQueue: (name) => api.post('/drama-queue', { name }),
  removeFromQueue: (id) => api.delete(`/drama-queue/${id}`),
  startQueue: () => api.post('/drama-queue/start'),
  stopQueue: () => api.post('/drama-queue/stop'),
  clearQueue: () => api.delete('/drama-queue/clear/all'),
  importAll: () => api.post('/drama-queue/import-all'),
  importD: (dramas) => api.post('/drama-queue/import', { dramas }),
  getAllDramas: () => api.get('/config/dramas'),
  getQueueStats: () => api.get('/drama-queue/stats'),
  getFailed: () => api.get('/drama-queue/failed'),
  retryFailed: (id) => api.post(`/drama-queue/retry/${id}`),
  clearFailed: () => api.delete('/drama-queue/failed'),
  getHistory: () => api.get('/history/list'),
  reorder: (orderedIds) => api.post('/drama-queue/reorder', { ordered_ids: orderedIds }),
  getConfig: () => api.get('/drama-queue/config'),
  setConcurrentLimit: (limit) => api.post('/drama-queue/config/concurrent', { limit }),
  setAccountsPerChannel: (count) => api.post('/drama-queue/config/accounts-per-channel', { count })
}

// Toolkit API
export const toolkitAPI = {
  getTools: () => api.get('/toolkit/tools'),
  executeTool: (toolName, params) => api.post(`/toolkit/tools/${toolName}/execute`, { params })
}

// Brain/AI API
export const brainAPI = {
  chat: (message) => api.post('/brain/chat', { message }),
  getTools: () => api.get('/brain/tools'),
  getState: () => api.get('/brain/state'),
  reset: () => api.post('/brain/reset')
}

// Claude Code API
export const claudeAPI = {
  chat: (message, systemPrompt = null) => api.post('/claude/chat', { message, system_prompt: systemPrompt }),
  executeTask: (task) => api.post('/claude/task', { task }),
  getStatus: () => api.get('/claude/status')
}

// AI对话管理 API
export const aiChatAPI = {
  getConversations: () => api.get('/ai/conversations'),
  createConversation: (title = null) => api.post('/ai/conversations', { title }),
  getConversation: (id) => api.get(`/ai/conversations/${id}`),
  deleteConversation: (id) => api.delete(`/ai/conversations/${id}`),
  chat: (conversationId, message) => api.post('/ai/chat', { conversation_id: conversationId, message }),
  updateTitle: (id, title) => api.put(`/ai/conversations/${id}`, title)
}

// 抖音号配置 API
export const douyinAPI = {
  getAccounts: () => api.get('/config/douyin-accounts'),
  saveAccounts: (accounts) => api.post('/config/douyin-accounts', { accounts })
}

// Browser API
export const browserAPI = {
  startBrowser: () => api.post('/settings/browser/start'),
  checkStatus: () => api.get('/settings/browser/status')
}

// Settings API
export const settingsAPI = {
  getSettings: () => api.get('/settings'),
  saveSettings: (data) => api.put('/settings', data)
}

// Scheduler API
export const schedulerAPI = {
  getTasks: () => api.get('/scheduler'),
  getTask: (id) => api.get(`/scheduler/${id}`),
  createTask: (data) => api.post('/scheduler', data),
  updateTask: (id, data) => api.put(`/scheduler/${id}`, data),
  deleteTask: (id) => api.delete(`/scheduler/${id}`),
  pauseTask: (id) => api.post(`/scheduler/${id}/pause`),
  resumeTask: (id) => api.post(`/scheduler/${id}/resume`),
  runTask: (id) => api.post(`/scheduler/${id}/run`),
  getStatus: () => api.get('/scheduler/status/is_running')
}

// Debug API - 步骤调试
export const debugAPI = {
  // 获取所有打开的页面
  getPages: () => api.get('/debug/pages'),

  // 获取所有渠道
  getChannels: () => api.get('/debug/channels'),

  // 获取所有短剧
  getDramas: () => api.get('/debug/dramas'),

  // 执行选定的步骤
  executeSteps: (channelId, dramaName, accounts, steps, douyinAccounts) =>
    api.post('/debug/execute-steps', {
      channel_id: channelId,
      drama_name: dramaName,
      accounts: accounts,
      steps: steps,
      douyin_accounts: douyinAccounts
    }),

  // 查找元素
  findElements: (pageIndex, selector) => api.post('/debug/element/find', { page_index: pageIndex, selector }),

  // 点击元素
  clickElement: (pageIndex, selector) => api.post('/debug/element/click', { page_index: pageIndex, selector }),

  // 输入文本
  inputText: (pageIndex, selector, text) => api.post('/debug/element/input', { page_index: pageIndex, selector, text }),

  // 获取流程步骤层级结构（含 sub_steps）
  getFlowSteps: (flowType = 'native_app') => api.get('/debug/flow-steps', { params: { flow_type: flowType } }),

  // 将调试步骤加入流程配置
  promoteStep: (method, stepName, stepDesc, flowType, afterStepId) =>
    api.post('/debug/promote-step', {
      method,
      step_name: stepName,
      step_desc: stepDesc,
      flow_type: flowType,
      after_step_id: afterStepId
    })
}