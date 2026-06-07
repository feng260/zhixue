'use client'

import { useState, useEffect } from 'react'
import {
  getProfile,
  getProfileVisualization,
  getLearningPath,
  getBehaviorStats,
  getDueReviews,
  getSRSStats,
  type ProfileData,
  type LearningPathData,
  type BehaviorStats,
  type SRSDueReview,
  type SRSStats,
} from '@/lib/api'
import { Badge } from '@/components/ui/badge'
import { Progress } from '@/components/ui/progress'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { Clock, Brain, BookOpen, Flame, TrendingUp, Target, Zap, Sparkles, RotateCcw, GraduationCap, BarChart3, ArrowUpRight } from 'lucide-react'
import { cn } from '@/lib/utils'
import RadarChart from '@/components/RadarChart'

/* ── Stat Card ── */

function StatCard({
  icon: Icon,
  label,
  value,
  unit,
  gradient,
  delay,
  loading,
  accent,
}: {
  icon: React.ElementType
  label: string
  value: string | number
  unit?: string
  gradient: string
  delay: number
  loading?: boolean
  accent?: boolean
}) {
  return (
    <div
      className={cn(
        'card-elevated rounded-2xl relative group animate-slide-up',
        accent ? 'p-6' : 'p-5'
      )}
      style={{ animationDelay: `${delay}ms` }}
    >
      {/* Subtle gradient accent in top-right corner */}
      <div className={cn('absolute top-0 right-0 w-24 h-24 rounded-bl-[3rem] opacity-[0.04] pointer-events-none', gradient)} />

      <div className="flex items-center gap-3 mb-3">
        <div className={cn('flex items-center justify-center rounded-xl shadow-sm', accent ? 'w-11 h-11' : 'w-9 h-9', gradient)}>
          <Icon className={cn('text-white', accent ? 'w-5 h-5' : 'w-4 h-4')} />
        </div>
        <span className={cn(
          'text-[rgb(var(--muted-foreground))] font-medium',
          accent ? 'text-sm' : 'text-xs'
        )}>{label}</span>
      </div>
      {loading ? (
        <Skeleton className={cn('w-24 mb-1', accent ? 'h-10' : 'h-7')} />
      ) : (
        <div className="flex items-baseline gap-1">
          <span className={cn(
            'font-bold text-[rgb(var(--foreground))] tracking-tight',
            accent ? 'text-4xl' : 'text-2xl'
          )}>{value}</span>
          {unit && <span className={cn('text-[rgb(var(--muted-foreground))] font-medium', accent ? 'text-base' : 'text-sm')}>{unit}</span>}
        </div>
      )}
    </div>
  )
}

/* ── Activity ── */

interface ActivityItem {
  id: string
  type: 'quiz' | 'tutoring' | 'resource' | 'path'
  title: string
  description: string
  time: string
}

const activityTypeConfig: Record<ActivityItem['type'], { label: string; variant: 'primary' | 'accent' | 'success' | 'warning'; dot: string }> = {
  quiz: { label: '测验', variant: 'primary', dot: 'bg-primary-400' },
  tutoring: { label: '辅导', variant: 'accent', dot: 'bg-accent-400' },
  resource: { label: '资源', variant: 'success', dot: 'bg-success-400' },
  path: { label: '学习路径', variant: 'warning', dot: 'bg-warning-400' },
}

function ActivityTimeline({ activities }: { activities: ActivityItem[] }) {
  if (activities.length === 0) {
    return (
      <div className="text-center py-12">
        <div className="w-14 h-14 rounded-2xl bg-[rgb(var(--muted))]/60 flex items-center justify-center mx-auto mb-4">
          <Clock className="w-6 h-6 text-[rgb(var(--muted-foreground))] opacity-30" />
        </div>
        <p className="text-sm font-medium text-[rgb(var(--muted-foreground))]">暂无学习活动记录</p>
        <p className="text-xs text-[rgb(var(--muted-foreground))] mt-1 opacity-50">
          开始学习后，你的活动将显示在这里
        </p>
      </div>
    )
  }

  return (
    <div className="space-y-1">
      {activities.map((activity, index) => {
        const config = activityTypeConfig[activity.type]
        return (
          <div key={activity.id} className="flex gap-3 group/item">
            <div className="flex flex-col items-center pt-2">
              <div className={cn('w-1.5 h-1.5 rounded-full shrink-0', config.dot)} />
              {index < activities.length - 1 && (
                <div className="w-px flex-1 bg-[rgb(var(--border))] mt-1.5" />
              )}
            </div>
            <div className="flex-1 pb-4 group-hover/item:bg-[rgb(var(--muted))]/30 -mx-2 px-2 py-1.5 rounded-lg transition-colors duration-200">
              <div className="flex items-center gap-2 mb-0.5">
                <Badge variant={config.variant} size="sm">{config.label}</Badge>
                <span className="text-[11px] text-[rgb(var(--muted-foreground))] opacity-60">{activity.time}</span>
              </div>
              <p className="text-[13px] font-medium text-[rgb(var(--foreground))]">{activity.title}</p>
              <p className="text-xs text-[rgb(var(--muted-foreground))] mt-0.5 leading-relaxed">{activity.description}</p>
            </div>
          </div>
        )
      })}
    </div>
  )
}

