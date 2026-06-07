/**
 * 学习行为跟踪工具
 * Fire-and-forget 模式，不阻塞主流程，静默捕获错误
 */

import { getStudentId, getAuthToken } from '@/lib/api'
import { API_BASE } from '@/lib/constants'

/** 预定义事件类型 */
export const BehaviorEventType = {
  PAGE_VIEW: 'PAGE_VIEW',
  QUIZ_START: 'QUIZ_START',
  QUIZ_COMPLETE: 'QUIZ_COMPLETE',
  RESOURCE_VIEW: 'RESOURCE_VIEW',
  TUTORING_ASK: 'TUTORING_ASK',
  CHAT_SEND: 'CHAT_SEND',
  PROFILE_UPDATE: 'PROFILE_UPDATE',
} as const

export type BehaviorEventTypeValue = (typeof BehaviorEventType)[keyof typeof BehaviorEventType]

/**
 * 记录一条学习行为事件
 * Fire-and-forget：不等待响应，静默处理错误
 */
export function trackBehavior(
  eventType: string,
  data?: Record<string, unknown>,
): void {
  const studentId = getStudentId()
  if (!studentId) return

  const token = getAuthToken()
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
  }
  if (token) {
    headers['Authorization'] = `Bearer ${token}`
  }

  fetch(`${API_BASE}/api/behavior/track`, {
    method: 'POST',
    headers,
    body: JSON.stringify({
      event_type: eventType,
      student_id: studentId,
      data: data || {},
    }),
  }).catch(() => {
    // 静默忽略错误，不影响主流程
  })
}
