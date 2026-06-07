import { create } from 'zustand'
import { getSubscriptionStatus, type SubscriptionStatus } from './api'

interface SubscriptionState {
  status: SubscriptionStatus | null
  loading: boolean
  fetchStatus: () => Promise<void>
  isPro: () => boolean
  hasFeature: (feature: string) => boolean
  getQuota: (type: 'chat' | 'knowledge_base') => { used: number; limit: number; remaining: number }
}

export const useSubscription = create<SubscriptionState>((set, get) => ({
  status: null,
  loading: false,
  fetchStatus: async () => {
    set({ loading: true })
    try {
      const status = await getSubscriptionStatus()
      set({ status, loading: false })
    } catch {
      set({ loading: false })
    }
  },
  isPro: () => {
    const s = get().status
    return s?.subscription?.plan === 'pro' && (s?.subscription?.status === 'active' || s?.subscription?.status === 'trial')
  },
  hasFeature: (feature: string) => {
    const s = get().status
    if (!s) return false
    const val = s.features[feature]
    if (typeof val === 'boolean') return val
    return val !== undefined && val !== 'none'
  },
  getQuota: (type) => {
    const s = get().status
    if (!s) return { used: 0, limit: 0, remaining: 0 }
    if (type === 'chat') {
      return {
        used: s.quota.daily_chat_count,
        limit: s.quota.daily_chat_limit,
        remaining: s.quota.daily_chat_remaining,
      }
    }
    return {
      used: s.quota.total_knowledge_bases,
      limit: s.quota.max_knowledge_bases,
      remaining: s.quota.max_knowledge_bases === -1 ? 999 : s.quota.max_knowledge_bases - s.quota.total_knowledge_bases,
    }
  },
}))
