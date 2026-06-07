import { API_BASE } from '@/lib/constants'

const DEFAULT_STUDENT_ID = '1'

function logAuthError(operation: string, error: unknown, context?: string) {
  const errorMessage = error instanceof Error ? error.message : String(error)
  console.error(`[Auth Error] ${operation}`, {
    message: errorMessage,
    context,
  })
}

export function getStudentId(): string {
  if (typeof window !== 'undefined') {
    try {
      const authData = localStorage.getItem('zhixue-auth')
      if (authData) {
        const parsed = JSON.parse(authData)
        if (parsed.state?.user?.id) {
          return String(parsed.state.user.id)
        }
      }
    } catch (error) {
      logAuthError('getStudentId', error, 'Failed to parse auth data from localStorage')
      if (error instanceof SyntaxError) {
        localStorage.removeItem('zhixue-auth')
      }
    }
    return localStorage.getItem('zhixue_student_id') || DEFAULT_STUDENT_ID
  }
  return DEFAULT_STUDENT_ID
}

export function setStudentId(id: string): void {
  if (typeof window !== 'undefined') {
    localStorage.setItem('zhixue_student_id', id)
  }
}

export interface StreamChunk {
  type: 'text' | 'status' | 'thinking' | 'resource' | 'path' | 'quiz' | 'profile_update' | 'progress' | 'error' | 'done'
  content?: string
  data?: Record<string, unknown>
}

export function getAuthToken(): string | null {
  if (typeof window !== 'undefined') {
    try {
      const authData = localStorage.getItem('zhixue-auth')
      if (authData) {
        const parsed = JSON.parse(authData)
        const token = parsed.state?.accessToken || null
        if (token && isTokenExpired(token)) {
          return null
        }
        return token
      }
    } catch (error) {
      logAuthError('getAuthToken', error, 'Failed to parse auth data from localStorage')
      if (error instanceof SyntaxError) {
        localStorage.removeItem('zhixue-auth')
      }
    }
  }
  return null
}

function isTokenExpired(token: string): boolean {
  try {
    const payload = JSON.parse(atob(token.split('.')[1]))
    return payload.exp * 1000 < Date.now()
  } catch {
    return true
  }
}

function handleAuthExpired(): never {
  if (typeof window !== 'undefined') {
    localStorage.removeItem('auth_token')
    localStorage.removeItem('student_id')
    localStorage.removeItem('user_info')
    window.dispatchEvent(new CustomEvent('auth-expired', { detail: { message: '登录已过期，请重新登录' } }))
  }
  throw new Error('登录已过期，请重新登录')
}

async function fetchJSON<T>(url: string, options: RequestInit = {}, maxRetries: number = 2): Promise<T> {
  const headers: Record<string, string> = { 'Content-Type': 'application/json' }
  const token = getAuthToken()
  if (token) {
    headers['Authorization'] = `Bearer ${token}`
  }

  let lastError: Error | null = null

  for (let attempt = 0; attempt <= maxRetries; attempt++) {
    try {
      const res = await fetch(url, {
        headers: { ...headers, ...options.headers as Record<string, string> },
        ...options,
      })
      if (!res.ok) {
        if (res.status === 401) {
          handleAuthExpired()
        }
        if (res.status >= 500 && attempt < maxRetries) {
          const delay = Math.pow(2, attempt) * 500
          await new Promise(resolve => setTimeout(resolve, delay))
          continue
        }
        const detail = await res.text().catch(() => '请求失败')
        throw new Error(`请求失败 (${res.status}): ${detail}`)
      }
      return res.json() as Promise<T>
    } catch (error) {
      lastError = error instanceof Error ? error : new Error('请求失败')
      if (error instanceof DOMException && error.name === 'AbortError') {
        throw lastError
      }
      if (error instanceof Error && error.message === '登录已过期，请重新登录') {
        throw error
      }
      if (attempt < maxRetries && !(error instanceof Error && error.message.includes('请求失败 (4'))) {
        const delay = Math.pow(2, attempt) * 500
        await new Promise(resolve => setTimeout(resolve, delay))
        continue
      }
    }
  }

  throw lastError || new Error('请求失败')
}

