'use client'

import { useState, useEffect } from 'react'
import {
  Crown,
  Check,
  X,
  Sparkles,
  Gift,
  Users,
  Tag,
  Loader2,
  ShieldCheck,
} from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { useSubscription } from '@/lib/subscription'
import {
  activateTrial,
  createOrder,
  verifyPayment,
  validatePromoCode,
  getPricingPlans,
  type PricingPlan,
} from '@/lib/api'
import { cn } from '@/lib/utils'

const freeFeatures = [
  { label: '最多3个知识库', included: true },
  { label: '每日20次对话', included: true },
  { label: '基础学习画像', included: true },
  { label: '只读知识图谱', included: true },
  { label: '学习路径规划', included: false },
  { label: '知识评估/测验', included: false },
  { label: '学习资源生成', included: false },
  { label: '思维导图生成', included: false },
  { label: '专属客服', included: false },
]

const proFeatures = [
  { label: '无限知识库', included: true },
  { label: '无限对话', included: true },
  { label: '完整学习画像+可视化', included: true },
  { label: '学习路径规划', included: true },
  { label: '知识评估/测验', included: true },
  { label: '学习资源生成', included: true },
  { label: '知识图谱可编辑+导出', included: true },
  { label: '思维导图/练习题生成', included: true },
  { label: '专属客服', included: true },
]

interface PriceOption {
  id: string
  label: string
  monthlyPrice: string
  totalPrice: string
  discountPercent: number
  durationDays: number
}

const defaultPriceOptions: PriceOption[] = [
  { id: 'pro_monthly', label: '月度', monthlyPrice: '¥19.9', totalPrice: '¥19.9/月', discountPercent: 0, durationDays: 30 },
  { id: 'pro_quarterly', label: '季度', monthlyPrice: '¥16.6', totalPrice: '¥49.9/季', discountPercent: 17, durationDays: 90 },
  { id: 'pro_yearly', label: '年度', monthlyPrice: '¥13.3', totalPrice: '¥159/年', discountPercent: 33, durationDays: 365 },
]

