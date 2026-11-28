/** 工序教材接口：图谱送出、培训方案预习/正式发放，统一走 /api/courseware。 */
import { request } from './client'

export type CoursewareStep = {
  序号: number
  名称: string
  说明: string
  确认状态: string
}

export type CoursewareMaterial = {
  原料ID: number
  原料名称: string
  用量: number | string | null
  单位: string
  必需: boolean
}

export type CoursewareTool = {
  工具ID: number
  工具名称: string
  工具说明: string
  必需: boolean
}

export type CoursewarePack = {
  id: number
  教材包编号: string
  配方ID: number
  配方编号: string
  配方版本: string
  技艺ID: number
  技艺名称: string
  类型: string
  状态: string
  工序: CoursewareStep[]
  用料: CoursewareMaterial[]
  工具: CoursewareTool[]
  工序已确认: boolean
  原料齐全: boolean
  工具说明齐全: boolean
  可预习: boolean
  可正式发放: boolean
  缺项: string[]
}

export type CoursewareIssue = {
  id: number
  发放编号: string
  类型: string
  状态: string
  教材包ID: number
  配方版本: string
  课程名称: string
  学徒姓名: string
  工序快照: CoursewareStep[]
  用料快照: CoursewareMaterial[]
  工具快照: CoursewareTool[]
  调整清单: {
    原料ID: number
    原料名称: string
    原用量: number | string
    新用量: number | string
    单位: string
    需回收量: number | string
    提示: string
  }[]
  回执提示: string
}

export type Correction = {
  id: number
  更正编号: string
  旧版本: string
  新版本: string
  状态: string
  原料调整: {
    原料ID: number
    原料名称: string
    原用量: number
    新用量: number
    单位: string
    回收量: number
  }[]
}

type PackResponse = { ok: boolean; message: string; pack: CoursewarePack }
type PacksResponse = { ok: boolean; packs: CoursewarePack[] }
type IssueResponse = { ok: boolean; message: string; issue: CoursewareIssue }
type IssuesResponse = { ok: boolean; issues: CoursewareIssue[] }
type CorrectionsResponse = { ok: boolean; corrections: Correction[] }

async function post<T>(path: string, body: unknown): Promise<T> {
  const response = await request(path, { method: 'POST', body: JSON.stringify(body) })
  const payload = (await response.json()) as T & { detail?: string; message?: string }
  if (!response.ok) {
    throw new Error(payload?.detail || payload?.message || `接口返回 ${response.status}`)
  }
  return payload
}

async function get<T>(path: string): Promise<T> {
  const response = await request(path)
  if (!response.ok) {
    const payload = (await response.json().catch(() => ({}))) as { detail?: string }
    throw new Error(payload.detail || `接口返回 ${response.status}`)
  }
  return (await response.json()) as T
}

export const sendCourseware = (skillCardId: number, packType: string) =>
  post<PackResponse>('/api/courseware/send', { skill_card_id: skillCardId, pack_type: packType })

export const listPacks = (skillCardId?: number) =>
  get<PacksResponse>(`/api/courseware/packs${skillCardId ? `?skill_card_id=${skillCardId}` : ''}`)

export const setToolInstruction = (toolId: number, instruction: string) =>
  post<{ ok: boolean; message: string }>(
    `/api/courseware/tooling/${toolId}/instruction`, { instruction },
  )

export const claimPreview = (trainingPlanId: number, apprenticeId: number, packId: number) =>
  post<IssueResponse>('/api/courseware/preview-claims', {
    training_plan_id: trainingPlanId, apprentice_id: apprenticeId, pack_id: packId,
  })

export const issueFormal = (
  trainingPlanId: number,
  apprenticeId: number,
  packId: number,
  correctionId?: number,
) =>
  post<IssueResponse>('/api/courseware/issues', {
    training_plan_id: trainingPlanId,
    apprentice_id: apprenticeId,
    pack_id: packId,
    correction_id: correctionId ?? null,
  })

export const listIssues = (trainingPlanId?: number) =>
  get<IssuesResponse>(
    `/api/courseware/issues${trainingPlanId ? `?training_plan_id=${trainingPlanId}` : ''}`,
  )

export const listCorrections = () => get<CorrectionsResponse>('/api/courseware/corrections')

export const applyCorrection = (correctionId: number) =>
  post<{ ok: boolean; message: string }>(
    '/api/courseware/corrections/apply', { correction_id: correctionId },
  )

export async function downloadPackFile(packId: number, filename: string): Promise<void> {
  const response = await request(`/api/courseware/packs/${packId}/export`)
  if (!response.ok) {
    const payload = (await response.json().catch(() => ({}))) as { detail?: string }
    throw new Error(payload.detail || '教材包导出失败')
  }
  const url = URL.createObjectURL(await response.blob())
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = filename
  document.body.appendChild(anchor)
  anchor.click()
  document.body.removeChild(anchor)
  URL.revokeObjectURL(url)
}

export async function downloadIssueFile(issueNo: string): Promise<void> {
  const response = await request(`/api/courseware/issues/${encodeURIComponent(issueNo)}/export`)
  if (!response.ok) {
    const payload = (await response.json().catch(() => ({}))) as { detail?: string }
    throw new Error(payload.detail || '发放材料导出失败')
  }
  const url = URL.createObjectURL(await response.blob())
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = `${issueNo}.csv`
  document.body.appendChild(anchor)
  anchor.click()
  document.body.removeChild(anchor)
  URL.revokeObjectURL(url)
}
