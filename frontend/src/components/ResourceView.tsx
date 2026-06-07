﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿'use client'

import { useState, useEffect, useCallback } from 'react'
import {
  BookOpen,
  Plus,
  Loader2,
  Sparkles,
  FileText,
  Video,
  GitBranch,
  Bookmark,
  Code,
  Presentation,
} from 'lucide-react'
import {
  getResources,
  generateResourceStream,
  getCourses,
  type ResourceData,
  type StreamChunk,
} from '@/lib/api'
import { useSubscription } from '@/lib/subscription'
import UpgradePrompt from '@/components/UpgradePrompt'
import ResourceCard from '@/components/ResourceCard'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Progress } from '@/components/ui/progress'
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogFooter,
} from '@/components/ui/dialog'
import { SkeletonCard } from '@/components/ui/skeleton'
import { cn } from '@/lib/utils'
import { DEFAULT_COURSE_OPTIONS, difficultyLabel } from '@/lib/constants'

const typeOptions: { value: string; label: string; icon: React.ElementType; color: string }[] = [
  { value: 'doc', label: '文档', icon: FileText, color: 'text-[rgb(var(--primary))]' },
  { value: 'mindmap', label: '思维导图', icon: GitBranch, color: 'text-[rgb(var(--accent))]' },
  { value: 'exercise', label: '练习', icon: FileText, color: 'text-[rgb(var(--accent))]' },
  { value: 'reading', label: '阅读材料', icon: Bookmark, color: 'text-[rgb(var(--primary))]' },
  { value: 'video', label: '视频', icon: Video, color: 'text-[rgb(var(--accent))]' },
  { value: 'code', label: '代码', icon: Code, color: 'text-[rgb(var(--primary))]' },
  { value: 'ppt', label: 'PPT', icon: Presentation, color: 'text-[rgb(var(--accent))]' },
]

const difficultyOptions = [1, 2, 3, 4, 5].map(v => ({ value: v, label: difficultyLabel(v) }))

