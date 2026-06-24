<script setup>
import { ref, onMounted } from 'vue'
import { dashboardAPI } from '../api'

const channels = ref([])
const loading = ref(false)

const loadDashboard = async () => {
  loading.value = true
  try {
    const data = await dashboardAPI.getDashboard()
    channels.value = data.channels || []
  } catch (e) {
    console.error('Failed to load dashboard:', e)
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  loadDashboard()
})
</script>

<template>
  <div v-loading="loading" class="dashboard">
    <div class="scroll-x">
      <div v-for="ch in channels" :key="ch.id" class="ch-col">
        <div class="ch-header">
          <span class="ch-name">{{ ch.name }}</span>
          <span class="ch-flow" :class="ch.flow_type">{{ ch.flow_type_label }}</span>
        </div>
        <div class="ch-id">{{ ch.id }}</div>
        <div class="acc-list">
          <div v-for="acc in ch.accounts" :key="acc.id" class="acc-row">
            <span class="acc-id">{{ acc.id }}</span>
            <span v-if="acc.drama_tag" class="acc-tag">{{ acc.drama_tag }}</span>
          </div>
          <div v-if="!ch.accounts || ch.accounts.length === 0" class="acc-row empty">No accounts</div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.dashboard {
  height: 100%;
}
.scroll-x {
  display: flex;
  gap: 0;
  overflow-x: auto;
  height: 100%;
  align-items: flex-start;
}
.ch-col {
  flex-shrink: 0;
  width: 200px;
  border-right: 1px solid #e8e8e8;
  padding: 8px 10px;
}
.ch-col:last-child {
  border-right: none;
}
.ch-header {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 2px;
}
.ch-name {
  font-weight: 600;
  font-size: 13px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.ch-flow {
  font-size: 10px;
  padding: 1px 5px;
  border-radius: 3px;
  white-space: nowrap;
}
.ch-flow.native_app {
  background: #fdf6ec;
  color: #e6a23c;
}
.ch-flow.standard {
  background: #ecf5ff;
  color: #409eff;
}
.ch-id {
  font-size: 10px;
  color: #bbb;
  margin-bottom: 8px;
  font-family: Consolas, monospace;
}
.acc-list {
  display: flex;
  flex-direction: column;
  gap: 1px;
}
.acc-row {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 1px 4px;
  border-radius: 3px;
  font-size: 11px;
  white-space: nowrap;
}
.acc-row:hover {
  background: #f5f7fa;
}
.acc-row.empty {
  color: #ccc;
  font-size: 10px;
}
.acc-id {
  font-family: Consolas, monospace;
  color: #333;
  flex-shrink: 0;
}
.acc-tag {
  color: #409eff;
  background: #ecf5ff;
  padding: 0 5px;
  border-radius: 3px;
  font-size: 10px;
  line-height: 16px;
  user-select: none;
  -webkit-user-select: none;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 100px;
}
</style>