function createSSEStream(
  url: string,
  body: Record<string, unknown>,
  onChunk: (chunk: StreamChunk) => void,
  onError: (error: Error) => void,
): AbortController {
  const controller = new AbortController()
  
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    'Accept': 'text/event-stream',
  }
  const token = getAuthToken()
  if (token) {
    headers['Authorization'] = `Bearer ${token}`
  }

  fetch(url, {
    method: 'POST',
    headers,
    body: JSON.stringify(body),
    signal: controller.signal,
  })
    .then(async (res) => {
      if (!res.ok) {
        if (res.status === 401) {
          handleAuthExpired()
        }
        throw new Error(`SSE 连接失败 (${res.status})`)
      }
      const reader = res.body?.getReader()
      if (!reader) throw new Error('无法读取响应流')

      const decoder = new TextDecoder()
      let buffer = ''

      while (true) {
        const { done, value } = await reader.read()
        if (done) break

        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split('\n')
        buffer = lines.pop() || ''

        for (const line of lines) {
          const trimmed = line.trim()
          if (!trimmed) continue

          let raw = trimmed
          if (raw.startsWith('data: ')) {
            raw = raw.slice(6)
          }

          try {
            const chunk: StreamChunk = JSON.parse(raw)
            onChunk(chunk)
            if (chunk.type === 'done' || chunk.type === 'error') return
          } catch {
            continue
          }
        }
      }
    })
    .catch((e) => {
      if (!controller.signal.aborted) {
        onError(e instanceof Error ? e : new Error('连接失败'))
      }
    })

  return controller
}

// ==================== Chat ====================

export interface ChatHistoryItem {
  role: string
  content: string
  timestamp: string
}

export function sendMessageStream(
  message: string,
  onChunk: (chunk: StreamChunk) => void,
  onError: (error: Error) => void,
  studentId?: string,
): AbortController {
  return createSSEStream(
    `${API_BASE}/api/chat/send`,
    { message, student_id: studentId || getStudentId(), session_id: 'default' },
    onChunk,
    onError,
  )
}

export async function sendMessageSync(message: string, studentId?: string) {
  return fetchJSON<{ student_id: string; message: string; role: string }>(
    `${API_BASE}/api/chat/send_sync`,
    {
      method: 'POST',
      body: JSON.stringify({ message, student_id: studentId || getStudentId(), session_id: 'default' }),
    },
  )
}

export async function getChatHistory(studentId?: string) {
  return fetchJSON<{ student_id: string; history: ChatHistoryItem[]; total_messages: number }>(
    `${API_BASE}/api/chat/history/${studentId || getStudentId()}`,
  )
}

export async function clearChatHistory(studentId?: string) {
  return fetchJSON<{ success: boolean }>(
    `${API_BASE}/api/chat/history/${studentId || getStudentId()}`,
    { method: 'DELETE' },
  )
}

export async function submitFeedback(messageId: number, feedback: 'positive' | 'negative') {
  return fetchJSON<{ success: boolean }>(
    `${API_BASE}/api/chat/feedback`,
    {
      method: 'POST',
      body: JSON.stringify({ message_id: messageId, feedback }),
    },
  )
}

// ==================== Profile ====================

export interface ProfileData {
  student_id: string
  name: string
  cognitive_style: string
  cognitive_style_cn: string
  learning_pace: string
  learning_pace_cn: string
  strengths: string[]
  weaknesses: string[]
  preferred_resources: string[]
  knowledge_level: Record<string, number | string>
  interests: string[]
  goals: string[]
  notes: string
  courses_enrolled: string[]
  total_interactions: number
  total_resources_generated: number
  created_at: string
  updated_at: string
}

export async function getProfile(studentId?: string) {
  const res = await fetchJSON<{ student_id: string; profile: ProfileData }>(
    `${API_BASE}/api/profile/${studentId || getStudentId()}`,
  )
  return res.profile
}

export async function createProfile(studentId: string, name: string, courseName?: string) {
  const res = await fetchJSON<{ student_id: string; profile: ProfileData; message: string }>(
    `${API_BASE}/api/profile/create`,
    {
      method: 'POST',
      body: JSON.stringify({ student_id: studentId, name, course_name: courseName || '' }),
    },
  )
  return res.profile
}

export async function updateProfile(updates: Partial<ProfileData>, studentId?: string) {
  const res = await fetchJSON<{ student_id: string; profile: ProfileData; message: string }>(
    `${API_BASE}/api/profile/${studentId || getStudentId()}`,
    {
      method: 'PUT',
      body: JSON.stringify(updates),
    },
  )
  return res.profile
}

