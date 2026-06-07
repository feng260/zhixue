﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿﻿'use client'

import { useState, useEffect } from 'react'
import {
  BarChart3,
  TrendingUp,
  Clock,
  Award,
  Target,
  CheckCircle2,
  XCircle,
  ChevronRight,
  RefreshCw,
  Loader2,
  Trophy,
  BookOpen,
  Sparkles,
  Brain,
} from 'lucide-react'
import {
  generateQuiz,
  submitAnswer,
  getProgressReport,
  analyzePerformance,
  getCourses,
  catStartTest,
  catGetNextQuestion,
  catSubmitAnswer,
  catGetResult,
  type QuizData,
  type QuizQuestion,
  type CATQuestion,
  type CATTestResult,
} from '@/lib/api'
import { useSubscription } from '@/lib/subscription'
import UpgradePrompt from '@/components/UpgradePrompt'
import { trackBehavior, BehaviorEventType } from '@/lib/behavior'
import { Card, CardHeader, CardTitle, CardContent } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Progress } from '@/components/ui/progress'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { MarkdownRenderer } from '@/components/MarkdownRenderer'
import { cn } from '@/lib/utils'
import { DEFAULT_COURSE_OPTIONS, difficultyLabel } from '@/lib/constants'

interface AnswerResult {
  questionId: string
  isCorrect: boolean
  feedback: string
  knowledgeGaps?: string[]
  recommendedReview?: string[]
  similarQuestionsHint?: string[]
}

type ViewState = 'select' | 'quiz' | 'result' | 'report' | 'analysis' | 'cat' | 'cat_result'

