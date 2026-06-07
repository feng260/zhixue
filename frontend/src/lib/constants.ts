export const DEFAULT_COURSE_OPTIONS = [
  '数据库',
  '计算机组成原理',
  '操作系统',
  '计算机网络基础',
] as const

export type CourseName = string

export const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'

export const DIFFICULTY_LABELS: Record<number, string> = {
  1: '入门',
  2: '基础',
  3: '中等',
  4: '进阶',
  5: '高级',
}

export const DIFFICULTY_COLORS: Record<number, string> = {
  1: 'text-emerald-500',
  2: 'text-blue-500',
  3: 'text-amber-500',
  4: 'text-orange-500',
  5: 'text-red-500',
}

export const RESOURCE_TYPE_MAP: Record<string, string> = {
  doc: '文档笔记',
  mindmap: '思维导图',
  exercise: '练习题',
  reading: '阅读材料',
  video: '视频脚本',
  code: '代码示例',
  ppt: '演示文稿',
}

export function difficultyLabel(level: number): string {
  return DIFFICULTY_LABELS[level] || '未知'
}

export function difficultyColor(level: number): string {
  return DIFFICULTY_COLORS[level] || 'text-gray-500'
}

export function resourceTypeLabel(type: string): string {
  return RESOURCE_TYPE_MAP[type] || type
}