export async function getProfileSummary(studentId?: string) {
  return fetchJSON<{ student_id: string; summary: string; raw_profile: ProfileData }>(
    `${API_BASE}/api/profile/${studentId || getStudentId()}/summary`,
  )
}

export async function getProfileVisualization(studentId?: string) {
  return fetchJSON<{
    student_id: string
    radar_chart: { labels: string[]; datasets: { data: number[] }[] }
    bar_chart: { labels: string[]; datasets: { data: number[] }[] }
    summary: { total_knowledge_points: number; average_mastery: number; strongest: string; weakest: string }
  }>(`${API_BASE}/api/profile/${studentId || getStudentId()}/visualization`)
}

export async function syncProfileFromBehavior(studentId?: string) {
  const res = await fetchJSON<{ student_id: string; profile: ProfileData; message: string }>(
    `${API_BASE}/api/profile/${studentId || getStudentId()}/sync-behavior`,
    { method: 'POST' },
  )
  return res
}

export async function resetProfile(studentId?: string) {
  const res = await fetchJSON<{ student_id: string; profile: ProfileData; message: string }>(
    `${API_BASE}/api/profile/${studentId || getStudentId()}/reset`,
    { method: 'POST' },
  )
  return res
}

export async function getGuidedQuestions(studentId?: string) {
  const res = await fetchJSON<{
    student_id: string
    introduction: string
    questions: Array<{ dimension: string; dimension_name: string; question: string; options: string[] }>
    completeness: number
    profile: ProfileData
  }>(
    `${API_BASE}/api/profile/${studentId || getStudentId()}/guided-questions`,
  )
  return res
}

export async function submitGuidedAnswer(answer: string, currentDimension?: string, studentId?: string) {
  const res = await fetchJSON<{
    student_id: string
    response: string
    profile_updated: boolean
    completeness: number
    next_questions: Array<{ dimension: string; dimension_name: string; question: string; options: string[] }>
    profile: ProfileData
  }>(
    `${API_BASE}/api/profile/${studentId || getStudentId()}/guided-answer`,
    {
      method: 'POST',
      body: JSON.stringify({ answer, current_dimension: currentDimension || '' }),
    },
  )
  return res
}

// ==================== Resources ====================

export interface ResourceData {
  id: string
  type: string
  topic: string
  course_name: string
  difficulty: number
  content: Record<string, unknown>
  filepath?: string
  created_at: string
}

export function generateResourceStream(
  params: { resource_type: string; topic: string; course_name?: string; difficulty?: number },
  onChunk: (chunk: StreamChunk) => void,
  onError: (error: Error) => void,
  studentId?: string,
): AbortController {
  return createSSEStream(
    `${API_BASE}/api/resources/generate`,
    {
      student_id: studentId || getStudentId(),
      resource_type: params.resource_type,
      topic: params.topic,
      course_name: params.course_name || '',
      difficulty: params.difficulty || 3,
    },
    onChunk,
    onError,
  )
}

export async function getResources(params?: { resource_type?: string; course_name?: string }, studentId?: string) {
  const searchParams = new URLSearchParams()
  if (params?.resource_type) searchParams.set('resource_type', params.resource_type)
  if (params?.course_name) searchParams.set('course_name', params.course_name)
  const query = searchParams.toString()
  return fetchJSON<{ student_id: string; total: number; resources: ResourceData[] }>(
    `${API_BASE}/api/resources/${studentId || getStudentId()}${query ? `?${query}` : ''}`,
  )
}

export async function getResource(resourceId: string, studentId?: string) {
  return fetchJSON<{ student_id: string; resource: ResourceData }>(
    `${API_BASE}/api/resources/${studentId || getStudentId()}/${resourceId}`,
  )
}

export async function deleteResource(resourceId: string) {
  return fetchJSON<{ success: boolean; message: string }>(
    `${API_BASE}/api/resources/${resourceId}`,
    { method: 'DELETE' },
  )
}

// 视频生成API

export interface VideoGenerationResult {
  success: boolean
  data: {
    status: string
    video_url: string
    concept?: string
    explanation?: string
    duration?: number
    task_id?: string
    fallback_reason?: string
    message?: string
  }
}

