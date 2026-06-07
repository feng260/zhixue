﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿'use client'

import { useState, useRef, useEffect } from 'react'
import {
  HelpCircle,
  Send,
  Lightbulb,
  Bot,
  RefreshCw,
  Volume2,
  Square,
} from 'lucide-react'
import {
  askQuestionStream,
  getHint,
  getCourses,
  getTutoringHistory,
  clearTutoringHistory,
  synthesizeSpeech,
  type StreamChunk,
} from '@/lib/api'
import { useSubscription } from '@/lib/subscription'
import QuotaWarning from '@/components/QuotaWarning'
import { trackBehavior, BehaviorEventType } from '@/lib/behavior'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Avatar, AvatarFallback, AvatarImage } from '@/components/ui/avatar'
import { MarkdownRenderer } from '@/components/MarkdownRenderer'
import { cn } from '@/lib/utils'
import { DEFAULT_COURSE_OPTIONS } from '@/lib/constants'
import { useAuthStore } from '@/lib/auth'

interface TutoringMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  audio_available?: boolean
  audio_url?: string | null
}

const suggestedQuestions = [
  '请解释快速排序算法的原理和实现步骤',
  '我不理解TCP拥塞控制中的慢启动算法',
  '数据库中的索引是如何提高查询性能的？',
  '请帮我分析进程和线程的区别',
]

