'use client'

import { useState, useEffect, useRef } from 'react'
import {
  Brain,
  Target,
  Clock,
  TrendingUp,
  BookOpen,
  Lightbulb,
  Star,
  Edit3,
  Save,
  X,
  Play,
  Send,
  Bot,
  Loader2,
  ArrowLeft,
  RefreshCw,
  ChevronDown,
  Trash2,
} from 'lucide-react'
import { Avatar, AvatarFallback, AvatarImage } from '@/components/ui/avatar'
import {
  getProfile,
  getProfileVisualization,
  getProfileSummary,
  updateProfile,
  getGuidedQuestions,
  submitGuidedAnswer,
  getStudentId,
  syncProfileFromBehavior,
  resetProfile,
  ktGetHeatmap,
  type ProfileData,
  type KTHotmapData,
} from '@/lib/api'
import { useAuthStore } from '@/lib/auth'
import { Card, CardHeader, CardTitle, CardContent } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Progress } from '@/components/ui/progress'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import { MarkdownRenderer } from '@/components/MarkdownRenderer'
import AvatarUpload from '@/components/AvatarUpload'
import { cn } from '@/lib/utils'
import { resourceTypeLabel } from '@/lib/constants'
import RadarChart from '@/components/RadarChart'

interface ProfileChatMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
}

// ─── 中文映射 ────────────────────────────────────────────────────────────────────

const COGNITIVE_STYLE_MAP: Record<string, string> = {
  visual: '视觉型',
  auditory: '听觉型',
  kinesthetic: '动觉型',
  reading: '阅读型',
  mixed: '混合型',
}

const LEARNING_PACE_MAP: Record<string, string> = {
  slow: '慢速',
  moderate: '适中',
  fast: '快速',
  intensive: '高强度',
}

const COGNITIVE_STYLE_OPTIONS = [
  { value: 'visual', label: '视觉型' },
  { value: 'auditory', label: '听觉型' },
  { value: 'kinesthetic', label: '动觉型' },
  { value: 'reading', label: '阅读型' },
  { value: 'mixed', label: '混合型' },
]

const LEARNING_PACE_OPTIONS = [
  { value: 'slow', label: '慢速' },
  { value: 'moderate', label: '适中' },
  { value: 'fast', label: '快速' },
  { value: 'intensive', label: '高强度' },
]



function SelectField({
  label,
  value,
  displayValue,
  options,
  onSave,
}: {
  label: string
  value: string
  displayValue?: string
  options: { value: string; label: string }[]
  onSave: (val: string) => void
}) {
  const [open, setOpen] = useState(false)
  const currentLabel = displayValue || options.find(o => o.value === value)?.label || value

  return (
    <div className="flex items-center justify-between py-1.5 relative">
      <span className="text-sm text-[rgb(var(--muted-foreground))]">{label}</span>
      <div className="relative">
        <button
          onClick={() => setOpen(!open)}
          className="flex items-center gap-1.5 px-2 py-0.5 rounded-md text-sm font-medium text-[rgb(var(--foreground))] hover:bg-[rgb(var(--muted))] transition-colors"
        >
          {currentLabel}
          <ChevronDown className="w-3 h-3 text-[rgb(var(--muted-foreground))]" />
        </button>
        {open && (
          <>
            <div className="fixed inset-0 z-40" onClick={() => setOpen(false)} />
            <div className="absolute right-0 top-full mt-1 z-50 bg-[rgb(var(--card))] border border-[rgb(var(--border))] rounded-lg shadow-lg overflow-hidden min-w-[120px]">
              {options.map(opt => (
                <button
                  key={opt.value}
                  onClick={() => { onSave(opt.value); setOpen(false) }}
                  className={cn(
                    'w-full text-left px-3 py-2 text-sm transition-colors',
                    opt.value === value
                      ? 'bg-[rgb(var(--primary))]/10 text-[rgb(var(--primary))] font-medium'
                      : 'text-[rgb(var(--foreground))] hover:bg-[rgb(var(--muted))]',
                  )}
                >
                  {opt.label}
                </button>
              ))}
            </div>
          </>
        )}
      </div>
    </div>
  )
}