export async function generateConceptVideo(
  concept: string,
  explanation: string = '',
) {
  return fetchJSON<VideoGenerationResult>(
    `${API_BASE}/api/resources/generate-video`,
    {
      method: 'POST',
      body: JSON.stringify({ concept, explanation }),
    },
  )
}

// ==================== Learning Path ====================

export interface PathNode {
  id: string
  title: string
  description: string
  type: string
  status: 'not_started' | 'in_progress' | 'completed'
  difficulty: number
  estimated_time: number
  estimated_hours?: number
  resources: string[]
  resource_suggestions?: string[]
  learning_objectives?: string[]
  prerequisites: string[]
  children: string[]
  score?: number
  time_spent?: number
  order?: number
  assessment_checkpoint?: boolean
}

export interface LearningPathData {
  id: string
  student_id: string
  course_name: string
  goal?: string
  overall_progress: number
  total_nodes: number
  completed_nodes: number
  total_estimated_hours?: number
  weekly_plan?: { sessions_per_week: number; hours_per_session: number }
  recommendations?: { study_strategy: string; key_focus_areas: string[]; risk_areas: string[] }
  nodes: PathNode[]
  created_at: string
  updated_at: string
}

export function generateLearningPathStream(
  courseName: string,
  goal: string,
  onChunk: (chunk: StreamChunk) => void,
  onError: (error: Error) => void,
  studentId?: string,
): AbortController {
  return createSSEStream(
    `${API_BASE}/api/learning-path/generate`,
    { student_id: studentId || getStudentId(), course_name: courseName, goal },
    onChunk,
    onError,
  )
}

export async function getLearningPath(courseName: string, studentId?: string) {
  const res = await fetchJSON<{ student_id: string; course_name: string; path: LearningPathData }>(
    `${API_BASE}/api/learning-path/${studentId || getStudentId()}/${encodeURIComponent(courseName)}`,
  )
  return res.path
}

export async function updateNodeProgress(
  nodeId: string,
  status: 'not_started' | 'in_progress' | 'completed',
  score?: number,
  timeSpent?: number,
  studentId?: string,
) {
  return fetchJSON<{ student_id: string; node_id: string; status: string; message: string }>(
    `${API_BASE}/api/learning-path/${studentId || getStudentId()}/progress`,
    {
      method: 'PUT',
      body: JSON.stringify({ node_id: nodeId, status, score, time_spent: timeSpent }),
    },
  )
}

export async function getRecommendations(studentId?: string) {
  return fetchJSON<{ student_id: string; recommendations: { course_name: string; node: PathNode; reason: string; priority: string }[] }>(
    `${API_BASE}/api/learning-path/${studentId || getStudentId()}/recommendations`,
  )
}

// ==================== Tutoring ====================

export function askQuestionStream(
  question: string,
  courseName?: string,
  context?: string,
  onChunk?: (chunk: StreamChunk) => void,
  onError?: (error: Error) => void,
  studentId?: string,
): AbortController {
  return createSSEStream(
    `${API_BASE}/api/tutoring/ask`,
    { student_id: studentId || getStudentId(), question, course_name: courseName || '', context: context || '' },
    onChunk || (() => {}),
    onError || (() => {}),
  )
}

export async function getHint(question: string, hintLevel: number = 1, courseName?: string, studentId?: string) {
  return fetchJSON<{ student_id: string; question: string; hint_level: number; hint: string }>(
    `${API_BASE}/api/tutoring/hint`,
    {
      method: 'POST',
      body: JSON.stringify({
        student_id: studentId || getStudentId(),
        question,
        hint_level: hintLevel,
        course_name: courseName || '',
      }),
    },
  )
}

export interface ConceptExplanation {
  definition: string
  importance: string
  analogy: string
  key_points: string[]
  diagram_description: string
  simple_example: string
  advanced_example: string
  common_misconceptions: string[]
  related_concepts: string[]
  check_questions: string[]
}

export async function explainConcept(concept: string, depth: 'basic' | 'medium' | 'advanced' = 'medium', studentId?: string) {
  return fetchJSON<{ student_id: string; concept: string; depth: string; explanation: ConceptExplanation }>(
    `${API_BASE}/api/tutoring/explain`,
    {
      method: 'POST',
      body: JSON.stringify({ student_id: studentId || getStudentId(), concept, depth }),
    },
  )
}