export default function TutoringView() {
  const { user } = useAuthStore()
  const { getQuota, fetchStatus } = useSubscription()
  const [messages, setMessages] = useState<TutoringMessage[]>([])
  const [courseOptions, setCourseOptions] = useState<string[]>([...DEFAULT_COURSE_OPTIONS])
  const [input, setInput] = useState('')
  const [isStreaming, setIsStreaming] = useState(false)
  const [streamingContent, setStreamingContent] = useState('')
  const [hintMode, setHintMode] = useState(false)
  const [selectedCourse, setSelectedCourse] = useState('')
  const [topicInput, setTopicInput] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [playingAudioId, setPlayingAudioId] = useState<string | null>(null)
  const messagesEndRef = useRef<HTMLDivElement>(null)
  const lastSentMessageRef = useRef<string>('')
  const abortControllerRef = useRef<AbortController | null>(null)
  const pendingQuestionRef = useRef<string>('')
  const audioRef = useRef<HTMLAudioElement | null>(null)

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, streamingContent])

  useEffect(() => {
    getCourses().then((courses) => {
      if (courses.length > 0) setCourseOptions(courses)
    })
    if (user?.id) {
      getTutoringHistory(String(user.id)).then((history) => {
        if (history && history.length > 0) {
          const loaded: TutoringMessage[] = history.map((msg) => ({
            id: `tutor-hist-${msg.id}`,
            role: msg.role as 'user' | 'assistant',
            content: msg.content,
          }))
          setMessages(loaded)
        }
      }).catch(() => {})
    }
    fetchStatus()
  }, [user?.id, fetchStatus])

  useEffect(() => {
    return () => {
      if (abortControllerRef.current) {
        abortControllerRef.current.abort()
      }
      if (audioRef.current) {
        audioRef.current.pause()
        audioRef.current = null
      }
    }
  }, [])

  useEffect(() => {
    const handleTutoringAsk = (e: Event) => {
      const { question } = (e as CustomEvent).detail || {}
      if (question) {
        pendingQuestionRef.current = question
        setInput(question)
      }
    }
    window.addEventListener('tutoring-ask', handleTutoringAsk)
    return () => window.removeEventListener('tutoring-ask', handleTutoringAsk)
  }, [])

  useEffect(() => {
    if (pendingQuestionRef.current && input === pendingQuestionRef.current && !isStreaming) {
      const q = pendingQuestionRef.current
      pendingQuestionRef.current = ''
      handleSend()
    }
  }, [input])

  const handleSend = async () => {
    const trimmed = input.trim()
    if (!trimmed || isStreaming) return

    lastSentMessageRef.current = trimmed

    trackBehavior(BehaviorEventType.TUTORING_ASK, { question: trimmed, course_name: selectedCourse, hint_mode: hintMode })

    const userMsg: TutoringMessage = {
      id: `tutor-${Date.now()}-user`,
      role: 'user',
      content: trimmed,
    }

    setMessages((prev) => [...prev, userMsg])
    setInput('')
    setIsStreaming(true)
    setStreamingContent('')
    setError(null)

    if (hintMode) {
      try {
        const res = await getHint(trimmed, 1, selectedCourse)
        const assistantMsg: TutoringMessage = {
          id: `tutor-${Date.now()}-assistant`,
          role: 'assistant',
          content: res.hint,
        }
        setMessages((prev) => [...prev, assistantMsg])
      } catch (err) {
        setError(err instanceof Error ? err.message : '获取提示失败')
      } finally {
        setIsStreaming(false)
      }
    } else {
      let fullContent = ''

      abortControllerRef.current = askQuestionStream(
        trimmed,
        selectedCourse,
        topicInput,
        (chunk: StreamChunk) => {
          if (chunk.type === 'text' && chunk.content) {
            fullContent += chunk.content
            setStreamingContent(fullContent)
          } else if (chunk.type === 'done') {
            const msgId = `tutor-${Date.now()}-assistant`
            const assistantMsg: TutoringMessage = {
              id: msgId,
              role: 'assistant',
              content: fullContent,
              audio_available: false,
              audio_url: null,
            }
            setMessages((prev) => [...prev, assistantMsg])
            setIsStreaming(false)
            setStreamingContent('')
            abortControllerRef.current = null

            // 异步请求语音合成，成功后更新消息状态
            synthesizeSpeech(fullContent).then((result) => {
              if (result.success && result.audio_url) {
                setMessages((prev) =>
                  prev.map((m) =>
                    m.id === msgId
                      ? { ...m, audio_available: true, audio_url: result.audio_url }
                      : m
                  )
                )
              }
            }).catch(() => {
              // 语音合成失败，不影响文字回答
            })
          } else if (chunk.type === 'error') {
            setError((chunk.data?.message as string) || '请求出错')
            setIsStreaming(false)
            setStreamingContent('')
            abortControllerRef.current = null
          }
        },
        (err: Error) => {
          setError(err.message)
          setIsStreaming(false)
          setStreamingContent('')
          abortControllerRef.current = null
        },
      )
    }
  }

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSend()
    }
  }

  const handleSuggestedQuestion = (question: string) => {
    setInput(question)
  }

  const handlePlayAudio = async (msg: TutoringMessage) => {
    // 如果正在播放同一条消息，则停止
    if (playingAudioId === msg.id) {
      if (audioRef.current) {
        audioRef.current.pause()
        audioRef.current = null
      }
      setPlayingAudioId(null)
      return
    }

    // 停止当前播放
    if (audioRef.current) {
      audioRef.current.pause()
      audioRef.current = null
    }

    // 如果有现成的音频URL，直接播放
    if (msg.audio_url) {
      const audio = new Audio(msg.audio_url)
      audioRef.current = audio
      setPlayingAudioId(msg.id)
      audio.onended = () => {
        setPlayingAudioId(null)
        audioRef.current = null
      }
      audio.onerror = () => {
        setPlayingAudioId(null)
        audioRef.current = null
      }
      audio.play().catch(() => {
        setPlayingAudioId(null)
        audioRef.current = null
      })
      return
    }

    // 否则调用语音合成API
    try {
      setPlayingAudioId(msg.id)
      const result = await synthesizeSpeech(msg.content)
      if (result.success && result.audio_url) {
        const audio = new Audio(result.audio_url)
        audioRef.current = audio
        audio.onended = () => {
          setPlayingAudioId(null)
          audioRef.current = null
        }
        audio.onerror = () => {
          setPlayingAudioId(null)
          audioRef.current = null
        }
        audio.play().catch(() => {
          setPlayingAudioId(null)
          audioRef.current = null
        })
      } else {
        setPlayingAudioId(null)
      }
    } catch {
      setPlayingAudioId(null)
    }
  }

  const handleClear = async () => {
    setMessages([])
    setStreamingContent('')
    setError(null)
    if (user?.id) {
      try { await clearTutoringHistory(String(user.id)) } catch {}
    }
  }

  const chatQuota = getQuota('chat')

  return (
    <div className="flex flex-col h-full">
      {chatQuota.limit > 0 && <div className="px-4 pt-3"><QuotaWarning type="chat" used={chatQuota.used} limit={chatQuota.limit} /></div>}
      <header className="px-6 h-16 border-b border-[rgb(var(--border))] bg-[rgb(var(--card))] flex items-center justify-between shrink-0">
        <div className="flex items-center gap-2">
          <HelpCircle className="w-5 h-5 text-[rgb(var(--primary))]" />
          <h2 className="font-serif text-lg font-semibold text-[rgb(var(--foreground))]">
            智能辅导
          </h2>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => setHintMode(!hintMode)}
            className={cn(
              'flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border transition-all duration-200',
              hintMode
                ? 'bg-accent-50 border-accent-300 text-accent-700 dark:bg-accent-900/30 dark:border-accent-700 dark:text-accent-300'
                : 'border-[rgb(var(--border))] text-[rgb(var(--muted-foreground))] hover:border-accent-200',
            )}
          >
            <Lightbulb className="w-3.5 h-3.5" />
            提示模式{hintMode ? ' 已开启' : ' 已关闭'}
          </button>
          <Button
            variant="ghost"
            size="sm"
            onClick={handleClear}
            disabled={messages.length === 0}
          >
            <RefreshCw className="w-4 h-4" />
          </Button>
        </div>
      </header>

      <div className="flex-1 overflow-y-auto">
        {messages.length === 0 && !isStreaming ? (
          <div className="flex flex-col items-center justify-center h-full px-6 py-12">
            <div className="flex items-center justify-center w-20 h-20 rounded-2xl bg-gradient-to-br from-[rgb(var(--accent))] to-[rgb(var(--primary))] mb-6 shadow-lg shadow-[rgb(var(--accent))]/20">
              <HelpCircle className="w-10 h-10 text-[rgb(var(--primary-foreground))]" />
            </div>
            <h3 className="font-serif text-2xl font-bold text-[rgb(var(--foreground))] mb-2">
              智能辅导
            </h3>
            <p className="text-[rgb(var(--muted-foreground))] text-center mb-6 max-w-md">
              输入你的问题，AI辅导老师会一步步引导你理解概念、掌握方法。开启"提示模式"可获取思考引导而非直接答案。
            </p>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 w-full max-w-lg">
              {suggestedQuestions.map((question, i) => (
                <button
                  key={i}
                  onClick={() => handleSuggestedQuestion(question)}
                  className="text-left px-4 py-3 rounded-xl border border-[rgb(var(--border))] text-sm text-[rgb(var(--muted-foreground))] hover:border-[rgb(var(--primary))]/30 hover:bg-primary-50/50 dark:hover:bg-primary-900/20 transition-all duration-200"
                >
                  {question}
                </button>
              ))}
            </div>
          </div>
        ) : (
          <div className="max-w-3xl mx-auto px-4 py-6 space-y-6">
            {messages.map((msg) => (
              <div
                key={msg.id}
                className={cn(
                  'flex gap-4 animate-fade-in',
                  msg.role === 'user' && 'flex-row-reverse',
                )}
              >
                <div
                  className={cn(
                    'w-8 h-8 rounded-full shrink-0 overflow-hidden',
                    msg.role === 'assistant'
                      ? 'flex items-center justify-center bg-gradient-to-br from-[rgb(var(--accent))] to-[rgb(var(--primary))]'
                      : '',
                  )}
                >
                  {msg.role === 'assistant' ? (
                    <Bot className="w-4 h-4 text-[rgb(var(--primary-foreground))]" />
                  ) : (
                    <Avatar className="w-8 h-8">
                      {user?.avatar && <AvatarImage src={user.avatar} alt={user?.name || 'U'} />}
                      <AvatarFallback className="bg-[rgb(var(--primary))] text-white text-xs font-medium">
                        {(user?.name || 'U').charAt(0).toUpperCase()}
                      </AvatarFallback>
                    </Avatar>
                  )}
                </div>
                <div
                  className={cn(
                    'max-w-[80%] rounded-2xl px-4 py-3',
                    msg.role === 'assistant'
                      ? 'bg-[rgb(var(--card))] border border-[rgb(var(--border))]'
                      : 'bg-[rgb(var(--accent))] text-[rgb(var(--accent-foreground))]',
                  )}
                >
                  {msg.role === 'user' ? (
                    <p className="text-sm whitespace-pre-wrap">{msg.content}</p>
                  ) : (
                    <div>
                      <MarkdownRenderer content={msg.content} />
                      {msg.audio_available && (
                        <button
                          onClick={() => handlePlayAudio(msg)}
                          className="mt-2 inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border border-[rgb(var(--border))] text-[rgb(var(--muted-foreground))] hover:border-[rgb(var(--primary))]/30 hover:text-[rgb(var(--primary))] transition-all duration-200"
                          title={playingAudioId === msg.id ? '停止播放' : '语音播放'}
                        >
                          {playingAudioId === msg.id ? (
                            <>
                              <Square className="w-3.5 h-3.5" />
                              停止播放
                            </>
                          ) : (
                            <>
                              <Volume2 className="w-3.5 h-3.5" />
                              语音播放
                            </>
                          )}
                        </button>
                      )}
                    </div>
                  )}
                </div>
              </div>
            ))}

            {isStreaming && streamingContent && (
              <div className="flex gap-4 animate-fade-in">
                <div className="flex items-center justify-center w-8 h-8 rounded-full shrink-0 bg-gradient-to-br from-[rgb(var(--accent))] to-[rgb(var(--primary))]">
                  <Bot className="w-4 h-4 text-[rgb(var(--primary-foreground))]" />
                </div>
                <div className="max-w-[80%] rounded-2xl px-4 py-3 bg-[rgb(var(--card))] border border-[rgb(var(--border))]">
                  <MarkdownRenderer content={streamingContent} />
                  <span className="inline-block w-[2px] h-4 bg-[rgb(var(--accent))] ml-0.5 animate-pulse align-middle" />
                </div>
              </div>
            )}

            {isStreaming && !streamingContent && !hintMode && (
              <div className="flex gap-4 animate-fade-in">
                <div className="flex items-center justify-center w-8 h-8 rounded-full shrink-0 bg-gradient-to-br from-[rgb(var(--accent))] to-[rgb(var(--primary))]">
                  <Bot className="w-4 h-4 text-[rgb(var(--primary-foreground))]" />
                </div>
                <div className="rounded-2xl px-4 py-3 bg-[rgb(var(--card))] border border-[rgb(var(--border))]">
                  <span className="inline-flex items-center gap-1">
                    <span className="streaming-dot" />
                    <span className="streaming-dot" />
                    <span className="streaming-dot" />
                  </span>
                </div>
              </div>
            )}

            {isStreaming && hintMode && (
              <div className="flex gap-4 animate-fade-in">
                <div className="flex items-center justify-center w-8 h-8 rounded-full shrink-0 bg-gradient-to-br from-[rgb(var(--accent))] to-[rgb(var(--primary))]">
                  <Bot className="w-4 h-4 text-[rgb(var(--primary-foreground))]" />
                </div>
                <div className="rounded-2xl px-4 py-3 bg-[rgb(var(--card))] border border-[rgb(var(--border))]">
                  <span className="text-xs text-[rgb(var(--muted-foreground))]">正在生成提示...</span>
                </div>
              </div>
            )}

            {hintMode && messages.length > 0 && (
              <div className="flex justify-center">
                <div className="flex items-center gap-2 px-4 py-2 rounded-lg bg-accent-50 dark:bg-accent-900/20 border border-accent-200 dark:border-accent-800 text-xs text-accent-700 dark:text-accent-300">
                  <Lightbulb className="w-3.5 h-3.5" />
                  提示模式已开启，AI会提供引导性提示而非直接答案
                </div>
              </div>
            )}

            {error && (
              <div className="flex justify-center">
                <div className="flex items-center gap-2 px-4 py-2 rounded-lg bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 text-sm text-red-600 dark:text-red-400">
                  <span>{error}</span>
                  <button onClick={() => { if (lastSentMessageRef.current) { setInput(lastSentMessageRef.current); setTimeout(() => handleSend(), 0); } }} className="underline hover:no-underline">
                    重试
                  </button>
                </div>
              </div>
            )}

            <div ref={messagesEndRef} />
          </div>
        )}
      </div>

      <div className="border-t border-[rgb(var(--border))] bg-[rgb(var(--card))] p-4 shrink-0">
        <div className="max-w-3xl mx-auto space-y-2">
          <div className="flex items-center gap-2">
            <select
              value={selectedCourse}
              onChange={(e) => setSelectedCourse(e.target.value)}
              className="px-3 py-1.5 rounded-lg border border-[rgb(var(--border))] bg-[rgb(var(--card))] text-xs text-[rgb(var(--foreground))] focus:outline-none focus:ring-2 focus:ring-[rgb(var(--primary))]"
            >
              <option value="">选择课程上下文...</option>
              {courseOptions.map((c) => (
                <option key={c} value={c}>{c}</option>
              ))}
            </select>
            <Input
              value={topicInput}
              onChange={(e) => setTopicInput(e.target.value)}
              placeholder="输入具体知识点（可选）"
              className="flex-1 text-xs"
            />
          </div>

          <div className="flex items-center gap-3">
            <Input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="输入你的问题..."
              disabled={isStreaming}
              className="flex-1"
            />
            <Button
              onClick={handleSend}
              disabled={!input.trim() || isStreaming}
              size="md"
              className="shrink-0 gap-2"
            >
              <Send className="w-4 h-4" />
              提问
            </Button>
          </div>
        </div>
      </div>
    </div>
  )
}
