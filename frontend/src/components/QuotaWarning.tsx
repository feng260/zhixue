'use client'

import { AlertTriangle, Crown } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'

interface QuotaWarningProps {
  type: 'chat' | 'knowledge_base'
  used: number
  limit: number
}

export default function QuotaWarning({ type, used, limit }: QuotaWarningProps) {
  const isNearLimit = limit > 0 && used >= limit * 0.8
  const isAtLimit = limit > 0 && used >= limit
  const isUnlimited = limit === -1

  if (isUnlimited || !isNearLimit) return null

  const label = type === 'chat' ? '今日对话' : '知识库'
  const unit = type === 'chat' ? '次' : '个'

  return (
    <div className={cn(
      'flex items-center justify-between gap-4 px-4 py-3 rounded-xl border',
      isAtLimit
        ? 'bg-gradient-to-r from-red-50 to-orange-50 border-red-200/60'
        : 'bg-gradient-to-r from-amber-50 to-yellow-50 border-amber-200/60'
    )}>
      <div className="flex items-center gap-2.5">
        <AlertTriangle className={cn(
          'w-4 h-4 shrink-0',
          isAtLimit ? 'text-red-500' : 'text-amber-500'
        )} />
        <span className={cn(
          'text-sm font-medium',
          isAtLimit ? 'text-red-700' : 'text-amber-700'
        )}>
          {isAtLimit
            ? `${label}已达 ${used}/${limit === -1 ? '∞' : limit} ${unit}`
            : `${label}已达 ${used}/${limit} ${unit}，即将达到上限`}
        </span>
      </div>
      <Button
        size="sm"
        className="bg-gradient-to-r from-purple-500 to-indigo-500 hover:from-purple-600 hover:to-indigo-600 text-white border-0 shrink-0"
        onClick={() => window.dispatchEvent(new CustomEvent('navigate', { detail: 'pricing' }))}
      >
        <Crown className="w-3.5 h-3.5 mr-1" />
        升级专业版
      </Button>
    </div>
  )
}