export async function getTutoringHistory(studentId: string) {
  const res = await fetchJSON(`${API_BASE}/api/tutoring/history/${studentId}`) as { messages: Array<{ id: number; role: string; content: string; timestamp: string }> }
  return res.messages
}

export async function clearTutoringHistory(studentId: string) {
  return fetchJSON(`${API_BASE}/api/tutoring/history/${studentId}`, { method: 'DELETE' })
}

// 语音合成
export async function synthesizeSpeech(text: string, voice?: string) {
  const res = await fetchJSON<{
    success: boolean
    audio_url: string
    text_length: number
    audio_size: number
  }>(
    `${API_BASE}/api/tutoring/synthesize`,
    {
      method: 'POST',
      body: JSON.stringify({ text, voice: voice || '' }),
    },
  )
  // 将相对路径转为完整URL
  if (res.audio_url && !res.audio_url.startsWith('http')) {
    res.audio_url = `${API_BASE}${res.audio_url}`
  }
  return res
}

// ==================== Evaluation ====================

export interface QuizQuestion {
  id: string
  number: number
  type: string
  content: string
  difficulty: number
  estimated_time: number
  options?: string[]
  answer?: string
  answer_hint?: string
  explanation?: string
  common_mistakes?: string[]
  hint?: string
  related_topics?: string[]
}

export interface QuizData {
  id: string
  student_id: string
  course_name: string
  topic: string
  difficulty: number
  total_questions: number
  generated_at: string
  questions: QuizQuestion[]
}

export async function generateQuiz(
  courseName: string,
  topic?: string,
  questionCount: number = 5,
  difficulty: number = 3,
  questionTypes: string[] = ['single_choice', 'true_false', 'short_answer'],
  studentId?: string,
) {
  return fetchJSON<QuizData>(
    `${API_BASE}/api/evaluation/generate-quiz`,
    {
      method: 'POST',
      body: JSON.stringify({
        student_id: studentId || getStudentId(),
        course_name: courseName,
        topic: topic || '',
        question_count: questionCount,
        difficulty,
        question_types: questionTypes,
      }),
    },
  )
}

export async function submitAnswer(
  questionId: string,
  questionContent: string,
  studentAnswer: string,
  correctAnswer: string,
  questionType: string = 'single_choice',
  courseName: string = '',
  studentId?: string,
) {
  return fetchJSON<{ evaluation_id: string; is_correct: boolean; feedback: string; message: string; knowledge_gaps?: string[]; recommended_review?: string[]; similar_questions_hint?: string }>(
    `${API_BASE}/api/evaluation/submit-answer`,
    {
      method: 'POST',
      body: JSON.stringify({
        student_id: studentId || getStudentId(),
        question_id: questionId,
        question_content: questionContent,
        student_answer: studentAnswer,
        correct_answer: correctAnswer,
        question_type: questionType,
        course_name: courseName,
      }),
    },
  )
}

export async function getProgressReport(courseName?: string, studentId?: string) {
  const params = courseName ? `?course_name=${encodeURIComponent(courseName)}` : ''
  return fetchJSON<{
    student_id: string
    course_name: string
    total_questions: number
    correct_answers: number
    accuracy: number
    by_question_type: Record<string, { total: number; correct: number; accuracy: number }>
    summary: { strengths: string[]; weaknesses: string[]; recommendation: string }
    generated_at: string
  }>(`${API_BASE}/api/evaluation/progress/${studentId || getStudentId()}${params}`)
}

export async function analyzePerformance(courseName?: string, timeRange: string = 'all', studentId?: string) {
  return fetchJSON<{
    student_id: string
    course_name: string
    time_range: string
    total_evaluations: number
    accuracy: number
    level: string
    recommendation: string
    next_steps: string[]
    generated_at: string
  }>(
    `${API_BASE}/api/evaluation/analyze`,
    {
      method: 'POST',
      body: JSON.stringify({
        student_id: studentId || getStudentId(),
        course_name: courseName || '',
        time_range: timeRange,
      }),
    },
  )
}

export async function uploadAvatar(avatarData: string, contentType: string = 'image/png') {
  const res = await fetchJSON<{
    success: boolean
    message: string
    avatar: string
    user: { id: number; username: string; name: string; avatar: string; email: string }
  }>(
    `${API_BASE}/api/auth/avatar`,
    {
      method: 'POST',
      body: JSON.stringify({ avatar_data: avatarData, content_type: contentType }),
    },
  )
  return res
}

