<template>
  <section class="page courseware-page">
    <header class="page-head">
      <div>
        <h2>工序教材</h2>
        <p class="page-desc">
          把技艺图谱里已确认的工序、实际用料和工具说明配成可核对的实操教材包；
          培训方案先领预习，配齐后再办理正式发放。
        </p>
      </div>
      <div class="page-actions">
        <button class="btn primary" data-testid="send-preview" type="button" :disabled="busy" @click="send('预习稿')">
          图谱送出预习稿
        </button>
        <button class="btn" data-testid="send-formal" type="button" :disabled="busy" @click="send('正式稿')">
          图谱送出正式稿
        </button>
        <button class="btn ghost" data-testid="refresh" type="button" :disabled="busy" @click="reload">
          刷新
        </button>
      </div>
    </header>

    <div class="stat-row">
      <article class="stat-card">
        <span class="stat-label">教材包总数</span>
        <strong class="stat-value" data-testid="pack-count">{{ packs.length }}</strong>
      </article>
      <article class="stat-card">
        <span class="stat-label">可正式发放</span>
        <strong class="stat-value" data-testid="formal-ready-count">{{ formalReadyCount }}</strong>
      </article>
      <article class="stat-card">
        <span class="stat-label">发放记录</span>
        <strong class="stat-value" data-testid="issue-count">{{ issues.length }}</strong>
      </article>
    </div>

    <p v-if="message" class="notice" :data-ok="messageOk" data-testid="message">{{ message }}</p>
    <p v-if="errorMessage" class="error-text" data-testid="error">{{ errorMessage }}</p>

    <div class="toolbar">
      <label class="filter-item">
        <span>技艺卡片</span>
        <select v-model.number="skillCardId" data-testid="skill-select">
          <option v-for="card in cards" :key="card.id" :value="card.id">
            {{ card.id }} · {{ card['技艺名称'] }}
          </option>
        </select>
      </label>
      <label class="filter-item">
        <span>培训方案</span>
        <select v-model.number="trainingPlanId" data-testid="plan-select">
          <option v-for="plan in plans" :key="plan.id" :value="plan.id">
            {{ plan.id }} · {{ plan['课程名称'] }}
          </option>
        </select>
      </label>
      <label class="filter-item">
        <span>学徒</span>
        <select v-model.number="apprenticeId" data-testid="apprentice-select">
          <option v-for="appr in apprentices" :key="appr.id" :value="appr.id">
            {{ appr.id }} · {{ appr['学徒姓名'] }}
          </option>
        </select>
      </label>
    </div>

    <h3 class="section-title">教材包</h3>
    <table class="data-table">
      <thead>
        <tr>
          <th>教材包编号</th><th>技艺</th><th>类型</th><th>配方版本</th>
          <th>工序确认</th><th>原料</th><th>工具说明</th><th>可正式发放</th>
          <th>缺项</th><th>操作</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="pack in packs" :key="pack.id" :data-testid="`pack-${pack.id}`">
          <td>{{ pack.教材包编号 }}</td>
          <td>{{ pack.技艺名称 }}</td>
          <td>
            <span class="badge" :data-kind="pack.类型">{{ pack.类型 }}</span>
          </td>
          <td>{{ pack.配方版本 }}</td>
          <td>{{ pack.工序已确认 ? '是' : '否' }}</td>
          <td>{{ pack.原料齐全 ? '齐' : '缺' }}</td>
          <td>{{ pack.工具说明齐全 ? '齐' : '缺' }}</td>
          <td>
            <span class="badge" :data-ok="pack.可正式发放">
              {{ pack.可正式发放 ? '可发放' : '不可发放' }}
            </span>
          </td>
          <td class="missing-cell">
            <span v-for="item in pack.缺项" :key="item" class="missing-item">{{ item }}</span>
            <span v-if="!pack.缺项.length">—</span>
          </td>
          <td class="row-actions">
            <button class="link" type="button" :data-testid="`download-pack-${pack.id}`" @click="downloadPack(pack)">
              下载
            </button>
            <button class="link" type="button" :data-testid="`claim-${pack.id}`" @click="claim(pack)">
              领预习
            </button>
            <button class="link" type="button" :data-testid="`issue-${pack.id}`" @click="issue(pack)">
              正式发放
            </button>
          </td>
        </tr>
        <tr v-if="!packs.length">
          <td colspan="10" class="empty-state">还没有教材包，先从技艺图谱送出</td>
        </tr>
      </tbody>
    </table>

    <h3 class="section-title">配方更正</h3>
    <table class="data-table">
      <thead>
        <tr><th>更正编号</th><th>版本</th><th>原料调整</th><th>状态</th><th>操作</th></tr>
      </thead>
      <tbody>
        <tr v-for="item in corrections" :key="item.id" :data-testid="`correction-${item.id}`">
          <td>{{ item.更正编号 }}</td>
          <td>{{ item.旧版本 }} → {{ item.新版本 }}</td>
          <td>
            <span v-for="adj in item.原料调整" :key="adj.原料ID">
              {{ adj.原料名称 }} {{ adj.原用量 }}{{ adj.单位 }} → {{ adj.新用量 }}{{ adj.单位 }}
              （回收 {{ adj.回收量 }}{{ adj.单位 }}）
            </span>
          </td>
          <td>{{ item.状态 }}</td>
          <td class="row-actions">
            <label class="inline-check">
              <input v-model="issueCorrectionIds" type="checkbox" :value="item.id" data-testid="use-correction" />
              与发放同办
            </label>
            <button class="link" type="button" :data-testid="`apply-correction-${item.id}`" @click="applyCorr(item)">
              直接生效
            </button>
          </td>
        </tr>
        <tr v-if="!corrections.length">
          <td colspan="5" class="empty-state">暂无配方更正</td>
        </tr>
      </tbody>
    </table>

    <h3 class="section-title">发放记录</h3>
    <table class="data-table">
      <thead>
        <tr>
          <th>发放编号</th><th>类型</th><th>学徒</th><th>配方版本</th>
          <th>蓝靛用量</th><th>状态</th><th>调整回执</th><th>操作</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="issue in issues" :key="issue.id" :data-testid="`issue-row-${issue.id}`">
          <td>{{ issue.发放编号 }}</td>
          <td>{{ issue.类型 }}</td>
          <td>{{ issue.学徒姓名 }}</td>
          <td>{{ issue.配方版本 }}</td>
          <td>{{ indigoQty(issue) }}</td>
          <td>{{ issue.状态 }}</td>
          <td class="missing-cell">
            <span v-if="issue.回执提示" data-testid="receipt-hint">{{ issue.回执提示 }}</span>
            <span v-else>—</span>
          </td>
          <td class="row-actions">
            <button class="link" type="button" :data-testid="`download-issue-${issue.发放编号}`" @click="downloadIssue(issue)">
              按发放号下载
            </button>
            <button
              v-if="issue.类型 === '正式' && issue.状态 === '已受理'"
              class="link" type="button" :data-testid="`sign-${issue.发放编号}`" @click="sign(issue)"
            >
              签回执
            </button>
          </td>
        </tr>
        <tr v-if="!issues.length">
          <td colspan="8" class="empty-state">暂无发放记录</td>
        </tr>
      </tbody>
    </table>

    <h3 class="section-title">工具说明补录</h3>
    <div class="toolbar">
      <label class="filter-item">
        <span>工具</span>
        <select v-model.number="toolId" data-testid="tool-select">
          <option v-for="tool in tools" :key="tool.id" :value="tool.id">
            {{ tool.id }} · {{ tool['工具名称'] }}
          </option>
        </select>
      </label>
      <label class="filter-item grow">
        <span>工具说明</span>
        <input v-model="toolInstruction" data-testid="tool-instruction" placeholder="填写操作要点，补录后可正式发料" />
      </label>
      <button class="btn" type="button" data-testid="save-tool" :disabled="busy" @click="saveTool">
        补录说明
      </button>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import { listEntries } from '@/api/backend-service'
