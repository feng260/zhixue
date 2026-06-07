﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿'use client'

import { useState, useEffect, useCallback, useRef } from 'react'
import {
  Map,
  CheckCircle2,
  Circle,
  Clock,
  Loader2,
  Play,
  Sparkles,
  ChevronDown,
  ChevronRight,
  BookOpen,
  Lightbulb,
  Target,
  ArrowRight,
  X,
} from 'lucide-react'
import {
  getLearningPath,
  generateLearningPathStream,
  updateNodeProgress,
  explainConcept,
  getCourses,
  type LearningPathData,
  type PathNode,
  type StreamChunk,
  type ConceptExplanation,
} from '@/lib/api'
import { useSubscription } from '@/lib/subscription'
import UpgradePrompt from '@/components/UpgradePrompt'
import { Card, CardContent } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Progress } from '@/components/ui/progress'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { cn } from '@/lib/utils'
import { DEFAULT_COURSE_OPTIONS, difficultyLabel } from '@/lib/constants'

const statusConfig = {
  not_started: { label: '未开始', color: 'text-[rgb(var(--muted-foreground))]', bgColor: 'bg-[rgb(var(--card))]', borderColor: 'border-[rgb(var(--border))]', dotColor: 'bg-[rgb(var(--muted-foreground))]' },
  in_progress: { label: '进行中', color: 'text-[rgb(var(--primary))]', bgColor: 'bg-primary-50 dark:bg-primary-900/10', borderColor: 'border-primary-300 dark:border-primary-700', dotColor: 'bg-[rgb(var(--primary))]' },
  completed: { label: '已完成', color: 'text-[rgb(var(--primary))]', bgColor: 'bg-primary-50 dark:bg-primary-900/10', borderColor: 'border-primary-300 dark:border-primary-700', dotColor: 'bg-[rgb(var(--primary))]' },
}



const typeLabels: Record<string, { label: string; icon: typeof BookOpen }> = {
  learning: { label: '理论学习', icon: BookOpen },
  reading: { label: '阅读理解', icon: BookOpen },
  practice: { label: '实践练习', icon: Target },
  discussion: { label: '讨论交流', icon: Lightbulb },
  evaluation: { label: '评估测试', icon: Target },
}

interface NodeDetailPanelProps {
  node: PathNode
  courseName: string
  onClose: () => void
  onStartLearning: () => void
  onComplete: () => void
}