/* ── Study Time Chart ── */

function StudyTimeChart({ activityByDay }: { activityByDay: Record<string, number> }) {
  const days = Object.entries(activityByDay)
  if (days.length === 0) {
    return (
      <div className="text-center py-12">
        <div className="w-14 h-14 rounded-2xl bg-[rgb(var(--muted))]/60 flex items-center justify-center mx-auto mb-4">
          <TrendingUp className="w-6 h-6 text-[rgb(var(--muted-foreground))] opacity-30" />
        </div>
        <p className="text-sm font-medium text-[rgb(var(--muted-foreground))]">暂无学习时间数据</p>
      </div>
    )
  }

  const maxVal = Math.max(...days.map(([, v]) => v), 1)
  const dayNames = ['日', '一', '二', '三', '四', '五', '六']

  return (
    <div className="space-y-3">
      {days.map(([dateStr, count]) => {
        const d = new Date(dateStr + 'T00:00:00')
        const label = `周${dayNames[d.getDay()]}`
        const pct = (count / maxVal) * 100
        return (
          <div key={dateStr} className="group/bar">
            <div className="flex items-center justify-between text-[13px] mb-1.5">
              <span className="text-[rgb(var(--foreground))] font-medium">
                {label} <span className="text-[11px] text-[rgb(var(--muted-foreground))] ml-0.5">{dateStr.slice(5)}</span>
              </span>
              <span className="text-[rgb(var(--muted-foreground))] text-[11px] font-semibold tabular-nums">{count}次</span>
            </div>
            <div className="h-1.5 w-full rounded-full bg-[rgb(var(--muted))] overflow-hidden">
              <div
                className="h-full rounded-full bg-gradient-to-r from-primary-500 to-primary-400 transition-all duration-700 ease-out group-hover/bar:from-primary-400 group-hover/bar:to-primary-300"
                style={{ width: `${pct}%` }}
              />
            </div>
          </div>
        )
      })}
    </div>
  )
}

/* ── Section Header ── */

function SectionHeader({ icon: Icon, title, action }: { icon: React.ElementType; title: string; action?: React.ReactNode }) {
  return (
    <div className="flex items-center justify-between mb-5">
      <div className="flex items-center gap-2">
        <Icon className="w-4 h-4 text-primary-500/70" />
        <h3 className="font-serif text-[15px] font-semibold text-[rgb(var(--foreground))] tracking-tight">
          {title}
        </h3>
      </div>
      {action}
    </div>
  )
}

/* ── Main Dashboard ── */