export async function updateUserProfile(updates: { name?: string; avatar?: string; major?: string; grade_level?: string }) {
  const res = await fetchJSON<{
    success: boolean
    message: string
    user: { id: number; username: string; name: string; avatar: string; email: string; major: string; grade_level: string }
  }>(
    `${API_BASE}/api/auth/profile`,
    {
      method: 'PUT',
      body: JSON.stringify(updates),
    },
  )
  return res
}

export interface BehaviorStats {
  total_study_time: number
  questions_asked: number
  quizzes_taken: number
  resources_viewed: number
  learning_streak: number
  last_active: string | null
  activity_by_hour: Record<string, number>
  activity_by_day: Record<string, number>
}

export async function getBehaviorStats(studentId?: string) {
  const res = await fetchJSON<{ student_id: string; stats: BehaviorStats }>(
    `${API_BASE}/api/behavior/${studentId || getStudentId()}/stats`,
  )
  return res.stats
}

export async function getCourses(): Promise<string[]> {
  try {
    const res = await fetchJSON<{ courses: string[] }>(`${API_BASE}/api/knowledge/courses/list`)
    return res.courses || []
  } catch {
    return []
  }
}

export async function uploadKnowledgeBase(
  file: File,
  courseName: string,
  chapter: string = '综合',
  source: string = '',
): Promise<{ success: boolean; message: string; imported_count: number }> {
  const formData = new FormData()
  formData.append('file', file)
  formData.append('course_name', courseName)
  formData.append('chapter', chapter)
  formData.append('source', source)

  const token = getAuthToken()
  const res = await fetch(`${API_BASE}/api/knowledge/upload`, {
    method: 'POST',
    headers: token ? { Authorization: `Bearer ${token}` } : {},
    body: formData,
  })

  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: '上传失败' }))
    throw new Error(err.detail || '上传失败')
  }

  return res.json()
}

// ==================== Knowledge Tracing (BKT) ====================

export interface KTState {
  id: number
  student_id: string
  knowledge_id: string
  course_name: string
  knowledge_title: string
  p_known: number
  p_learn: number
  p_guess: number
  p_slip: number
  total_attempts: number
  correct_attempts: number
  last_updated: string
  created_at: string
}

export interface KTHotmapCourse {
  [knowledgeId: string]: {
    knowledge_id: string
    knowledge_title: string
    p_known: number
    total_attempts: number
    correct_attempts: number
    accuracy: number
  }[]
}

export interface KTHotmapData {
  student_id: string
  total_knowledge_points: number
  average_mastery: number
  courses: KTHotmapCourse
}

export interface KTPredictDetail {
  knowledge_id: string
  knowledge_title: string
  p_known: number
  p_correct: number
  attempts: number
}

export async function ktUpdateState(
  knowledgeId: string,
  correct: boolean,
  courseName: string = '',
  knowledgeTitle: string = '',
  studentId?: string,
) {
  const res = await fetchJSON<{ success: boolean; state: KTState }>(
    `${API_BASE}/api/kt/${studentId || getStudentId()}/update`,
    {
      method: 'POST',
      body: JSON.stringify({
        knowledge_id: knowledgeId,
        correct,
        course_name: courseName,
        knowledge_title: knowledgeTitle,
      }),
    },
  )
  return res.state
}

export async function ktGetState(knowledgeId: string, studentId?: string) {
  const res = await fetchJSON<{ state: KTState }>(
    `${API_BASE}/api/kt/${studentId || getStudentId()}/state/${encodeURIComponent(knowledgeId)}`,
  )
  return res.state
}

export async function ktGetWeakKnowledge(threshold: number = 0.5, studentId?: string) {
  return fetchJSON<{
    student_id: string
    threshold: number
    weak_count: number
    weak_points: KTState[]
  }>(`${API_BASE}/api/kt/${studentId || getStudentId()}/weak?threshold=${threshold}`)
}

export async function ktGetHeatmap(studentId?: string) {
  return fetchJSON<KTHotmapData>(
    `${API_BASE}/api/kt/${studentId || getStudentId()}/heatmap`,
  )
}

