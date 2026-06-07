'use client'

import { useState, useCallback } from 'react'
import {
  BookOpen,
  GitBranch,
  FileText,
  Bookmark,
  Video,
  Code,
  Presentation,
  Download,
  ChevronDown,
  ChevronUp,
  Clock,
  Play,
  Loader2,
} from 'lucide-react'
import type { ResourceData } from '@/lib/api'
import { generateConceptVideo } from '@/lib/api'
import { trackBehavior, BehaviorEventType } from '@/lib/behavior'
import { Card, CardContent } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'
import { difficultyLabel } from '@/lib/constants'

const typeConfig: Record<string, { icon: React.ElementType; label: string; color: string; bgColor: string }> = {
  doc: { icon: BookOpen, label: '文档', color: 'text-[rgb(var(--primary))]', bgColor: 'bg-primary-50 dark:bg-primary-900/20' },
  mindmap: { icon: GitBranch, label: '思维导图', color: 'text-[rgb(var(--accent))]', bgColor: 'bg-accent-50 dark:bg-accent-900/20' },
  exercise: { icon: FileText, label: '练习', color: 'text-[rgb(var(--accent))]', bgColor: 'bg-accent-50 dark:bg-accent-900/20' },
  reading: { icon: Bookmark, label: '阅读材料', color: 'text-[rgb(var(--primary))]', bgColor: 'bg-primary-50 dark:bg-primary-900/20' },
  video: { icon: Video, label: '视频', color: 'text-[rgb(var(--primary))]', bgColor: 'bg-primary-50 dark:bg-primary-900/20' },
  code: { icon: Code, label: '代码', color: 'text-[rgb(var(--primary))]', bgColor: 'bg-primary-50 dark:bg-primary-900/20' },
  ppt: { icon: Presentation, label: 'PPT', color: 'text-[rgb(var(--primary))]', bgColor: 'bg-primary-50 dark:bg-primary-900/20' },
}

const difficultyVariants: Record<number, 'success' | 'primary' | 'accent' | 'warning' | 'danger'> = {
  1: 'success',
  2: 'primary',
  3: 'accent',
  4: 'warning',
  5: 'danger',
}

interface ResourceCardProps {
  resource: ResourceData
  className?: string
}

