'use client'

import { Lock, Crown } from 'lucide-react'
import { Button } from '@/components/ui/button'

interface UpgradePromptProps {
  feature: string
  description?: string
  onClose?: () => void
}

export default function UpgradePrompt({ feature, description, onClose }: UpgradePromptProps) {
  const handleUpgrade = () => {
    window.dispatchEvent(new CustomEvent('navigate', { detail: 'pricing' }))
  }

  return (
    <div className="flex-1 flex items-center justify-center p-6">
      <div className="max-w-sm w-full text-center">
        <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-purple-100 to-indigo-100 flex items-center justify-center mx-auto mb-5">
          <Lock className="w-7 h-7 text-purple-500" />
        </div>
        <h3 className="text-xl font-bold text-[rgb(var(--foreground))] mb-2">
          {feature}
        </h3>
        {description && (
          <p className="text-sm text-[rgb(var(--muted-foreground))] mb-6">
            {description}
          </p>
        )}
        {!description && (
          <p className="text-sm text-[rgb(var(--muted-foreground))] mb-6">
            升级到专业版即可解锁此功能
          </p>
        )}
        <Button
          size="lg"
          className="bg-gradient-to-r from-purple-500 to-indigo-500 hover:from-purple-600 hover:to-indigo-600 text-white border-0 shadow-md"
          onClick={handleUpgrade}
        >
          <Crown className="w-4 h-4 mr-1.5" />
          升级到专业版
        </Button>
        {onClose && (
          <button
            onClick={onClose}
            className="block mx-auto mt-3 text-sm text-[rgb(var(--muted-foreground))] hover:text-[rgb(var(--foreground))] transition-colors"
          >
            暂不升级
          </button>
        )}
      </div>
    </div>
  )
}