function NodeDetailPanel({ node, courseName, onClose, onStartLearning, onComplete }: NodeDetailPanelProps) {
  const [explanation, setExplanation] = useState<ConceptExplanation | null>(null)
  const [isLoadingExplanation, setIsLoadingExplanation] = useState(false)
  const [explanationError, setExplanationError] = useState<string | null>(null)
  const panelRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (panelRef.current && !panelRef.current.contains(e.target as Node)) {
        onClose()
      }
    }
    document.addEventListener('mousedown', handleClickOutside)
    return () => document.removeEventListener('mousedown', handleClickOutside)
  }, [onClose])

  const handleExplain = async () => {
    if (explanation) return
    setIsLoadingExplanation(true)
    setExplanationError(null)
    try {
      const res = await explainConcept(node.title, 'medium')
      setExplanation(res.explanation)
    } catch (err) {
      setExplanationError(err instanceof Error ? err.message : '获取解释失败')
    } finally {
      setIsLoadingExplanation(false)
    }
  }

  const typeInfo = typeLabels[node.type] || typeLabels.learning
  const TypeIcon = typeInfo.icon

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm animate-fade-in" onClick={onClose}>
      <div
        ref={panelRef}
        className="w-full max-w-2xl max-h-[85vh] mx-4 bg-[rgb(var(--card))] rounded-2xl border border-[rgb(var(--border))] shadow-2xl overflow-hidden flex flex-col animate-fade-in"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between px-6 py-4 border-b border-[rgb(var(--border))]">
          <div className="flex items-center gap-3">
            <div className={cn(
              'w-10 h-10 rounded-xl flex items-center justify-center',
              node.status === 'completed' ? 'bg-green-100 dark:bg-green-900/30' :
              node.status === 'in_progress' ? 'bg-primary-100 dark:bg-primary-900/30' :
              'bg-[rgb(var(--muted))]'
            )}>
              <TypeIcon className={cn(
                'w-5 h-5',
                node.status === 'completed' ? 'text-green-600 dark:text-green-400' :
                node.status === 'in_progress' ? 'text-[rgb(var(--primary))]' :
                'text-[rgb(var(--muted-foreground))]'
              )} />
            </div>
            <div>
              <h3 className="text-lg font-semibold text-[rgb(var(--foreground))] font-serif">{node.title}</h3>
              <p className="text-xs text-[rgb(var(--muted-foreground))]">{courseName} · {typeInfo.label}</p>
            </div>
          </div>
          <button onClick={onClose} className="p-2 rounded-lg hover:bg-[rgb(var(--muted))] transition-colors">
            <X className="w-5 h-5 text-[rgb(var(--muted-foreground))]" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto px-6 py-5 space-y-5">
          <div className="flex flex-wrap gap-2">
            <Badge variant={node.status === 'completed' ? 'success' : node.status === 'in_progress' ? 'primary' : 'default'} size="sm">
              {statusConfig[node.status].label}
            </Badge>
            <Badge variant="accent" size="sm">
              难度 {difficultyLabel(node.difficulty) || node.difficulty}
            </Badge>
            <Badge variant="outline" size="sm">
              <Clock className="w-3 h-3 mr-1" />
              预计 {node.estimated_time} 分钟
            </Badge>
            {node.time_spent != null && (
              <Badge variant="outline" size="sm">
                已用 {node.time_spent} 分钟
              </Badge>
            )}
          </div>

          <div className="space-y-2">
              <h4 className="text-sm font-semibold text-[rgb(var(--foreground))] flex items-center gap-2">
                <Target className="w-4 h-4 text-[rgb(var(--primary))]" />
                学习目标
              </h4>
              <div className="pl-6">
                {node.learning_objectives?.length ? (
                  <ul className="space-y-1">
                    {node.learning_objectives.map((obj, i) => (
                      <li key={i} className="text-sm text-[rgb(var(--muted-foreground))] flex items-start gap-2">
                        <span className="text-[rgb(var(--primary))] mt-1 shrink-0">&bull;</span>
                        {obj}
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-sm text-[rgb(var(--muted-foreground))] leading-relaxed">
                    {node.description}
                  </p>
                )}
              </div>
            </div>

            {node.resource_suggestions && node.resource_suggestions.length > 0 && (
              <div className="space-y-2">
                <h4 className="text-sm font-semibold text-[rgb(var(--foreground))] flex items-center gap-2">
                  <BookOpen className="w-4 h-4 text-[rgb(var(--accent))]" />
                  学习资源
                </h4>
                <div className="flex flex-wrap gap-2 pl-6">
                  {node.resource_suggestions!.map((res) => (
                    <Badge key={res} variant="outline" size="sm">{res}</Badge>
                  ))}
                </div>
              </div>
            )}

            {node.prerequisites.length > 0 && (
              <div className="space-y-2">
                <h4 className="text-sm font-semibold text-[rgb(var(--foreground))] flex items-center gap-2">
                  <ArrowRight className="w-4 h-4 text-[rgb(var(--primary))]" />
                  前置知识
                </h4>
                <div className="flex flex-wrap gap-2 pl-6">
                  {node.prerequisites.map((prereq) => (
                    <Badge key={prereq} variant="outline" size="sm">{prereq}</Badge>
                  ))}
                </div>
              </div>
            )}

            <div className="space-y-2">
              <h4 className="text-sm font-semibold text-[rgb(var(--foreground))] flex items-center gap-2">
                <Lightbulb className="w-4 h-4 text-amber-500" />
                概念解读
              </h4>
              <div className="pl-6">
                {!explanation && !isLoadingExplanation && !explanationError && (
                  <Button variant="outline" size="sm" onClick={handleExplain} className="gap-2">
                    <Lightbulb className="w-4 h-4" />
                    点击获取概念解读
                  </Button>
                )}
                {isLoadingExplanation && (
                  <div className="flex items-center gap-2 text-sm text-[rgb(var(--muted-foreground))]">
                    <Loader2 className="w-4 h-4 animate-spin" />
                    正在生成概念解读...
                  </div>
                )}
                {explanationError && (
                  <div className="text-sm text-red-500">{explanationError}</div>
                )}
                {explanation && (
                  <div className="space-y-3 bg-[rgb(var(--muted))] rounded-lg p-4">
                    {explanation.definition && (
                      <div>
                        <p className="text-xs font-semibold text-[rgb(var(--primary))] mb-1">概念定义</p>
                        <p className="text-sm text-[rgb(var(--foreground))] leading-relaxed">{explanation.definition}</p>
                      </div>
                    )}
                    {explanation.importance && (
                      <div>
                        <p className="text-xs font-semibold text-[rgb(var(--primary))] mb-1">为什么重要</p>
                        <p className="text-sm text-[rgb(var(--foreground))] leading-relaxed">{explanation.importance}</p>
                      </div>
                    )}
                    {explanation.analogy && (
                      <div>
                        <p className="text-xs font-semibold text-[rgb(var(--primary))] mb-1">形象理解</p>
                        <p className="text-sm text-[rgb(var(--foreground))] leading-relaxed italic">{explanation.analogy}</p>
                      </div>
                    )}
                    {explanation.key_points.length > 0 && (
                      <div>
                        <p className="text-xs font-semibold text-[rgb(var(--primary))] mb-1">核心要点</p>
                        <ul className="list-disc list-inside space-y-0.5">
                          {explanation.key_points.map((point, i) => (
                            <li key={i} className="text-sm text-[rgb(var(--foreground))]">{point}</li>
                          ))}
                        </ul>
                      </div>
                    )}
                    {explanation.diagram_description && (
                      <div>
                        <p className="text-xs font-semibold text-[rgb(var(--primary))] mb-1">图解结构</p>
                        <p className="text-sm text-[rgb(var(--foreground))] leading-relaxed">{explanation.diagram_description}</p>
                      </div>
                    )}
                    {explanation.simple_example && (
                      <div>
                        <p className="text-xs font-semibold text-[rgb(var(--primary))] mb-1">简单例子</p>
                        <p className="text-sm text-[rgb(var(--foreground))] leading-relaxed">{explanation.simple_example}</p>
                      </div>
                    )}
                    {explanation.advanced_example && (
                      <div>
                        <p className="text-xs font-semibold text-[rgb(var(--primary))] mb-1">进阶例子</p>
                        <p className="text-sm text-[rgb(var(--foreground))] leading-relaxed">{explanation.advanced_example}</p>
                      </div>
                    )}
                    {explanation.common_misconceptions.length > 0 && (
                      <div>
                        <p className="text-xs font-semibold text-amber-600 mb-1">常见误区</p>
                        <ul className="space-y-1">
                          {explanation.common_misconceptions.map((m, i) => (
                            <li key={i} className="text-sm text-[rgb(var(--foreground))] flex items-start gap-2">
                              <span className="text-amber-500 mt-1 shrink-0">!</span>
                              {m}
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}
                    {explanation.related_concepts.length > 0 && (
                      <div>
                        <p className="text-xs font-semibold text-[rgb(var(--primary))] mb-1">关联概念</p>
                        <div className="flex flex-wrap gap-1.5">
                          {explanation.related_concepts.map((c) => (
                            <Badge key={c} variant="primary" size="sm">{c}</Badge>
                          ))}
                        </div>
                      </div>
                    )}
                    {explanation.check_questions.length > 0 && (
                      <div>
                        <p className="text-xs font-semibold text-[rgb(var(--primary))] mb-1">自我检测</p>
                        <ul className="space-y-1">
                          {explanation.check_questions.map((q, i) => (
                            <li key={i} className="text-sm text-[rgb(var(--foreground))] flex items-start gap-2">
                              <span className="text-[rgb(var(--primary))] mt-1 shrink-0">{i + 1}.</span>
                              {q}
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}
                  </div>
                )}
              </div>
            </div>

            {node.status === 'completed' && node.score != null && (
              <div className="space-y-2">
                <h4 className="text-sm font-semibold text-[rgb(var(--foreground))]">学习成果</h4>
                <div className="pl-6">
                  <Badge variant="success" size="md">得分：{node.score}分</Badge>
                </div>
              </div>
            )}
        </div>

        <div className="px-6 py-4 border-t border-[rgb(var(--border))] bg-[rgb(var(--muted))]/30 flex items-center justify-between">
          <div className="text-xs text-[rgb(var(--muted-foreground))]">
            {node.status === 'not_started' && '准备好开始学习了吗？'}
            {node.status === 'in_progress' && '继续学习，完成后可标记为已完成'}
            {node.status === 'completed' && '恭喜完成本节学习！'}
          </div>
          <div className="flex items-center gap-2">
            {node.status === 'not_started' && (
              <Button size="sm" onClick={onStartLearning} className="gap-2">
                <Play className="w-4 h-4" />
                开始学习
              </Button>
            )}
            {node.status === 'in_progress' && (
              <>
                <Button variant="outline" size="sm" onClick={onStartLearning} className="gap-2">
                  继续学习
                </Button>
                <Button size="sm" onClick={onComplete} className="gap-2">
                  <CheckCircle2 className="w-4 h-4" />
                  标记完成
                </Button>
              </>
            )}
            {node.status === 'completed' && (
              <Button variant="outline" size="sm" onClick={onStartLearning} className="gap-2">
                <BookOpen className="w-4 h-4" />
                复习
              </Button>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}

function PathNodeItem({
  node,
  isLast,
  onToggleStatus,
  onClickNode,
}: {
  node: PathNode
  isLast: boolean
  onToggleStatus: (nodeId: string, currentStatus: PathNode['status']) => void
  onClickNode: (node: PathNode) => void
}) {
  const config = statusConfig[node.status]
  const typeInfo = typeLabels[node.type] || typeLabels.learning
  const TypeIcon = typeInfo.icon

  return (
    <div className="flex gap-4 animate-fade-in">
      <div className="flex flex-col items-center">
        <button
          onClick={(e) => { e.stopPropagation(); onToggleStatus(node.id, node.status) }}
          className={cn(
            'flex items-center justify-center w-8 h-8 rounded-full border-2 shrink-0 transition-all duration-200',
            node.status === 'completed' && 'bg-[rgb(var(--primary))] border-[rgb(var(--primary))] text-[rgb(var(--primary-foreground))]',
            node.status === 'in_progress' && 'bg-[rgb(var(--primary))] border-[rgb(var(--primary))] text-[rgb(var(--primary-foreground))]',
            node.status === 'not_started' && 'border-[rgb(var(--border))] bg-[rgb(var(--card))] hover:border-primary-400',
          )}
        >
          {node.status === 'completed' ? (
            <CheckCircle2 className="w-4 h-4" />
          ) : node.status === 'in_progress' ? (
            <Circle className="w-4 h-4 text-[rgb(var(--primary-foreground))] fill-[rgb(var(--primary-foreground))]" />
          ) : (
            <Circle className="w-4 h-4 text-[rgb(var(--muted-foreground))]" />
          )}
        </button>
        {!isLast && (
          <div
            className={cn(
              'w-0.5 flex-1 min-h-[2rem] my-1',
              node.status === 'completed' ? 'bg-primary-300' : node.status === 'in_progress' ? 'bg-primary-300' : 'bg-[rgb(var(--border))]',
            )}
          />
        )}
      </div>

      <div className="flex-1 pb-8">
        <Card
          hover
          padding="sm"
          className={cn('ml-1 cursor-pointer group', config.borderColor)}
          onClick={() => onClickNode(node)}
        >
          <div className="flex items-start justify-between mb-2">
            <div className="flex-1">
              <h4 className="text-sm font-semibold text-[rgb(var(--foreground))] flex items-center gap-2 font-serif group-hover:text-[rgb(var(--primary))] transition-colors">
                <TypeIcon className="w-4 h-4 shrink-0 opacity-60" />
                {node.title}
                {node.status === 'completed' && node.score != null && (
                  <Badge variant="success" size="sm">{node.score}分</Badge>
                )}
              </h4>
              <p className="text-xs text-[rgb(var(--muted-foreground))] mt-1">
                {node.description}
              </p>
            </div>
            <div className="flex items-center gap-2 shrink-0 ml-2">
              <Badge
                variant={node.status === 'completed' ? 'success' : node.status === 'in_progress' ? 'primary' : 'default'}
                size="sm"
              >
                {config.label}
              </Badge>
              <span className="flex items-center gap-1 text-xs text-[rgb(var(--muted-foreground))]">
                <Clock className="w-3 h-3" />
                {node.estimated_time}分钟
              </span>
            </div>
          </div>

          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Badge variant="accent" size="sm">
                难度 {difficultyLabel(node.difficulty) || node.difficulty}
              </Badge>
              <Badge variant="outline" size="sm">
                {typeInfo.label}
              </Badge>
              {node.time_spent != null && (
                <span className="text-xs text-[rgb(var(--muted-foreground))]">
                  已用 {node.time_spent}分钟
                </span>
              )}
            </div>
            <div className="flex items-center gap-1 text-xs text-[rgb(var(--muted-foreground))] opacity-0 group-hover:opacity-100 transition-opacity">
              点击查看详情
              <ChevronRight className="w-3 h-3" />
            </div>
          </div>

          {node.status === 'not_started' && (
            <div className="mt-3 pt-3 border-t border-[rgb(var(--border))]/50">
              <Button variant="outline" size="sm" className="w-full gap-2" onClick={(e) => { e.stopPropagation(); onClickNode(node) }}>
                <Play className="w-4 h-4" />
                开始学习
              </Button>
            </div>
          )}
          {node.status === 'in_progress' && (
            <div className="mt-3 pt-3 border-t border-[rgb(var(--border))]/50">
              <Button size="sm" className="w-full gap-2" onClick={(e) => { e.stopPropagation(); onClickNode(node) }}>
                继续学习
                <ArrowRight className="w-4 h-4" />
              </Button>
            </div>
          )}
        </Card>
      </div>
    </div>
  )
}

export default function LearningPathView() {
  const { isPro, fetchStatus } = useSubscription()
  const [pathData, setPathData] = useState<LearningPathData | null>(null)
  const [isLoading, setIsLoading] = useState(false)
  const [isGenerating, setIsGenerating] = useState(false)
  const [generationStatus, setGenerationStatus] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [courseOptions, setCourseOptions] = useState<string[]>([...DEFAULT_COURSE_OPTIONS])
  const [selectedCourse, setSelectedCourse] = useState<string>('')
  const [selectedNode, setSelectedNode] = useState<PathNode | null>(null)

  useEffect(() => {
    getCourses().then((courses) => {
      if (courses.length > 0) {
        setCourseOptions(courses)
        setSelectedCourse(courses[0])
      }
    })
    fetchStatus()
  }, [fetchStatus])

  const fetchPath = useCallback(async () => {
    setIsLoading(true)
    setError(null)
    try {
      const data = await getLearningPath(selectedCourse)
      setPathData(data)
    } catch (err) {
      if (err instanceof Error && err.message.includes('404')) {
        setPathData(null)
      } else {
        setError(err instanceof Error ? err.message : '获取学习路径失败')
      }
    } finally {
      setIsLoading(false)
    }
  }, [selectedCourse])

  useEffect(() => {
    fetchPath()
  }, [fetchPath])

  const handleGenerate = () => {
    setIsGenerating(true)
    setGenerationStatus('正在生成学习路径...')
    setError(null)

    generateLearningPathStream(
      selectedCourse,
      '全面掌握课程知识',
      (chunk: StreamChunk) => {
        if (chunk.type === 'status' && chunk.content) {
          setGenerationStatus(chunk.content)
        } else if (chunk.type === 'path') {
          const pathPayload = chunk.data || (chunk.content && typeof chunk.content === 'string' ? JSON.parse(chunk.content) : chunk.content)
          if (pathPayload) {
            setPathData(pathPayload as unknown as LearningPathData)
          }
        } else if (chunk.type === 'done') {
          setIsGenerating(false)
          setGenerationStatus(null)
          fetchPath()
        } else if (chunk.type === 'error') {
          setIsGenerating(false)
          setGenerationStatus(null)
          setError((chunk.data?.message as string) || '生成路径失败')
        }
      },
      (err: Error) => {
        setIsGenerating(false)
        setGenerationStatus(null)
        setError(err.message)
      },
    )
  }

  const handleToggleStatus = async (nodeId: string, currentStatus: PathNode['status']) => {
    const nextStatus: Record<PathNode['status'], PathNode['status']> = {
      not_started: 'in_progress',
      in_progress: 'completed',
      completed: 'not_started',
    }
    const newStatus = nextStatus[currentStatus]

    if (pathData) {
      setPathData({
        ...pathData,
        nodes: pathData.nodes.map((n) =>
          n.id === nodeId ? { ...n, status: newStatus } : n,
        ),
      })
    }

    try {
      await updateNodeProgress(nodeId, newStatus)
    } catch (err) {
      setError(err instanceof Error ? err.message : '更新进度失败')
      fetchPath()
    }
  }

  const handleStartLearning = async (node: PathNode) => {
    if (node.status === 'not_started') {
      await handleToggleStatus(node.id, 'not_started')
    }
    setSelectedNode(null)
  }

  const handleComplete = async () => {
    if (!selectedNode) return
    await handleToggleStatus(selectedNode.id, 'in_progress')
    setSelectedNode(null)
  }

  const progress = pathData ? Math.round((pathData.completed_nodes / pathData.total_nodes) * 100) : 0

  if (!isPro()) {
    return <UpgradePrompt feature="学习路径规划" description="升级到专业版，即可获得个性化学习路径规划功能" />
  }

  return (
    <div className="flex-1 overflow-y-auto">
      <header className="px-6 h-16 border-b border-[rgb(var(--border))] bg-[rgb(var(--card))] flex items-center justify-between shrink-0">
        <div className="flex items-center gap-2">
          <Map className="w-5 h-5 text-[rgb(var(--primary))]" />
          <h2 className="text-lg font-semibold text-[rgb(var(--foreground))] font-serif">
            学习路径
          </h2>
        </div>
        <div className="flex items-center gap-3">
          <select
            value={selectedCourse}
            onChange={(e) => setSelectedCourse(e.target.value)}
            className="px-3 py-1.5 rounded-lg border border-[rgb(var(--border))] bg-[rgb(var(--card))] text-sm text-[rgb(var(--foreground))] focus:outline-none focus:ring-2 focus:ring-[rgb(var(--primary))]"
          >
            {courseOptions.map((c) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </select>
          <Button size="sm" className="gap-2" onClick={handleGenerate} disabled={isGenerating}>
            {isGenerating ? <Loader2 className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4" />}
            生成路径
          </Button>
        </div>
      </header>

      <div className="p-6 max-w-3xl mx-auto space-y-6">
        {error && (
          <div className="flex items-center gap-2 px-4 py-2 rounded-lg bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 text-sm text-red-600 dark:text-red-400">
            <span>{error}</span>
            <button onClick={() => { setError(null); fetchPath() }} className="underline hover:no-underline">
              重试
            </button>
          </div>
        )}

        {isGenerating && generationStatus && (
          <div className="rounded-xl border border-primary-200 bg-primary-50 dark:bg-primary-900/20 dark:border-primary-800 p-5 animate-fade-in">
            <div className="flex items-center gap-3">
              <Loader2 className="w-5 h-5 text-[rgb(var(--primary))] animate-spin" />
              <div>
                <p className="text-sm font-medium text-primary-700 dark:text-primary-300">
                  AI 正在生成学习路径
                </p>
                <p className="text-xs text-primary-600/70 dark:text-primary-400/70">
                  {generationStatus}
                </p>
              </div>
            </div>
          </div>
        )}

        {isLoading ? (
          <div className="space-y-6">
            <Skeleton className="h-8 w-full" />
            <Skeleton className="h-32 w-full" />
            {Array.from({ length: 4 }).map((_, i) => (
              <Skeleton key={i} className="h-24 w-full" />
            ))}
          </div>
        ) : !pathData ? (
          <div className="flex flex-col items-center justify-center py-20 text-[rgb(var(--muted-foreground))]">
            <Map className="w-16 h-16 mb-4 opacity-20" />
            <p className="text-lg font-medium mb-1 font-serif">暂无学习路径</p>
            <p className="text-sm mb-4">点击"生成路径"为当前课程创建个性化学习路径</p>
            <Button onClick={handleGenerate} disabled={isGenerating} className="gap-2">
              <Sparkles className="w-4 h-4" />
              生成学习路径
            </Button>
          </div>
        ) : (
          <>
            <Card>
              <CardContent className="flex flex-col sm:flex-row items-start sm:items-center gap-4 p-5">
                <div className="flex-1">
                  <h3 className="text-lg font-semibold text-[rgb(var(--foreground))] mb-1 font-serif">
                    {pathData.course_name} 学习路径
                  </h3>
                  <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-[rgb(var(--muted-foreground))]">
                    <span>共 {pathData.total_nodes} 个学习节点</span>
                    {pathData.total_estimated_hours != null && (
                      <>
                        <span className="text-[rgb(var(--border))]">|</span>
                        <span>预计总学时 {pathData.total_estimated_hours}小时</span>
                      </>
                    )}
                    {pathData.weekly_plan && (
                      <>
                        <span className="text-[rgb(var(--border))]">|</span>
                        <span>每周 {pathData.weekly_plan.sessions_per_week} 次，每次 {pathData.weekly_plan.hours_per_session}小时</span>
                      </>
                    )}
                  </div>
                  {pathData.recommendations?.study_strategy && (
                    <p className="text-xs text-[rgb(var(--muted-foreground))] mt-2 italic">
                      {pathData.recommendations.study_strategy}
                    </p>
                  )}
                </div>
                <div className="text-right shrink-0">
                  <div className="text-2xl font-bold text-[rgb(var(--primary))]">
                    {progress}%
                  </div>
                  <p className="text-xs text-[rgb(var(--muted-foreground))]">
                    {pathData.completed_nodes}/{pathData.total_nodes} 节点已完成
                  </p>
                </div>
              </CardContent>
              <div className="px-5 pb-4">
                <Progress value={progress} showValue />
              </div>
            </Card>

            <div className="space-y-0">
              {pathData.nodes.map((node, i) => (
                <PathNodeItem
                  key={node.id}
                  node={node}
                  isLast={i === pathData.nodes.length - 1}
                  onToggleStatus={handleToggleStatus}
                  onClickNode={setSelectedNode}
                />
              ))}
            </div>
          </>
        )}
      </div>

      {selectedNode && pathData && (
        <NodeDetailPanel
          node={selectedNode}
          courseName={pathData.course_name}
          onClose={() => setSelectedNode(null)}
          onStartLearning={() => handleStartLearning(selectedNode)}
          onComplete={handleComplete}
        />
      )}
    </div>
  )
}