export default function ResourceCard({ resource, className }: ResourceCardProps) {
  const [expanded, setExpanded] = useState(false)
  const [isGeneratingVideo, setIsGeneratingVideo] = useState(false)
  const [videoData, setVideoData] = useState<{
    status: string
    video_url: string
    message?: string
    fallback_reason?: string
  } | null>(null)

  const config = typeConfig[resource.type] || typeConfig.doc
  const Icon = config.icon
  const diffVariant = difficultyVariants[resource.difficulty] || difficultyVariants[3]
  const title = (resource.content?.title as string) || resource.topic
  const sections = (resource.content?.sections as Array<{ title: string; body: string; bullet_points: string[] }>) || []
  const summary = (resource.content?.summary as string) || ''
  const questions = (resource.content?.questions as string[]) || []
  const hasContent = sections.length > 0 || summary || questions.length > 0

  // 检查是否包含视频生成数据
  const videoGeneration = resource.content?.video_generation as {
    status: string
    video_url: string
    message?: string
    fallback_reason?: string
  } | undefined
  const isVideoResource = resource.type === 'video' || resource.type === 'teaching_video_script'
  const hasVideoUrl = (videoGeneration?.video_url || videoData?.video_url) ? true : false

  const handleToggle = useCallback(() => {
    setExpanded((prev) => {
      if (!prev) {
        trackBehavior(BehaviorEventType.RESOURCE_VIEW, {
          resource_id: resource.id,
          resource_type: resource.type,
          topic: resource.topic,
          course_name: resource.course_name,
        })
      }
      return !prev
    })
  }, [resource.id, resource.type, resource.topic, resource.course_name])

  // 处理视频生成
  const handleGenerateVideo = useCallback(async () => {
    setIsGeneratingVideo(true)
    try {
      const concept = resource.topic
      const explanation = summary || sections.map(s => s.body).join(' ')
      const result = await generateConceptVideo(concept, explanation)
      setVideoData(result.data as { status: string; video_url: string; message?: string; fallback_reason?: string })
    } catch (err) {
      setVideoData({
        status: 'fallback',
        video_url: '',
        message: err instanceof Error ? err.message : '视频生成失败',
      })
    } finally {
      setIsGeneratingVideo(false)
    }
  }, [resource.topic, summary, sections])

  return (
    <Card
      hover
      className={cn(
        'flex flex-col transition-all duration-200',
        expanded && 'ring-2 ring-primary-500/50',
        className,
      )}
      padding="none"
    >
      <div
        className={cn(
          'flex items-center gap-3 px-5 py-4 border-b border-[rgb(var(--border))] cursor-pointer',
          config.bgColor,
        )}
        onClick={handleToggle}
      >
        <div className={cn('flex items-center justify-center w-10 h-10 rounded-lg', config.bgColor)}>
          <Icon className={cn('w-5 h-5', config.color)} />
        </div>
        <div className="flex-1 min-w-0">
          <h3 className="text-sm font-semibold text-[rgb(var(--foreground))] truncate">
            {title}
          </h3>
          <div className="flex items-center gap-2 mt-0.5">
            <Badge variant={diffVariant} size="sm">
              {difficultyLabel(resource.difficulty)}
            </Badge>
            <span className="text-xs text-[rgb(var(--muted-foreground))]">
              {config.label}
            </span>
          </div>
        </div>
        {hasContent && (
          <div
            className={cn(
              'flex items-center justify-center w-8 h-8 rounded-full transition-colors',
              expanded
                ? 'bg-primary-500 text-white'
                : 'bg-[rgb(var(--muted))] text-[rgb(var(--muted-foreground))]',
            )}
          >
            {expanded ? (
              <ChevronUp className="w-4 h-4" />
            ) : (
              <ChevronDown className="w-4 h-4" />
            )}
          </div>
        )}
      </div>

      <CardContent className="flex-1 flex flex-col p-5">
        <div className="mb-3 flex items-center justify-between">
          <span className="text-xs text-[rgb(var(--muted-foreground))]">
            {resource.course_name} · {resource.topic}
          </span>
          {resource.created_at && (
            <span className="text-xs text-[rgb(var(--muted-foreground))] flex items-center gap-1">
              <Clock className="w-3 h-3" />
              {new Date(resource.created_at).toLocaleDateString()}
            </span>
          )}
        </div>

        {expanded && hasContent && (
          <div className="mb-3 max-h-80 overflow-y-auto rounded-lg border border-[rgb(var(--border))] p-3 space-y-3">
            {/* 视频播放器：当资源类型为视频且包含视频URL时渲染 */}
            {isVideoResource && hasVideoUrl && (
              <div className="rounded-lg overflow-hidden border border-[rgb(var(--border))]">
                <video
                  controls
                  className="w-full rounded-lg"
                  src={videoGeneration?.video_url || videoData?.video_url}
                >
                  您的浏览器不支持视频播放
                </video>
              </div>
            )}

            {/* 视频生成按钮：视频资源但尚无视频URL时显示 */}
            {isVideoResource && !hasVideoUrl && (
              <div className="flex flex-col items-center gap-2 p-4 rounded-lg border border-dashed border-[rgb(var(--border))] bg-[rgb(var(--muted))]/30">
                <Video className="w-8 h-8 text-[rgb(var(--muted-foreground))]" />
                <p className="text-xs text-[rgb(var(--muted-foreground))]">
                  {videoData?.message || videoGeneration?.message || '暂无视频，可点击下方按钮生成'}
                </p>
                <Button
                  size="sm"
                  variant="outline"
                  className="gap-1.5 text-xs"
                  disabled={isGeneratingVideo}
                  onClick={handleGenerateVideo}
                >
                  {isGeneratingVideo ? (
                    <>
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                      正在生成视频...
                    </>
                  ) : (
                    <>
                      <Play className="w-3.5 h-3.5" />
                      生成概念动画
                    </>
                  )}
                </Button>
              </div>
            )}

            {sections.map((section, i) => (
              <div key={i}>
                <h4 className="text-sm font-semibold text-[rgb(var(--foreground))] mb-1">
                  {section.title}
                </h4>
                {section.body && (
                  <p className="text-sm text-[rgb(var(--muted-foreground))] mb-2 leading-relaxed">
                    {section.body}
                  </p>
                )}
                {section.bullet_points?.length > 0 && (
                  <ul className="list-disc list-inside space-y-0.5">
                    {section.bullet_points.map((point, j) => (
                      <li key={j} className="text-sm text-[rgb(var(--muted-foreground))]">
                        {point}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            ))}
            {summary && (
              <div className="pt-2 border-t border-[rgb(var(--border))]">
                <p className="text-xs font-medium text-[rgb(var(--foreground))] mb-1">总结</p>
                <p className="text-sm text-[rgb(var(--muted-foreground))]">{summary}</p>
              </div>
            )}
            {questions.length > 0 && (
              <div className="pt-2 border-t border-[rgb(var(--border))]">
                <p className="text-xs font-medium text-[rgb(var(--foreground))] mb-1">思考题</p>
                <ul className="list-decimal list-inside space-y-0.5">
                  {questions.map((q, j) => (
                    <li key={j} className="text-sm text-[rgb(var(--muted-foreground))]">
                      {q}
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}

        <div className="mt-auto flex items-center gap-2 pt-3 border-t border-[rgb(var(--border))]">
          {hasContent && (
            <Button
              variant="ghost"
              size="sm"
              className="flex-1 gap-1 text-xs"
              onClick={handleToggle}
            >
              {expanded ? (
                <>
                  <ChevronUp className="w-3.5 h-3.5" />
                  收起
                </>
              ) : (
                <>
                  <ChevronDown className="w-3.5 h-3.5" />
                  查看
                </>
              )}
            </Button>
          )}
          {resource.filepath && (
            <Button
              variant="ghost"
              size="sm"
              className="flex-1 gap-1 text-xs"
              onClick={(e) => {
                e.stopPropagation()
                window.open(resource.filepath, '_blank')
              }}
            >
              <Download className="w-3.5 h-3.5" />
              下载
            </Button>
          )}
        </div>
      </CardContent>
    </Card>
  )
}