export default function PricingView() {
  const { status, fetchStatus, isPro } = useSubscription()
  const [selectedPlan, setSelectedPlan] = useState<string>('pro_quarterly')
  const [promoCode, setPromoCode] = useState('')
  const [promoValidating, setPromoValidating] = useState(false)
  const [promoResult, setPromoResult] = useState<{ valid: boolean; discount_percent: number; description: string } | null>(null)
  const [ordering, setOrdering] = useState(false)
  const [trialActivating, setTrialActivating] = useState(false)
  const [plans, setPlans] = useState<PricingPlan[]>([])
  const [orderMsg, setOrderMsg] = useState<{ type: 'success' | 'error'; text: string } | null>(null)

  useEffect(() => {
    fetchStatus()
    getPricingPlans()
      .then((res) => {
        if (res.plans && res.plans.length > 0) {
          setPlans(res.plans)
        }
      })
      .catch(() => {})
  }, [fetchStatus])

  const handleValidatePromo = async () => {
    if (!promoCode.trim()) return
    setPromoValidating(true)
    setPromoResult(null)
    try {
      const result = await validatePromoCode(promoCode.trim())
      setPromoResult(result)
    } catch {
      setPromoResult({ valid: false, discount_percent: 0, description: '验证失败，请重试' })
    } finally {
      setPromoValidating(false)
    }
  }

  const handleActivateTrial = async () => {
    setTrialActivating(true)
    try {
      const result = await activateTrial()
      if (result.success) {
        await fetchStatus()
      }
    } catch {
      // ignore
    } finally {
      setTrialActivating(false)
    }
  }

  const handleCreateOrder = async () => {
    setOrdering(true)
    setOrderMsg(null)
    try {
      const result = await createOrder(selectedPlan, promoResult?.valid ? promoCode : undefined)
      const orderNo = result.order.order_no
      // 模拟支付确认
      const payResult = await verifyPayment(orderNo, 'alipay')
      if (payResult.success) {
        setOrderMsg({ type: 'success', text: '订阅成功！已开通专业版' })
        await fetchStatus()
      } else {
        setOrderMsg({ type: 'error', text: '支付验证失败，请重试' })
      }
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : '订阅失败，请重试'
      setOrderMsg({ type: 'error', text: msg })
    } finally {
      setOrdering(false)
    }
  }

  const priceOptions = plans.length > 0
    ? plans.map((p) => ({
        id: p.id,
        label: p.label,
        monthlyPrice: p.monthly_price,
        totalPrice: p.label === '月度' ? `${p.monthly_price}/月` : p.label === '季度' ? `¥${(p.amount_cents / 100).toFixed(1)}/季` : `¥${(p.amount_cents / 100).toFixed(0)}/年`,
        discountPercent: p.discount_percent,
        durationDays: p.duration_days,
      }))
    : defaultPriceOptions

  return (
    <div className="flex-1 overflow-y-auto">
      <div className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 py-8 sm:py-12">
        {/* Header */}
        <div className="text-center mb-10 sm:mb-14">
          <div className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full bg-primary-50 border border-primary-200/60 text-primary-600 text-sm font-medium mb-4">
            <Crown className="w-4 h-4" />
            定价方案
          </div>
          <h1 className="text-3xl sm:text-4xl font-bold text-[rgb(var(--foreground))] mb-3">
            选择适合你的方案
          </h1>
          <p className="text-base sm:text-lg text-[rgb(var(--muted-foreground))] max-w-xl mx-auto">
            解锁全部学习功能，让AI助你高效学习
          </p>
        </div>

        {/* Pricing Cards */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6 lg:gap-8 mb-10">
          {/* Free Plan */}
          <div className="relative rounded-2xl border border-[rgb(var(--border))] bg-[rgb(var(--card))] p-6 sm:p-8 flex flex-col">
            <div className="mb-6">
              <h2 className="text-xl font-bold text-[rgb(var(--foreground))] mb-1">免费版</h2>
              <p className="text-sm text-[rgb(var(--muted-foreground))]">适合初步体验</p>
            </div>
            <div className="mb-6">
              <span className="text-4xl font-bold text-[rgb(var(--foreground))]">¥0</span>
              <span className="text-[rgb(var(--muted-foreground))] ml-1">/月</span>
            </div>
            <ul className="space-y-3 flex-1 mb-8">
              {freeFeatures.map((f) => (
                <li key={f.label} className="flex items-center gap-2.5 text-sm">
                  {f.included ? (
                    <Check className="w-4 h-4 text-emerald-500 shrink-0" />
                  ) : (
                    <X className="w-4 h-4 text-[rgb(var(--muted-foreground))] shrink-0" />
                  )}
                  <span className={f.included ? 'text-[rgb(var(--foreground))]' : 'text-[rgb(var(--muted-foreground))]'}>
                    {f.label}
                  </span>
                </li>
              ))}
            </ul>
            <Button
              variant="outline"
              size="lg"
              className="w-full"
              disabled={status?.subscription?.plan === 'free'}
            >
              {status?.subscription?.plan === 'free' ? '当前方案' : '免费开始'}
            </Button>
          </div>

          {/* Pro Plan */}
          <div className="relative rounded-2xl border-2 border-purple-400 bg-gradient-to-br from-purple-50/80 via-[rgb(var(--card))] to-indigo-50/60 p-6 sm:p-8 flex flex-col shadow-lg shadow-purple-500/10">
            <div className="absolute -top-3 left-1/2 -translate-x-1/2">
              <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-gradient-to-r from-purple-500 to-indigo-500 text-white text-xs font-semibold shadow-md">
                <Sparkles className="w-3 h-3" />
                推荐
              </div>
            </div>
            <div className="mb-6">
              <h2 className="text-xl font-bold text-[rgb(var(--foreground))] mb-1">专业版</h2>
              <p className="text-sm text-[rgb(var(--muted-foreground))]">解锁全部学习功能</p>
            </div>

            {/* Price Options */}
            <div className="grid grid-cols-3 gap-2 mb-6">
              {priceOptions.map((option) => (
                <button
                  key={option.id}
                  onClick={() => setSelectedPlan(option.id)}
                  className={cn(
                    'relative rounded-xl border-2 p-3 text-center transition-all duration-200',
                    selectedPlan === option.id
                      ? 'border-purple-500 bg-purple-50 shadow-sm'
                      : 'border-[rgb(var(--border))] bg-[rgb(var(--card))] hover:border-purple-300'
                  )}
                >
                  {option.discountPercent > 0 && (
                    <div className="absolute -top-2 -right-2 px-1.5 py-0.5 rounded-full bg-red-500 text-white text-[10px] font-bold">
                      省{option.discountPercent}%
                    </div>
                  )}
                  <div className={cn(
                    'text-xs font-medium mb-1',
                    selectedPlan === option.id ? 'text-purple-600' : 'text-[rgb(var(--muted-foreground))]'
                  )}>
                    {option.label}
                  </div>
                  <div className={cn(
                    'text-sm font-bold',
                    selectedPlan === option.id ? 'text-purple-700' : 'text-[rgb(var(--foreground))]'
                  )}>
                    {option.monthlyPrice}
                  </div>
                  <div className="text-[10px] text-[rgb(var(--muted-foreground))]">
                    /月
                  </div>
                </button>
              ))}
            </div>

            <div className="mb-4 text-center">
              <span className="text-2xl font-bold text-[rgb(var(--foreground))]">
                {priceOptions.find(o => o.id === selectedPlan)?.totalPrice}
              </span>
            </div>

            <ul className="space-y-3 flex-1 mb-8">
              {proFeatures.map((f) => (
                <li key={f.label} className="flex items-center gap-2.5 text-sm">
                  <Check className="w-4 h-4 text-purple-500 shrink-0" />
                  <span className="text-[rgb(var(--foreground))]">{f.label}</span>
                </li>
              ))}
            </ul>

            {isPro() ? (
              <Button
                variant="outline"
                size="lg"
                className="w-full"
                disabled
              >
                <ShieldCheck className="w-4 h-4 mr-1" />
                已是专业版
              </Button>
            ) : (
              <>
              <Button
                size="lg"
                className="w-full bg-gradient-to-r from-purple-500 to-indigo-500 hover:from-purple-600 hover:to-indigo-600 text-white border-0 shadow-md"
                onClick={handleCreateOrder}
                isLoading={ordering}
              >
                <Crown className="w-4 h-4 mr-1" />
                立即订阅
              </Button>
              {orderMsg && (
                <div className={cn(
                  'mt-3 text-sm px-3 py-2 rounded-lg text-center',
                  orderMsg.type === 'success'
                    ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                    : 'bg-red-50 text-red-700 border border-red-200'
                )}>
                  {orderMsg.text}
                </div>
              )}
              </>
            )}
          </div>
        </div>

        {/* Promo Code */}
        <div className="max-w-md mx-auto mb-10">
          <div className="flex items-center gap-2 mb-3">
            <Tag className="w-4 h-4 text-[rgb(var(--muted-foreground))]" />
            <span className="text-sm font-medium text-[rgb(var(--foreground))]">优惠码</span>
          </div>
          <div className="flex gap-2">
            <Input
              value={promoCode}
              onChange={(e) => { setPromoCode(e.target.value); setPromoResult(null) }}
              placeholder="输入优惠码"
              className="flex-1"
            />
            <Button
              variant="outline"
              onClick={handleValidatePromo}
              isLoading={promoValidating}
              disabled={!promoCode.trim()}
            >
              验证
            </Button>
          </div>
          {promoResult && (
            <div className={cn(
              'mt-2 text-sm px-3 py-2 rounded-lg',
              promoResult.valid
                ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                : 'bg-red-50 text-red-700 border border-red-200'
            )}>
              {promoResult.valid
                ? `${promoResult.description}（优惠 ${promoResult.discount_percent}%）`
                : promoResult.description}
            </div>
          )}
        </div>

        {/* Trial CTA */}
        {status?.subscription?.plan === 'free' && status?.subscription?.status !== 'trial' && (
          <div className="max-w-md mx-auto mb-10 text-center">
            <Button
              variant="outline"
              size="lg"
              onClick={handleActivateTrial}
              isLoading={trialActivating}
              className="border-purple-300 text-purple-600 hover:bg-purple-50"
            >
              <Gift className="w-4 h-4 mr-1.5" />
              免费试用7天专业版
            </Button>
          </div>
        )}

        {/* Bottom Promo */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 max-w-lg mx-auto">
          <div className="flex items-center gap-3 px-4 py-3 rounded-xl bg-primary-50/60 border border-primary-200/50">
            <Gift className="w-5 h-5 text-primary-500 shrink-0" />
            <span className="text-sm text-primary-700">新用户注册即送7天专业版</span>
          </div>
          <div className="flex items-center gap-3 px-4 py-3 rounded-xl bg-primary-50/60 border border-primary-200/50">
            <Users className="w-5 h-5 text-primary-500 shrink-0" />
            <span className="text-sm text-primary-700">邀请好友各得7天会员</span>
          </div>
        </div>
      </div>
    </div>
  )
}
