'use client'

import { useState, useEffect, useCallback, useRef } from 'react'
import {
  BookOpen,
  Search,
  ChevronRight,
  ChevronDown,
  FileText,
  Brain,
  Award,
  BarChart3,
  Loader2,
  RefreshCw,
  Upload,
  X,
} from 'lucide-react'
import { cn } from '@/lib/utils'
import { uploadKnowledgeBase } from '@/lib/api'
import { useSubscription } from '@/lib/subscription'
import QuotaWarning from '@/components/QuotaWarning'
import { API_BASE } from '@/lib/constants'
import { fetchWithAuth } from '@/lib/auth'

interface KnowledgeEntry {
  id: number
  course_name: string
  chapter: string
  section: string
  title: string
  content_preview: string
  content_type: string
  difficulty: number
}

interface KnowledgeDetail {
  id: number
  course_name: string
  chapter: string
  section: string
  page_number: number
  title: string
  content: string
  content_type: string
  keywords: string[]
  difficulty: number
  source: string
}

interface SearchResult {
  content: string
  metadata: {
    course_name: string
    chapter: string
    section: string
    content_type: string
    difficulty: string
  }
  relevance: number
  entry_id?: number
}

type TabType = 'browse' | 'search' | 'stats' | 'upload'

interface KnowledgeStats {
  total_entries: number
  by_course: Record<string, number>
  by_type: Record<string, number>
}

