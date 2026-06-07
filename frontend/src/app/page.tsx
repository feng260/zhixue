'use client'

import { useState, useEffect } from 'react'
import dynamic from 'next/dynamic'
import Sidebar from '@/components/Sidebar'
import AuthPage from '@/components/AuthPage'
import { useAuthStore, useHydration } from '@/lib/auth'
import { API_BASE } from '@/lib/constants'

const ChatView = dynamic(() => import('@/components/ChatView'))
const ProfileView = dynamic(() => import('@/components/ProfileView'))
const ResourceView = dynamic(() => import('@/components/ResourceView'))
const LearningPathView = dynamic(() => import('@/components/LearningPathView'))
const TutoringView = dynamic(() => import('@/components/TutoringView'))
const EvaluationView = dynamic(() => import('@/components/EvaluationView'))
const KnowledgeView = dynamic(() => import('@/components/KnowledgeView'))
const DashboardView = dynamic(() => import('@/components/DashboardView'))
const KnowledgeGraphView = dynamic(() => import('@/components/KnowledgeGraphView'), {
  loading: () => <div className="flex-1 flex items-center justify-center"><div className="w-8 h-8 border-[3px] border-[rgb(var(--primary))] border-t-transparent rounded-full animate-spin" /></div>
})
const PricingView = dynamic(() => import('@/components/PricingView'))

type ActiveView =
  | 'chat'
  | 'profile'
  | 'resources'
  | 'learning-path'
  | 'tutoring'
  | 'evaluation'
  | 'knowledge'
  | 'dashboard'
  | 'knowledge-graph'
  | 'pricing'

export default function Home() {
  const [activeView, setActiveView] = useState<ActiveView>('chat')
  const [sidebarOpen, setSidebarOpen] = useState(true)
  const { isAuthenticated, accessToken } = useAuthStore()
  const hasHydrated = useHydration()
  const [isValidating, setIsValidating] = useState(true)

  useEffect(() => {
    if (!hasHydrated) return

    const validateToken = async () => {
      if (accessToken) {
        try {
          const response = await fetch(`${API_BASE}/api/auth/me`, {
            headers: {
              Authorization: `Bearer ${accessToken}`,
            },
          })

          if (!response.ok) {
            useAuthStore.getState().logout()
          }
        } catch {
          useAuthStore.getState().logout()
        }
      }
      setIsValidating(false)
    }

    validateToken()
  }, [hasHydrated, accessToken])

  // 监听 DashboardView 等组件的导航事件
  useEffect(() => {
    const handleNavigate = (e: Event) => {
      const view = (e as CustomEvent).detail as ActiveView
      if (view) setActiveView(view)
    }
    window.addEventListener('navigate', handleNavigate)
    return () => window.removeEventListener('navigate', handleNavigate)
  }, [])

  useEffect(() => {
    const handleAuthExpired = () => {
      useAuthStore.getState().logout()
    }
    window.addEventListener('auth-expired', handleAuthExpired)
    return () => window.removeEventListener('auth-expired', handleAuthExpired)
  }, [])

  if (!hasHydrated || isValidating) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[rgb(var(--background))] relative">
        <div className="absolute inset-0 pointer-events-none">
          <div className="absolute top-1/4 left-1/4 w-[500px] h-[500px] rounded-full opacity-[0.03]"
            style={{ background: 'radial-gradient(circle, rgb(var(--primary)) 0%, transparent 60%)' }} />
          <div className="absolute bottom-1/4 right-1/4 w-[400px] h-[400px] rounded-full opacity-[0.02]"
            style={{ background: 'radial-gradient(circle, rgb(var(--accent)) 0%, transparent 60%)' }} />
        </div>
        <div className="flex flex-col items-center relative z-10">
          <div className="w-14 h-14 rounded-2xl bg-gradient-to-br from-primary-500 to-primary-600 flex items-center justify-center mb-6 shadow-lg shadow-primary-500/20">
            <svg className="w-7 h-7 text-white" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M22 10v6M2 10l10-5 10 5-10 5z" />
              <path d="M6 12v5c3 3 9 3 12 0v-5" />
            </svg>
          </div>
          <div className="w-8 h-8 border-[2.5px] border-primary-400 border-t-transparent rounded-full animate-spin mb-4" />
          <p className="text-sm text-[rgb(var(--muted-foreground))] font-medium">正在加载智学</p>
        </div>
      </div>
    )
  }

  if (!isAuthenticated) {
    return <AuthPage onSuccess={() => {}} />
  }

  return (
    <div className="flex h-screen bg-[rgb(var(--background))] overflow-hidden relative">
      {/* Atmospheric background */}
      <div className="absolute inset-0 pointer-events-none overflow-hidden">
        <div className="absolute -top-32 -left-48 w-[600px] h-[600px] rounded-full bg-primary-500/[0.035] blur-[100px]" />
        <div className="absolute top-[40%] -right-24 w-[480px] h-[480px] rounded-full bg-accent-500/[0.025] blur-[80px]" />
        <div className="absolute -bottom-20 left-[30%] w-[360px] h-[360px] rounded-full bg-primary-500/[0.02] blur-[72px]" />
      </div>

      <Sidebar
        activeView={activeView}
        onViewChange={setActiveView}
        isOpen={sidebarOpen}
        onToggle={() => setSidebarOpen(!sidebarOpen)}
      />

      <main className="relative z-10 flex-1 flex flex-col overflow-hidden">
        {activeView === 'chat' && <ChatView />}
        {activeView === 'profile' && <ProfileView />}
        {activeView === 'resources' && <ResourceView />}
        {activeView === 'learning-path' && <LearningPathView />}
        {activeView === 'tutoring' && <TutoringView />}
        {activeView === 'evaluation' && <EvaluationView />}
        {activeView === 'knowledge' && <KnowledgeView />}
        {activeView === 'dashboard' && <DashboardView />}
        {activeView === 'knowledge-graph' && <KnowledgeGraphView />}
        {activeView === 'pricing' && <PricingView />}
      </main>
    </div>
  )
}