export async function ktPredictPerformance(knowledgeIds: string[], studentId?: string) {
  return fetchJSON<{
    student_id: string
    overall_probability: number
    details: KTPredictDetail[]
  }>(
    `${API_BASE}/api/kt/${studentId || getStudentId()}/predict`,
    {
      method: 'POST',
      body: JSON.stringify({ knowledge_ids: knowledgeIds }),
    },
  )
}

// ==================== CAT (Adaptive Testing) ====================

export interface CATQuestion {
  id: string
  type: string
  content: string
  options: string[]
  difficulty: number
}

export interface CATNextQuestion {
  status: string
  question?: CATQuestion
  current_theta: number
  se: number
  answered_count: number
  max_items: number
  message?: string
}

export interface CATAnswerResult {
  is_correct: boolean
  correct_answer: string
  theta_before: number
  theta_after: number
  se: number
  info: number
  status: string
  explanation: string
}

export interface CATTestResult {
  session_id: string
  status: string
  theta: number
  se: number
  ci_lower: number
  ci_upper: number
  level: string
  total_questions: number
  correct_count: number
  accuracy: number
  course_name: string
  topic: string
  responses: Array<{
    id: number
    session_id: string
    question_id: string
    correct: number
    theta_before: number
    theta_after: number
    info: number
  }>
}

export async function catStartTest(
  courseName: string,
  topic: string = '',
  studentId?: string,
) {
  return fetchJSON<{
    session_id: string
    status: string
    current_theta: number
    se: number
    message: string
  }>(
    `${API_BASE}/api/cat/${studentId || getStudentId()}/start`,
    {
      method: 'POST',
      body: JSON.stringify({ course_name: courseName, topic }),
    },
  )
}

export async function catGetNextQuestion(sessionId: string) {
  return fetchJSON<CATNextQuestion>(
    `${API_BASE}/api/cat/session/${sessionId}/next`,
  )
}

export async function catSubmitAnswer(
  sessionId: string,
  questionId: string,
  answer: string,
) {
  return fetchJSON<CATAnswerResult>(
    `${API_BASE}/api/cat/session/${sessionId}/answer`,
    {
      method: 'POST',
      body: JSON.stringify({ question_id: questionId, answer }),
    },
  )
}

export async function catGetResult(sessionId: string) {
  return fetchJSON<CATTestResult>(
    `${API_BASE}/api/cat/session/${sessionId}/result`,
  )
}

// ==================== SRS (Spaced Repetition) ====================

export interface SRSReviewResult {
  id: number
  knowledge_id: number
  difficulty: number
  stability: number
  retrievability: number
  reps: number
  lapses: number
  next_review: string | null
  interval_days: number
}

export interface SRSDueReview {
  id: number
  knowledge_id: number
  course_name: string
  knowledge_title: string
  difficulty: number
  stability: number
  retrievability: number
  reps: number
  lapses: number
  last_review: string | null
  next_review: string | null
}

export interface SRSStats {
  total_cards: number
  due_count: number
  avg_stability: number
  avg_difficulty: number
  avg_retrievability: number
  total_reps: number
  total_lapses: number
  mastered: number
  learning: number
  weak: number
  by_course: Array<{
    course_name: string
    count: number
    avg_stability: number
  }>
}

export async function getDueReviews(limit: number = 20, studentId?: string) {
  return fetchJSON<{ student_id: string; due_count: number; due_reviews: SRSDueReview[] }>(
    `${API_BASE}/api/srs/${studentId || getStudentId()}/due?limit=${limit}`,
  )
}

export async function submitSRSReview(
  knowledgeId: number,
  rating: number,
  courseName: string = '',
  knowledgeTitle: string = '',
  studentId?: string,
) {
  const res = await fetchJSON<{ student_id: string; review: SRSReviewResult }>(
    `${API_BASE}/api/srs/${studentId || getStudentId()}/review`,
    {
      method: 'POST',
      body: JSON.stringify({
        knowledge_id: knowledgeId,
        rating,
        course_name: courseName,
        knowledge_title: knowledgeTitle,
      }),
    },
  )
  return res.review
}

export async function getSRSStats(studentId?: string) {
  const res = await fetchJSON<{ student_id: string; stats: SRSStats }>(
    `${API_BASE}/api/srs/${studentId || getStudentId()}/stats`,
  )
  return res.stats
}