export default function ResourceView() {
  const { isPro, fetchStatus } = useSubscription()
  const [resources, setResources] = useState<ResourceData[]>([])
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [isGenerating, setIsGenerating] = useState(false)
  const [generationProgress, setGenerationProgress] = useState(0)
  const [generationStatus, setGenerationStatus] = useState<string | null>(null)
  const [selectedType, setSelectedType] = useState<string | null>(null)
  const [selectedDifficulty, setSelectedDifficulty] = useState<number | null>(null)
  const [courseOptions, setCourseOptions] = useState<string[]>([...DEFAULT_COURSE_OPTIONS])
  const [selectedCourse, setSelectedCourse] = useState<string | null>(null)
  const [dialogOpen, setDialogOpen] = useState(false)
  const [genForm, setGenForm] = useState({
    courseName: '',
    topic: '',
    type: 'doc',
    difficulty: 3,
  })

  useEffect(() => {
    getCourses().then((courses) => {
      if (courses.length > 0) setCourseOptions(courses)
    })
    fetchStatus()
  }, [fetchStatus])

  const fetchResources = useCallback(async () => {
    setIsLoading(true)
    setError(null)
    try {
      const params: { resource_type?: string; course_name?: string } = {}
      if (selectedType) params.resource_type = selectedType
      if (selectedCourse) params.course_name = selectedCourse
      const res = await getResources(Object.keys(params).length > 0 ? params : undefined)
      setResources(res.resources)
    } catch (err) {
      setError(err instanceof Error ? err.message : '获取资源失败')
    } finally {
      setIsLoading(false)
    }
  }, [selectedType, selectedCourse])

  useEffect(() => {
    fetchResources()
  }, [fetchResources])

  const filteredResources = resources.filter((r) => {
    if (selectedDifficulty && r.difficulty !== selectedDifficulty) return false
    return true
  })

  const handleGenerate = () => {
    setIsGenerating(true)
    setGenerationProgress(0)
    setGenerationStatus('正在初始化...')
    setDialogOpen(false)

    generateResourceStream(
      {
        resource_type: genForm.type,
        topic: genForm.topic,
        course_name: genForm.courseName,
        difficulty: genForm.difficulty,
      },
      (chunk: StreamChunk) => {
        if (chunk.type === 'status' && chunk.content) {
          setGenerationStatus(chunk.content)
          setGenerationProgress((prev) => Math.min(prev + 15, 90))
        } else if (chunk.type === 'progress' && chunk.data) {
          const pct = chunk.data.progress as number
          if (typeof pct === 'number') setGenerationProgress(pct)
        } else if (chunk.type === 'resource' && chunk.data) {
          const newResource = chunk.data as unknown as ResourceData
          setResources((prev) => [newResource, ...prev])
        } else if (chunk.type === 'done') {
          setIsGenerating(false)
          setGenerationProgress(100)
          setGenerationStatus(null)
          fetchResources()
        } else if (chunk.type === 'error') {
          setIsGenerating(false)
          setGenerationProgress(0)
          setGenerationStatus(null)
          setError((chunk.data?.message as string) || '生成资源失败')
        }
      },
      (err: Error) => {
        setIsGenerating(false)
        setGenerationProgress(0)
        setGenerationStatus(null)
        setError(err.message)
      },
    )
  }

  if (!isPro()) {
    return <UpgradePrompt feature="学习资源生成" description="升级到专业版，即可使用AI生成文档、思维导图、练习题等学习资源" />
  }

  return (
    <div className="flex-1 overflow-y-auto">
      <header className="px-6 h-16 border-b border-[rgb(var(--border))] bg-[rgb(var(--card))] flex items-center justify-between shrink-0">
        <div className="flex items-center gap-2">
          <BookOpen className="w-5 h-5 text-[rgb(var(--primary))]" />
          <h2 className="text-lg font-semibold text-[rgb(var(--foreground))] font-serif">
            学习资源
          </h2>
        </div>
        <Button size="sm" className="gap-2" onClick={() => setDialogOpen(true)}>
          <Plus className="w-4 h-4" />
          生成资源
        </Button>
      </header>

      <div className="p-6 max-w-6xl mx-auto space-y-6">
        {isGenerating && (
          <div className="rounded-xl border border-primary-200 bg-primary-50 dark:bg-primary-900/20 dark:border-primary-800 p-5 animate-fade-in">
            <div className="flex items-center gap-3 mb-3">
              <Loader2 className="w-5 h-5 text-[rgb(var(--primary))] animate-spin" />
              <div>
                <p className="text-sm font-medium text-primary-700 dark:text-primary-300">
                  AI 正在生成学习资源
                </p>
                <p className="text-xs text-primary-600/70 dark:text-primary-400/70">
                  {typeOptions.find((t) => t.value === genForm.type)?.label || genForm.type} · {genForm.topic}
                </p>
              </div>
            </div>
            <Progress
              value={generationProgress}
              indicatorClassName="bg-[rgb(var(--primary))]"
              showValue
            />
            {generationStatus && (
              <p className="text-xs text-primary-600/70 dark:text-primary-400/70 mt-2">
                {generationStatus}
              </p>
            )}
          </div>
        )}

        {error && (
          <div className="flex items-center gap-2 px-4 py-2 rounded-lg bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 text-sm text-red-600 dark:text-red-400">
            <span>{error}</span>
            <button onClick={() => { setError(null); fetchResources() }} className="underline hover:no-underline">
              重试
            </button>
          </div>
        )}

        <div className="flex flex-col sm:flex-row gap-3">
          <div className="flex gap-2 flex-wrap">
            {typeOptions.map((t) => (
              <button
                key={t.value}
                onClick={() => setSelectedType(selectedType === t.value ? null : t.value)}
                className={cn(
                  'flex items-center gap-1 px-3 py-1.5 rounded-lg text-xs font-medium border transition-all duration-200',
                  selectedType === t.value
                    ? 'bg-primary-50 border-primary-300 text-primary-700 dark:bg-primary-900/30 dark:border-primary-700 dark:text-primary-300'
                    : 'border-[rgb(var(--border))] text-[rgb(var(--muted-foreground))] hover:border-primary-200',
                )}
              >
                <t.icon className="w-3.5 h-3.5" />
                {t.label}
              </button>
            ))}
          </div>
        </div>

        <div className="flex gap-2 flex-wrap">
          <span className="text-xs text-[rgb(var(--muted-foreground))] self-center mr-1">难度:</span>
          {difficultyOptions.map((d) => (
            <button
              key={d.value}
              onClick={() => setSelectedDifficulty(selectedDifficulty === d.value ? null : d.value)}
              className={cn(
                'px-3 py-1 rounded-lg text-xs font-medium border transition-all duration-200',
                selectedDifficulty === d.value
                  ? 'bg-accent-50 border-accent-300 text-accent-700 dark:bg-accent-900/30 dark:border-accent-700 dark:text-accent-300'
                  : 'border-[rgb(var(--border))] text-[rgb(var(--muted-foreground))] hover:border-accent-200',
              )}
            >
              {d.label}
            </button>
          ))}
          <span className="text-xs text-[rgb(var(--muted-foreground))] self-center mx-1">课程:</span>
          {courseOptions.map((c) => (
            <button
              key={c}
              onClick={() => setSelectedCourse(selectedCourse === c ? null : c)}
              className={cn(
                'px-3 py-1 rounded-lg text-xs font-medium border transition-all duration-200',
                selectedCourse === c
                  ? 'bg-primary-50 border-primary-300 text-primary-700 dark:bg-primary-900/30 dark:border-primary-700 dark:text-primary-300'
                  : 'border-[rgb(var(--border))] text-[rgb(var(--muted-foreground))] hover:border-primary-200',
              )}
            >
              {c}
            </button>
          ))}
          {(selectedType || selectedDifficulty || selectedCourse) && (
            <button
              onClick={() => {
                setSelectedType(null)
                setSelectedDifficulty(null)
                setSelectedCourse(null)
              }}
              className="px-3 py-1 rounded-lg text-xs font-medium text-red-600 hover:bg-red-50 dark:hover:bg-red-900/20 border border-transparent hover:border-red-200 transition-all duration-200"
            >
              清除筛选
            </button>
          )}
        </div>

        {isLoading ? (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 items-start">
            {Array.from({ length: 6 }).map((_, i) => (
              <SkeletonCard key={i} />
            ))}
          </div>
        ) : filteredResources.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-20 text-[rgb(var(--muted-foreground))]">
            <BookOpen className="w-16 h-16 mb-4 opacity-20" />
            <p className="text-lg font-medium mb-1 font-serif">暂无学习资源</p>
            <p className="text-sm">点击"生成资源"按钮创建你的第一个学习资源</p>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 items-start">
            {filteredResources.map((resource) => (
              <ResourceCard key={resource.id} resource={resource} />
            ))}
          </div>
        )}
      </div>

      <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2">
              <Sparkles className="w-5 h-5 text-[rgb(var(--primary))]" />
              生成学习资源
            </DialogTitle>
            <DialogDescription>
              AI 将根据你的学习画像为你生成个性化的学习资源。
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-4 mt-2">
            <div>
              <label className="text-sm font-medium text-[rgb(var(--foreground))] mb-1.5 block">
                选择课程
              </label>
              <select
                value={genForm.courseName}
                onChange={(e) => setGenForm({ ...genForm, courseName: e.target.value })}
                className="w-full rounded-lg border border-[rgb(var(--border))] bg-[rgb(var(--card))] px-3 py-2 text-sm text-[rgb(var(--foreground))] focus:outline-none focus:ring-2 focus:ring-[rgb(var(--primary))]"
              >
                <option value="">选择课程...</option>
                {courseOptions.map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="text-sm font-medium text-[rgb(var(--foreground))] mb-1.5 block">
                主题名称
              </label>
              <Input
                placeholder="例如: TCP拥塞控制"
                value={genForm.topic}
                onChange={(e) => setGenForm({ ...genForm, topic: e.target.value })}
              />
            </div>
            <div>
              <label className="text-sm font-medium text-[rgb(var(--foreground))] mb-1.5 block">
                资源类型
              </label>
              <div className="grid grid-cols-4 gap-2">
                {typeOptions.map((t) => (
                  <button
                    key={t.value}
                    onClick={() => setGenForm({ ...genForm, type: t.value })}
                    className={cn(
                      'flex flex-col items-center gap-1 p-2 rounded-lg border text-xs transition-all duration-200',
                      genForm.type === t.value
                        ? 'border-primary-400 bg-primary-50 text-primary-700 dark:bg-primary-900/30 dark:border-primary-700 dark:text-primary-300'
                        : 'border-[rgb(var(--border))] text-[rgb(var(--muted-foreground))] hover:border-primary-200',
                    )}
                  >
                    <t.icon className="w-4 h-4" />
                    {t.label}
                  </button>
                ))}
              </div>
            </div>
            <div>
              <label className="text-sm font-medium text-[rgb(var(--foreground))] mb-1.5 block">
                难度级别
              </label>
              <div className="flex gap-2">
                {difficultyOptions.map((d) => (
                  <button
                    key={d.value}
                    onClick={() => setGenForm({ ...genForm, difficulty: d.value })}
                    className={cn(
                      'flex-1 py-2 rounded-lg border text-sm font-medium transition-all duration-200',
                      genForm.difficulty === d.value
                        ? 'border-primary-400 bg-primary-50 text-primary-700 dark:bg-primary-900/30 dark:border-primary-700 dark:text-primary-300'
                        : 'border-[rgb(var(--border))] text-[rgb(var(--muted-foreground))] hover:border-primary-200',
                    )}
                  >
                    {d.label}
                  </button>
                ))}
              </div>
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setDialogOpen(false)}>
              取消
            </Button>
            <Button
              onClick={handleGenerate}
              disabled={!genForm.courseName || !genForm.topic}
              className="gap-2"
            >
              <Sparkles className="w-4 h-4" />
              开始生成
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  )
}