export default function KnowledgeView() {
  const { getQuota, fetchStatus } = useSubscription()
  const [activeTab, setActiveTab] = useState<TabType>('browse')
  const [courses, setCourses] = useState<{ course_name: string; entry_count: number }[]>([])
  const [chapters, setChapters] = useState<{ chapter: string; entry_count: number }[]>([])
  const [entries, setEntries] = useState<KnowledgeEntry[]>([])
  const [selectedEntry, setSelectedEntry] = useState<KnowledgeDetail | null>(null)
  const [searchResults, setSearchResults] = useState<SearchResult[]>([])
  const [stats, setStats] = useState<KnowledgeStats | null>(null)

  const [selectedCourse, setSelectedCourse] = useState<string>('')
  const [selectedChapter, setSelectedChapter] = useState<string>('')
  const [searchQuery, setSearchQuery] = useState('')
  const [loading, setLoading] = useState(false)
  const [entryLoading, setEntryLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const [uploadFile, setUploadFile] = useState<File | null>(null)
  const [uploadCourseName, setUploadCourseName] = useState('')
  const [uploadChapter, setUploadChapter] = useState('综合')
  const [uploadSource, setUploadSource] = useState('')
  const [uploading, setUploading] = useState(false)
  const [uploadResult, setUploadResult] = useState<string | null>(null)
  const fileInputRef = useRef<HTMLInputElement>(null)

  const [page, setPage] = useState(1)
  const [total, setTotal] = useState(0)
  const pageSize = 20

  const fetchCourses = useCallback(async () => {
    try {
      const res = await fetchWithAuth(`${API_BASE}/api/knowledge/courses`)
      if (res.ok) {
        const data = await res.json()
        setCourses(data.courses || [])
        if (data.courses?.length > 0 && !selectedCourse) {
          setSelectedCourse(data.courses[0].course_name)
        }
      }
    } catch (err) { setError('获取课程列表失败') }
  }, [])

  const fetchChapters = useCallback(async () => {
    if (!selectedCourse) return
    try {
      const res = await fetchWithAuth(`${API_BASE}/api/knowledge/chapters/${encodeURIComponent(selectedCourse)}`)
      if (res.ok) {
        const data = await res.json()
        setChapters(data.chapters || [])
      }
    } catch (err) { setError('获取章节列表失败') }
  }, [selectedCourse])

  const fetchEntries = useCallback(async () => {
    setLoading(true)
    try {
      const params = new URLSearchParams({
        page: String(page),
        page_size: String(pageSize),
      })
      if (selectedCourse) params.set('course_name', selectedCourse)
      if (selectedChapter) params.set('chapter', selectedChapter)

      const res = await fetchWithAuth(`${API_BASE}/api/knowledge/entries?${params}`)
      if (res.ok) {
        const data = await res.json()
        setEntries(data.entries || [])
        setTotal(data.total || 0)
      }
    } catch (err) { setError('获取知识条目失败') } finally {
      setLoading(false)
    }
  }, [selectedCourse, selectedChapter, page])

  const fetchStats = useCallback(async () => {
    try {
      const res = await fetchWithAuth(`${API_BASE}/api/knowledge/stats`)
      if (res.ok) {
        const data = await res.json()
        setStats(data)
      }
    } catch (err) { setError('获取统计数据失败') }
  }, [])

  useEffect(() => {
    fetchCourses()
    fetchStats()
    fetchStatus()
  }, [fetchStatus])

  useEffect(() => {
    fetchChapters()
    setSelectedChapter('')
    setPage(1)
  }, [selectedCourse])

  useEffect(() => {
    fetchEntries()
  }, [selectedCourse, selectedChapter, page])

  const handleSearch = async () => {
    if (!searchQuery.trim()) return
    setLoading(true)
    try {
      const res = await fetchWithAuth(`${API_BASE}/api/knowledge/search`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          query: searchQuery,
          course_name: selectedCourse || undefined,
          n_results: 10,
        }),
      })
      if (res.ok) {
        const data = await res.json()
        setSearchResults(data.results || [])
      }
    } catch (err) { setError('搜索失败，请重试') } finally {
      setLoading(false)
    }
  }

  const handleEntryClick = async (entryId: number) => {
    setEntryLoading(true)
    try {
      const res = await fetchWithAuth(`${API_BASE}/api/knowledge/entry/${entryId}`)
      if (res.ok) {
        const data = await res.json()
        setSelectedEntry(data)
      }
    } catch (err) { setError('加载知识详情失败') } finally {
      setEntryLoading(false)
    }
  }

  const getTypeIcon = (type: string) => {
    switch (type) {
      case 'theory': return <FileText className="w-4 h-4 text-[rgb(var(--primary))]" />
      case 'exercise': return <Brain className="w-4 h-4 text-[rgb(var(--accent))]" />
      case 'exam': return <Award className="w-4 h-4 text-[rgb(var(--accent))]" />
      default: return <FileText className="w-4 h-4 text-[rgb(var(--muted-foreground))]" />
    }
  }

  const getTypeLabel = (type: string) => {
    switch (type) {
      case 'theory': return '理论'
      case 'exercise': return '习题'
      case 'exam': return '真题'
      case 'summary': return '总结'
      case 'example': return '示例'
      case 'concept': return '概念'
      case 'definition': return '定义'
      case 'formula': return '公式'
      case 'algorithm': return '算法'
      case 'note': return '笔记'
      default: return '其他'
    }
  }

  const getDifficultyColor = (d: number) => {
    if (d <= 2) return 'text-[rgb(var(--primary))] bg-[rgb(var(--primary))]/10'
    if (d <= 3) return 'text-[rgb(var(--accent))] bg-[rgb(var(--accent))]/10'
    return 'text-[rgb(var(--foreground))] bg-[rgb(var(--muted))]'
  }

  const totalPages = Math.ceil(total / pageSize)
  const kbQuota = getQuota('knowledge_base')

  return (
    <div className="flex h-full">
      <div className="flex-1 flex flex-col overflow-hidden">
        {kbQuota.limit > 0 && <QuotaWarning type="knowledge_base" used={kbQuota.used} limit={kbQuota.limit} />}
        <div className="px-6 py-4 border-b border-[rgb(var(--border))]">
          <h2 className="text-xl font-bold font-serif text-[rgb(var(--foreground))]">知识库</h2>
          <p className="text-sm text-[rgb(var(--muted-foreground))] mt-1">
            系统化的课程知识体系，支持智能检索与浏览
          </p>

          <div className="flex gap-2 mt-4">
            {(['browse', 'search', 'stats', 'upload'] as TabType[]).map((tab) => (
              <button
                key={tab}
                onClick={() => setActiveTab(tab)}
                className={cn(
                  'px-4 py-2 rounded-lg text-sm font-medium transition-all',
                  activeTab === tab
                    ? 'bg-[rgb(var(--primary))] text-[rgb(var(--primary-foreground))]'
                    : 'bg-[rgb(var(--muted))] text-[rgb(var(--muted-foreground))] hover:bg-[rgb(var(--border))]'
                )}
              >
                {tab === 'browse' ? '浏览' : tab === 'search' ? '搜索' : tab === 'stats' ? '统计' : '上传知识库'}
              </button>
            ))}
          </div>
          {error && (
            <div className="flex items-center gap-2 px-4 py-2 rounded-lg bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 text-sm text-red-600 dark:text-red-400 mt-3">
              <span>{error}</span>
              <button onClick={() => setError(null)} className="underline hover:no-underline">关闭</button>
            </div>
          )}
        </div>

        <div className="flex-1 overflow-y-auto p-6">
          {activeTab === 'browse' && (
            <div className="space-y-4">
              <div className="flex gap-3 flex-wrap">
                <select
                  value={selectedCourse}
                  onChange={(e) => setSelectedCourse(e.target.value)}
                  className="px-3 py-2 rounded-lg border border-[rgb(var(--border))] bg-[rgb(var(--card))] text-sm"
                >
                  <option value="">全部课程</option>
                  {courses.map((c) => (
                    <option key={c.course_name} value={c.course_name}>
                      {c.course_name} ({c.entry_count})
                    </option>
                  ))}
                </select>

                <select
                  value={selectedChapter}
                  onChange={(e) => setSelectedChapter(e.target.value)}
                  className="px-3 py-2 rounded-lg border border-[rgb(var(--border))] bg-[rgb(var(--card))] text-sm"
                >
                  <option value="">全部章节</option>
                  {chapters.map((ch) => (
                    <option key={ch.chapter} value={ch.chapter}>
                      {ch.chapter} ({ch.entry_count})
                    </option>
                  ))}
                </select>
              </div>

              {loading ? (
                <div className="flex items-center justify-center py-12">
                  <Loader2 className="w-6 h-6 animate-spin text-[rgb(var(--primary))]" />
                  <span className="ml-2 text-[rgb(var(--muted-foreground))]">加载中...</span>
                </div>
              ) : entries.length === 0 ? (
                <div className="text-center py-12 text-[rgb(var(--muted-foreground))]">
                  <BookOpen className="w-12 h-12 mx-auto mb-3 opacity-50" />
                  <p>暂无知识条目</p>
                  <p className="text-sm mt-1">请先导入知识库数据</p>
                </div>
              ) : (
                <>
                  <div className="space-y-2">
                    {entries.map((entry) => (
                      <button
                        key={entry.id}
                        onClick={() => handleEntryClick(entry.id)}
                        className={cn(
                          'w-full text-left p-4 rounded-lg border transition-all hover:shadow-sm',
                          selectedEntry?.id === entry.id
                            ? 'border-[rgb(var(--primary))]/40 bg-[rgb(var(--primary))]/5'
                            : 'border-[rgb(var(--border))] bg-[rgb(var(--card))] hover:border-[rgb(var(--primary))]/30'
                        )}
                      >
                        <div className="flex items-start gap-3">
                          {getTypeIcon(entry.content_type)}
                          <div className="flex-1 min-w-0">
                            <div className="flex items-center gap-2">
                              <span className="text-sm font-medium text-[rgb(var(--foreground))] truncate">
                                {entry.title || entry.section || `第${entry.id}条`}
                              </span>
                              <span className={cn('text-xs px-2 py-0.5 rounded-full', getDifficultyColor(entry.difficulty))}>
                                难度{entry.difficulty}
                              </span>
                              <span className="text-xs px-2 py-0.5 rounded-full bg-[rgb(var(--muted))] text-[rgb(var(--muted-foreground))]">
                                {getTypeLabel(entry.content_type)}
                              </span>
                            </div>
                            <p className="text-xs text-[rgb(var(--muted-foreground))] mt-1 line-clamp-2">
                              {entry.content_preview}
                            </p>
                            <p className="text-xs text-[rgb(var(--muted-foreground))] mt-1">
                              {entry.chapter} {entry.section ? `—${entry.section}` : ''}
                            </p>
                          </div>
                        </div>
                      </button>
                    ))}
                  </div>

                  {totalPages > 1 && (
                    <div className="flex items-center justify-center gap-2 mt-4">
                      <button
                        onClick={() => setPage(Math.max(1, page - 1))}
                        disabled={page === 1}
                        className="px-3 py-1 rounded text-sm border border-[rgb(var(--border))] disabled:opacity-50"
                      >
                        上一页                      </button>
                      <span className="text-sm text-[rgb(var(--muted-foreground))]">
                        {page} / {totalPages} (共{total}条)
                      </span>
                      <button
                        onClick={() => setPage(Math.min(totalPages, page + 1))}
                        disabled={page === totalPages}
                        className="px-3 py-1 rounded text-sm border border-[rgb(var(--border))] disabled:opacity-50"
                      >
                        下一页                      </button>
                    </div>
                  )}
                </>
              )}
            </div>
          )}

          {activeTab === 'search' && (
            <div className="space-y-4">
              <div className="flex gap-2">
                <input
                  type="text"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  onKeyDown={(e) => e.key === 'Enter' && handleSearch()}
                  placeholder="输入关键词搜索知识库..."
                  className="flex-1 px-4 py-2.5 rounded-lg border border-[rgb(var(--border))] bg-[rgb(var(--card))] text-sm focus:ring-2 focus:ring-[rgb(var(--primary))] focus:border-transparent"
                />
                <button
                  onClick={handleSearch}
                  disabled={loading}
                  className="px-4 py-2.5 rounded-lg bg-[rgb(var(--primary))] text-[rgb(var(--primary-foreground))] text-sm font-medium hover:bg-[rgb(var(--primary))]/90 disabled:opacity-50 flex items-center gap-2"
                >
                  {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Search className="w-4 h-4" />}
                  搜索
                </button>
              </div>

              {searchResults.length > 0 && (
                <div className="space-y-3">
                  <p className="text-sm text-[rgb(var(--muted-foreground))]">
                    找到 {searchResults.length} 条相关结果                  </p>
                  {searchResults.map((result, i) => (
                    <div
                      key={i}
                      onClick={() => result.entry_id && handleEntryClick(result.entry_id)}
                      className={cn(
                        'p-4 rounded-lg border border-[rgb(var(--border))] bg-[rgb(var(--card))]',
                        result.entry_id ? 'cursor-pointer hover:shadow-sm hover:border-[rgb(var(--primary))]/30' : ''
                      )}
                    >
                      <div className="flex items-center gap-2 mb-2">
                        {getTypeIcon(result.metadata.content_type)}
                        <span className="text-xs text-[rgb(var(--muted-foreground))]">
                          {result.metadata.chapter}
                          {result.metadata.section ? ` —${result.metadata.section}` : ''}
                        </span>
                        <span className="text-xs px-2 py-0.5 rounded-full bg-[rgb(var(--primary))]/10 text-[rgb(var(--primary))]">
                          相关度{Math.round(result.relevance * 100)}%
                        </span>
                      </div>
                      <p className="text-sm text-[rgb(var(--foreground))] line-clamp-4">
                        {result.content}
                      </p>
                    </div>
                  ))}
                </div>
              )}

              {!loading && searchQuery && searchResults.length === 0 && (
                <div className="text-center py-12 text-[rgb(var(--muted-foreground))]">
                  <Search className="w-12 h-12 mx-auto mb-3 opacity-50" />
                  <p>未找到相关结果，请尝试其他关键词</p>
                </div>
              )}
            </div>
          )}

          {activeTab === 'stats' && stats && (
            <div className="space-y-6">
              <div className="grid grid-cols-3 gap-4">
                <div className="p-4 rounded-lg bg-[rgb(var(--primary))]/10 border border-[rgb(var(--primary))]/20">
                  <p className="text-2xl font-bold font-serif text-[rgb(var(--primary))]">{stats.total_entries}</p>
                  <p className="text-sm text-[rgb(var(--primary))]/70">知识条目总数</p>
                </div>
                <div className="p-4 rounded-lg bg-[rgb(var(--primary))]/5 border border-[rgb(var(--primary))]/15">
                  <p className="text-2xl font-bold font-serif text-[rgb(var(--primary))]">
                    {Object.keys(stats.by_course || {}).length}
                  </p>
                  <p className="text-sm text-[rgb(var(--primary))]/70">课程数量</p>
                </div>
                <div className="p-4 rounded-lg bg-[rgb(var(--accent))]/10 border border-[rgb(var(--accent))]/20">
                  <p className="text-2xl font-bold font-serif text-[rgb(var(--accent))]">
                    {(stats.by_type?.theory || 0) + (stats.by_type?.exercise || 0) + (stats.by_type?.exam || 0)}
                  </p>
                  <p className="text-sm text-[rgb(var(--accent))]/70">内容类型</p>
                </div>
              </div>

              <div>
                <h3 className="text-sm font-medium font-serif text-[rgb(var(--foreground))] mb-3">按课程分布</h3>
                <div className="space-y-2">
                  {Object.entries(stats.by_course || {}).map(([course, count]) => (
                    <div key={course} className="flex items-center gap-3">
                      <span className="text-sm text-[rgb(var(--foreground))] w-24">{course}</span>
                      <div className="flex-1 h-6 bg-[rgb(var(--muted))] rounded-full overflow-hidden">
                        <div
                          className="h-full bg-[rgb(var(--primary))] rounded-full transition-all"
                          style={{ width: `${((count as number) / stats.total_entries) * 100}%` }}
                        />
                      </div>
                      <span className="text-sm text-[rgb(var(--muted-foreground))] w-16 text-right">{count as number} 条</span>
                    </div>
                  ))}
                </div>
              </div>

              <div>
                <h3 className="text-sm font-medium font-serif text-[rgb(var(--foreground))] mb-3">按类型分布</h3>
                <div className="flex gap-4">
                  {[
                    { key: 'theory', label: '理论知识', color: 'bg-[rgb(var(--primary))]' },
                    { key: 'exercise', label: '习题', color: 'bg-[rgb(var(--accent))]' },
                    { key: 'exam', label: '考研真题', color: 'bg-[rgb(var(--accent))]/70' },
                  ].map(({ key, label, color }) => (
                    <div key={key} className="flex items-center gap-2">
                      <div className={cn('w-3 h-3 rounded-full', color)} />
                      <span className="text-sm text-[rgb(var(--foreground))]">{label}</span>
                      <span className="text-sm text-[rgb(var(--muted-foreground))]">
                        {stats.by_type?.[key] || 0} 条                      </span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}

          {activeTab === 'upload' && (
            <div className="space-y-6 max-w-lg">
              <div className="p-6 rounded-xl border-2 border-dashed border-[rgb(var(--border))] hover:border-[rgb(var(--primary))]/50 transition-colors">
                <div className="text-center space-y-3">
                  <Upload className="w-10 h-10 mx-auto text-[rgb(var(--muted-foreground))]" />
                  <div>
                    <p className="text-sm font-medium text-[rgb(var(--foreground))]">上传知识库文件</p>
                    <p className="text-xs text-[rgb(var(--muted-foreground))] mt-1">
                      支持 TXT、MD、PDF、DOCX、CSV、JSON 格式，最大 50MB
                    </p>
                  </div>
                  <input
                    ref={fileInputRef}
                    type="file"
                    accept=".txt,.md,.pdf,.docx,.csv,.json"
                    className="hidden"
                    onChange={(e) => {
                      const f = e.target.files?.[0]
                      if (f) {
                        setUploadFile(f)
                        setUploadResult(null)
                      }
                    }}
                  />
                  <button
                    onClick={() => fileInputRef.current?.click()}
                    className="px-4 py-2 rounded-lg bg-[rgb(var(--primary))] text-[rgb(var(--primary-foreground))] text-sm font-medium hover:opacity-90 transition-opacity"
                  >
                    选择文件
                  </button>
                </div>
                {uploadFile && (
                  <div className="mt-4 flex items-center gap-2 px-3 py-2 rounded-lg bg-[rgb(var(--muted))]">
                    <FileText className="w-4 h-4 text-[rgb(var(--primary))]" />
                    <span className="text-sm text-[rgb(var(--foreground))] flex-1 truncate">{uploadFile.name}</span>
                    <span className="text-xs text-[rgb(var(--muted-foreground))]">
                      {(uploadFile.size / 1024 / 1024).toFixed(1)} MB
                    </span>
                    <button onClick={() => setUploadFile(null)} className="text-[rgb(var(--muted-foreground))] hover:text-[rgb(var(--foreground))]">
                      <X className="w-4 h-4" />
                    </button>
                  </div>
                )}
              </div>

              <div className="space-y-4">
                <div>
                  <label className="block text-sm font-medium text-[rgb(var(--foreground))] mb-1">课程名称 *</label>
                  <input
                    type="text"
                    value={uploadCourseName}
                    onChange={(e) => setUploadCourseName(e.target.value)}
                    placeholder="例如：高等数学、英语语法、物理力学..."
                    className="w-full px-3 py-2 rounded-lg border border-[rgb(var(--border))] bg-[rgb(var(--card))] text-sm"
                  />
                  {courses.length > 0 && (
                    <div className="flex flex-wrap gap-1 mt-2">
                      {courses.map((c) => (
                        <button
                          key={c.course_name}
                          onClick={() => setUploadCourseName(c.course_name)}
                          className={cn(
                            'text-xs px-2 py-1 rounded-full border transition-colors',
                            uploadCourseName === c.course_name
                              ? 'border-[rgb(var(--primary))] bg-[rgb(var(--primary))]/10 text-[rgb(var(--primary))]'
                              : 'border-[rgb(var(--border))] text-[rgb(var(--muted-foreground))] hover:border-[rgb(var(--primary))]/50'
                          )}
                        >
                          {c.course_name}
                        </button>
                      ))}
                    </div>
                  )}
                </div>

                <div>
                  <label className="block text-sm font-medium text-[rgb(var(--foreground))] mb-1">章节名称</label>
                  <input
                    type="text"
                    value={uploadChapter}
                    onChange={(e) => setUploadChapter(e.target.value)}
                    placeholder="例如：第一章、综合"
                    className="w-full px-3 py-2 rounded-lg border border-[rgb(var(--border))] bg-[rgb(var(--card))] text-sm"
                  />
                </div>

                <div>
                  <label className="block text-sm font-medium text-[rgb(var(--foreground))] mb-1">来源</label>
                  <input
                    type="text"
                    value={uploadSource}
                    onChange={(e) => setUploadSource(e.target.value)}
                    placeholder="例如：教材名称、网站链接..."
                    className="w-full px-3 py-2 rounded-lg border border-[rgb(var(--border))] bg-[rgb(var(--card))] text-sm"
                  />
                </div>

                <button
                  onClick={async () => {
                    if (!uploadFile) { setError('请选择文件'); return }
                    if (!uploadCourseName.trim()) { setError('请输入课程名称'); return }
                    setUploading(true)
                    setUploadResult(null)
                    setError(null)
                    try {
                      const result = await uploadKnowledgeBase(uploadFile, uploadCourseName.trim(), uploadChapter, uploadSource)
                      setUploadResult(result.message)
                      setUploadFile(null)
                      setUploadCourseName('')
                      setUploadChapter('综合')
                      setUploadSource('')
                      if (fileInputRef.current) fileInputRef.current.value = ''
                      fetchCourses()
                    } catch (err) {
                      setError(err instanceof Error ? err.message : '上传失败')
                    } finally {
                      setUploading(false)
                    }
                  }}
                  disabled={!uploadFile || !uploadCourseName.trim() || uploading}
                  className={cn(
                    'w-full py-2.5 rounded-lg text-sm font-medium transition-all',
                    uploadFile && uploadCourseName.trim() && !uploading
                      ? 'bg-[rgb(var(--primary))] text-[rgb(var(--primary-foreground))] hover:opacity-90'
                      : 'bg-[rgb(var(--muted))] text-[rgb(var(--muted-foreground))] cursor-not-allowed'
                  )}
                >
                  {uploading ? (
                    <span className="flex items-center justify-center gap-2">
                      <Loader2 className="w-4 h-4 animate-spin" />
                      正在上传并处理...
                    </span>
                  ) : '上传并导入'}
                </button>

                {uploadResult && (
                  <div className="p-3 rounded-lg bg-green-50 dark:bg-green-900/20 border border-green-200 dark:border-green-800 text-sm text-green-600 dark:text-green-400">
                    {uploadResult}
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      </div>

      {selectedEntry && (
        <div className="w-[420px] border-l border-[rgb(var(--border))] flex flex-col overflow-hidden">
          <div className="px-4 py-3 border-b border-[rgb(var(--border))] flex items-center justify-between">
            <h3 className="text-sm font-medium font-serif text-[rgb(var(--foreground))]">知识详情</h3>
            <button
              onClick={() => setSelectedEntry(null)}
              className="text-[rgb(var(--muted-foreground))] hover:text-[rgb(var(--foreground))] text-lg"
            >
              ×
            </button>
          </div>
          <div className="flex-1 overflow-y-auto p-4 space-y-4">
            {entryLoading ? (
              <div className="flex items-center justify-center py-12">
                <Loader2 className="w-6 h-6 animate-spin text-[rgb(var(--primary))]" />
                <span className="ml-2 text-[rgb(var(--muted-foreground))]">加载中...</span>
              </div>
            ) : (
            <>
            <div>
              <div className="flex items-center gap-2 mb-2">
                {getTypeIcon(selectedEntry.content_type)}
                <span className="text-xs px-2 py-0.5 rounded-full bg-[rgb(var(--muted))] text-[rgb(var(--muted-foreground))]">
                  {getTypeLabel(selectedEntry.content_type)}
                </span>
                <span className={cn('text-xs px-2 py-0.5 rounded-full', getDifficultyColor(selectedEntry.difficulty))}>
                  难度{selectedEntry.difficulty}
                </span>
              </div>
              <h4 className="text-base font-bold font-serif text-[rgb(var(--foreground))]">
                {selectedEntry.title || selectedEntry.section || '知识条目'}
              </h4>
              <p className="text-xs text-[rgb(var(--muted-foreground))] mt-1">
                {selectedEntry.chapter} {selectedEntry.section ? `—${selectedEntry.section}` : ''}
                {selectedEntry.page_number ? ` —第${selectedEntry.page_number}页` : ''}
              </p>
            </div>

            {selectedEntry.keywords?.length > 0 && (
              <div className="flex flex-wrap gap-1">
                {selectedEntry.keywords.map((kw, i) => (
                  <span
                    key={i}
                    className="text-xs px-2 py-0.5 rounded-full bg-[rgb(var(--primary))]/10 text-[rgb(var(--primary))]"
                  >
                    {kw}
                  </span>
                ))}
              </div>
            )}

            <div className="text-sm text-[rgb(var(--foreground))] leading-relaxed whitespace-pre-wrap">
              {selectedEntry.content}
            </div>

            {selectedEntry.source && (
              <p className="text-xs text-[rgb(var(--muted-foreground))] pt-2 border-t border-[rgb(var(--border))]">
                来源：{selectedEntry.source}
              </p>
            )}
            </>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