// ==================== Knowledge Graph ====================

export interface KGNode {
  id: number
  course_name: string
  node_id: string
  title: string
  description: string
  node_type: string
  created_at: string
}

export interface KGEdge {
  id: number
  source_id: number
  target_id: number
  source_node_id: string
  target_node_id: string
  source_title: string
  target_title: string
  relation_type: string
  weight: number
  created_at: string
}

export interface KGGraphData {
  course_name: string
  nodes: KGNode[]
  edges: KGEdge[]
}

export interface KGGapNode {
  node_id: string
  title: string
  description: string
  node_type: string
  mastery_status: string
}

export interface KGGapPath {
  target_node_id: string
  target_title: string
  path: string[]
  gap_length: number
}

export interface KGGapsData {
  student_id: string
  course_name: string
  total_nodes: number
  mastered_count: number
  gap_count: number
  gaps: KGGapNode[]
  gap_paths: KGGapPath[]
}

export async function getKnowledgeGraph(courseName: string) {
  return fetchJSON<KGGraphData>(
    `${API_BASE}/api/kg/${encodeURIComponent(courseName)}/graph`,
  )
}

export async function getKnowledgeGaps(courseName: string, studentId?: string) {
  return fetchJSON<KGGapsData>(
    `${API_BASE}/api/kg/${encodeURIComponent(courseName)}/gaps/${studentId || getStudentId()}`,
  )
}

export async function buildKnowledgeGraph(courseName: string) {
  const controller = new AbortController()
  const timeout = setTimeout(() => controller.abort(), 300000)
  try {
    return await fetchJSON<{ status: string; course_name: string; node_count: number; edge_count: number }>(
      `${API_BASE}/api/kg/${encodeURIComponent(courseName)}/build`,
      { method: 'POST', signal: controller.signal },
    )
  } finally {
    clearTimeout(timeout)
  }
}

// ==================== Subscription ====================

export interface SubscriptionData {
  plan: 'free' | 'pro'
  status: 'active' | 'trial' | 'expired' | 'cancelled'
  trial_expires_at: string | null
  current_period_end: string | null
  days_remaining: number
}

export interface QuotaData {
  daily_chat_count: number
  daily_chat_limit: number  // -1 表示无限
  daily_chat_remaining: number
  total_knowledge_bases: number
  max_knowledge_bases: number  // -1 表示无限
}

export interface SubscriptionStatus {
  subscription: SubscriptionData
  quota: QuotaData
  features: Record<string, boolean | string>
}

export interface PricingPlan {
  id: string
  label: string
  amount_cents: number
  duration_days: number
  monthly_price: string
  discount_percent: number
  popular: boolean
}

export async function getSubscriptionStatus(): Promise<SubscriptionStatus> {
  return fetchJSON(`${API_BASE}/api/subscription/status`)
}

export async function activateTrial(): Promise<{ success: boolean; message: string }> {
  return fetchJSON(`${API_BASE}/api/subscription/trial`, { method: 'POST' })
}

export async function createOrder(planId: string, promoCode?: string): Promise<{ success: boolean; order: { order_no: string; amount_cents: number; plan: string; status: string } }> {
  return fetchJSON(`${API_BASE}/api/subscription/create-order`, {
    method: 'POST',
    body: JSON.stringify({ plan: planId, discount_code: promoCode || undefined }),
  })
}

export async function verifyPayment(orderNo: string, paymentMethod: string = 'alipay'): Promise<{ success: boolean; order: Record<string, unknown> }> {
  return fetchJSON(`${API_BASE}/api/subscription/verify-payment`, {
    method: 'POST',
    body: JSON.stringify({ order_no: orderNo, payment_method: paymentMethod }),
  })
}

export async function cancelSubscription(): Promise<{ success: boolean; message: string }> {
  return fetchJSON(`${API_BASE}/api/subscription/cancel`, { method: 'POST' })
}

export async function validatePromoCode(code: string): Promise<{ valid: boolean; discount_percent: number; description: string }> {
  return fetchJSON(`${API_BASE}/api/subscription/promo`, {
    method: 'POST',
    body: JSON.stringify({ code }),
  })
}

export async function getPricingPlans(): Promise<{ plans: PricingPlan[] }> {
  return fetchJSON(`${API_BASE}/api/subscription/pricing`)
}