import { request } from '@/api/client'
import {
  applyCorrection,
  claimPreview,
  downloadIssueFile,
  downloadPackFile,
  issueFormal,
  listCorrections,
  listIssues,
  listPacks,
  sendCourseware,
  setToolInstruction,
  type Correction,
  type CoursewareIssue,
  type CoursewarePack,
} from '@/api/courseware'
import type { EntryRow } from '@/data/types'

type Row = EntryRow

const cards = ref<Row[]>([])
const plans = ref<Row[]>([])
const apprentices = ref<Row[]>([])
const tools = ref<Row[]>([])
const packs = ref<CoursewarePack[]>([])
const issues = ref<CoursewareIssue[]>([])
const corrections = ref<Correction[]>([])

const skillCardId = ref(4)
const trainingPlanId = ref(4)
const apprenticeId = ref(4)
const toolId = ref(4)
const toolInstruction = ref('')
const issueCorrectionIds = ref<number[]>([])

const busy = ref(false)
const message = ref('')
const messageOk = ref(true)
const errorMessage = ref('')

const formalReadyCount = computed(() => packs.value.filter((p) => p.可正式发放).length)

function flash(text: string, ok = true) {
  message.value = text
  messageOk.value = ok
  errorMessage.value = ''
}

async function loadRows(key: string): Promise<Row[]> {
  const payload = await listEntries(key, {})
  return payload.items
}

