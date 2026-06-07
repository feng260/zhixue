'use client'

import { useState, useRef, useEffect, useCallback } from 'react'
import { Send, Sparkles, Bot, RefreshCw, BookOpen, Map, ClipboardList, ThumbsUp, ThumbsDown, Loader2 } from 'lucide-react'
import { sendMessageStream, clearChatHistory, getChatHistory, submitFeedback, getAuthToken, getStudentId, type StreamChunk } from '@/lib/api'
import { trackBehavior, BehaviorEventType } from '@/lib/behavior'
import { MarkdownRenderer } from '@/components/MarkdownRenderer'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Avatar, AvatarFallback, AvatarImage } from '@/components/ui/avatar'
import { cn } from '@/lib/utils'
import { useAuthStore } from '@/lib/auth'

interface StructuredData {
  type: 'quiz' | 'resource' | 'path' | 'profile_update'
  data: Record<string, unknown>
}

interface ChatMessage {
  id: string
  role: 'user' | 'assistant' | 'status'
  content: string
  structuredData?: StructuredData[]
  feedback?: 'positive' | 'negative' | null
  dbId?: number
}

const suggestedPrompts = [
  { text: '帮我理解计算机网络中的TCP三次握手过程', icon: '🌐', tag: '概念解析' },
  { text: '请为我生成一份关于线性代数的学习笔记', icon: '📝', tag: '学习资源' },
  { text: '请评估我目前在数据结构课程中的学习进度', icon: '📊', tag: '学习评估' },
  { text: '帮我规划下周的机器学习复习计划', icon: '🗺️', tag: '学习路径' },
]

function StreamingDots() {
  return (
    <span className="inline-flex items-center gap-1.5 px-1">
      <span className="streaming-dot" />
      <span className="streaming-dot" />
      <span className="streaming-dot" />
    </span>
  )
}