function QuizView({
  quiz,
  onComplete,
}: {
  quiz: QuizData
  onComplete: (results: AnswerResult[]) => void
}) {
  const [currentIndex, setCurrentIndex] = useState(0)
  const [answers, setAnswers] = useState<Record<string, string>>({})
  const [results, setResults] = useState<AnswerResult[]>([])
  const [submittedQuestions, setSubmittedQuestions] = useState<Set<string>>(new Set())
  const [isSubmitting, setIsSubmitting] = useState(false)

  const question = quiz.questions[currentIndex]
  const isLast = currentIndex === quiz.questions.length - 1
  const allSubmitted = quiz.questions.every((q) => submittedQuestions.has(q.id))

  const handleAnswer = (qId: string, answer: string) => {
    if (submittedQuestions.has(qId)) return
    setAnswers((prev) => ({ ...prev, [qId]: answer }))
  }

  const handleSubmitAnswer = async () => {
    if (!answers[question.id] || submittedQuestions.has(question.id)) return

    setIsSubmitting(true)
    try {
      const res = await submitAnswer(
        question.id,
        question.content,
        answers[question.id],
        question.answer || '',
        question.type,
        quiz.course_name,
      )
      const result: AnswerResult = {
        questionId: question.id,
        isCorrect: res.is_correct,
        feedback: res.feedback,
        knowledgeGaps: res.knowledge_gaps,
        recommendedReview: res.recommended_review,
        similarQuestionsHint: res.similar_questions_hint
          ? (Array.isArray(res.similar_questions_hint) ? res.similar_questions_hint : [res.similar_questions_hint])
          : undefined,
      }
      setResults((prev) => [...prev, result])
      setSubmittedQuestions((prev) => new Set(prev).add(question.id))
    } catch {
      setResults((prev) => [
        ...prev,
        { questionId: question.id, isCorrect: false, feedback: '提交失败，请重试' },
      ])
    } finally {
      setIsSubmitting(false)
    }
  }

  const handleComplete = () => {
    onComplete(results)
  }

  const getResult = (qId: string) => results.find((r) => r.questionId === qId)

  return (
    <div className="space-y-6 animate-fade-in">
      <Card>
        <CardContent className="p-5">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className="text-lg font-semibold font-serif text-[rgb(var(--foreground))]">
                {quiz.course_name} 测验
              </h3>
              <p className="text-sm text-[rgb(var(--muted-foreground))]">
                {quiz.topic} · {quiz.total_questions}题 · 难度 {quiz.difficulty}
              </p>
            </div>
            <Badge variant="primary">
              第{currentIndex + 1}/{quiz.questions.length} 题
            </Badge>
          </div>
          <Progress value={((currentIndex + 1) / quiz.questions.length) * 100} />
        </CardContent>
      </Card>

      <Card key={question.id}>
        <CardContent className="p-5 space-y-4">
          <div className="flex items-start gap-3">
            <Badge size="sm" variant="primary">{currentIndex + 1}</Badge>
            <div className="flex-1">
              <h4 className="text-sm font-medium font-serif text-[rgb(var(--foreground))] mb-3">
                {question.content}
              </h4>

              {question.type === 'single_choice' && (
                <div className="space-y-2">
                  {(question.options || []).map((option, idx) => {
                    const isSelected = answers[question.id] === option
                    const result = getResult(question.id)
                    const isCorrect = result && option === question.answer
                    const isWrong = result && isSelected && !result.isCorrect

                    return (
                      <button
                        key={idx}
                        onClick={() => handleAnswer(question.id, option)}
                        disabled={submittedQuestions.has(question.id)}
                        className={cn(
                          'w-full text-left px-4 py-3 rounded-lg border text-sm transition-all duration-200',
                          isSelected && !submittedQuestions.has(question.id) && 'border-primary-400 bg-primary-50 dark:bg-primary-900/20',
                          isCorrect && 'border-primary-400 bg-primary-50 dark:bg-primary-900/20',
                          isWrong && 'border-red-400 bg-red-50 dark:bg-red-900/20',
                          !isSelected && !submittedQuestions.has(question.id) && 'border-[rgb(var(--border))] hover:border-primary-200',
                          submittedQuestions.has(question.id) && !isSelected && !isCorrect && 'opacity-60',
                        )}
                      >
                        <div className="flex items-center justify-between">
                          <span>{option}</span>
                          {isCorrect && <CheckCircle2 className="w-4 h-4 text-[rgb(var(--primary))]" />}
                          {isWrong && <XCircle className="w-4 h-4 text-red-600" />}
                        </div>
                      </button>
                    )
                  })}
                </div>
              )}

              {question.type === 'true_false' && (
                <div className="flex gap-3">
                  {['正确', '错误'].map((option) => {
                    const isSelected = answers[question.id] === option
                    const result = getResult(question.id)
                    const isCorrect = result && option === question.answer
                    const isWrong = result && isSelected && !result.isCorrect

                    return (
                      <button
                        key={option}
                        onClick={() => handleAnswer(question.id, option)}
                        disabled={submittedQuestions.has(question.id)}
                        className={cn(
                          'flex-1 px-4 py-3 rounded-lg border text-sm font-medium transition-all duration-200',
                          isSelected && !submittedQuestions.has(question.id) && 'border-primary-400 bg-primary-50 dark:bg-primary-900/20',
                          isCorrect && 'border-primary-400 bg-primary-50 dark:bg-primary-900/20',
                          isWrong && 'border-red-400 bg-red-50 dark:bg-red-900/20',
                          !isSelected && !submittedQuestions.has(question.id) && 'border-[rgb(var(--border))] hover:border-primary-200',
                          submittedQuestions.has(question.id) && !isSelected && !isCorrect && 'opacity-60',
                        )}
                      >
                        <div className="flex items-center justify-center gap-2">
                          <span>{option}</span>
                          {isCorrect && <CheckCircle2 className="w-4 h-4 text-[rgb(var(--primary))]" />}
                          {isWrong && <XCircle className="w-4 h-4 text-red-600" />}
                        </div>
                      </button>
                    )
                  })}
                </div>
              )}

              {question.type === 'short_answer' && (
                <textarea
                  className="w-full rounded-lg border border-[rgb(var(--border))] bg-[rgb(var(--card))] p-3 text-sm min-h-[100px] focus:outline-none focus:ring-2 focus:ring-[rgb(var(--primary))]"
                  placeholder="请输入你的答案..."
                  value={answers[question.id] || ''}
                  onChange={(e) => handleAnswer(question.id, e.target.value)}
                  disabled={submittedQuestions.has(question.id)}
                />
              )}

              {getResult(question.id) && (
                <div className={cn(
                  'mt-3 p-3 rounded-lg border',
                  getResult(question.id)!.isCorrect
                    ? 'bg-primary-50 dark:bg-primary-900/20 border-primary-200 dark:border-primary-800'
                    : 'bg-red-50 dark:bg-red-900/20 border-red-200 dark:border-red-800',
                )}>
                  <p className={cn(
                    'text-xs font-medium mb-1',
                    getResult(question.id)!.isCorrect ? 'text-primary-700 dark:text-primary-300' : 'text-red-700 dark:text-red-300',
                  )}>
                    {getResult(question.id)!.isCorrect ? '回答正确！' : '回答错误'}
                  </p>
                  <p className="text-xs text-[rgb(var(--muted-foreground))]">
                    {getResult(question.id)!.feedback}
                  </p>
                  {!getResult(question.id)!.isCorrect && question.answer && (
                    <p className="text-xs text-[rgb(var(--muted-foreground))] mt-1">
                      正确答案: {question.answer}
                    </p>
                  )}
                  {question.explanation && (
                    <div className="mt-2 pt-2 border-t border-[rgb(var(--border))]/50">
                      <p className="text-xs font-medium text-[rgb(var(--foreground))] mb-0.5">解析</p>
                      <p className="text-xs text-[rgb(var(--muted-foreground))]">{question.explanation}</p>
                    </div>
                  )}
                  {question.common_mistakes && question.common_mistakes.length > 0 && (
                    <div className="mt-2 pt-2 border-t border-[rgb(var(--border))]/50">
                      <p className="text-xs font-medium text-amber-600 dark:text-amber-400 mb-0.5">常见错误</p>
                      <ul className="text-xs text-[rgb(var(--muted-foreground))] space-y-0.5">
                        {question.common_mistakes.map((m, i) => (
                          <li key={i} className="flex items-start gap-1">
                            <span className="text-amber-500 mt-0.5 shrink-0">•</span>
                            {m}
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                  {question.related_topics && question.related_topics.length > 0 && (
                    <div className="mt-2 pt-2 border-t border-[rgb(var(--border))]/50">
                      <p className="text-xs font-medium text-[rgb(var(--foreground))] mb-1">相关知识点</p>
                      <div className="flex flex-wrap gap-1">
                        {question.related_topics.map((t) => (
                          <Badge key={t} variant="outline" size="sm">{t}</Badge>
                        ))}
                      </div>
                    </div>
                  )}
                  {getResult(question.id)!.similarQuestionsHint && (
                    <div className="mt-2 pt-2 border-t border-[rgb(var(--border))]/50">
                      <p className="text-xs font-medium text-blue-600 dark:text-blue-400 mb-0.5">同类题提示</p>
                      <p className="text-xs text-[rgb(var(--muted-foreground))]">{getResult(question.id)!.similarQuestionsHint}</p>
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>
        </CardContent>
      </Card>

      <div className="flex justify-between">
        <Button
          variant="outline"
          disabled={currentIndex === 0}
          onClick={() => setCurrentIndex((prev) => prev - 1)}
        >
          上一题
        </Button>

        <div className="flex gap-2">
          {!submittedQuestions.has(question.id) ? (
            <Button
              onClick={handleSubmitAnswer}
              disabled={!answers[question.id] || isSubmitting}
              isLoading={isSubmitting}
            >
              提交答案
            </Button>
          ) : isLast || allSubmitted ? (
            <Button onClick={handleComplete} className="gap-2">
              <Trophy className="w-4 h-4" />
              完成测验
            </Button>
          ) : (
            <Button onClick={() => setCurrentIndex((prev) => prev + 1)}>
              下一题
              <ChevronRight className="w-4 h-4" />
            </Button>
          )}
        </div>
      </div>
    </div>
  )
}

function ResultView({
  quiz,
  results,
  onRetry,
  onNewQuiz,
}: {
  quiz: QuizData
  results: AnswerResult[]
  onRetry: () => void
  onNewQuiz: () => void
}) {
  const [showOnlyMistakes, setShowOnlyMistakes] = useState(false)
  const [expandedQuestions, setExpandedQuestions] = useState<Set<string>>(new Set())

  const correctCount = results.filter((r) => r.isCorrect).length
  const totalQuestions = quiz.questions.length
  const percentage = totalQuestions > 0 ? Math.round((correctCount / totalQuestions) * 100) : 0

  const wrongResults = results.filter((r) => !r.isCorrect)
  const allRecommendedReview = Array.from(new Set(results.flatMap((r) => r.recommendedReview || [])))
  const allKnowledgeGaps = Array.from(new Set(results.flatMap((r) => r.knowledgeGaps || [])))

  const displayedQuestions = showOnlyMistakes
    ? quiz.questions.filter((q) => !results.find((r) => r.questionId === q.id)?.isCorrect)
    : quiz.questions

  const toggleExpand = (qId: string) => {
    setExpandedQuestions((prev) => {
      const next = new Set(prev)
      if (next.has(qId)) next.delete(qId)
      else next.add(qId)
      return next
    })
  }

  return (
    <div className="space-y-6 animate-fade-in">
      <Card className="text-center">
        <CardContent className="p-8">
          <div className={cn(
            'flex items-center justify-center w-20 h-20 rounded-full mx-auto mb-4',
            percentage >= 60
              ? 'bg-gradient-to-br from-primary-400 to-primary-500'
              : 'bg-gradient-to-br from-red-400 to-orange-500',
          )}>
            <Trophy className="w-10 h-10 text-white" />
          </div>
          <h3 className="text-2xl font-bold font-serif text-[rgb(var(--foreground))] mb-2">
            测验完成！
          </h3>
          <div className={cn(
            'text-5xl font-bold mb-2',
            percentage >= 60 ? 'text-[rgb(var(--primary))]' : 'text-red-600',
          )}>
            {percentage}%
          </div>
          <p className="text-sm text-[rgb(var(--muted-foreground))]">
            正确 {correctCount}/{totalQuestions} 题
          </p>
        </CardContent>
      </Card>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <Card>
          <CardContent className="p-4 text-center">
            <Award className="w-8 h-8 text-[rgb(var(--accent))] mx-auto mb-2" />
            <div className="text-xl font-bold text-[rgb(var(--foreground))]">{correctCount}</div>
            <p className="text-xs text-[rgb(var(--muted-foreground))]">正确题数</p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4 text-center">
            <CheckCircle2 className="w-8 h-8 text-[rgb(var(--primary))] mx-auto mb-2" />
            <div className="text-xl font-bold text-[rgb(var(--foreground))]">
              {percentage}%
            </div>
            <p className="text-xs text-[rgb(var(--muted-foreground))]">正确率</p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4 text-center">
            <XCircle className="w-8 h-8 text-red-500 mx-auto mb-2" />
            <div className="text-xl font-bold text-[rgb(var(--foreground))]">{totalQuestions - correctCount}</div>
            <p className="text-xs text-[rgb(var(--muted-foreground))]">错误题数</p>
          </CardContent>
        </Card>
      </div>

      {allKnowledgeGaps.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 font-serif">
              <Target className="w-5 h-5 text-red-500" />
              知识盲区
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="flex flex-wrap gap-2">
              {allKnowledgeGaps.map((g) => (
                <Badge key={g} variant="danger">{g}</Badge>
              ))}
            </div>
          </CardContent>
        </Card>
      )}

      {allRecommendedReview.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 font-serif">
              <BookOpen className="w-5 h-5 text-[rgb(var(--primary))]" />
              建议复习
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="flex flex-wrap gap-2">
              {allRecommendedReview.map((t) => (
                <Badge key={t} variant="primary" className="cursor-pointer hover:opacity-80 transition-opacity">{t}</Badge>
              ))}
            </div>
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader>
          <div className="flex items-center justify-between">
            <CardTitle className="flex items-center gap-2 font-serif">
              <BarChart3 className="w-5 h-5 text-[rgb(var(--primary))]" />
              答题详情
            </CardTitle>
            {wrongResults.length > 0 && (
              <Button
                variant={showOnlyMistakes ? 'primary' : 'outline'}
                size="sm"
                onClick={() => setShowOnlyMistakes(!showOnlyMistakes)}
                className="gap-1.5"
              >
                <XCircle className="w-3.5 h-3.5" />
                {showOnlyMistakes ? '查看全部' : '错题回顾'}
              </Button>
            )}
          </div>
        </CardHeader>
        <CardContent className="space-y-3">
          {displayedQuestions.map((q, i) => {
            const result = results.find((r) => r.questionId === q.id)
            const isExpanded = expandedQuestions.has(q.id)
            return (
              <div
                key={q.id}
                className={cn(
                  'p-3 rounded-lg border',
                  result?.isCorrect
                    ? 'border-primary-200 bg-primary-50/50 dark:border-primary-800 dark:bg-primary-900/10'
                    : 'border-red-200 bg-red-50/50 dark:border-red-800 dark:bg-red-900/10',
                )}
              >
                <div
                  className="flex items-start gap-3 cursor-pointer"
                  onClick={() => toggleExpand(q.id)}
                >
                  {result?.isCorrect ? (
                    <CheckCircle2 className="w-4 h-4 text-[rgb(var(--primary))] mt-0.5 shrink-0" />
                  ) : (
                    <XCircle className="w-4 h-4 text-red-600 mt-0.5 shrink-0" />
                  )}
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center justify-between mb-1">
                      <p className="text-sm font-medium text-[rgb(var(--foreground))]">
                        第{i + 1}题 · {q.type === 'single_choice' ? '单选' : q.type === 'true_false' ? '判断' : '简答'}
                      </p>
                      <div className="flex items-center gap-2">
                        <Badge variant={result?.isCorrect ? 'success' : 'danger'} size="sm">
                          {result?.isCorrect ? '正确' : '错误'}
                        </Badge>
                        <ChevronRight className={cn(
                          'w-4 h-4 text-[rgb(var(--muted-foreground))] transition-transform',
                          isExpanded && 'rotate-90',
                        )} />
                      </div>
                    </div>
                    <p className="text-sm text-[rgb(var(--muted-foreground))] truncate">
                      {q.content}
                    </p>
                    {result?.feedback && !isExpanded && (
                      <p className="text-xs text-[rgb(var(--muted-foreground))] mt-1 truncate">
                        {result.feedback}
                      </p>
                    )}
                  </div>
                </div>

                {isExpanded && (
                  <div className="mt-3 pl-7 space-y-2">
                    {result?.feedback && (
                      <div>
                        <p className="text-xs font-medium text-[rgb(var(--foreground))] mb-0.5">反馈</p>
                        <p className="text-xs text-[rgb(var(--muted-foreground))]">{result.feedback}</p>
                      </div>
                    )}
                    {!result?.isCorrect && q.answer && (
                      <div>
                        <p className="text-xs font-medium text-[rgb(var(--foreground))] mb-0.5">正确答案</p>
                        <p className="text-xs text-[rgb(var(--primary))]">{q.answer}</p>
                      </div>
                    )}
                    {q.explanation && (
                      <div className="pt-2 border-t border-[rgb(var(--border))]/50">
                        <p className="text-xs font-medium text-[rgb(var(--foreground))] mb-0.5">详细解析</p>
                        <p className="text-xs text-[rgb(var(--muted-foreground))]">{q.explanation}</p>
                      </div>
                    )}
                    {q.common_mistakes && q.common_mistakes.length > 0 && (
                      <div className="pt-2 border-t border-[rgb(var(--border))]/50">
                        <p className="text-xs font-medium text-amber-600 dark:text-amber-400 mb-0.5">常见错误</p>
                        <ul className="text-xs text-[rgb(var(--muted-foreground))] space-y-0.5">
                          {q.common_mistakes.map((m, mi) => (
                            <li key={mi} className="flex items-start gap-1">
                              <span className="text-amber-500 mt-0.5 shrink-0">•</span>
                              {m}
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}
                    {q.related_topics && q.related_topics.length > 0 && (
                      <div className="pt-2 border-t border-[rgb(var(--border))]/50">
                        <p className="text-xs font-medium text-[rgb(var(--foreground))] mb-1">相关知识点</p>
                        <div className="flex flex-wrap gap-1">
                          {q.related_topics.map((t) => (
                            <Badge key={t} variant="outline" size="sm">{t}</Badge>
                          ))}
                        </div>
                      </div>
                    )}
                    {result?.knowledgeGaps && result.knowledgeGaps.length > 0 && (
                      <div className="pt-2 border-t border-[rgb(var(--border))]/50">
                        <p className="text-xs font-medium text-red-600 dark:text-red-400 mb-1">知识盲区</p>
                        <div className="flex flex-wrap gap-1">
                          {result.knowledgeGaps.map((g) => (
                            <Badge key={g} variant="danger" size="sm">{g}</Badge>
                          ))}
                        </div>
                      </div>
                    )}
                    {result?.recommendedReview && result.recommendedReview.length > 0 && (
                      <div className="pt-2 border-t border-[rgb(var(--border))]/50">
                        <p className="text-xs font-medium text-[rgb(var(--primary))] mb-1">建议复习</p>
                        <div className="flex flex-wrap gap-1">
                          {result.recommendedReview.map((t) => (
                            <Badge key={t} variant="primary" size="sm" className="cursor-pointer hover:opacity-80 transition-opacity">{t}</Badge>
                          ))}
                        </div>
                      </div>
                    )}
                    {result?.similarQuestionsHint && (
                      <div className="pt-2 border-t border-[rgb(var(--border))]/50">
                        <p className="text-xs font-medium text-blue-600 dark:text-blue-400 mb-0.5">同类题提示</p>
                        <p className="text-xs text-[rgb(var(--muted-foreground))]">{result.similarQuestionsHint}</p>
                      </div>
                    )}
                  </div>
                )}
              </div>
            )
          })}
        </CardContent>
      </Card>

      <div className="flex justify-center gap-3">
        <Button variant="outline" onClick={onRetry} className="gap-2">
          <RefreshCw className="w-4 h-4" />
          重做测验
        </Button>
        <Button onClick={onNewQuiz} className="gap-2">
          <Sparkles className="w-4 h-4" />
          生成新测验
        </Button>
      </div>
    </div>
  )
}

function ReportView({ onBack, courseOptions }: { onBack: () => void; courseOptions: string[] }) {
  const [report, setReport] = useState<Awaited<ReturnType<typeof getProgressReport>> | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [selectedCourse, setSelectedCourse] = useState('')

  const fetchReport = async (course?: string) => {
    setIsLoading(true)
    setError(null)
    try {
      const data = await getProgressReport(course || undefined)
      setReport(data)
    } catch (err) {
      setError(err instanceof Error ? err.message : '获取报告失败')
    } finally {
      setIsLoading(false)
    }
  }

  useEffect(() => {
    fetchReport()
  }, [])

  const handleCourseChange = (course: string) => {
    setSelectedCourse(course)
    fetchReport(course || undefined)
  }

  if (isLoading) {
    return (
      <div className="space-y-6">
        <Skeleton className="h-48 w-full" />
        <Skeleton className="h-32 w-full" />
      </div>
    )
  }

  if (error) {
    return (
      <div className="flex flex-col items-center gap-4 py-12">
        <p className="text-sm text-red-500">{error}</p>
        <Button onClick={() => fetchReport(selectedCourse)} variant="outline" size="sm">
          重试
        </Button>
      </div>
    )
  }

  return (
    <div className="space-y-6 animate-fade-in">
      <div className="flex items-center justify-between">
        <h3 className="text-lg font-semibold font-serif text-[rgb(var(--foreground))]">学习进度报告</h3>
        <select
          value={selectedCourse}
          onChange={(e) => handleCourseChange(e.target.value)}
          className="px-3 py-1.5 rounded-lg border border-[rgb(var(--border))] bg-[rgb(var(--card))] text-sm text-[rgb(var(--foreground))] focus:outline-none focus:ring-2 focus:ring-[rgb(var(--primary))]"
        >
          <option value="">全部课程</option>
          {courseOptions.map((c) => (
            <option key={c} value={c}>{c}</option>
          ))}
        </select>
      </div>

      {report && (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <Card>
              <CardContent className="p-4 text-center">
                <Target className="w-8 h-8 text-[rgb(var(--primary))] mx-auto mb-2" />
                <div className="text-xl font-bold text-[rgb(var(--foreground))]">{report.total_questions}</div>
                <p className="text-xs text-[rgb(var(--muted-foreground))]">总题数</p>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="p-4 text-center">
                <CheckCircle2 className="w-8 h-8 text-[rgb(var(--primary))] mx-auto mb-2" />
                <div className="text-xl font-bold text-[rgb(var(--foreground))]">{report.correct_answers}</div>
                <p className="text-xs text-[rgb(var(--muted-foreground))]">正确题数</p>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="p-4 text-center">
                <Award className="w-8 h-8 text-[rgb(var(--accent))] mx-auto mb-2" />
                <div className="text-xl font-bold text-[rgb(var(--foreground))]">{(report.accuracy * 100).toFixed(0)}%</div>
                <p className="text-xs text-[rgb(var(--muted-foreground))]">正确率</p>
              </CardContent>
            </Card>
          </div>

          {report.by_question_type && Object.keys(report.by_question_type).length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-base font-serif">
                  <BarChart3 className="w-5 h-5 text-[rgb(var(--primary))]" />
                  各题型表现
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-3">
                {Object.entries(report.by_question_type).map(([type, data]) => (
                  <div key={type}>
                    <div className="flex items-center justify-between text-sm mb-1">
                      <span className="text-[rgb(var(--foreground))]">
                        {type === 'single_choice' ? '单选题' : type === 'true_false' ? '判断题' : '简答题'}
                      </span>
                      <span className="text-[rgb(var(--muted-foreground))]">
                        {data.correct}/{data.total} ({(data.accuracy * 100).toFixed(0)}%)
                      </span>
                    </div>
                    <Progress value={data.accuracy * 100} />
                  </div>
                ))}
              </CardContent>
            </Card>
          )}

          {report.summary && (
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-base font-serif">
                  <TrendingUp className="w-5 h-5 text-[rgb(var(--primary))]" />
                  综合分析
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-3">
                {report.summary.strengths.length > 0 && (
                  <div>
                    <p className="text-sm font-medium text-[rgb(var(--primary))] mb-1">优势</p>
                    <div className="flex flex-wrap gap-2">
                      {report.summary.strengths.map((s) => (
                        <Badge key={s} variant="success">{s}</Badge>
                      ))}
                    </div>
                  </div>
                )}
                {report.summary.weaknesses.length > 0 && (
                  <div>
                    <p className="text-sm font-medium text-red-600 mb-1">待提升</p>
                    <div className="flex flex-wrap gap-2">
                      {report.summary.weaknesses.map((w) => (
                        <Badge key={w} variant="danger">{w}</Badge>
                      ))}
                    </div>
                  </div>
                )}
                {report.summary.recommendation && (
                  <div>
                    <p className="text-sm font-medium text-[rgb(var(--foreground))] mb-1">建议</p>
                    <p className="text-sm text-[rgb(var(--muted-foreground))]">{report.summary.recommendation}</p>
                  </div>
                )}
              </CardContent>
            </Card>
          )}
        </>
      )}

      <div className="flex justify-center">
        <Button variant="outline" onClick={onBack} className="gap-2">
          返回
        </Button>
      </div>
    </div>
  )
}

function AnalysisView({ onBack, courseOptions }: { onBack: () => void; courseOptions: string[] }) {
  const [analysis, setAnalysis] = useState<Awaited<ReturnType<typeof analyzePerformance>> | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [selectedCourse, setSelectedCourse] = useState('')

  const fetchAnalysis = async (course?: string) => {
    setIsLoading(true)
    setError(null)
    try {
      const data = await analyzePerformance(course || undefined)
      setAnalysis(data)
    } catch (err) {
      setError(err instanceof Error ? err.message : '分析失败')
    } finally {
      setIsLoading(false)
    }
  }

  useEffect(() => {
    fetchAnalysis()
  }, [])

  const handleCourseChange = (course: string) => {
    setSelectedCourse(course)
    fetchAnalysis(course || undefined)
  }

  if (isLoading) {
    return (
      <div className="space-y-6">
        <Skeleton className="h-48 w-full" />
        <Skeleton className="h-32 w-full" />
      </div>
    )
  }

  if (error) {
    return (
      <div className="flex flex-col items-center gap-4 py-12">
        <p className="text-sm text-red-500">{error}</p>
        <Button onClick={() => fetchAnalysis(selectedCourse)} variant="outline" size="sm">
          重试
        </Button>
      </div>
    )
  }

  return (
    <div className="space-y-6 animate-fade-in">
      <div className="flex items-center justify-between">
        <h3 className="text-lg font-semibold font-serif text-[rgb(var(--foreground))]">学习分析</h3>
        <select
          value={selectedCourse}
          onChange={(e) => handleCourseChange(e.target.value)}
          className="px-3 py-1.5 rounded-lg border border-[rgb(var(--border))] bg-[rgb(var(--card))] text-sm text-[rgb(var(--foreground))] focus:outline-none focus:ring-2 focus:ring-[rgb(var(--primary))]"
        >
          <option value="">全部课程</option>
          {courseOptions.map((c) => (
            <option key={c} value={c}>{c}</option>
          ))}
        </select>
      </div>

      {analysis && (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <Card>
              <CardContent className="p-4 text-center">
                <BookOpen className="w-8 h-8 text-[rgb(var(--primary))] mx-auto mb-2" />
                <div className="text-xl font-bold text-[rgb(var(--foreground))]">{analysis.total_evaluations}</div>
                <p className="text-xs text-[rgb(var(--muted-foreground))]">总评估次数</p>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="p-4 text-center">
                <Target className="w-8 h-8 text-[rgb(var(--primary))] mx-auto mb-2" />
                <div className="text-xl font-bold text-[rgb(var(--foreground))]">{(analysis.accuracy * 100).toFixed(0)}%</div>
                <p className="text-xs text-[rgb(var(--muted-foreground))]">正确率</p>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="p-4 text-center">
                <Award className="w-8 h-8 text-[rgb(var(--accent))] mx-auto mb-2" />
                <div className="text-xl font-bold text-[rgb(var(--foreground))]">{analysis.level}</div>
                <p className="text-xs text-[rgb(var(--muted-foreground))]">当前水平</p>
              </CardContent>
            </Card>
          </div>

          {analysis.recommendation && (
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-base font-serif">
                  <TrendingUp className="w-5 h-5 text-[rgb(var(--primary))]" />
                  学习建议
                </CardTitle>
              </CardHeader>
              <CardContent>
                <MarkdownRenderer content={analysis.recommendation} />
              </CardContent>
            </Card>
          )}

          {analysis.next_steps.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-base font-serif">
                  <BookOpen className="w-5 h-5 text-[rgb(var(--primary))]" />
                  下一步行动
                </CardTitle>
              </CardHeader>
              <CardContent>
                <ul className="space-y-2">
                  {analysis.next_steps.map((step, i) => (
                    <li key={i} className="flex items-start gap-2 text-sm text-[rgb(var(--muted-foreground))]">
                      <span className="text-[rgb(var(--primary))] mt-0.5 shrink-0">•</span>
                      {step}
                    </li>
                  ))}
                </ul>
              </CardContent>
            </Card>
          )}
        </>
      )}

      <div className="flex justify-center">
        <Button variant="outline" onClick={onBack} className="gap-2">
          返回
        </Button>
      </div>
    </div>
  )
}

function CATView({
  sessionId,
  onComplete,
}: {
  sessionId: string
  onComplete: (result: CATTestResult) => void
}) {
  const [currentQuestion, setCurrentQuestion] = useState<CATQuestion | null>(null)
  const [selectedAnswer, setSelectedAnswer] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [feedback, setFeedback] = useState<{
    isCorrect: boolean
    correctAnswer: string
    explanation: string
  } | null>(null)
  const [theta, setTheta] = useState(0)
  const [se, setSe] = useState(1)
  const [answeredCount, setAnsweredCount] = useState(0)
  const [maxItems, setMaxItems] = useState(20)

  const fetchNextQuestion = async () => {
    setIsLoading(true)
    setError(null)
    setFeedback(null)
    setSelectedAnswer('')
    try {
      const data = await catGetNextQuestion(sessionId)
      if (data.status === 'completed') {
        const result = await catGetResult(sessionId)
        onComplete(result)
        return
      }
      if (data.question) {
        setCurrentQuestion(data.question)
        setTheta(data.current_theta)
        setSe(data.se)
        setAnsweredCount(data.answered_count)
        setMaxItems(data.max_items)
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : '获取题目失败')
    } finally {
      setIsLoading(false)
    }
  }

  useEffect(() => {
    fetchNextQuestion()
  }, [])

  const handleSubmitAnswer = async () => {
    if (!selectedAnswer || !currentQuestion || isSubmitting) return
    setIsSubmitting(true)
    try {
      const res = await catSubmitAnswer(sessionId, currentQuestion.id, selectedAnswer)
      setFeedback({
        isCorrect: res.is_correct,
        correctAnswer: res.correct_answer,
        explanation: res.explanation,
      })
      setTheta(res.theta_after)
      setSe(res.se)

      if (res.status === 'completed') {
        setTimeout(async () => {
          const result = await catGetResult(sessionId)
          onComplete(result)
        }, 1500)
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : '提交答案失败')
    } finally {
      setIsSubmitting(false)
    }
  }

  const handleNext = () => {
    fetchNextQuestion()
  }

  if (isLoading) {
    return (
      <div className="flex flex-col items-center justify-center py-20 gap-4">
        <Loader2 className="w-8 h-8 text-[rgb(var(--primary))] animate-spin" />
        <p className="text-sm text-[rgb(var(--muted-foreground))]">正在选择最适合你的题目...</p>
      </div>
    )
  }

  if (error && !currentQuestion) {
    return (
      <div className="flex flex-col items-center gap-4 py-12">
        <p className="text-sm text-red-500">{error}</p>
        <Button onClick={fetchNextQuestion} variant="outline" size="sm">重试</Button>
      </div>
    )
  }

  return (
    <div className="space-y-6 animate-fade-in">
      <Card>
        <CardContent className="p-5">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className="text-lg font-semibold font-serif text-[rgb(var(--foreground))]">
                自适应测试
              </h3>
              <p className="text-sm text-[rgb(var(--muted-foreground))]">
                根据你的能力动态调整题目难度
              </p>
            </div>
            <Badge variant="primary">
              第{answeredCount + 1}/{maxItems} 题
            </Badge>
          </div>
          <Progress value={(answeredCount / maxItems) * 100} />
          <div className="flex items-center justify-between mt-3 text-xs text-[rgb(var(--muted-foreground))]">
            <span>能力估计 θ = {theta.toFixed(2)}</span>
            <span>标准误 SE = {se.toFixed(2)}</span>
          </div>
        </CardContent>
      </Card>

      {currentQuestion && (
        <Card>
          <CardContent className="p-5 space-y-4">
            <div className="flex items-start gap-3">
              <Badge size="sm" variant="primary">{answeredCount + 1}</Badge>
              <div className="flex-1">
                <h4 className="text-sm font-medium font-serif text-[rgb(var(--foreground))] mb-3">
                  {currentQuestion.content}
                </h4>

                {currentQuestion.type === 'single_choice' && (
                  <div className="space-y-2">
                    {(currentQuestion.options || []).map((option, idx) => {
                      const isSelected = selectedAnswer === option
                      const isCorrectOption = feedback && option === feedback.correctAnswer
                      const isWrongSelection = feedback && isSelected && !feedback.isCorrect

                      return (
                        <button
                          key={idx}
                          onClick={() => !feedback && setSelectedAnswer(option)}
                          disabled={!!feedback}
                          className={cn(
                            'w-full text-left px-4 py-3 rounded-lg border text-sm transition-all duration-200',
                            isSelected && !feedback && 'border-primary-400 bg-primary-50 dark:bg-primary-900/20',
                            isCorrectOption && 'border-primary-400 bg-primary-50 dark:bg-primary-900/20',
                            isWrongSelection && 'border-red-400 bg-red-50 dark:bg-red-900/20',
                            !isSelected && !feedback && 'border-[rgb(var(--border))] hover:border-primary-200',
                            feedback && !isSelected && !isCorrectOption && 'opacity-60',
                          )}
                        >
                          <div className="flex items-center justify-between">
                            <span>{option}</span>
                            {isCorrectOption && <CheckCircle2 className="w-4 h-4 text-[rgb(var(--primary))]" />}
                            {isWrongSelection && <XCircle className="w-4 h-4 text-red-600" />}
                          </div>
                        </button>
                      )
                    })}
                  </div>
                )}

                {currentQuestion.type === 'true_false' && (
                  <div className="flex gap-3">
                    {['正确', '错误'].map((option) => {
                      const isSelected = selectedAnswer === option
                      const isCorrectOption = feedback && option === feedback.correctAnswer
                      const isWrongSelection = feedback && isSelected && !feedback.isCorrect

                      return (
                        <button
                          key={option}
                          onClick={() => !feedback && setSelectedAnswer(option)}
                          disabled={!!feedback}
                          className={cn(
                            'flex-1 px-4 py-3 rounded-lg border text-sm font-medium transition-all duration-200',
                            isSelected && !feedback && 'border-primary-400 bg-primary-50 dark:bg-primary-900/20',
                            isCorrectOption && 'border-primary-400 bg-primary-50 dark:bg-primary-900/20',
                            isWrongSelection && 'border-red-400 bg-red-50 dark:bg-red-900/20',
                            !isSelected && !feedback && 'border-[rgb(var(--border))] hover:border-primary-200',
                            feedback && !isSelected && !isCorrectOption && 'opacity-60',
                          )}
                        >
                          <div className="flex items-center justify-center gap-2">
                            <span>{option}</span>
                            {isCorrectOption && <CheckCircle2 className="w-4 h-4 text-[rgb(var(--primary))]" />}
                            {isWrongSelection && <XCircle className="w-4 h-4 text-red-600" />}
                          </div>
                        </button>
                      )
                    })}
                  </div>
                )}

                {feedback && (
                  <div className={cn(
                    'mt-3 p-3 rounded-lg border',
                    feedback.isCorrect
                      ? 'bg-primary-50 dark:bg-primary-900/20 border-primary-200 dark:border-primary-800'
                      : 'bg-red-50 dark:bg-red-900/20 border-red-200 dark:border-red-800',
                  )}>
                    <p className={cn(
                      'text-xs font-medium mb-1',
                      feedback.isCorrect ? 'text-primary-700 dark:text-primary-300' : 'text-red-700 dark:text-red-300',
                    )}>
                      {feedback.isCorrect ? '回答正确！' : '回答错误'}
                    </p>
                    {!feedback.isCorrect && feedback.correctAnswer && (
                      <p className="text-xs text-[rgb(var(--muted-foreground))]">
                        正确答案: {feedback.correctAnswer}
                      </p>
                    )}
                    {feedback.explanation && (
                      <p className="text-xs text-[rgb(var(--muted-foreground))] mt-1">
                        {feedback.explanation}
                      </p>
                    )}
                  </div>
                )}
              </div>
            </div>
          </CardContent>
        </Card>
      )}

      <div className="flex justify-end">
        {!feedback ? (
          <Button
            onClick={handleSubmitAnswer}
            disabled={!selectedAnswer || isSubmitting}
            isLoading={isSubmitting}
          >
            提交答案
          </Button>
        ) : (
          <Button onClick={handleNext} className="gap-2">
            下一题
            <ChevronRight className="w-4 h-4" />
          </Button>
        )}
      </div>
    </div>
  )
}

function CATResultView({
  result,
  onBack,
}: {
  result: CATTestResult
  onBack: () => void
}) {
  const thetaLevel = result.theta
  const levelColor = thetaLevel >= 2 ? 'text-[rgb(var(--primary))]' : thetaLevel >= 0 ? 'text-amber-500' : 'text-red-500'

  return (
    <div className="space-y-6 animate-fade-in">
      <Card className="text-center">
        <CardContent className="p-8">
          <div className="flex items-center justify-center w-20 h-20 rounded-full mx-auto mb-4 bg-gradient-to-br from-primary-400 to-primary-500">
            <Brain className="w-10 h-10 text-white" />
          </div>
          <h3 className="text-2xl font-bold font-serif text-[rgb(var(--foreground))] mb-2">
            自适应测试完成
          </h3>
          <div className={cn('text-5xl font-bold mb-2', levelColor)}>
            {result.theta.toFixed(2)}
          </div>
          <p className="text-sm text-[rgb(var(--muted-foreground))]">
            能力估计值 (θ)
          </p>
        </CardContent>
      </Card>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <Card>
          <CardContent className="p-4 text-center">
            <Award className="w-8 h-8 text-[rgb(var(--accent))] mx-auto mb-2" />
            <div className="text-xl font-bold text-[rgb(var(--foreground))]">{result.level}</div>
            <p className="text-xs text-[rgb(var(--muted-foreground))]">能力等级</p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4 text-center">
            <Target className="w-8 h-8 text-[rgb(var(--primary))] mx-auto mb-2" />
            <div className="text-xl font-bold text-[rgb(var(--foreground))]">
              {result.correct_count}/{result.total_questions}
            </div>
            <p className="text-xs text-[rgb(var(--muted-foreground))]">正确题数</p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4 text-center">
            <TrendingUp className="w-8 h-8 text-[rgb(var(--primary))] mx-auto mb-2" />
            <div className="text-xl font-bold text-[rgb(var(--foreground))]">
              ±{(1.96 * result.se).toFixed(2)}
            </div>
            <p className="text-xs text-[rgb(var(--muted-foreground))]">95%置信区间</p>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 font-serif">
            <BarChart3 className="w-5 h-5 text-[rgb(var(--primary))]" />
            详细分析
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          <div className="flex items-center justify-between text-sm">
            <span className="text-[rgb(var(--muted-foreground))]">能力估计 θ</span>
            <span className="font-medium text-[rgb(var(--foreground))]">{result.theta.toFixed(4)}</span>
          </div>
          <div className="flex items-center justify-between text-sm">
            <span className="text-[rgb(var(--muted-foreground))]">标准误 SE</span>
            <span className="font-medium text-[rgb(var(--foreground))]">{result.se.toFixed(4)}</span>
          </div>
          <div className="flex items-center justify-between text-sm">
            <span className="text-[rgb(var(--muted-foreground))]">95% 置信区间</span>
            <span className="font-medium text-[rgb(var(--foreground))]">[{result.ci_lower.toFixed(2)}, {result.ci_upper.toFixed(2)}]</span>
          </div>
          <div className="flex items-center justify-between text-sm">
            <span className="text-[rgb(var(--muted-foreground))]">正确率</span>
            <span className="font-medium text-[rgb(var(--foreground))]">{(result.accuracy * 100).toFixed(1)}%</span>
          </div>
          <div className="flex items-center justify-between text-sm">
            <span className="text-[rgb(var(--muted-foreground))]">答题数</span>
            <span className="font-medium text-[rgb(var(--foreground))]">{result.total_questions}</span>
          </div>
        </CardContent>
      </Card>

      {result.responses.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 font-serif">
              <Clock className="w-5 h-5 text-[rgb(var(--primary))]" />
              答题历程
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2">
            {result.responses.map((r, i) => (
              <div key={r.id} className="flex items-center gap-3 text-sm p-2 rounded-lg bg-[rgb(var(--muted))]/30">
                <Badge variant={r.correct ? 'success' : 'danger'} size="sm">
                  {r.correct ? '✓' : '✗'}
                </Badge>
                <span className="text-[rgb(var(--muted-foreground))]">第{i + 1}题</span>
                <span className="flex-1 text-right text-[rgb(var(--muted-foreground))]">
                  θ: {r.theta_before.toFixed(2)} → {r.theta_after.toFixed(2)}
                </span>
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      <div className="flex justify-center">
        <Button variant="outline" onClick={onBack} className="gap-2">
          返回评估
        </Button>
      </div>
    </div>
  )
}

export default function EvaluationView() {
  const { isPro, fetchStatus } = useSubscription()
  const [view, setView] = useState<ViewState>('select')
  const [quiz, setQuiz] = useState<QuizData | null>(null)
  const [quizResults, setQuizResults] = useState<AnswerResult[]>([])
  const [isGenerating, setIsGenerating] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [courseOptions, setCourseOptions] = useState<string[]>([...DEFAULT_COURSE_OPTIONS])
  const [genCourse, setGenCourse] = useState<string>('')
  const [genTopic, setGenTopic] = useState('')
  const [genDifficulty, setGenDifficulty] = useState(3)
  const [genQuestionCount, setGenQuestionCount] = useState(10)
  const [catSessionId, setCatSessionId] = useState<string | null>(null)
  const [catResult, setCatResult] = useState<CATTestResult | null>(null)
  const [catCourse, setCatCourse] = useState('')
  const [catTopic, setCatTopic] = useState('')
  const [isStartingCAT, setIsStartingCAT] = useState(false)

  useEffect(() => {
    getCourses().then((courses) => {
      if (courses.length > 0) {
        setCourseOptions(courses)
        setGenCourse(courses[0])
      }
    })
    fetchStatus()
  }, [fetchStatus])

  const handleGenerateQuiz = async () => {
    setIsGenerating(true)
    setError(null)
    try {
      const data = await generateQuiz(
        genCourse,
        genTopic || undefined,
        genQuestionCount,
        genDifficulty,
        ['single_choice', 'true_false', 'short_answer'],
      )
      setQuiz(data)
      setQuizResults([])
      setView('quiz')
      trackBehavior(BehaviorEventType.QUIZ_START, { course_name: genCourse, topic: genTopic, difficulty: genDifficulty, question_count: genQuestionCount })
    } catch (err) {
      setError(err instanceof Error ? err.message : '生成测验失败')
    } finally {
      setIsGenerating(false)
    }
  }

  const handleQuizComplete = (results: AnswerResult[]) => {
    setQuizResults(results)
    setView('result')
    const correctCount = results.filter((r) => r.isCorrect).length
    const accuracy = results.length > 0 ? correctCount / results.length : 0
    trackBehavior(BehaviorEventType.QUIZ_COMPLETE, {
      course_name: quiz?.course_name,
      topic: quiz?.topic,
      total: results.length,
      correct: correctCount,
      score: Math.round(accuracy * 100),
    })
  }

  const handleRetry = () => {
    setQuizResults([])
    setView('quiz')
  }

  const handleNewQuiz = () => {
    setQuiz(null)
    setQuizResults([])
    setView('select')
  }

  const handleStartCAT = async () => {
    setIsStartingCAT(true)
    setError(null)
    try {
      const data = await catStartTest(catCourse || genCourse, catTopic)
      if (data.status === 'no_questions') {
        setError(data.message || '无法生成题目')
        return
      }
      setCatSessionId(data.session_id)
      setCatResult(null)
      setView('cat')
    } catch (err) {
      setError(err instanceof Error ? err.message : '启动自适应测试失败')
    } finally {
      setIsStartingCAT(false)
    }
  }

  const handleCATComplete = (result: CATTestResult) => {
    setCatResult(result)
    setView('cat_result')
  }

  if (!isPro()) {
    return <UpgradePrompt feature="知识评估/测验" description="升级到专业版，即可使用智能评估与自适应测验功能" />
  }

  return (
    <div className="flex-1 overflow-y-auto">
      <header className="px-6 h-16 border-b border-[rgb(var(--border))] bg-[rgb(var(--card))] flex items-center shrink-0">
        <div className="flex items-center gap-2">
          <BarChart3 className="w-5 h-5 text-[rgb(var(--primary))]" />
          <h2 className="text-lg font-semibold font-serif text-[rgb(var(--foreground))]">
            学习评估
          </h2>
        </div>
      </header>

      <div className="p-6 max-w-3xl mx-auto">
        {error && (
          <div className="mb-4 flex items-center gap-2 px-4 py-2 rounded-lg bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 text-sm text-red-600 dark:text-red-400">
            <span>{error}</span>
            <button onClick={() => { setError(null); handleGenerateQuiz() }} className="underline hover:no-underline">
              重试
            </button>
          </div>
        )}

        {view === 'select' ? (
          <div className="space-y-6 animate-fade-in">
            <div className="text-center py-8">
              <div className="flex items-center justify-center w-20 h-20 rounded-2xl bg-gradient-to-br from-primary-500 to-primary-600 mx-auto mb-6 shadow-lg shadow-primary-500/20">
                <BarChart3 className="w-10 h-10 text-white" />
              </div>
              <h3 className="text-2xl font-bold font-serif text-[rgb(var(--foreground))] mb-2">
                学习评估
              </h3>
              <p className="text-[rgb(var(--muted-foreground))] max-w-md mx-auto">
                通过智能测验评估你的学习效果，了解你的知识掌握情况和薄弱环节
              </p>
            </div>

            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2 font-serif">
                  <Sparkles className="w-5 h-5 text-[rgb(var(--accent))]" />
                  生成测验
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-4">
                <div>
                  <label className="text-sm font-medium text-[rgb(var(--foreground))] mb-1.5 block">
                    选择课程
                  </label>
                  <select
                    value={genCourse}
                    onChange={(e) => setGenCourse(e.target.value)}
                    className="w-full rounded-lg border border-[rgb(var(--border))] bg-[rgb(var(--card))] px-3 py-2 text-sm text-[rgb(var(--foreground))] focus:outline-none focus:ring-2 focus:ring-[rgb(var(--primary))]"
                  >
                    {courseOptions.map((c) => (
                      <option key={c} value={c}>{c}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="text-sm font-medium text-[rgb(var(--foreground))] mb-1.5 block">
                    主题（可选）
                  </label>
                  <input
                    value={genTopic}
                    onChange={(e) => setGenTopic(e.target.value)}
                    placeholder="例如: SQL查询优化"
                    className="w-full rounded-lg border border-[rgb(var(--border))] bg-[rgb(var(--card))] px-3 py-2 text-sm text-[rgb(var(--foreground))] focus:outline-none focus:ring-2 focus:ring-[rgb(var(--primary))]"
                  />
                </div>
                <div>
                  <label className="text-sm font-medium text-[rgb(var(--foreground))] mb-1.5 block">
                    难度
                  </label>
                  <div className="flex gap-2">
                    {[1, 2, 3, 4, 5].map((d) => (
                      <button
                        key={d}
                        onClick={() => setGenDifficulty(d)}
                        className={cn(
                          'flex-1 py-2 rounded-lg border text-sm font-medium transition-all duration-200',
                          genDifficulty === d
                            ? 'border-primary-400 bg-primary-50 text-primary-700 dark:bg-primary-900/30 dark:border-primary-700 dark:text-primary-300'
                            : 'border-[rgb(var(--border))] text-[rgb(var(--muted-foreground))] hover:border-primary-200',
                        )}
                      >
                        {difficultyLabel(d)}
                      </button>
                    ))}
                  </div>
                </div>
                <div>
                  <label className="text-sm font-medium text-[rgb(var(--foreground))] mb-1.5 block">
                    题目数量
                  </label>
                  <div className="flex gap-2">
                    {[5, 10, 15, 20].map((n) => (
                      <button
                        key={n}
                        onClick={() => setGenQuestionCount(n)}
                        className={cn(
                          'flex-1 py-2 rounded-lg border text-sm font-medium transition-all duration-200',
                          genQuestionCount === n
                            ? 'border-primary-400 bg-primary-50 text-primary-700 dark:bg-primary-900/30 dark:border-primary-700 dark:text-primary-300'
                            : 'border-[rgb(var(--border))] text-[rgb(var(--muted-foreground))] hover:border-primary-200',
                        )}
                      >
                        {n}题
                      </button>
                    ))}
                  </div>
                </div>
                <Button
                  onClick={handleGenerateQuiz}
                  disabled={isGenerating}
                  isLoading={isGenerating}
                  className="w-full gap-2"
                >
                  <Target className="w-4 h-4" />
                  生成测验
                </Button>
              </CardContent>
            </Card>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <Card hover padding="lg" onClick={() => setView('report')}>
                <div className="flex items-start gap-3">
                  <div className="flex items-center justify-center w-10 h-10 rounded-lg bg-accent-50 dark:bg-accent-900/30">
                    <TrendingUp className="w-5 h-5 text-[rgb(var(--accent))]" />
                  </div>
                  <div>
                    <h4 className="font-semibold font-serif text-[rgb(var(--foreground))] mb-1">
                      查看报告
                    </h4>
                    <p className="text-xs text-[rgb(var(--muted-foreground))]">
                      查看详细的学习进度报告和成绩分析
                    </p>
                  </div>
                </div>
              </Card>

              <Card hover padding="lg" onClick={() => setView('analysis')}>
                <div className="flex items-start gap-3">
                  <div className="flex items-center justify-center w-10 h-10 rounded-lg bg-primary-50 dark:bg-primary-900/30">
                    <BarChart3 className="w-5 h-5 text-[rgb(var(--primary))]" />
                  </div>
                  <div>
                    <h4 className="font-semibold font-serif text-[rgb(var(--foreground))] mb-1">
                      学习分析
                    </h4>
                    <p className="text-xs text-[rgb(var(--muted-foreground))]">
                      获取个性化学习分析和改进建议
                    </p>
                  </div>
                </div>
              </Card>
            </div>

            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2 font-serif">
                  <Brain className="w-5 h-5 text-[rgb(var(--primary))]" />
                  自适应测试 (CAT)
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-4">
                <p className="text-sm text-[rgb(var(--muted-foreground))]">
                  基于项目反应理论(IRT)的自适应测试，根据你的答题表现动态调整题目难度，精准评估你的能力水平。
                </p>
                <div>
                  <label className="text-sm font-medium text-[rgb(var(--foreground))] mb-1.5 block">
                    选择课程
                  </label>
                  <select
                    value={catCourse || genCourse}
                    onChange={(e) => setCatCourse(e.target.value)}
                    className="w-full rounded-lg border border-[rgb(var(--border))] bg-[rgb(var(--card))] px-3 py-2 text-sm text-[rgb(var(--foreground))] focus:outline-none focus:ring-2 focus:ring-[rgb(var(--primary))]"
                  >
                    {courseOptions.map((c) => (
                      <option key={c} value={c}>{c}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="text-sm font-medium text-[rgb(var(--foreground))] mb-1.5 block">
                    主题（可选）
                  </label>
                  <input
                    value={catTopic}
                    onChange={(e) => setCatTopic(e.target.value)}
                    placeholder="例如: 进程管理"
                    className="w-full rounded-lg border border-[rgb(var(--border))] bg-[rgb(var(--card))] px-3 py-2 text-sm text-[rgb(var(--foreground))] focus:outline-none focus:ring-2 focus:ring-[rgb(var(--primary))]"
                  />
                </div>
                <Button
                  onClick={handleStartCAT}
                  disabled={isStartingCAT}
                  isLoading={isStartingCAT}
                  className="w-full gap-2"
                >
                  <Brain className="w-4 h-4" />
                  开始自适应测试
                </Button>
              </CardContent>
            </Card>
          </div>
        ) : view === 'quiz' && quiz ? (
          <QuizView quiz={quiz} onComplete={handleQuizComplete} />
        ) : view === 'result' && quiz ? (
          <ResultView quiz={quiz} results={quizResults} onRetry={handleRetry} onNewQuiz={handleNewQuiz} />
        ) : view === 'report' ? (
          <ReportView onBack={() => setView('select')} courseOptions={courseOptions} />
        ) : view === 'analysis' ? (
          <AnalysisView onBack={() => setView('select')} courseOptions={courseOptions} />
        ) : view === 'cat' && catSessionId ? (
          <CATView sessionId={catSessionId} onComplete={handleCATComplete} />
        ) : view === 'cat_result' && catResult ? (
          <CATResultView result={catResult} onBack={() => setView('select')} />
        ) : null}
      </div>
    </div>
  )
}