function KnowledgeCourseCard({ name, levelStr, numVal, subItems }: {
  name: string
  levelStr: string
  numVal: number
  subItems: [string, unknown][]
}) {
  const [expanded, setExpanded] = useState(false)
  const LEVEL_NUM: Record<string, number> = { '入门': 25, '中等': 50, '进阶': 75, '精通': 100 }

  return (
    <div className="rounded-xl border border-[rgb(var(--border))] bg-[rgb(var(--background))]/50">
      <button
        onClick={() => setExpanded(!expanded)}
        className="w-full flex items-center gap-3 px-4 py-3 text-left hover:bg-[rgb(var(--muted))]/30 transition-colors"
      >
        <div className="flex items-center justify-center w-8 h-8 rounded-lg bg-[rgb(var(--primary))]/10 shrink-0">
          <BookOpen className="w-4 h-4 text-[rgb(var(--primary))]" />
        </div>
        <div className="flex-1 min-w-0">
          <div className="flex items-center justify-between">
            <span className="text-sm font-medium text-[rgb(var(--foreground))]">{name}</span>
            <span className={cn(
              'text-xs font-medium px-2 py-0.5 rounded-full shrink-0',
              numVal >= 75 ? 'bg-green-100 text-green-700 dark:bg-green-900/30 dark:text-green-400' :
              numVal >= 50 ? 'bg-blue-100 text-blue-700 dark:bg-blue-900/30 dark:text-blue-400' :
              numVal >= 25 ? 'bg-yellow-100 text-yellow-700 dark:bg-yellow-900/30 dark:text-yellow-400' :
              'bg-red-100 text-red-700 dark:bg-red-900/30 dark:text-red-400'
            )}>
              {levelStr}
            </span>
          </div>
          <div className="mt-1.5 h-1.5 rounded-full bg-[rgb(var(--muted))]">
            <div
              className="h-full rounded-full bg-gradient-to-r from-indigo-500 to-purple-500 transition-all duration-500"
              style={{ width: `${numVal}%` }}
            />
          </div>
        </div>
        <ChevronDown className={cn(
          'w-4 h-4 text-[rgb(var(--muted-foreground))] shrink-0 transition-transform duration-200',
          expanded && 'rotate-180'
        )} />
      </button>

      {expanded && subItems.length > 0 && (
        <div className="px-4 pb-3 pt-1 border-t border-[rgb(var(--border))] space-y-2">
          {subItems.map(([sk, sv]) => {
            const svNum = typeof sv === 'number' ? sv : (LEVEL_NUM[String(sv)] ?? 50)
            const svLabel = typeof sv === 'number' ? `${sv}%` : String(sv)
            return (
              <div key={sk} className="flex items-center gap-2">
                <span className="text-xs text-[rgb(var(--muted-foreground))] shrink-0 w-20 truncate">{sk}</span>
                <div className="flex-1 h-1.5 rounded-full bg-[rgb(var(--muted))]">
                  <div
                    className="h-full rounded-full bg-[rgb(var(--primary))] transition-all duration-500"
                    style={{ width: `${svNum}%` }}
                  />
                </div>
                <span className="text-xs text-[rgb(var(--muted-foreground))] shrink-0 w-8 text-right">{svLabel}</span>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}

function KTHeatmap({ data }: { data: KTHotmapData }) {
  const getHeatColor = (pKnown: number): string => {
    if (pKnown >= 0.8) return 'bg-emerald-500'
    if (pKnown >= 0.6) return 'bg-green-400'
    if (pKnown >= 0.4) return 'bg-yellow-400'
    if (pKnown >= 0.2) return 'bg-orange-400'
    return 'bg-red-500'
  }

  const getHeatTextColor = (pKnown: number): string => {
    if (pKnown >= 0.8) return 'text-emerald-700 dark:text-emerald-300'
    if (pKnown >= 0.6) return 'text-green-700 dark:text-green-300'
    if (pKnown >= 0.4) return 'text-yellow-700 dark:text-yellow-300'
    if (pKnown >= 0.2) return 'text-orange-700 dark:text-orange-300'
    return 'text-red-700 dark:text-red-300'
  }

  const courseEntries = Object.entries(data.courses)
  if (courseEntries.length === 0) return null

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <p className="text-xs text-[rgb(var(--muted-foreground))] font-medium uppercase tracking-wider">
          BKT 知识追踪热力图
        </p>
        <div className="flex items-center gap-2">
          <span className="text-xs text-[rgb(var(--muted-foreground))]">未掌握</span>
          <div className="flex gap-0.5">
            <div className="w-4 h-3 rounded-sm bg-red-500" />
            <div className="w-4 h-3 rounded-sm bg-orange-400" />
            <div className="w-4 h-3 rounded-sm bg-yellow-400" />
            <div className="w-4 h-3 rounded-sm bg-green-400" />
            <div className="w-4 h-3 rounded-sm bg-emerald-500" />
          </div>
          <span className="text-xs text-[rgb(var(--muted-foreground))]">已掌握</span>
        </div>
      </div>

      {courseEntries.map(([courseName, items]) => (
        <div key={courseName} className="space-y-2">
          <div className="flex items-center gap-2">
            <BookOpen className="w-3.5 h-3.5 text-[rgb(var(--primary))]" />
            <span className="text-sm font-medium text-[rgb(var(--foreground))]">{courseName}</span>
            <span className="text-xs text-[rgb(var(--muted-foreground))]">({items.length}个知识点)</span>
          </div>
          <div className="flex flex-wrap gap-1.5">
            {items.map((item) => (
              <div
                key={item.knowledge_id}
                className={cn(
                  'group relative px-2.5 py-1.5 rounded-md text-xs font-medium transition-all duration-200 cursor-default',
                  getHeatColor(item.p_known),
                  getHeatTextColor(item.p_known),
                )}
                title={`${item.knowledge_title}: 掌握概率 ${(item.p_known * 100).toFixed(1)}% | 答题 ${item.total_attempts} 次 | 正确率 ${(item.accuracy * 100).toFixed(1)}%`}
              >
                <span className="truncate max-w-[80px] inline-block align-bottom">{item.knowledge_title}</span>
                <div className="absolute bottom-full left-1/2 -translate-x-1/2 mb-2 hidden group-hover:block z-50 w-48 p-2 rounded-lg bg-[rgb(var(--card))] border border-[rgb(var(--border))] shadow-lg text-xs text-[rgb(var(--foreground))]">
                  <p className="font-medium mb-1">{item.knowledge_title}</p>
                  <div className="space-y-0.5 text-[rgb(var(--muted-foreground))]">
                    <p>掌握概率: <span className="font-medium text-[rgb(var(--foreground))]">{(item.p_known * 100).toFixed(1)}%</span></p>
                    <p>答题次数: <span className="font-medium text-[rgb(var(--foreground))]">{item.total_attempts}</span></p>
                    <p>正确率: <span className="font-medium text-[rgb(var(--foreground))]">{(item.accuracy * 100).toFixed(1)}%</span></p>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      ))}

      <div className="flex items-center gap-4 pt-2 border-t border-[rgb(var(--border))]">
        <div className="flex items-center gap-1.5">
          <Target className="w-3.5 h-3.5 text-[rgb(var(--primary))]" />
          <span className="text-xs text-[rgb(var(--muted-foreground))]">
            总知识点: <span className="font-medium text-[rgb(var(--foreground))]">{data.total_knowledge_points}</span>
          </span>
        </div>
        <div className="flex items-center gap-1.5">
          <TrendingUp className="w-3.5 h-3.5 text-[rgb(var(--primary))]" />
          <span className="text-xs text-[rgb(var(--muted-foreground))]">
            平均掌握度: <span className="font-medium text-[rgb(var(--foreground))]">{(data.average_mastery * 100).toFixed(1)}%</span>
          </span>
        </div>
      </div>
    </div>
  )
}

function EditableField({
  label,
  value,
  onSave,
}: {
  label: string
  value: string | number
  onSave: (val: string) => void
}) {
  const [editing, setEditing] = useState(false)
  const [editVal, setEditVal] = useState(String(value))

  useEffect(() => {
    setEditVal(String(value))
  }, [value])

  const handleSave = () => {
    onSave(editVal)
    setEditing(false)
  }

  return (
    <div className="flex items-center justify-between py-1.5 group">
      <span className="text-sm text-[rgb(var(--muted-foreground))]">{label}</span>
      <div className="flex items-center gap-2">
        {editing ? (
          <>
            <input
              value={editVal}
              onChange={(e) => setEditVal(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && handleSave()}
              className="w-32 px-2 py-0.5 text-sm rounded border border-[rgb(var(--border))] bg-[rgb(var(--card))] focus:outline-none focus:ring-1 focus:ring-[rgb(var(--primary))]"
              autoFocus
            />
            <button onClick={handleSave} className="text-[rgb(var(--primary))] hover:opacity-80">
              <Save className="w-3.5 h-3.5" />
            </button>
            <button onClick={() => setEditing(false)} className="text-red-500 hover:text-red-600">
              <X className="w-3.5 h-3.5" />
            </button>
          </>
        ) : (
          <>
            <span className="text-sm font-medium text-[rgb(var(--foreground))]">{value}</span>
            <button
              onClick={() => setEditing(true)}
              className="opacity-0 group-hover:opacity-100 text-[rgb(var(--muted-foreground))] hover:text-[rgb(var(--foreground))] transition-opacity"
            >
              <Edit3 className="w-3 h-3" />
            </button>
          </>
        )}
      </div>
    </div>
  )
}

export default function ProfileView() {
  const { user, setUser } = useAuthStore()
  const [profile, setProfile] = useState<ProfileData | null>(null)
  const [radarLabels, setRadarLabels] = useState<string[]>([])
  const [radarData, setRadarData] = useState<number[]>([])
  const [summary, setSummary] = useState<string | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [isBuilding, setIsBuilding] = useState(false)
  const [buildStatus, setBuildStatus] = useState('')
  const [chatMessages, setChatMessages] = useState<ProfileChatMessage[]>([])
  const [chatInput, setChatInput] = useState('')
  const [isChatStreaming, setIsChatStreaming] = useState(false)
  const [currentDimension, setCurrentDimension] = useState('')
  const [currentOptions, setCurrentOptions] = useState<string[]>([])
  const [guidedCompleteness, setGuidedCompleteness] = useState(0)
  const chatEndRef = useRef<HTMLDivElement>(null)
  const [isSyncing, setIsSyncing] = useState(false)
  const [syncMessage, setSyncMessage] = useState<string | null>(null)
  const [heatmapData, setHeatmapData] = useState<KTHotmapData | null>(null)

  const handleAvatarChange = (avatarUrl: string) => {
    if (user) {
      setUser({ ...user, avatar: avatarUrl })
    }
  }

  const fetchData = async () => {
    setIsLoading(true)
    setError(null)
    try {
      const [profileData, vizData, summaryData] = await Promise.all([
        getProfile(),
        getProfileVisualization(),
        getProfileSummary(),
      ])
      setProfile(profileData)
      if (vizData.radar_chart) {
        setRadarLabels(vizData.radar_chart.labels)
        setRadarData(vizData.radar_chart.datasets[0]?.data || [])
      }
      setSummary(summaryData.summary)
      ktGetHeatmap().then(setHeatmapData).catch(() => {})
    } catch (err) {
      setError(err instanceof Error ? err.message : '获取画像数据失败')
    } finally {
      setIsLoading(false)
    }
  }

  useEffect(() => {
    fetchData()
  }, [])

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [chatMessages])

  const handleFieldSave = async (field: string, value: string) => {
    try {
      const updated = await updateProfile({ [field]: value })
      setProfile(updated)
    } catch (err) {
      setError(err instanceof Error ? err.message : '更新失败')
    }
  }

  const handleSyncBehavior = async () => {
    setIsSyncing(true)
    setSyncMessage(null)
    try {
      const res = await syncProfileFromBehavior()
      setSyncMessage(res.message || '学习数据同步成功')
      await fetchData()
      setTimeout(() => setSyncMessage(null), 3000)
    } catch (err) {
      setError(err instanceof Error ? err.message : '同步学习数据失败')
    } finally {
      setIsSyncing(false)
    }
  }

  const handleResetProfile = async () => {
    if (!window.confirm('确定要重置画像吗？这将清空所有学习画像数据，重新开始构建。')) return
    try {
      await resetProfile()
      await fetchData()
      handleStartBuilding()
    } catch (err) {
      setError(err instanceof Error ? err.message : '重置失败')
    }
  }

  const handleStartBuilding = async () => {
    setIsBuilding(true)
    setBuildStatus('正在准备问题...')
    setChatMessages([])
    setCurrentDimension('')
    setCurrentOptions([])
    setGuidedCompleteness(0)

    try {
      const result = await getGuidedQuestions()
      setGuidedCompleteness(result.completeness)

      const intro = result.introduction || '让我来了解一下你的学习情况吧！'
      setChatMessages([
        {
          id: `build-${Date.now()}`,
          role: 'assistant',
          content: intro,
        },
      ])

      // 添加第一个问题
      if (result.questions && result.questions.length > 0) {
        const q = result.questions[0]
        setCurrentDimension(q.dimension)
        setCurrentOptions(q.options || [])
        setTimeout(() => {
          setChatMessages(prev => [
            ...prev,
            {
              id: `build-${Date.now()}-q`,
              role: 'assistant',
              content: q.question + (q.options?.length ? '\n\n' + q.options.map((o, i) => `${i + 1}. ${o}`).join('\n') : ''),
            },
          ])
        }, 300)
      }
      setBuildStatus('')
    } catch (err) {
      // 降级：使用默认问题
      const fallbackMsg = '你好！让我来了解你的学习情况。请告诉我：你目前就读什么专业？'
      setChatMessages([
        {
          id: `build-${Date.now()}`,
          role: 'assistant',
          content: fallbackMsg,
        },
      ])
      setCurrentDimension('major')
      setCurrentOptions([])
      setBuildStatus('')
    }
  }

  const handleChatSend = async () => {
    const trimmed = chatInput.trim()
    if (!trimmed || isChatStreaming) return

    const userMsg: ProfileChatMessage = {
      id: `build-${Date.now()}-user`,
      role: 'user',
      content: trimmed,
    }
    setChatMessages((prev) => [...prev, userMsg])
    setChatInput('')
    setIsChatStreaming(true)
    setBuildStatus('正在分析你的回答...')

    try {
      const result = await submitGuidedAnswer(trimmed, currentDimension)
      setGuidedCompleteness(result.completeness)

      // 添加AI回应
      const assistantMsg: ProfileChatMessage = {
        id: `build-${Date.now()}-assistant`,
        role: 'assistant',
        content: result.response,
      }
      setChatMessages((prev) => [...prev, assistantMsg])

      // 更新下一个问题
      if (result.next_questions && result.next_questions.length > 0) {
        const nextQ = result.next_questions[0]
        setCurrentDimension(nextQ.dimension)
        setCurrentOptions(nextQ.options || [])
        setTimeout(() => {
          setChatMessages(prev => [
            ...prev,
            {
              id: `build-${Date.now()}-q`,
              role: 'assistant',
              content: nextQ.question + (nextQ.options?.length ? '\n\n' + nextQ.options.map((o: string, i: number) => `${i + 1}. ${o}`).join('\n') : ''),
            },
          ])
        }, 500)
      } else {
        setCurrentDimension('')
        setCurrentOptions([])
      }

      // 刷新画像数据
      fetchData()
      setBuildStatus('')
    } catch (err) {
      const errorMsg: ProfileChatMessage = {
        id: `build-${Date.now()}-err`,
        role: 'assistant',
        content: '抱歉，处理你的回答时出了点问题。请再试一次，或者换一种方式回答。',
      }
      setChatMessages((prev) => [...prev, errorMsg])
      setBuildStatus('')
    } finally {
      setIsChatStreaming(false)
    }
  }

  if (isLoading) {
    return (
      <div className="flex-1 p-6 space-y-6 overflow-y-auto">
        <Skeleton className="h-8 w-48" />
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <Skeleton className="h-64" />
          <Skeleton className="h-64 lg:col-span-2" />
        </div>
      </div>
    )
  }

  if (error && !profile) {
    return (
      <div className="flex-1 flex flex-col items-center justify-center gap-4">
        <p className="text-sm text-red-500">{error}</p>
        <Button onClick={fetchData} variant="outline" size="sm">
          重试
        </Button>
      </div>
    )
  }

  if (isBuilding) {
    return (
      <div className="flex flex-col h-full">
        <header className="px-6 h-16 border-b border-[rgb(var(--border))] bg-[rgb(var(--card))] flex items-center justify-between shrink-0">
          <div className="flex items-center gap-3">
            <Button variant="ghost" size="sm" onClick={() => setIsBuilding(false)}>
              <ArrowLeft className="w-4 h-4 mr-1" />
              返回
            </Button>
            <div className="h-5 w-px bg-[rgb(var(--border))]" />
            <div className="flex items-center gap-2">
              <div className="flex items-center justify-center w-7 h-7 rounded-lg bg-[rgb(var(--primary))]/10">
                <Brain className="w-4 h-4 text-[rgb(var(--primary))]" />
              </div>
              <h2 className="text-base font-semibold text-[rgb(var(--foreground))]">
                画像构建
              </h2>
            </div>
          </div>
          <div className="flex items-center gap-3">
            {guidedCompleteness > 0 && (
              <div className="flex items-center gap-2">
                <span className="text-xs text-[rgb(var(--muted-foreground))]">完整度</span>
                <div className="w-24 h-1.5 rounded-full bg-[rgb(var(--muted))]">
                  <div
                    className="h-full rounded-full bg-gradient-to-r from-indigo-500 to-purple-500 transition-all duration-500"
                    style={{ width: `${guidedCompleteness * 100}%` }}
                  />
                </div>
                <span className="text-xs font-medium text-[rgb(var(--primary))]">
                  {Math.round(guidedCompleteness * 100)}%
                </span>
              </div>
            )}
            {buildStatus && (
              <Badge variant="primary" className="animate-pulse">
                {buildStatus}
              </Badge>
            )}
          </div>
        </header>

        <div className="flex-1 overflow-y-auto bg-[rgb(var(--background))]">
          <div className="max-w-2xl mx-auto px-4 py-8 space-y-5">
            {chatMessages.map((msg, idx) => (
              <div
                key={msg.id}
                className={cn(
                  'flex gap-3 animate-fade-in',
                  msg.role === 'user' && 'flex-row-reverse',
                )}
              >
                <div
                  className={cn(
                    'flex items-center justify-center w-9 h-9 rounded-full shrink-0 shadow-sm',
                    msg.role === 'assistant'
                      ? 'bg-gradient-to-br from-indigo-500 to-purple-600'
                      : 'bg-[rgb(var(--accent))]',
                  )}
                >
                  {msg.role === 'assistant' ? (
                    <Bot className="w-5 h-5 text-white" />
                  ) : (
                    <Avatar className="w-5 h-5">
                      {user?.avatar && <AvatarImage src={user.avatar} alt={user?.name || 'U'} />}
                      <AvatarFallback className="bg-gradient-to-br from-accent-400 to-accent-500 text-white text-[10px] font-medium">
                        {(user?.name || 'U').charAt(0).toUpperCase()}
                      </AvatarFallback>
                    </Avatar>
                  )}
                </div>
                <div
                  className={cn(
                    'max-w-[75%] rounded-2xl px-5 py-3.5 shadow-sm',
                    msg.role === 'assistant'
                      ? 'bg-[rgb(var(--card))] border border-[rgb(var(--border))]'
                      : 'bg-gradient-to-r from-indigo-600 to-purple-600 text-white',
                  )}
                >
                  {msg.role === 'user' ? (
                    <p className="text-sm whitespace-pre-wrap">{msg.content}</p>
                  ) : (
                    <div className="text-sm leading-relaxed">
                      <MarkdownRenderer content={msg.content} />
                    </div>
                  )}
                </div>
              </div>
            ))}

            {isChatStreaming && (
              <div className="flex gap-3 animate-fade-in">
                <div className="flex items-center justify-center w-9 h-9 rounded-full shrink-0 bg-gradient-to-br from-indigo-500 to-purple-600 shadow-sm">
                  <Bot className="w-5 h-5 text-white" />
                </div>
                <div className="rounded-2xl px-5 py-4 bg-[rgb(var(--card))] border border-[rgb(var(--border))] shadow-sm">
                  <div className="flex items-center gap-2">
                    <div className="flex gap-1">
                      <span className="w-2 h-2 rounded-full bg-[rgb(var(--primary))] animate-bounce" style={{ animationDelay: '0ms' }} />
                      <span className="w-2 h-2 rounded-full bg-[rgb(var(--primary))] animate-bounce" style={{ animationDelay: '150ms' }} />
                      <span className="w-2 h-2 rounded-full bg-[rgb(var(--primary))] animate-bounce" style={{ animationDelay: '300ms' }} />
                    </div>
                    <span className="text-xs text-[rgb(var(--muted-foreground))]">思考中...</span>
                  </div>
                </div>
              </div>
            )}

            <div ref={chatEndRef} />
          </div>
        </div>

        <div className="border-t border-[rgb(var(--border))] bg-[rgb(var(--card))] p-4 shrink-0">
          <div className="max-w-2xl mx-auto">
            {/* 快捷选项 */}
            {currentOptions.length > 0 && !isChatStreaming && (
              <div className="flex flex-wrap gap-2 mb-3">
                {currentOptions.map((opt, i) => (
                  <button
                    key={i}
                    onClick={() => { setChatInput(opt); setTimeout(() => handleChatSend(), 50) }}
                    className="px-4 py-2 rounded-xl text-sm border border-[rgb(var(--primary))]/20 bg-[rgb(var(--primary))]/5 text-[rgb(var(--primary))] hover:bg-[rgb(var(--primary))]/10 hover:border-[rgb(var(--primary))]/40 transition-all duration-200 font-medium"
                  >
                    {opt}
                  </button>
                ))}
              </div>
            )}

            <div className="flex items-center gap-3">
              <Input
                value={chatInput}
                onChange={(e) => setChatInput(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && !e.shiftKey && handleChatSend()}
                placeholder={currentDimension ? '输入你的回答，或点击上方选项...' : '输入消息...'}
                disabled={isChatStreaming}
                className="flex-1 rounded-xl"
              />
              <Button
                onClick={handleChatSend}
                disabled={!chatInput.trim() || isChatStreaming}
                size="sm"
                className="shrink-0 rounded-xl bg-gradient-to-r from-indigo-600 to-purple-600 hover:from-indigo-700 hover:to-purple-700"
              >
                {isChatStreaming ? <Loader2 className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
              </Button>
            </div>
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className="flex-1 overflow-y-auto">
      <header className="px-6 h-16 border-b border-[rgb(var(--border))] bg-[rgb(var(--card))] flex items-center justify-between shrink-0">
        <div className="flex items-center gap-2">
          <Avatar className="w-5 h-5">
            {user?.avatar && <AvatarImage src={user.avatar} alt={user?.name || 'U'} />}
            <AvatarFallback className="bg-gradient-to-br from-accent-400 to-accent-500 text-white text-[10px] font-medium">
              {(user?.name || 'U').charAt(0).toUpperCase()}
            </AvatarFallback>
          </Avatar>
          <h2 className="text-lg font-semibold font-serif text-[rgb(var(--foreground))]">
            学习画像
          </h2>
        </div>
        <div className="flex items-center gap-2">
          <Button size="sm" variant="outline" className="gap-2" onClick={handleSyncBehavior} disabled={isSyncing}>
            {isSyncing ? <Loader2 className="w-4 h-4 animate-spin" /> : <RefreshCw className="w-4 h-4" />}
            同步学习数据
          </Button>
          <Button size="sm" variant="outline" className="gap-2 text-red-600 hover:text-red-700 border-red-200 hover:border-red-300" onClick={handleResetProfile}>
            <Trash2 className="w-4 h-4" />
            重新构建
          </Button>
          <Button size="sm" className="gap-2" onClick={handleStartBuilding}>
            <Play className="w-4 h-4" />
            开始画像构建
          </Button>
        </div>
      </header>

      {error && (
        <div className="mx-6 mt-4 flex items-center gap-2 px-4 py-2 rounded-lg bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 text-sm text-red-600 dark:text-red-400">
          <span>{error}</span>
          <button onClick={() => setError(null)} className="underline hover:no-underline">
            关闭
          </button>
        </div>
      )}

      {syncMessage && (
        <div className="mx-6 mt-4 flex items-center gap-2 px-4 py-2 rounded-lg bg-green-50 dark:bg-green-900/20 border border-green-200 dark:border-green-800 text-sm text-green-600 dark:text-green-400">
          <span>{syncMessage}</span>
        </div>
      )}

      <div className="p-6 space-y-6 max-w-5xl mx-auto">
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <Card className="lg:col-span-1">
            <CardHeader>
              <CardTitle className="flex items-center gap-2 font-serif">
                <Brain className="w-5 h-5 text-[rgb(var(--primary))]" />
                能力雷达图
              </CardTitle>
            </CardHeader>
            <CardContent className="flex justify-center">
              {radarLabels.length > 0 && radarData.length > 0 ? (
                <RadarChart labels={radarLabels} data={radarData} />
              ) : (
                <div className="text-center py-8">
                  <Brain className="w-10 h-10 text-[rgb(var(--muted-foreground))] mx-auto mb-3 opacity-30" />
                  <p className="text-sm text-[rgb(var(--muted-foreground))]">
                    暂无能力数据
                  </p>
                  <p className="text-xs text-[rgb(var(--muted-foreground))] mt-1 opacity-70">
                    点击"开始画像构建"建立你的学习画像
                  </p>
                </div>
              )}
            </CardContent>
          </Card>

          <Card className="lg:col-span-2">
            <CardHeader>
              <CardTitle className="flex items-center gap-2 font-serif">
                <Target className="w-5 h-5 text-[rgb(var(--primary))]" />
                基本信息
              </CardTitle>
            </CardHeader>
            <CardContent>
              {profile && (
                <div className="flex gap-6">
                  <div className="shrink-0">
                    <AvatarUpload
                      currentAvatar={user?.avatar}
                      name={profile.name || user?.username || '用户'}
                      onAvatarChange={handleAvatarChange}
                      size="lg"
                    />
                  </div>
                  <div className="flex-1 space-y-0.5">
                    <EditableField label="姓名" value={profile.name} onSave={(v) => handleFieldSave('name', v)} />
                    <SelectField label="认知风格" value={profile.cognitive_style} displayValue={profile.cognitive_style_cn} options={COGNITIVE_STYLE_OPTIONS} onSave={(v) => handleFieldSave('cognitive_style', v)} />
                    <SelectField label="学习节奏" value={profile.learning_pace} displayValue={profile.learning_pace_cn} options={LEARNING_PACE_OPTIONS} onSave={(v) => handleFieldSave('learning_pace', v)} />
                    <EditableField label="备注" value={profile.notes} onSave={(v) => handleFieldSave('notes', v)} />
                    <div className="flex items-center justify-between py-1.5">
                      <span className="text-sm text-[rgb(var(--muted-foreground))]">总交互次数</span>
                      <span className="text-sm font-medium text-[rgb(var(--foreground))]">{profile.total_interactions}</span>
                    </div>
                  </div>
                </div>
              )}

              {profile && Object.keys(profile.knowledge_level).length > 0 && (() => {
                const META_KEYS = ['level', 'known_concepts', 'weak_concepts', 'completeness', 'error_prone_areas', 'asked_dimensions']
                const LEVEL_NUM: Record<string, number> = { '入门': 25, '中等': 50, '进阶': 75, '精通': 100 }
                const COURSE_SUBTOPICS: Record<string, string[]> = {
                  '操作系统': ['进程管理', '进程调度', '内存管理', '文件系统', '死锁', '线程', '同步', 'I/O'],
                  '软件工程': ['需求分析', '设计模式', '测试', '项目管理', '项目实践', '软件项目实践'],
                  '数据结构': ['树结构', '链表', '二叉树', '图', '栈', '队列', '哈希表'],
                  '算法': ['排序算法', '搜索算法', '动态规划', '贪心算法', '分治'],
                  '数据库系统': ['SQL', '关系模型', '事务', '索引', '范式'],
                  '计算机网络': ['TCP/IP', 'HTTP', '路由', '传输层', '应用层'],
                  '面向对象程序设计': ['封装', '继承', '多态', '设计模式'],
                  '计算机组成原理': ['指令系统', '流水线', '存储器', '总线'],
                  '编译原理': ['词法分析', '语法分析', '语义分析', '代码生成'],
                  '人工智能': ['搜索', '推理', '机器学习', '神经网络'],
                  '机器学习': ['监督学习', '无监督学习', '深度学习', '强化学习'],
                  '离散数学': ['集合论', '图论', '逻辑', '代数结构'],
                  '线性代数': ['矩阵', '向量空间', '特征值', '线性变换'],
                  '概率论与数理统计': ['概率', '分布', '假设检验', '回归'],
                  '微积分': ['极限', '导数', '积分', '级数'],
                }
                const allEntries = Object.entries(profile.knowledge_level).filter(([k]) => !META_KEYS.includes(k))
                const courseSet = new Set(profile.courses_enrolled || [])
                const subtopicToCourse = new Map<string, string>()
                for (const [course, subs] of Object.entries(COURSE_SUBTOPICS)) {
                  for (const sub of subs) {
                    subtopicToCourse.set(sub, course)
                  }
                }

                const courseMap = new Map<string, Map<string, unknown>>()

                for (const [key, val] of allEntries) {
                  if (courseSet.has(key)) {
                    if (!courseMap.has(key)) courseMap.set(key, new Map())
                    const isDict = typeof val === 'object' && val !== null
                    if (isDict) {
                      for (const [sk, sv] of Object.entries(val as Record<string, unknown>)) {
                        if (sk !== 'level') courseMap.get(key)!.set(sk, sv)
                      }
                    }
                    courseMap.get(key)!.set('__level__', val)
                  } else if (subtopicToCourse.has(key)) {
                    const course = subtopicToCourse.get(key)!
                    if (courseSet.has(course)) {
                      if (!courseMap.has(course)) courseMap.set(course, new Map())
                      courseMap.get(course)!.set(key, val)
                      if (!courseMap.get(course)!.has('__level__')) {
                        courseMap.get(course)!.set('__level__', val)
                      }
                    }
                  }
                }

                const getLevelInfo = (val: unknown) => {
                  const isDict = typeof val === 'object' && val !== null
                  const levelStr = isDict
                    ? String((val as Record<string, unknown>).level ?? '中等')
                    : typeof val === 'number' ? `${val}%` : String(val)
                  const numVal = typeof val === 'number' ? val : (LEVEL_NUM[levelStr] ?? 50)
                  return { levelStr, numVal }
                }

                return (
                  <div className="pt-4 mt-4 border-t border-[rgb(var(--border))]">
                    <p className="text-sm font-medium text-[rgb(var(--foreground))] mb-3 flex items-center gap-1.5">
                      <BookOpen className="w-4 h-4 text-[rgb(var(--primary))]" />
                      知识掌握度
                    </p>

                    {courseMap.size > 0 && (
                      <div className="space-y-2 mb-3">
                        <p className="text-xs text-[rgb(var(--muted-foreground))] font-medium uppercase tracking-wider">课程掌握度</p>
                        {Array.from(courseMap.entries()).map(([courseName, items]) => {
                          const levelVal = items.get('__level__')
                          items.delete('__level__')
                          const { levelStr, numVal } = getLevelInfo(levelVal)
                          const subItems = Array.from(items.entries())
                          return (
                            <KnowledgeCourseCard key={courseName} name={courseName} levelStr={levelStr} numVal={numVal} subItems={subItems as [string, unknown][]} />
                          )
                        })}
                      </div>
                    )}

                    {heatmapData && heatmapData.total_knowledge_points > 0 && (
                      <div className="mt-4 pt-4 border-t border-[rgb(var(--border))]">
                        <KTHeatmap data={heatmapData} />
                      </div>
                    )}

                  </div>
                )
              })()}
            </CardContent>
          </Card>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 font-serif">
                <Star className="w-5 h-5 text-[rgb(var(--accent))]" />
                优势与待提升
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {profile && (
                <>
                  <div>
                    <p className="text-sm font-medium text-[rgb(var(--primary))] mb-2 flex items-center gap-1">
                      <TrendingUp className="w-4 h-4" />
                      优势
                    </p>
                    {profile.strengths.length > 0 ? (
                      <div className="flex flex-wrap gap-2">
                        {profile.strengths.map((s) => (
                          <Badge key={s} variant="success">{s}</Badge>
                        ))}
                      </div>
                    ) : (
                      <p className="text-xs text-[rgb(var(--muted-foreground))]">完成画像构建后自动分析</p>
                    )}
                  </div>
                  <div>
                    <p className="text-sm font-medium text-red-600 mb-2 flex items-center gap-1">
                      <TrendingUp className="w-4 h-4 rotate-180" />
                      待提升
                    </p>
                    {profile.weaknesses.length > 0 ? (
                      <div className="flex flex-wrap gap-2">
                        {profile.weaknesses.map((w) => (
                          <Badge key={w} variant="danger">{w}</Badge>
                        ))}
                      </div>
                    ) : (
                      <p className="text-xs text-[rgb(var(--muted-foreground))]">完成画像构建后自动分析</p>
                    )}
                  </div>
                </>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 font-serif">
                <BookOpen className="w-5 h-5 text-[rgb(var(--primary))]" />
                学习概况
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {profile && (
                <>
                  <div>
                    <p className="text-sm font-medium text-[rgb(var(--foreground))] mb-2 flex items-center gap-1">
                      <Target className="w-4 h-4 text-[rgb(var(--primary))]" />
                      学习目标
                    </p>
                    {profile.goals.length > 0 ? (
                      <ul className="space-y-1">
                        {profile.goals.map((g, i) => (
                          <li key={i} className="text-sm text-[rgb(var(--muted-foreground))] flex items-start gap-2">
                            <span className="text-[rgb(var(--primary))] mt-1">&bull;</span>
                            {g}
                          </li>
                        ))}
                      </ul>
                    ) : (
                      <p className="text-xs text-[rgb(var(--muted-foreground))]">完成画像构建后自动分析</p>
                    )}
                  </div>
                  <div>
                    <p className="text-sm font-medium text-[rgb(var(--foreground))] mb-2 flex items-center gap-1">
                      <Clock className="w-4 h-4 text-[rgb(var(--accent))]" />
                      当前课程
                    </p>
                    {profile.courses_enrolled.length > 0 ? (
                      <div className="flex flex-wrap gap-2">
                        {profile.courses_enrolled.map((c) => (
                          <Badge key={c} variant="primary">{c}</Badge>
                        ))}
                      </div>
                    ) : (
                      <p className="text-xs text-[rgb(var(--muted-foreground))]">完成画像构建后自动分析</p>
                    )}
                  </div>
                  <div>
                    <p className="text-sm font-medium text-[rgb(var(--foreground))] mb-2 flex items-center gap-1">
                      <Lightbulb className="w-4 h-4 text-[rgb(var(--accent))]" />
                      偏好资源类型
                    </p>
                    {profile.preferred_resources.length > 0 ? (
                      <div className="flex flex-wrap gap-2">
                        {profile.preferred_resources.map((t) => (
                          <Badge key={t} variant="accent">{resourceTypeLabel(t)}</Badge>
                        ))}
                      </div>
                    ) : (
                      <p className="text-xs text-[rgb(var(--muted-foreground))]">完成画像构建后自动分析</p>
                    )}
                  </div>
                </>
              )}
            </CardContent>
          </Card>
        </div>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 font-serif">
              <TrendingUp className="w-5 h-5 text-[rgb(var(--primary))]" />
              综合评估摘要
            </CardTitle>
          </CardHeader>
          <CardContent>
            {summary ? (
              <MarkdownRenderer content={summary} />
            ) : (
              <div className="text-center py-4">
                <TrendingUp className="w-8 h-8 text-[rgb(var(--muted-foreground))] mx-auto mb-2 opacity-30" />
                <p className="text-sm text-[rgb(var(--muted-foreground))]">
                  暂无评估摘要
                </p>
                <p className="text-xs text-[rgb(var(--muted-foreground))] mt-1 opacity-70">
                  点击"开始画像构建"让AI分析你的学习情况
                </p>
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  )
}