function StructuredDataCard({ data }: { data: StructuredData }) {
  if (data.type === 'quiz') {
    const quiz = data.data as { questions?: Array<{ question?: string; options?: string[]; answer?: string }>; topic?: string }
    return (
      <div className="mt-3 rounded-xl border border-[rgb(var(--border))] bg-[rgb(var(--background))]/50 p-4">
        <div className="flex items-center gap-2 mb-3">
          <ClipboardList className="w-4 h-4 text-[rgb(var(--primary))]" />
          <span className="font-serif text-sm font-semibold text-[rgb(var(--foreground))]">测验题目</span>
          {quiz.topic && <span className="text-xs text-[rgb(var(--muted-foreground))]">· {String(quiz.topic)}</span>}
        </div>
        {quiz.questions && Array.isArray(quiz.questions) && quiz.questions.map((q, i) => (
          <div key={i} className="mb-3 last:mb-0">
            <p className="text-sm font-medium text-[rgb(var(--foreground))] mb-1.5">{i + 1}. {q.question || ''}</p>
            {q.options && Array.isArray(q.options) && (
              <div className="space-y-1 ml-4">
                {q.options.map((opt, j) => (
                  <p key={j} className={cn(
                    'text-sm px-2.5 py-1 rounded-lg transition-colors',
                    String(opt).startsWith(String(q.answer) || '___')
                      ? 'text-[rgb(var(--primary))] bg-primary-50 font-medium'
                      : 'text-[rgb(var(--muted-foreground))]'
                  )}>
                    {String.fromCharCode(65 + j)}. {opt}
                  </p>
                ))}
              </div>
            )}
          </div>
        ))}
      </div>
    )
  }

  if (data.type === 'resource') {
    const res = data.data as { title?: string; type?: string; content?: string; url?: string }
    return (
      <div className="mt-3 rounded-xl border border-[rgb(var(--border))] bg-[rgb(var(--background))]/50 p-4">
        <div className="flex items-center gap-2 mb-2">
          <BookOpen className="w-4 h-4 text-[rgb(var(--accent))]" />
          <span className="font-serif text-sm font-semibold text-[rgb(var(--foreground))]">学习资源</span>
          {res.type && <span className="text-xs text-[rgb(var(--muted-foreground))]">· {String(res.type)}</span>}
        </div>
        {res.title && <p className="text-sm font-medium text-[rgb(var(--foreground))]">{String(res.title)}</p>}
        {res.content && <p className="text-sm text-[rgb(var(--muted-foreground))] mt-1 line-clamp-3">{String(res.content)}</p>}
      </div>
    )
  }

  if (data.type === 'path') {
    const path = data.data as { course?: string; steps?: Array<{ title?: string; description?: string }>; total_weeks?: number }
    return (
      <div className="mt-3 rounded-xl border border-[rgb(var(--border))] bg-[rgb(var(--background))]/50 p-4">
        <div className="flex items-center gap-2 mb-3">
          <Map className="w-4 h-4 text-[rgb(var(--primary))]" />
          <span className="font-serif text-sm font-semibold text-[rgb(var(--foreground))]">学习路径</span>
          {path.course && <span className="text-xs text-[rgb(var(--muted-foreground))]">· {String(path.course)}</span>}
          {path.total_weeks && <span className="text-xs text-[rgb(var(--muted-foreground))]">· {String(path.total_weeks)}周</span>}
        </div>
        {path.steps && Array.isArray(path.steps) && (
          <div className="space-y-2">
            {path.steps.map((step, i) => (
              <div key={i} className="flex gap-3 items-start">
                <div className="flex items-center justify-center w-6 h-6 rounded-full bg-[rgb(var(--primary))] text-[rgb(var(--primary-foreground))] text-xs font-bold shrink-0">
                  {i + 1}
                </div>
                <div>
                  <p className="text-sm font-medium text-[rgb(var(--foreground))]">{step.title || `第${i + 1}阶段`}</p>
                  {step.description && <p className="text-xs text-[rgb(var(--muted-foreground))] mt-0.5">{step.description}</p>}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    )
  }

  if (data.type === 'profile_update') {
    return (
      <div className="mt-3 rounded-xl border border-[rgb(var(--border))] bg-[rgb(var(--background))]/50 p-4">
        <div className="flex items-center gap-2">
          <Bot className="w-4 h-4 text-[rgb(var(--primary))]" />
          <span className="font-serif text-sm font-semibold text-[rgb(var(--foreground))]">学习画像已更新</span>
        </div>
      </div>
    )
  }

  return null
}

export default function ChatView() {
  const { user } = useAuthStore()
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [input, setInput] = useState('')
  const [isStreaming, setIsStreaming] = useState(false)
  const [streamingContent, setStreamingContent] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [statusMessage, setStatusMessage] = useState<string | null>(null)
  const [isLoadingHistory, setIsLoadingHistory] = useState(true)
  const messagesEndRef = useRef<HTMLDivElement>(null)
  const inputRef = useRef<HTMLInputElement>(null)
  const abortRef = useRef<AbortController | null>(null)
  const structuredDataRef = useRef<StructuredData[]>([])
  const lastSentMessageRef = useRef<string>('')

  useEffect(() => {
    setIsLoadingHistory(true)
    getChatHistory(getStudentId())
      .then((data) => {
        if (data.history && data.history.length > 0) {
          const loadedMessages: ChatMessage[] = []
          data.history.forEach((item, index) => {
            const histItem = item as { role: string; content: string; feedback?: string; id?: number }
            loadedMessages.push({
              id: `msg-history-${index}`,
              role: item.role as 'user' | 'assistant',
              content: item.content,
              feedback: (histItem.feedback as 'positive' | 'negative') || null,
              dbId: histItem.id,
            })
          })
          setMessages(loadedMessages)
        }
      })
      .catch(() => {})
      .finally(() => setIsLoadingHistory(false))
  }, [])

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, streamingContent, statusMessage])

  useEffect(() => {
    return () => {
      if (abortRef.current) {
        abortRef.current.abort()
      }
    }
  }, [])

  const handleSend = useCallback(() => {
    const trimmed = input.trim()
    if (!trimmed || isStreaming) return

    const token = getAuthToken()
    if (!token) {
      setError('请先登录后再发送消息')
      return
    }

    lastSentMessageRef.current = trimmed

    trackBehavior(BehaviorEventType.CHAT_SEND, { message_length: trimmed.length })

    const userMsg: ChatMessage = {
      id: `msg-${Date.now()}-user`,
      role: 'user',
      content: trimmed,
    }

    setMessages((prev) => [...prev, userMsg])
    setInput('')
    setIsStreaming(true)
    setStreamingContent('')
    setError(null)
    setStatusMessage(null)
    structuredDataRef.current = []

    let fullContent = ''

    abortRef.current = sendMessageStream(
      trimmed,
      (chunk: StreamChunk) => {
        if (chunk.type === 'text' && chunk.content) {
          fullContent += chunk.content
          setStreamingContent(fullContent)
        } else if (chunk.type === 'status' || chunk.type === 'thinking') {
          setStatusMessage(chunk.content || (chunk.type === 'thinking' ? '正在思考...' : '处理中...'))
        } else if (chunk.type === 'quiz' || chunk.type === 'resource' || chunk.type === 'path') {
          structuredDataRef.current.push({
            type: chunk.type,
            data: (chunk.data as Record<string, unknown>) || {},
          })
        } else if (chunk.type === 'profile_update') {
          structuredDataRef.current.push({
            type: 'profile_update',
            data: (chunk.data as Record<string, unknown>) || {},
          })
        } else if (chunk.type === 'done') {
          const structuredData = structuredDataRef.current.length > 0
            ? structuredDataRef.current
            : undefined
          const assistantMsg: ChatMessage = {
            id: `msg-${Date.now()}-assistant`,
            role: 'assistant',
            content: fullContent,
            structuredData,
          }
          setMessages((prev) => [...prev, assistantMsg])
          setIsStreaming(false)
          setStreamingContent('')
          setStatusMessage(null)
        } else if (chunk.type === 'error') {
          setError((chunk.data?.message as string) || '流式传输出错')
          setIsStreaming(false)
          setStreamingContent('')
          setStatusMessage(null)
        }
      },
      (err: Error) => {
        if (err.message.includes('登录已过期') || err.message.includes('请重新登录')) {
          useAuthStore.getState().logout()
        }
        setError(err.message || '连接失败')
        setIsStreaming(false)
        setStreamingContent('')
        setStatusMessage(null)
      },
    )
  }, [input, isStreaming])

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSend()
    }
  }

  const handleSuggestedPrompt = (prompt: string) => {
    setInput(prompt)
    inputRef.current?.focus()
  }

  const handleClear = async () => {
    try {
      await clearChatHistory()
      setMessages([])
      setStreamingContent('')
      setError(null)
      setStatusMessage(null)
    } catch (err) {
      setError(err instanceof Error ? err.message : '清空对话失败')
    }
  }

  return (
    <div className="flex flex-col h-full bg-mesh">
      <header className="relative z-10 flex items-center justify-between px-6 h-14 border-b border-[rgb(var(--border))] bg-[rgb(var(--card))]/70 backdrop-blur-xl shrink-0">
        <div className="flex items-center gap-3">
          <div className="flex items-center justify-center w-8 h-8 rounded-xl bg-gradient-to-br from-primary-500 to-primary-600 shadow-sm shadow-primary-500/20">
            <Sparkles className="w-4 h-4 text-white" />
          </div>
          <div>
            <h2 className="font-serif text-[15px] font-semibold text-[rgb(var(--foreground))] tracking-tight">
              学习对话
            </h2>
          </div>
        </div>
        <Button
          variant="ghost"
          size="sm"
          onClick={handleClear}
          disabled={messages.length === 0}
          className="text-[rgb(var(--muted-foreground))] hover:text-[rgb(var(--foreground))] rounded-lg"
        >
          <RefreshCw className="w-3.5 h-3.5 mr-1.5" />
          清空对话
        </Button>
      </header>

      <div className="flex-1 overflow-y-auto relative z-10">
        {isLoadingHistory && messages.length === 0 ? (
          <div className="flex items-center justify-center h-full">
            <div className="flex flex-col items-center gap-3">
              <Loader2 className="w-6 h-6 animate-spin text-[rgb(var(--primary))]" />
              <span className="text-sm text-[rgb(var(--muted-foreground))]">加载历史消息...</span>
            </div>
          </div>
        ) : messages.length === 0 && !isStreaming ? (
          <div className="flex flex-col items-center justify-center h-full px-6 py-10 relative">
            {/* Background decoration */}
            <div className="absolute top-[8%] left-[10%] w-56 h-56 rounded-full bg-primary-500/[0.04] blur-[80px] pointer-events-none" />
            <div className="absolute bottom-[15%] right-[12%] w-44 h-44 rounded-full bg-accent-500/[0.03] blur-[64px] pointer-events-none" />

            {/* Hero */}
            <div className="relative mb-10 animate-float-gentle">
              {/* Outer glow ring */}
              <div className="absolute -inset-3 rounded-[28px] bg-gradient-to-br from-primary-500/15 via-accent-500/10 to-primary-500/5 blur-xl" />

              {/* Main icon container */}
              <div className="relative flex items-center justify-center w-[88px] h-[88px] rounded-[24px] bg-gradient-to-br from-primary-500 via-primary-600 to-emerald-700 shadow-2xl shadow-primary-500/25">
                <Sparkles className="w-11 h-11 text-white" strokeWidth={1.6} />

                {/* Inner shine overlay */}
                <div className="absolute inset-0 rounded-[24px] bg-gradient-to-tr from-white/[0.08] to-transparent" />
              </div>

              {/* Orbiting elements */}
              <div className="absolute -top-1.5 -right-2.5 w-4 h-4 rounded-full bg-accent-400 border-[2.5px] border-white shadow-sm shadow-accent-400/30"
                   style={{ animation: 'breathe 3s ease-in-out infinite' }} />
              <div className="absolute bottom-[-4px] -left-3.5 w-3 h-3 rounded-full bg-primary-300 border-[2.5px] border-white shadow-sm shadow-primary-300/20"
                   style={{ animation: 'breathe 3s ease-in-out infinite 1.5s' }} />
              <div className="absolute top-1/2 -right-7 w-2 h-2 rounded-full bg-accent-300/70"
                   style={{ animation: 'breathe 3s ease-in-out infinite 0.75s' }} />
            </div>

            {/* Title & subtitle */}
            <h3 className="font-serif text-[26px] font-bold text-[rgb(var(--foreground))] mb-2.5 tracking-tight text-balance text-center leading-tight">
              你好，我是智学助手
            </h3>
            <p className="text-[rgb(var(--muted-foreground))] text-center text-sm mb-11 max-w-sm leading-relaxed">
              我是你的专属AI学习助手，可以帮你解答问题、生成学习资源、规划学习路径、评估学习效果
            </p>

            {/* Suggested prompts grid */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 w-full max-w-lg">
              {suggestedPrompts.map((prompt, i) => (
                <button
                  key={i}
                  onClick={() => handleSuggestedPrompt(prompt.text)}
                  className="group text-left px-4 py-4 rounded-2xl border border-[rgb(var(--border))]/80 bg-[rgb(var(--card))] hover:bg-[rgb(var(--card))] hover:border-primary-200 hover:shadow-xl hover:shadow-primary-500/6 transition-all duration-350 animate-slide-up relative overflow-hidden"
                  style={{ animationDelay: `${i * 90}ms` }}
                >
                  {/* Hover shimmer effect */}
                  <div className="absolute inset-0 opacity-0 group-hover:opacity-100 transition-opacity duration-500">
                    <div className="absolute inset-0 bg-gradient-to-r from-transparent via-primary-500/[0.03] to-transparent translate-x-[-100%] group-hover:translate-x-[100%] duration-1000" />
                  </div>

                  <div className="flex items-start gap-3 relative z-10">
                    <span className="text-xl mt-0.5 shrink-0">{prompt.icon}</span>
                    <div className="min-w-0">
                      <span className="text-[9.5px] font-bold uppercase tracking-[0.13em] text-primary-500/65">{prompt.tag}</span>
                      <p className="text-[13px] text-[rgb(var(--muted-foreground))] group-hover:text-[rgb(var(--foreground))/85] transition-colors duration-250 leading-snug mt-1">
                        {prompt.text}
                      </p>
                    </div>
                  </div>

                  {/* Bottom accent line on hover */}
                  <div className="absolute bottom-0 left-4 right-4 h-[1.5px] bg-gradient-to-r from-primary-400 via-primary-500 to-primary-400 opacity-0 group-hover:opacity-60 transition-opacity duration-300 rounded-full scale-x-0 group-hover:scale-x-100 origin-left" />
                </button>
              ))}
            </div>
          </div>
        ) : (
          <div className="max-w-3xl mx-auto px-4 py-6 space-y-5">
            {messages.map((msg) => (
              <div
                key={msg.id}
                className={cn(
                  'flex gap-3 animate-fade-in',
                  msg.role === 'user' && 'flex-row-reverse',
                  msg.role === 'status' && 'justify-center',
                )}
              >
                {msg.role === 'status' ? (
                  <span className="text-xs text-[rgb(var(--muted-foreground))] italic">
                    {msg.content}
                  </span>
                ) : (
                  <>
                    <div
                      className={cn(
                        'w-8 h-8 rounded-xl shrink-0 shadow-sm overflow-hidden',
                        msg.role === 'assistant'
                          ? 'flex items-center justify-center bg-gradient-to-br from-primary-500 to-primary-700'
                          : '',
                      )}
                    >
                      {msg.role === 'assistant' ? (
                        <Bot className="w-4 h-4 text-white" />
                      ) : (
                        <Avatar className="w-8 h-8">
                          {user?.avatar && <AvatarImage src={user.avatar} alt={user?.name || 'U'} />}
                          <AvatarFallback className="bg-gradient-to-br from-accent-400 to-accent-500 text-white text-xs font-medium">
                            {(user?.name || 'U').charAt(0).toUpperCase()}
                          </AvatarFallback>
                        </Avatar>
                      )}
                    </div>
                    <div
                      className={cn(
                        'max-w-[80%] rounded-2xl px-4 py-3',
                        msg.role === 'assistant'
                          ? 'bg-[rgb(var(--card))] border border-[rgb(var(--border))] shadow-sm'
                          : 'bg-gradient-to-br from-primary-500 to-primary-600 text-white shadow-md shadow-primary-500/15',
                      )}
                    >
                      {msg.role === 'user' ? (
                        <p className="text-sm whitespace-pre-wrap leading-relaxed">{msg.content}</p>
                      ) : (
                        <>
                          <MarkdownRenderer content={msg.content} />
                          {msg.structuredData && msg.structuredData.map((sd, i) => (
                            <StructuredDataCard key={i} data={sd} />
                          ))}
                          {msg.dbId && (
                            <div className="flex items-center gap-1 mt-2.5 pt-2.5 border-t border-[rgb(var(--border))]/50">
                              <button
                                onClick={() => {
                                  submitFeedback(msg.dbId!, 'positive')
                                    .then(() => setMessages(prev => prev.map(m => m.id === msg.id ? {...m, feedback: 'positive'} : m)))
                                    .catch(() => {})
                                }}
                                className={cn(
                                  'p-1.5 rounded-lg transition-all duration-200',
                                  msg.feedback === 'positive'
                                    ? 'text-[rgb(var(--primary))] bg-primary-50'
                                    : 'text-[rgb(var(--muted-foreground))] hover:text-[rgb(var(--primary))] hover:bg-primary-50'
                                )}
                                title="有帮助"
                              >
                                <ThumbsUp className="w-3.5 h-3.5" />
                              </button>
                              <button
                                onClick={() => {
                                  submitFeedback(msg.dbId!, 'negative')
                                    .then(() => setMessages(prev => prev.map(m => m.id === msg.id ? {...m, feedback: 'negative'} : m)))
                                    .catch(() => {})
                                }}
                                className={cn(
                                  'p-1.5 rounded-lg transition-all duration-200',
                                  msg.feedback === 'negative'
                                    ? 'text-red-500 bg-red-50'
                                    : 'text-[rgb(var(--muted-foreground))] hover:text-red-500 hover:bg-red-50'
                                )}
                                title="没帮助"
                              >
                                <ThumbsDown className="w-3.5 h-3.5" />
                              </button>
                            </div>
                          )}
                        </>
                      )}
                    </div>
                  </>
                )}
              </div>
            ))}

            {isStreaming && statusMessage && !streamingContent && (
              <div className="flex justify-center animate-fade-in">
                <span className="text-xs text-[rgb(var(--muted-foreground))] italic">
                  {statusMessage}
                </span>
              </div>
            )}

            {isStreaming && streamingContent && (
              <div className="flex gap-3 animate-fade-in">
                <div className="flex items-center justify-center w-8 h-8 rounded-xl shrink-0 bg-gradient-to-br from-primary-500 to-primary-700 shadow-sm">
                  <Bot className="w-4 h-4 text-white" />
                </div>
                <div className="max-w-[80%] rounded-2xl px-4 py-3 bg-[rgb(var(--card))] border border-[rgb(var(--border))] shadow-sm">
                  <MarkdownRenderer content={streamingContent} />
                  <span className="inline-block w-[2px] h-4 bg-[rgb(var(--primary))] ml-0.5 animate-pulse align-middle" />
                </div>
              </div>
            )}

            {isStreaming && !streamingContent && !statusMessage && (
              <div className="flex gap-3 animate-fade-in">
                <div className="flex items-center justify-center w-8 h-8 rounded-xl shrink-0 bg-gradient-to-br from-primary-500 to-primary-700 shadow-sm">
                  <Bot className="w-4 h-4 text-white" />
                </div>
                <div className="rounded-2xl px-4 py-3 bg-[rgb(var(--card))] border border-[rgb(var(--border))] shadow-sm">
                  <StreamingDots />
                </div>
              </div>
            )}

            {error && (
              <div className="flex justify-center">
                <div className="flex items-center gap-2 px-4 py-2.5 rounded-xl bg-red-50 border border-red-200/60 text-sm text-red-600 shadow-sm">
                  <span>{error}</span>
                  <button
                    onClick={() => { if (lastSentMessageRef.current) { setInput(lastSentMessageRef.current); setTimeout(() => handleSend(), 0); } }}
                    className="underline hover:no-underline font-medium"
                  >
                    重试
                  </button>
                </div>
              </div>
            )}

            <div ref={messagesEndRef} />
          </div>
        )}
      </div>

      <div className="relative z-10 border-t border-[rgb(var(--border))] bg-[rgb(var(--card))]/70 backdrop-blur-xl p-4 shrink-0">
        <div className="max-w-3xl mx-auto flex items-center gap-3">
          <div className="flex-1 relative">
            <Input
              ref={inputRef}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="输入你的问题，Enter 发送..."
              disabled={isStreaming}
              className="flex-1 pr-12 rounded-xl border-[rgb(var(--border))] bg-[rgb(var(--background))] focus:ring-primary-500/20 focus:border-primary-400 transition-shadow"
            />
          </div>
          <Button
            onClick={handleSend}
            disabled={!input.trim() || isStreaming}
            size="md"
            className="shrink-0 rounded-xl bg-gradient-to-r from-primary-500 to-primary-600 hover:from-primary-600 hover:to-primary-700 shadow-md shadow-primary-500/15 transition-all duration-200 hover:shadow-lg hover:shadow-primary-500/25"
          >
            <Send className="w-4 h-4" />
          </Button>
        </div>
        <p className="text-center text-[11px] text-[rgb(var(--muted-foreground))] mt-2.5 opacity-50">
          智学助手可能产生不准确的信息，请结合教材和教师指导使用
        </p>
      </div>
    </div>
  )
}