export default function DashboardView() {
  const [profile, setProfile] = useState<ProfileData | null>(null)
  const [radarLabels, setRadarLabels] = useState<string[]>([])
  const [radarData, setRadarData] = useState<number[]>([])
  const [vizSummary, setVizSummary] = useState<{
    total_knowledge_points: number
    average_mastery: number
    strongest: string
    weakest: string
  } | null>(null)
  const [learningPaths, setLearningPaths] = useState<LearningPathData[]>([])
  const [behaviorStats, setBehaviorStats] = useState<BehaviorStats | null>(null)
  const [dueReviews, setDueReviews] = useState<SRSDueReview[]>([])
  const [srsStats, setSrsStats] = useState<SRSStats | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const fetchData = async () => {
    setIsLoading(true)
    setError(null)
    try {
      const [profileData, vizData] = await Promise.all([
        getProfile(),
        getProfileVisualization(),
      ])

      getBehaviorStats().then(setBehaviorStats).catch(() => {})
      getDueReviews().then((res) => setDueReviews(res.due_reviews)).catch(() => {})
      getSRSStats().then(setSrsStats).catch(() => {})
      setProfile(profileData)

      if (vizData.radar_chart) {
        setRadarLabels(vizData.radar_chart.labels)
        setRadarData(vizData.radar_chart.datasets[0]?.data || [])
      }
      if (vizData.bar_chart) {
        // bar chart data available if needed
      }
      if (vizData.summary) {
        setVizSummary(vizData.summary)
      }

      if (profileData.courses_enrolled.length > 0) {
        const pathPromises = profileData.courses_enrolled.map((course) =>
          getLearningPath(course).catch(() => null)
        )
        const pathResults = await Promise.all(pathPromises)
        setLearningPaths(pathResults.filter((p): p is LearningPathData => p !== null))
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : '获取仪表盘数据失败')
    } finally {
      setIsLoading(false)
    }
  }

  useEffect(() => {
    fetchData()
  }, [])

  const totalStudyHours = behaviorStats ? +(behaviorStats.total_study_time / 60).toFixed(1) : 0
  const knowledgeMastery = vizSummary?.average_mastery ?? 0
  const coursesEnrolled = profile?.courses_enrolled.length ?? 0
  const learningStreak = behaviorStats?.learning_streak ?? 0

  const recentActivities: ActivityItem[] = []

  if (learningPaths.length > 0) {
    learningPaths.forEach((path) => {
      const completedNodes = path.nodes.filter((n) => n.status === 'completed')
      const inProgressNodes = path.nodes.filter((n) => n.status === 'in_progress')

      if (inProgressNodes.length > 0) {
        recentActivities.push({
          id: `path-progress-${path.course_name}`,
          type: 'path',
          title: `${path.course_name} - 学习中`,
          description: `已完成 ${completedNodes.length}/${path.total_nodes} 个节点，进度 ${Math.round(path.overall_progress)}%`,
          time: new Date(path.updated_at).toLocaleDateString('zh-CN'),
        })
      }

      if (completedNodes.length > 0) {
        const lastCompleted = completedNodes[completedNodes.length - 1]
        recentActivities.push({
          id: `path-completed-${lastCompleted.id}`,
          type: 'path',
          title: `完成节点: ${lastCompleted.title}`,
          description: `${path.course_name} - ${lastCompleted.description?.slice(0, 50) || ''}`,
          time: new Date(path.updated_at).toLocaleDateString('zh-CN'),
        })
      }
    })
  }

  if (profile && profile.total_interactions > 0) {
    recentActivities.push({
      id: 'interaction-summary',
      type: 'tutoring',
      title: 'AI辅导互动',
      description: `累计 ${profile.total_interactions} 次交互`,
      time: new Date(profile.updated_at).toLocaleDateString('zh-CN'),
    })
  }

  if (profile && profile.total_resources_generated > 0) {
    recentActivities.push({
      id: 'resource-summary',
      type: 'resource',
      title: '生成学习资源',
      description: `已生成 ${profile.total_resources_generated} 个学习资源`,
      time: new Date(profile.updated_at).toLocaleDateString('zh-CN'),
    })
  }

  if (isLoading) {
    return (
      <div className="flex-1 p-8 overflow-y-auto">
        <div className="max-w-6xl mx-auto space-y-6">
          <Skeleton className="h-8 w-48" />
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            {Array.from({ length: 4 }).map((_, i) => (
              <Skeleton key={i} className="h-28 rounded-2xl" />
            ))}
          </div>
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Skeleton className="h-80 rounded-2xl" />
            <Skeleton className="h-80 rounded-2xl" />
          </div>
        </div>
      </div>
    )
  }

  if (error && !profile) {
    return (
      <div className="flex-1 flex flex-col items-center justify-center gap-4">
        <div className="flex flex-col items-center">
          <div className="w-12 h-12 rounded-xl bg-danger-50 flex items-center justify-center mb-3">
            <Zap className="w-6 h-6 text-danger-400" />
          </div>
          <p className="text-sm text-danger-500 mb-3">{error}</p>
          <Button onClick={fetchData} variant="outline" size="sm">
            重试
          </Button>
        </div>
      </div>
    )
  }

  return (
    <div className="flex-1 overflow-y-auto">
      {/* Header */}
      <header className="px-8 h-14 border-b border-[rgb(var(--border))] bg-[rgb(var(--card))]/70 backdrop-blur-xl flex items-center gap-3 shrink-0 sticky top-0 z-10">
        <h2 className="text-[15px] font-serif font-semibold text-[rgb(var(--foreground))] tracking-tight">
          学习仪表盘
        </h2>
        <div className="ml-auto flex items-center gap-2">
          <div className="hidden sm:flex items-center gap-1.5 px-3 py-1 rounded-full bg-primary-50/80 border border-primary-200/40">
            <Sparkles className="w-3 h-3 text-primary-500" />
            <span className="text-[11px] font-medium text-primary-600">学习进行中</span>
          </div>
        </div>
      </header>

      {error && (
        <div className="mx-8 mt-4 flex items-center gap-2 px-4 py-2.5 rounded-xl bg-danger-50 border border-danger-200/60 text-sm text-danger-600">
          <span>{error}</span>
          <button onClick={() => setError(null)} className="underline hover:no-underline ml-auto">
            关闭
          </button>
        </div>
      )}

      <div className="p-8 max-w-6xl mx-auto space-y-6">
        {/* Hero Stats */}
        <div className="grid grid-cols-12 gap-4">
          {/* Primary stat — study hours */}
          <div className="col-span-12 lg:col-span-4 animate-slide-up" style={{ animationDelay: '0ms' }}>
            <StatCard
              icon={Clock}
              label="总学习时长"
              value={totalStudyHours.toFixed(1)}
              unit="小时"
              gradient="bg-gradient-to-br from-primary-500 to-primary-700"
              delay={0}
              loading={isLoading}
              accent
            />
          </div>
          {/* Secondary stats */}
          <div className="col-span-4 lg:col-span-2 animate-slide-up" style={{ animationDelay: '60ms' }}>
            <StatCard
              icon={Brain}
              label="知识掌握度"
              value={Math.round(knowledgeMastery)}
              unit="%"
              gradient="bg-gradient-to-br from-accent-500 to-accent-700"
              delay={60}
              loading={isLoading}
            />
          </div>
          <div className="col-span-4 lg:col-span-2 animate-slide-up" style={{ animationDelay: '120ms' }}>
            <StatCard
              icon={BookOpen}
              label="已修课程"
              value={coursesEnrolled}
              unit="门"
              gradient="bg-gradient-to-br from-primary-400 to-primary-600"
              delay={120}
              loading={isLoading}
            />
          </div>
          <div className="col-span-4 lg:col-span-2 animate-slide-up" style={{ animationDelay: '180ms' }}>
            <StatCard
              icon={Flame}
              label="连续学习"
              value={learningStreak}
              unit="天"
              gradient="bg-gradient-to-br from-warning-500 to-warning-700"
              delay={180}
              loading={isLoading}
            />
          </div>
          {/* Quick actions */}
          <div className="col-span-12 lg:col-span-2 card-elevated rounded-2xl p-4 animate-slide-up flex flex-col gap-1.5" style={{ animationDelay: '240ms' }}>
            <span className="text-[10px] font-semibold text-[rgb(var(--muted-foreground))]/60 uppercase tracking-wider mb-0.5">快捷操作</span>
            <Button
              className="w-full justify-start gap-2 rounded-lg h-8 text-[12px] hover:bg-primary-50 hover:text-primary-600"
              variant="ghost"
              onClick={() => window.dispatchEvent(new CustomEvent('navigate', { detail: 'evaluation' }))}
            >
              <Target className="w-3.5 h-3.5 text-primary-500" />
              开始测验
            </Button>
            <Button
              className="w-full justify-start gap-2 rounded-lg h-8 text-[12px] hover:bg-accent-50 hover:text-accent-600"
              variant="ghost"
              onClick={() => window.dispatchEvent(new CustomEvent('navigate', { detail: 'tutoring' }))}
            >
              <Brain className="w-3.5 h-3.5 text-accent-500" />
              向导师提问
            </Button>
          </div>
        </div>

        {/* Due Reviews Alert */}
        {dueReviews.length > 0 && (
          <div className="card-elevated rounded-2xl p-5 animate-slide-up" style={{ animationDelay: '280ms' }}>
            <SectionHeader
              icon={RotateCcw}
              title="今日待复习"
              action={<Badge variant="danger" size="sm">{dueReviews.length} 个待复习</Badge>}
            />
            <div className="space-y-1.5 max-h-56 overflow-y-auto">
              {dueReviews.slice(0, 8).map((item) => (
                <div key={item.id} className="flex items-center justify-between px-3 py-2.5 rounded-xl bg-[rgb(var(--muted))]/40 hover:bg-[rgb(var(--muted))]/70 transition-colors duration-200">
                  <div className="flex items-center gap-2.5 min-w-0">
                    <div className={cn(
                      'w-1.5 h-1.5 rounded-full shrink-0',
                      item.retrievability >= 0.9 ? 'bg-success-400' :
                      item.retrievability >= 0.6 ? 'bg-warning-400' : 'bg-danger-400'
                    )} />
                    <div className="min-w-0">
                      <p className="text-[13px] font-medium text-[rgb(var(--foreground))] truncate">
                        {item.knowledge_title || `知识点 #${item.knowledge_id}`}
                      </p>
                      <p className="text-[11px] text-[rgb(var(--muted-foreground))]">{item.course_name}</p>
                    </div>
                  </div>
                  <div className="flex items-center gap-3 shrink-0 ml-3">
                    <span className={cn(
                      'text-[11px] font-semibold tabular-nums',
                      item.retrievability >= 0.9 ? 'text-success-500' :
                      item.retrievability >= 0.6 ? 'text-warning-500' : 'text-danger-500'
                    )}>
                      {Math.round(item.retrievability * 100)}%
                    </span>
                    <span className="text-[11px] text-[rgb(var(--muted-foreground))] tabular-nums">
                      {item.reps}次
                    </span>
                  </div>
                </div>
              ))}
              {dueReviews.length > 8 && (
                <p className="text-[11px] text-center text-[rgb(var(--muted-foreground))] py-1">
                  还有 {dueReviews.length - 8} 个知识点待复习
                </p>
              )}
            </div>
            {srsStats && (
              <div className="mt-3 pt-3 border-t border-[rgb(var(--border))] flex items-center justify-between text-[11px] text-[rgb(var(--muted-foreground))]">
                <span>已掌握 <strong className="text-success-500">{srsStats.mastered}</strong> · 学习中 <strong className="text-warning-500">{srsStats.learning}</strong> · 薄弱 <strong className="text-danger-500">{srsStats.weak}</strong></span>
                <span>平均保持率 {Math.round((srsStats.avg_retrievability || 0) * 100)}%</span>
              </div>
            )}
          </div>
        )}

        {/* Two-column: Radar + Study Time */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div className="card-elevated rounded-2xl p-5 animate-slide-up" style={{ animationDelay: '300ms' }}>
            <SectionHeader icon={Brain} title="知识雷达图" />
            <div className="flex justify-center">
              {radarLabels.length > 0 && radarData.length > 0 ? (
                <RadarChart labels={radarLabels} data={radarData} showGlow />
              ) : (
                <div className="text-center py-12">
                  <div className="w-14 h-14 rounded-2xl bg-[rgb(var(--muted))]/60 flex items-center justify-center mx-auto mb-4">
                    <Brain className="w-6 h-6 text-[rgb(var(--muted-foreground))] opacity-25" />
                  </div>
                  <p className="text-sm font-medium text-[rgb(var(--muted-foreground))]">暂无能力数据</p>
                  <p className="text-xs text-[rgb(var(--muted-foreground))] mt-1 opacity-50">
                    完成画像构建后将自动生成
                  </p>
                </div>
              )}
            </div>
          </div>

          <div className="card-elevated rounded-2xl p-5 animate-slide-up" style={{ animationDelay: '380ms' }}>
            <SectionHeader icon={TrendingUp} title="学习时间分布" />
            <StudyTimeChart activityByDay={behaviorStats?.activity_by_day || {}} />
          </div>
        </div>

        {/* Learning Path Progress */}
        <div className="card-elevated rounded-2xl p-5 animate-slide-up" style={{ animationDelay: '460ms' }}>
          <SectionHeader
            icon={Target}
            title="学习路径进度"
            action={
              learningPaths.length > 0 && (
                <button
                  onClick={() => window.dispatchEvent(new CustomEvent('navigate', { detail: 'learning-path' }))}
                  className="flex items-center gap-1 text-[11px] font-medium text-primary-500 hover:text-primary-600 transition-colors"
                >
                  查看全部 <ArrowUpRight className="w-3 h-3" />
                </button>
              )
            }
          />
          {learningPaths.length > 0 ? (
            <div className="space-y-5">
              {learningPaths.map((path) => (
                <div key={path.id} className="group/path">
                  <div className="flex items-center justify-between mb-2">
                    <div className="flex items-center gap-2">
                      <BookOpen className="w-4 h-4 text-primary-500/70" />
                      <span className="text-[13px] font-medium text-[rgb(var(--foreground))]">
                        {path.course_name}
                      </span>
                    </div>
                    <div className="flex items-center gap-2">
                      <span className="text-[11px] text-[rgb(var(--muted-foreground))] tabular-nums">
                        {path.completed_nodes}/{path.total_nodes}
                      </span>
                      <Badge
                        variant={
                          path.overall_progress >= 80
                            ? 'success'
                            : path.overall_progress >= 40
                              ? 'primary'
                              : 'default'
                        }
                        size="sm"
                      >
                        {Math.round(path.overall_progress)}%
                      </Badge>
                    </div>
                  </div>
                  <Progress value={path.overall_progress} showValue />
                </div>
              ))}
            </div>
          ) : profile && profile.courses_enrolled.length > 0 ? (
            <div className="text-center py-10">
              <div className="w-14 h-14 rounded-2xl bg-[rgb(var(--muted))]/60 flex items-center justify-center mx-auto mb-4">
                <Target className="w-6 h-6 text-[rgb(var(--muted-foreground))] opacity-25" />
              </div>
              <p className="text-sm font-medium text-[rgb(var(--muted-foreground))]">
                尚未生成学习路径
              </p>
              <p className="text-xs text-[rgb(var(--muted-foreground))] mt-1 opacity-50">
                前往学习路径页面为课程生成路径
              </p>
            </div>
          ) : (
            <div className="text-center py-10">
              <div className="w-14 h-14 rounded-2xl bg-[rgb(var(--muted))]/60 flex items-center justify-center mx-auto mb-4">
                <BookOpen className="w-6 h-6 text-[rgb(var(--muted-foreground))] opacity-25" />
              </div>
              <p className="text-sm font-medium text-[rgb(var(--muted-foreground))]">
                暂无已注册课程
              </p>
              <p className="text-xs text-[rgb(var(--muted-foreground))] mt-1 opacity-50">
                完成画像构建后添加课程
              </p>
            </div>
          )}
        </div>

        {/* Activity + Knowledge Summary */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2 card-elevated rounded-2xl p-5 animate-slide-up" style={{ animationDelay: '540ms' }}>
            <SectionHeader icon={BarChart3} title="最近活动" />
            <ActivityTimeline activities={recentActivities} />
          </div>

          <div className="card-elevated rounded-2xl p-5 animate-slide-up" style={{ animationDelay: '620ms' }}>
            <SectionHeader icon={GraduationCap} title="知识概况" />
            {vizSummary ? (
              <div className="space-y-4">
                <div className="flex items-center justify-between">
                  <span className="text-[13px] text-[rgb(var(--muted-foreground))]">知识点总数</span>
                  <span className="text-xl font-bold text-[rgb(var(--foreground))] tabular-nums">{vizSummary.total_knowledge_points}</span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-[13px] text-[rgb(var(--muted-foreground))]">平均掌握度</span>
                  <span className="text-xl font-bold text-primary-500 tabular-nums">{Math.round(vizSummary.average_mastery)}%</span>
                </div>
                <div className="h-px bg-[rgb(var(--border))]" />
                <div className="flex items-center justify-between">
                  <span className="text-[13px] text-[rgb(var(--muted-foreground))]">最强项</span>
                  <Badge variant="success" size="sm">{vizSummary.strongest || '-'}</Badge>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-[13px] text-[rgb(var(--muted-foreground))]">待提升</span>
                  <Badge variant="danger" size="sm">{vizSummary.weakest || '-'}</Badge>
                </div>
              </div>
            ) : (
              <div className="text-center py-8">
                <p className="text-sm text-[rgb(var(--muted-foreground))]">暂无数据</p>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