async function reload() {
  errorMessage.value = ''
  try {
    ;[cards.value, plans.value, apprentices.value, tools.value] = await Promise.all([
      loadRows('skill_card'), loadRows('training_plan'),
      loadRows('apprentice'), loadRows('tooling'),
    ])
    const [packsPayload, issuesPayload, corrPayload] = await Promise.all([
      listPacks(), listIssues(), listCorrections(),
    ])
    packs.value = packsPayload.packs
    issues.value = issuesPayload.issues
    corrections.value = corrPayload.corrections
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '教材数据读取失败'
  }
}

async function withBusy(task: () => Promise<void>) {
  busy.value = true
  try {
    await task()
  } finally {
    busy.value = false
  }
}

async function send(packType: string) {
  await withBusy(async () => {
    try {
      const result = await sendCourseware(skillCardId.value, packType)
      flash(result.message, result.pack.可正式发放)
      await reload()
    } catch (error) {
      errorMessage.value = error instanceof Error ? error.message : '送出教材失败'
    }
  })
}

async function downloadPack(pack: CoursewarePack) {
  try {
    await downloadPackFile(pack.id, `${pack.教材包编号}.csv`)
    flash(`已下载教材包 ${pack.教材包编号}`)
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '教材包下载失败'
  }
}

async function claim(pack: CoursewarePack) {
  await withBusy(async () => {
    try {
      const result = await claimPreview(trainingPlanId.value, apprenticeId.value, pack.id)
      flash(result.message)
      await reload()
    } catch (error) {
      errorMessage.value = error instanceof Error ? error.message : '领取预习失败'
    }
  })
}

async function issue(pack: CoursewarePack) {
  await withBusy(async () => {
    try {
      const correctionId = issueCorrectionIds.value.length
        ? issueCorrectionIds.value[issueCorrectionIds.value.length - 1]
        : undefined
      const result = await issueFormal(
        trainingPlanId.value, apprenticeId.value, pack.id, correctionId)
      flash(result.message)
      await reload()
    } catch (error) {
      errorMessage.value = error instanceof Error ? error.message : '正式发放失败'
    }
  })
}

async function applyCorr(correction: Correction) {
  await withBusy(async () => {
    try {
      const result = await applyCorrection(correction.id)
      flash(result.message)
      await reload()
    } catch (error) {
      errorMessage.value = error instanceof Error ? error.message : '应用更正失败'
    }
  })
}

async function sign(issue: CoursewareIssue) {
  await withBusy(async () => {
    try {
      const response = await request('/api/courseware/issues/sign', {
        method: 'POST',
        body: JSON.stringify({ issue_no: issue.发放编号 }),
      })
      const payload = await response.json()
      if (!response.ok) throw new Error(payload.detail || '签收失败')
      flash(payload.message)
      await reload()
    } catch (error) {
      errorMessage.value = error instanceof Error ? error.message : '签收失败'
    }
  })
}

async function downloadIssue(issue: CoursewareIssue) {
  try {
    await downloadIssueFile(issue.发放编号)
    flash(`已按发放号 ${issue.发放编号} 取回首发材料`)
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '按发放号下载失败'
  }
}

async function saveTool() {
  await withBusy(async () => {
    try {
      const result = await setToolInstruction(toolId.value, toolInstruction.value)
      flash(result.message)
      toolInstruction.value = ''
      await reload()
    } catch (error) {
      errorMessage.value = error instanceof Error ? error.message : '工具说明补录失败'
    }
  })
}

function indigoQty(issue: CoursewareIssue): string {
  const item = issue.用料快照.find(
    (m) => m.原料名称 === '蓝靛' || m.原料ID === 4,
  )
  return item ? `${item.用量}${item.单位}` : '—'
}

onMounted(reload)
</script>

<style scoped>
.courseware-page :deep(.section-title) { margin: 20px 0 8px; font-size: 15px; }
.toolbar { display: flex; flex-wrap: wrap; gap: 10px; align-items: flex-end; margin-bottom: 8px; }
.toolbar .grow { flex: 1; min-width: 240px; }
.toolbar .grow input { width: 100%; }
.filter-item select { padding: 6px 10px; border: 1px solid var(--border); border-radius: 6px; font-size: 13px; }
.notice { padding: 8px 12px; border-radius: 6px; background: #ecfdf5; color: #065f46; font-size: 13px; }
.notice[data-ok='false'] { background: #fef3c7; color: #92400e; }
.badge { font-size: 11px; padding: 2px 8px; border-radius: 10px; background: #e5e7eb; }
.badge[data-kind='预习稿'] { background: #e0f2fe; color: #075985; }
.badge[data-kind='正式稿'] { background: #ede9fe; color: #5b21b6; }
.badge[data-ok='true'] { background: #dcfce7; color: #166534; }
.badge[data-ok='false'] { background: #fee2e2; color: #991b1b; }
.missing-cell { display: flex; flex-direction: column; gap: 2px; font-size: 12px; color: #b45309; }
.missing-item::before { content: '· '; }
.inline-check { display: inline-flex; align-items: center; gap: 4px; font-size: 12px; }
</style>
