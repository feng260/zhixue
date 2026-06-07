'use client'

import { useState, useEffect, useRef, useCallback } from 'react'
import { Eye, EyeOff, User, Mail, Lock, GraduationCap, Loader2, BookOpen, Brain, Sparkles, Check } from 'lucide-react'
import { useAuthStore, loginApi, registerApi, checkUsernameApi, checkEmailApi } from '@/lib/auth'

interface AuthPageProps {
  onSuccess?: () => void
}

// ─── Morphing Blob SVG ────────────────────────────────────────────────────────

function MorphingBlob() {
  const pathRef = useRef<SVGPathElement>(null)

  useEffect(() => {
    const el = pathRef.current
    if (!el) return

    const paths = [
      'M440,320Q430,390,370,430Q310,470,240,460Q170,450,120,400Q70,350,60,280Q50,210,90,150Q130,90,200,60Q270,30,340,70Q410,110,440,180Q470,250,440,320Z',
      'M450,310Q440,380,380,430Q320,480,250,460Q180,440,120,390Q60,340,70,270Q80,200,120,140Q160,80,230,60Q300,40,360,80Q420,120,450,190Q480,260,450,310Z',
      'M430,330Q420,400,360,440Q300,480,230,460Q160,440,110,380Q60,320,70,250Q80,180,130,130Q180,80,250,60Q320,40,380,90Q440,140,450,220Q460,300,430,330Z',
      'M460,300Q450,370,390,420Q330,470,260,460Q190,450,130,400Q70,350,60,280Q50,210,100,150Q150,90,220,60Q290,30,350,80Q410,130,440,200Q470,270,460,300Z',
    ]

    let idx = 0
    const interval = setInterval(() => {
      idx = (idx + 1) % paths.length
      el.style.transition = 'd 4s ease-in-out'
      el.setAttribute('d', paths[idx])
    }, 4000)

    return () => clearInterval(interval)
  }, [])

  return (
    <svg viewBox="0 0 500 500" className="absolute w-[600px] h-[600px] -top-20 -left-20 opacity-[0.12] pointer-events-none">
      <path
        ref={pathRef}
        d="M440,320Q430,390,370,430Q310,470,240,460Q170,450,120,400Q70,350,60,280Q50,210,90,150Q130,90,200,60Q270,30,340,70Q410,110,440,180Q470,250,440,320Z"
        fill="url(#blobGrad)"
        style={{ transition: 'd 4s ease-in-out' }}
      />
      <defs>
        <linearGradient id="blobGrad" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor="#818cf8" />
          <stop offset="100%" stopColor="#c084fc" />
        </linearGradient>
      </defs>
    </svg>
  )
}

// ─── Floating Orbs Background ──────────────────────────────────────────────────

function FloatingOrbs() {
  return (
    <div className="absolute inset-0 overflow-hidden pointer-events-none">
      {/* Large gradient orbs */}
      <div className="absolute -top-32 -left-32 w-96 h-96 rounded-full opacity-20 animate-float-slow"
        style={{ background: 'radial-gradient(circle, rgba(99,102,241,0.6) 0%, transparent 70%)' }} />
      <div className="absolute top-1/3 -right-24 w-80 h-80 rounded-full opacity-15 animate-float-medium"
        style={{ background: 'radial-gradient(circle, rgba(139,92,246,0.5) 0%, transparent 70%)' }} />
      <div className="absolute -bottom-20 left-1/4 w-72 h-72 rounded-full opacity-15 animate-float-fast"
        style={{ background: 'radial-gradient(circle, rgba(59,130,246,0.5) 0%, transparent 70%)' }} />

      {/* Morphing blob */}
      <MorphingBlob />

      {/* Grid lines */}
      <div className="absolute inset-0 opacity-[0.03]"
        style={{
          backgroundImage: `
            linear-gradient(rgba(255,255,255,0.1) 1px, transparent 1px),
            linear-gradient(90deg, rgba(255,255,255,0.1) 1px, transparent 1px)
          `,
          backgroundSize: '60px 60px',
        }} />

      {/* Animated particles with varying sizes */}
      {Array.from({ length: 25 }).map((_, i) => {
        const size = i < 5 ? 2 : i < 15 ? 1.5 : 1
        const opacity = i < 5 ? 0.5 : i < 15 ? 0.35 : 0.2
        return (
          <div
            key={i}
            className="absolute rounded-full animate-particle"
            style={{
              width: `${size}px`,
              height: `${size}px`,
              backgroundColor: i % 3 === 0 ? 'rgba(165,180,252,0.8)' : i % 3 === 1 ? 'rgba(196,181,253,0.8)' : 'rgba(255,255,255,0.6)',
              left: `${Math.random() * 100}%`,
              top: `${Math.random() * 100}%`,
              animationDelay: `${Math.random() * 10}s`,
              animationDuration: `${8 + Math.random() * 10}s`,
              opacity,
            }}
          />
        )
      })}

      {/* Shooting star lines */}
      <div className="absolute w-32 h-[1px] bg-gradient-to-r from-transparent via-white/40 to-transparent animate-shooting-star"
        style={{ top: '15%', left: '-10%', animationDelay: '2s' }} />
      <div className="absolute w-24 h-[1px] bg-gradient-to-r from-transparent via-purple-300/30 to-transparent animate-shooting-star"
        style={{ top: '60%', left: '-10%', animationDelay: '7s' }} />
    </div>
  )
}

// ─── Mouse Spotlight ──────────────────────────────────────────────────────────

function MouseSpotlight() {
  const spotlightRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const handler = (e: MouseEvent) => {
      if (spotlightRef.current) {
        spotlightRef.current.style.background = `radial-gradient(600px circle at ${e.clientX}px ${e.clientY}px, rgba(99,102,241,0.04), transparent 40%)`
      }
    }
    window.addEventListener('mousemove', handler)
    return () => window.removeEventListener('mousemove', handler)
  }, [])

  return <div ref={spotlightRef} className="absolute inset-0 pointer-events-none z-0 transition-background duration-300" />
}

// ─── Ripple Button Effect ───────────────────────────────────────────────────────

function RippleButton({ children, className, ...props }: React.ButtonHTMLAttributes<HTMLButtonElement> & { children: React.ReactNode }) {
  const btnRef = useRef<HTMLButtonElement>(null)

  const handleClick = (e: React.MouseEvent<HTMLButtonElement>) => {
    const btn = btnRef.current
    if (!btn) return

    const rect = btn.getBoundingClientRect()
    const x = e.clientX - rect.left
    const y = e.clientY - rect.top

    const ripple = document.createElement('span')
    ripple.className = 'absolute rounded-full bg-white/30 animate-ripple pointer-events-none'
    ripple.style.left = `${x}px`
    ripple.style.top = `${y}px`
    ripple.style.width = ripple.style.height = '0px'
    btn.appendChild(ripple)

    setTimeout(() => ripple.remove(), 600)
    props.onClick?.(e)
  }

  return (
    <button ref={btnRef} className={`${className} relative overflow-hidden`} {...props} onClick={handleClick}>
      {/* Breathing glow layer */}
      <span className="absolute inset-0 rounded-xl animate-btn-glow opacity-0 hover:opacity-100 transition-opacity duration-500"
        style={{ background: 'linear-gradient(135deg, rgba(99,102,241,0.3), rgba(168,85,247,0.3))', filter: 'blur(8px)' }} />
      <span className="relative z-10 flex items-center justify-center">{children}</span>
    </button>
  )
}

// ─── Animated Input ─────────────────────────────────────────────────────────────

function AnimatedInput({
  icon: Icon,
  label,
  error,
  value,
  onChange,
  onBlur,
  type = 'text',
  placeholder,
  rightElement,
  delay = 0,
}: {
  icon: React.ElementType
  label: string
  error?: string
  value: string
  onChange: (e: React.ChangeEvent<HTMLInputElement>) => void
  onBlur?: () => void
  type?: string
  placeholder: string
  rightElement?: React.ReactNode
  delay?: number
}) {
  const [focused, setFocused] = useState(false)
  const [visible, setVisible] = useState(false)

  useEffect(() => {
    const timer = setTimeout(() => setVisible(true), delay)
    return () => clearTimeout(timer)
  }, [delay])

  return (
    <div className={`group transition-all duration-500 ${visible ? 'opacity-100 translate-y-0' : 'opacity-0 translate-y-3'}`}>
      <label className="block text-sm font-medium text-[rgb(var(--foreground))] mb-1.5 transition-all duration-300"
        style={{
          color: focused ? 'rgb(var(--primary))' : undefined,
          transform: focused ? 'translateX(2px)' : 'translateX(0)',
        }}>
        {label}
      </label>
      <div className={`relative rounded-lg transition-all duration-300 ${
        error
          ? 'ring-2 ring-red-400/50'
          : focused
            ? 'ring-2 ring-[rgb(var(--primary))]/30 shadow-[0_0_0_3px_rgba(var(--primary),0.08),0_2px_8px_rgba(var(--primary),0.06)]'
            : ''
      }`}>
        <div className={`absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 flex items-center justify-center rounded transition-all duration-300 ${
          focused ? 'bg-[rgb(var(--primary))]/10' : ''
        }`}>
          <Icon className={`w-4 h-4 transition-all duration-300 ${
            focused ? 'text-[rgb(var(--primary))] scale-110' : 'text-[rgb(var(--muted-foreground))]'
          }`} />
        </div>
        <input
          type={type}
          value={value}
          onChange={onChange}
          onBlur={() => { setFocused(false); onBlur?.() }}
          onFocus={() => setFocused(true)}
          className={`w-full pl-10 ${rightElement ? 'pr-12' : 'pr-4'} py-2.5 rounded-lg border transition-all duration-300 text-sm bg-[rgb(var(--card))] text-[rgb(var(--foreground))] placeholder:text-[rgb(var(--muted-foreground))] outline-none ${
            error
              ? 'border-red-300 dark:border-red-600'
              : focused
                ? 'border-[rgb(var(--primary))]'
                : 'border-[rgb(var(--border))] hover:border-[rgb(var(--muted-foreground))]/30'
          }`}
          placeholder={placeholder}
        />
        {rightElement && (
          <div className="absolute right-3 top-1/2 -translate-y-1/2">{rightElement}</div>
        )}
        {/* Focus underline accent */}
        <div className={`absolute bottom-0 left-1/2 h-[2px] bg-gradient-to-r from-indigo-500 via-purple-500 to-pink-500 rounded-full transition-all duration-500 ${
          focused ? 'w-full -translate-x-1/2' : 'w-0 -translate-x-1/2'
        }`} />
      </div>
      {error && (
        <p className="mt-1 text-xs text-red-500 animate-shake">{error}</p>
      )}
    </div>
  )
}

// ─── Success Checkmark ─────────────────────────────────────────────────────────

function SuccessCheckmark() {
  return (
    <div className="flex items-center justify-center animate-success-pop">
      <div className="relative w-8 h-8">
        <svg className="w-8 h-8" viewBox="0 0 36 36">
          <circle cx="18" cy="18" r="16" fill="none" stroke="currentColor" strokeWidth="2"
            className="text-green-500 animate-circle-draw" style={{ strokeDasharray: 100, strokeDashoffset: 100 }} />
          <path d="M10 18 L16 24 L26 12" fill="none" stroke="currentColor" strokeWidth="2.5"
            strokeLinecap="round" strokeLinejoin="round"
            className="text-green-500 animate-check-draw" style={{ strokeDasharray: 30, strokeDashoffset: 30 }} />
        </svg>
      </div>
    </div>
  )
}

// ─── Typewriter Text ──────────────────────────────────────────────────────────

function TypewriterText({ text, delay = 0 }: { text: string; delay?: number }) {
  const [displayed, setDisplayed] = useState('')
  const [started, setStarted] = useState(false)

  useEffect(() => {
    const startTimer = setTimeout(() => setStarted(true), delay)
    return () => clearTimeout(startTimer)
  }, [delay])

  useEffect(() => {
    if (!started) return
    let idx = 0
    const interval = setInterval(() => {
      idx++
      setDisplayed(text.slice(0, idx))
      if (idx >= text.length) clearInterval(interval)
    }, 60)
    return () => clearInterval(interval)
  }, [started, text])

  return (
    <span>
      {displayed}
      {started && displayed.length < text.length && (
        <span className="animate-blink">|</span>
      )}
    </span>
  )
}

// ─── Main Auth Page ─────────────────────────────────────────────────────────────

export default function AuthPage({ onSuccess }: AuthPageProps) {
  const [mode, setMode] = useState<'login' | 'register'>('login')
  const [showPassword, setShowPassword] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [mounted, setMounted] = useState(false)
  const [modeTransition, setModeTransition] = useState(false)

  const [formData, setFormData] = useState({
    username: '',
    email: '',
    password: '',
    confirmPassword: '',
    name: '',
    major: '',
    gradeLevel: '',
    rememberMe: false,
  })

  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({})
  const [forgotPasswordMsg, setForgotPasswordMsg] = useState('')

  useEffect(() => {
    setMounted(true)
  }, [])

  useEffect(() => {
    const handleAuthExpired = (e: Event) => {
      const msg = (e as CustomEvent).detail?.message || '登录已过期，请重新登录'
      setError(msg)
    }
    window.addEventListener('auth-expired', handleAuthExpired)
    return () => window.removeEventListener('auth-expired', handleAuthExpired)
  }, [])

  const switchMode = useCallback((newMode: 'login' | 'register') => {
    setModeTransition(true)
    setTimeout(() => {
      setMode(newMode)
      setError('')
      setFieldErrors({})
      setModeTransition(false)
    }, 250)
  }, [])

  const handleInputChange = (field: string, value: string | boolean) => {
    setFormData(prev => ({ ...prev, [field]: value }))
    setFieldErrors(prev => ({ ...prev, [field]: '' }))
    setError('')
  }

  const validateForm = (): boolean => {
    const errors: Record<string, string> = {}
    if (mode === 'register') {
      if (!formData.username.trim()) errors.username = '请输入用户名'
      else if (formData.username.length < 3) errors.username = '用户名至少3个字符'
      if (!formData.email.trim()) errors.email = '请输入邮箱'
      else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(formData.email)) errors.email = '邮箱格式不正确'
    }
    if (mode === 'login' && !formData.username.trim()) errors.username = '请输入用户名或邮箱'
    if (!formData.password) errors.password = '请输入密码'
    else if (mode === 'register' && formData.password.length < 6) errors.password = '密码至少6个字符'
    if (mode === 'register') {
      if (!formData.confirmPassword) errors.confirmPassword = '请确认密码'
      else if (formData.password !== formData.confirmPassword) errors.confirmPassword = '两次密码不一致'
    }
    setFieldErrors(errors)
    return Object.keys(errors).length === 0
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!validateForm()) return
    setLoading(true)
    setError('')
    setSuccess('')
    try {
      if (mode === 'login') {
        const result = await loginApi(formData.username, formData.password, formData.rememberMe)
        if (result.success) {
          setSuccess('登录成功！')
          setTimeout(() => onSuccess?.(), 800)
        } else {
          setError(result.message)
        }
      } else {
        const result = await registerApi(formData.username, formData.email, formData.password, formData.name || formData.username, formData.major, formData.gradeLevel)
        if (result.success) {
          setSuccess('注册成功！')
          setTimeout(() => onSuccess?.(), 800)
        } else {
          setError(result.message)
        }
      }
    } finally {
      setLoading(false)
    }
  }

  const checkUsernameAvailability = async () => {
    if (formData.username.length >= 3) {
      try {
        const result = await checkUsernameApi(formData.username)
        if (!result.available) setFieldErrors(prev => ({ ...prev, username: result.message }))
      } catch { /* ignore */ }
    }
  }

  const checkEmailAvailability = async () => {
    if (formData.email && /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(formData.email)) {
      try {
        const result = await checkEmailApi(formData.email)
        if (!result.available) setFieldErrors(prev => ({ ...prev, email: result.message }))
      } catch { /* ignore */ }
    }
  }

  return (
    <div className="min-h-screen flex relative overflow-hidden">
      {/* ─── Unified full-page gradient background ─────────────────────────────── */}
      <div className="absolute inset-0 pointer-events-none">
        {/* Seamless gradient from left to right - no hard boundary */}
        <div className="absolute inset-0"
          style={{
            background: 'linear-gradient(135deg, #4338ca 0%, #6366f1 15%, #7c3aed 30%, rgba(139,92,246,0.3) 50%, rgba(168,85,247,0.1) 65%, transparent 80%)',
          }} />
        
        {/* Soft ambient glow layer */}
        <div className="absolute inset-0 animate-gradient-shift"
          style={{
            background: `
              radial-gradient(ellipse 80% 50% at 10% 50%, rgba(99,102,241,0.25) 0%, transparent 60%),
              radial-gradient(ellipse 60% 40% at 25% 30%, rgba(168,85,247,0.2) 0%, transparent 50%),
              radial-gradient(ellipse 50% 50% at 35% 70%, rgba(59,130,246,0.15) 0%, transparent 50%)
            `,
          }} />
        
        {/* Animated aurora effect - extends across */}
        <div className="absolute inset-0 animate-aurora opacity-20"
          style={{
            background: `
              linear-gradient(120deg, transparent 20%, rgba(139,92,246,0.15) 40%, transparent 60%),
              linear-gradient(240deg, transparent 30%, rgba(99,102,241,0.1) 50%, transparent 70%)
            `,
            backgroundSize: '300% 200%',
          }} />
        
        {/* Floating orbs that extend across entire page */}
        <FloatingOrbs />
        
        {/* Additional gradient orbs for seamless transition */}
        <div className="absolute left-[30%] top-1/3 w-72 h-72 rounded-full opacity-[0.06] animate-float-medium"
          style={{ background: 'radial-gradient(circle, rgba(139,92,246,0.5) 0%, transparent 70%)' }} />
        <div className="absolute left-[45%] bottom-1/4 w-56 h-56 rounded-full opacity-[0.04] animate-float-slow"
          style={{ background: 'radial-gradient(circle, rgba(99,102,241,0.4) 0%, transparent 70%)' }} />
        <div className="absolute left-[55%] top-1/4 w-40 h-40 rounded-full opacity-[0.03] animate-float-fast"
          style={{ background: 'radial-gradient(circle, rgba(168,85,247,0.3) 0%, transparent 70%)' }} />
        
        {/* Very subtle right-side tint */}
        <div className="absolute inset-0"
          style={{
            background: 'radial-gradient(ellipse 100% 80% at 100% 50%, rgba(248,250,252,0.95) 0%, transparent 50%)',
          }} />
      </div>

      {/* ─── Left Panel (content only) ───────────────────────────────────────────── */}
      <div className="hidden lg:flex lg:w-[480px] xl:w-[560px] relative shrink-0">
        {/* Content */}
        <div className={`relative z-10 flex flex-col justify-between p-10 xl:p-14 text-white transition-all duration-700 ${mounted ? 'opacity-100 translate-y-0' : 'opacity-0 translate-y-4'}`}>
          <div>
            <div className="flex items-center gap-3 mb-2">
              <div className="flex items-center justify-center w-11 h-11 rounded-xl bg-white/15 backdrop-blur-md border border-white/10 shadow-lg shadow-purple-900/20 animate-logo-glow">
                <GraduationCap className="w-6 h-6" />
              </div>
              <div>
                <span className="font-serif text-xl font-bold tracking-tight">智学平台</span>
                <p className="text-white/50 text-xs">智能学习平台</p>
              </div>
            </div>
          </div>

          <div className="space-y-8">
            <div>
              <h1 className="font-serif text-3xl xl:text-4xl font-bold leading-tight tracking-tight">
                <TypewriterText text="个性化学习，" delay={400} />
                <br />
                <span className="bg-gradient-to-r from-blue-200 via-purple-200 to-pink-200 bg-clip-text text-transparent animate-gradient-text">
                  <TypewriterText text="智能化成长" delay={1400} />
                </span>
              </h1>
              <p className={`text-white/60 mt-4 text-sm leading-relaxed max-w-sm transition-all duration-700 delay-[2000ms] ${mounted ? 'opacity-100 translate-y-0' : 'opacity-0 translate-y-2'}`}>
                基于多智能体架构的智能学习系统，为你量身定制学习路径、精准匹配学习资源、提供个性化辅导
              </p>
            </div>

            <div className="space-y-4">
              {[
                { icon: Brain, title: '智能辅导', desc: 'AI导师实时答疑，引导深度理解' },
                { icon: BookOpen, title: '知识图谱', desc: '系统化课程知识体系，智能检索' },
                { icon: Sparkles, title: '个性规划', desc: '量身定制学习路径与资源推荐' },
              ].map((item, i) => (
                <div key={i} className={`flex items-start gap-3 group/feature cursor-default transition-all duration-500 ${mounted ? 'opacity-100 translate-x-0' : 'opacity-0 -translate-x-4'}`}
                  style={{ transitionDelay: `${2200 + i * 150}ms` }}>
                  <div className="flex items-center justify-center w-9 h-9 rounded-lg bg-white/10 backdrop-blur-sm border border-white/5 shrink-0 mt-0.5 transition-all duration-300 group-hover/feature:bg-white/20 group-hover/feature:scale-110 group-hover/feature:shadow-lg group-hover/feature:shadow-purple-500/20 group-hover/feature:border-white/10">
                    <item.icon className="w-4 h-4 text-white/90 transition-all duration-300 group-hover/feature:scale-110 group-hover/feature:text-white" />
                  </div>
                  <div>
                    <p className="text-sm font-medium text-white/90 group-hover/feature:text-white transition-colors">{item.title}</p>
                    <p className="text-xs text-white/40 mt-0.5 group-hover/feature:text-white/60 transition-colors">{item.desc}</p>
                  </div>
                </div>
              ))}
            </div>
          </div>

          <p className="text-white/25 text-xs">
            © {new Date().getFullYear()} 智学平台 · 让学习更智能
          </p>
        </div>
      </div>

      {/* ─── Right Panel ─────────────────────────────────────────────────────── */}
      <div className="flex-1 flex items-center justify-center p-6 sm:p-8 relative z-10">
        {/* Subtle background texture */}
        <div className="absolute inset-0 opacity-[0.015]"
          style={{
            backgroundImage: `radial-gradient(circle at 1px 1px, rgb(var(--foreground)) 1px, transparent 0)`,
            backgroundSize: '32px 32px',
          }} />

        {/* Mouse-following spotlight */}
        <MouseSpotlight />

        {/* Animated gradient border decoration */}
        <div className="absolute top-0 right-0 w-64 h-64 opacity-[0.07] pointer-events-none">
          <div className="absolute inset-0 rounded-full animate-spin-slow"
            style={{ background: 'conic-gradient(from 0deg, transparent, rgba(99,102,241,0.5), transparent, rgba(168,85,247,0.5), transparent)' }} />
        </div>

        <div className={`w-full max-w-[420px] relative z-10 transition-all duration-500 ${mounted ? 'opacity-100 translate-y-0' : 'opacity-0 translate-y-6'} ${modeTransition ? 'opacity-0 scale-[0.98] translate-y-2' : ''}`}>
          {/* Mobile logo */}
          <div className="lg:hidden flex items-center gap-3 mb-8">
            <div className="flex items-center justify-center w-10 h-10 rounded-lg bg-[rgb(var(--primary))] shadow-lg shadow-[rgb(var(--primary))]/20 animate-logo-glow-light">
              <GraduationCap className="w-6 h-6 text-[rgb(var(--primary-foreground))]" />
            </div>
            <div>
              <span className="font-serif text-lg font-bold text-[rgb(var(--foreground))]">智学平台</span>
              <p className="text-xs text-[rgb(var(--muted-foreground))]">多智能体智能学习系统</p>
            </div>
          </div>

          {/* Header with animated entrance */}
          <div className="mb-8">
            <h2 className="font-serif text-2xl font-bold text-[rgb(var(--foreground))] tracking-tight transition-all duration-500"
              style={{ animationDelay: '200ms' }}>
              <span className={`inline-block transition-all duration-500 ${mounted ? 'opacity-100 translate-y-0' : 'opacity-0 -translate-y-2'}`}
                style={{ transitionDelay: '200ms' }}>
                {mode === 'login' ? '欢迎回来' : '创建账号'}
              </span>
            </h2>
            <p className={`text-sm text-[rgb(var(--muted-foreground))] mt-2 transition-all duration-500 ${mounted ? 'opacity-100 translate-y-0' : 'opacity-0 translate-y-2'}`}
              style={{ transitionDelay: '350ms' }}>
              {mode === 'login' ? '登录你的账号，继续学习之旅' : '注册新账号，开启智能学习之旅'}
            </p>
          </div>

          {/* Tab switcher with animated indicator */}
          <div className="flex border-b border-[rgb(var(--border))] mb-6">
            {(['login', 'register'] as const).map((m) => (
              <button
                key={m}
                type="button"
                onClick={() => switchMode(m)}
                className={`flex-1 pb-3 text-sm font-medium transition-all duration-300 relative ${
                  mode === m
                    ? 'text-[rgb(var(--primary))]'
                    : 'text-[rgb(var(--muted-foreground))] hover:text-[rgb(var(--foreground))]'
                }`}
              >
                {m === 'login' ? '登录' : '注册'}
                {mode === m && (
                  <span className="absolute bottom-0 left-0 right-0 h-[2px] bg-gradient-to-r from-indigo-500 via-purple-500 to-pink-500 rounded-full animate-tab-indicator" />
                )}
              </button>
            ))}
          </div>

          {error && (
            <div className="mb-4 p-3 rounded-lg bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 animate-slide-down">
              <p className="text-sm text-red-600 dark:text-red-400">{error}</p>
            </div>
          )}
          {success && (
            <div className="mb-4 p-3 rounded-lg bg-green-50 dark:bg-green-900/20 border border-green-200 dark:border-green-800 animate-slide-down flex items-center gap-2">
              <SuccessCheckmark />
              <p className="text-sm text-green-600 dark:text-green-400">{success}</p>
            </div>
          )}

          {/* Form with staggered animations */}
          <form onSubmit={handleSubmit} className="space-y-4">
            <AnimatedInput
              icon={User}
              label={mode === 'login' ? '用户名或邮箱' : '用户名'}
              error={fieldErrors.username}
              value={formData.username}
              onChange={(e) => handleInputChange('username', e.target.value)}
              onBlur={mode === 'register' ? checkUsernameAvailability : undefined}
              placeholder={mode === 'login' ? '请输入用户名或邮箱' : '请输入用户名'}
              delay={400}
            />

            {mode === 'register' && (
              <div className="animate-fade-in">
                <AnimatedInput
                  icon={Mail}
                  label="邮箱"
                  error={fieldErrors.email}
                  value={formData.email}
                  onChange={(e) => handleInputChange('email', e.target.value)}
                  onBlur={checkEmailAvailability}
                  placeholder="请输入邮箱地址"
                  delay={500}
                />
              </div>
            )}

            <AnimatedInput
              icon={Lock}
              label="密码"
              error={fieldErrors.password}
              value={formData.password}
              onChange={(e) => handleInputChange('password', e.target.value)}
              type={showPassword ? 'text' : 'password'}
              placeholder="请输入密码"
              delay={500}
              rightElement={
                <button
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  className="text-[rgb(var(--muted-foreground))] hover:text-[rgb(var(--foreground))] transition-all duration-200 hover:scale-110"
                >
                  {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              }
            />

            {mode === 'register' && (
              <div className="animate-fade-in">
                <AnimatedInput
                  icon={Lock}
                  label="确认密码"
                  error={fieldErrors.confirmPassword}
                  value={formData.confirmPassword}
                  onChange={(e) => handleInputChange('confirmPassword', e.target.value)}
                  type={showPassword ? 'text' : 'password'}
                  placeholder="请再次输入密码"
                  delay={600}
                />
              </div>
            )}

            {mode === 'register' && (
              <div className="grid grid-cols-2 gap-3 animate-fade-in">
                <div>
                  <label className="block text-sm font-medium text-[rgb(var(--foreground))] mb-1.5">专业（选填）</label>
                  <input
                    type="text"
                    value={formData.major}
                    onChange={(e) => handleInputChange('major', e.target.value)}
                    className="w-full px-3 py-2.5 rounded-lg border border-[rgb(var(--border))] bg-[rgb(var(--card))] text-[rgb(var(--foreground))] placeholder:text-[rgb(var(--muted-foreground))] focus:ring-2 focus:ring-[rgb(var(--primary))]/30 focus:border-[rgb(var(--primary))] transition-all duration-300 text-sm outline-none hover:border-[rgb(var(--muted-foreground))]/30"
                    placeholder="如：计算机科学"
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-[rgb(var(--foreground))] mb-1.5">年级（选填）</label>
                  <select
                    value={formData.gradeLevel}
                    onChange={(e) => handleInputChange('gradeLevel', e.target.value)}
                    className="w-full px-3 py-2.5 rounded-lg border border-[rgb(var(--border))] bg-[rgb(var(--card))] text-[rgb(var(--foreground))] focus:ring-2 focus:ring-[rgb(var(--primary))]/30 focus:border-[rgb(var(--primary))] transition-all duration-300 text-sm outline-none hover:border-[rgb(var(--muted-foreground))]/30"
                  >
                    <option value="">请选择</option>
                    <option value="大一">大一</option>
                    <option value="大二">大二</option>
                    <option value="大三">大三</option>
                    <option value="大四">大四</option>
                    <option value="研究生">研究生</option>
                  </select>
                </div>
              </div>
            )}

            {mode === 'login' && (
              <div className="flex items-center justify-between">
                <label className="flex items-center gap-2 cursor-pointer group">
                  <div className="relative">
                    <input
                      type="checkbox"
                      checked={formData.rememberMe}
                      onChange={(e) => handleInputChange('rememberMe', e.target.checked)}
                      className="w-4 h-4 rounded border-[rgb(var(--border))] text-[rgb(var(--primary))] focus:ring-[rgb(var(--primary))] transition-all duration-200"
                    />
                  </div>
                  <span className="text-sm text-[rgb(var(--muted-foreground))] group-hover:text-[rgb(var(--foreground))] transition-colors duration-200">
                    记住登录状态
                  </span>
                </label>
                <button
                  type="button"
                  className="text-sm text-[rgb(var(--muted-foreground))] hover:text-[rgb(var(--primary))] transition-colors duration-200 relative group"
                  onClick={() => {
                    setForgotPasswordMsg('请联系管理员重置密码')
                    setTimeout(() => setForgotPasswordMsg(''), 3000)
                  }}
                >
                  忘记密码？
                  <span className="absolute -bottom-0.5 left-0 w-0 h-[1px] bg-gradient-to-r from-indigo-500 to-purple-500 transition-all duration-300 group-hover:w-full" />
                </button>
              </div>
            )}

            {forgotPasswordMsg && (
              <p className="text-xs text-amber-600 dark:text-amber-400 animate-fade-in">{forgotPasswordMsg}</p>
            )}

            {/* Submit button with ripple + glow effect */}
            <RippleButton
              type="submit"
              disabled={loading}
              className="w-full py-3 px-4 rounded-xl bg-gradient-to-r from-indigo-600 via-purple-600 to-indigo-600 bg-[length:200%_100%] text-white font-medium focus:ring-2 focus:ring-[rgb(var(--primary))]/50 focus:ring-offset-2 disabled:opacity-50 disabled:cursor-not-allowed transition-all duration-300 flex items-center justify-center text-sm shadow-lg shadow-indigo-500/25 hover:shadow-xl hover:shadow-indigo-500/30 hover:scale-[1.02] hover:bg-[100%_0%] active:scale-[0.98] animate-btn-shimmer"
            >
              {loading ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin mr-2" />
                  {mode === 'login' ? '登录中...' : '注册中...'}
                </>
              ) : success ? (
                <>
                  <Check className="w-4 h-4 mr-2" />
                  {mode === 'login' ? '登录成功' : '注册成功'}
                </>
              ) : (
                mode === 'login' ? '登 录' : '注 册'
              )}
            </RippleButton>
          </form>

          {/* Switch mode */}
          <div className="mt-6 text-center text-sm text-[rgb(var(--muted-foreground))]">
            {mode === 'login' ? (
              <p>
                还没有账号？
                <button
                  type="button"
                  onClick={() => switchMode('register')}
                  className="ml-1 text-[rgb(var(--primary))] hover:text-[rgb(var(--primary))]/80 font-medium transition-all duration-200 hover:underline underline-offset-4 decoration-purple-400/50"
                >
                  立即注册
                </button>
              </p>
            ) : (
              <p>
                已有账号？
                <button
                  type="button"
                  onClick={() => switchMode('login')}
                  className="ml-1 text-[rgb(var(--primary))] hover:text-[rgb(var(--primary))]/80 font-medium transition-all duration-200 hover:underline underline-offset-4 decoration-purple-400/50"
                >
                  立即登录
                </button>
              </p>
            )}
          </div>

          <p className="text-center text-xs text-[rgb(var(--muted-foreground))] mt-8">
            登录即表示您同意我们的服务条款和隐私政策
          </p>
        </div>
      </div>

      {/* ─── Global Animations ──────────────────────────────────────────────── */}
      <style jsx global>{`
        @keyframes float-slow {
          0%, 100% { transform: translate(0, 0) scale(1); }
          33% { transform: translate(30px, -30px) scale(1.05); }
          66% { transform: translate(-20px, 20px) scale(0.95); }
        }
        @keyframes float-medium {
          0%, 100% { transform: translate(0, 0) scale(1); }
          33% { transform: translate(-25px, 25px) scale(1.1); }
          66% { transform: translate(15px, -15px) scale(0.9); }
        }
        @keyframes float-fast {
          0%, 100% { transform: translate(0, 0) scale(1); }
          33% { transform: translate(20px, 15px) scale(1.05); }
          66% { transform: translate(-15px, -20px) scale(0.95); }
        }
        @keyframes particle {
          0%, 100% { opacity: 0; transform: translateY(0) scale(0); }
          10% { opacity: 1; transform: scale(1); }
          90% { opacity: 1; }
          100% { opacity: 0; transform: translateY(-120px) scale(0); }
        }
        @keyframes ripple {
          to { width: 300px; height: 300px; margin-left: -150px; margin-top: -150px; opacity: 0; }
        }
        @keyframes slide-down {
          from { opacity: 0; transform: translateY(-8px); }
          to { opacity: 1; transform: translateY(0); }
        }
        @keyframes fade-in {
          from { opacity: 0; transform: translateY(6px); }
          to { opacity: 1; transform: translateY(0); }
        }
        @keyframes shake {
          0%, 100% { transform: translateX(0); }
          20% { transform: translateX(-4px); }
          40% { transform: translateX(4px); }
          60% { transform: translateX(-2px); }
          80% { transform: translateX(2px); }
        }
        @keyframes gradient-shift {
          0%, 100% { opacity: 1; }
          50% { opacity: 0.7; }
        }
        @keyframes aurora {
          0% { background-position: 0% 50%; }
          50% { background-position: 100% 50%; }
          100% { background-position: 0% 50%; }
        }
        @keyframes blink {
          0%, 50% { opacity: 1; }
          51%, 100% { opacity: 0; }
        }
        @keyframes logo-glow {
          0%, 100% { box-shadow: 0 0 0 0 rgba(255,255,255,0); }
          50% { box-shadow: 0 0 20px 4px rgba(255,255,255,0.1); }
        }
        @keyframes logo-glow-light {
          0%, 100% { box-shadow: 0 4px 6px -1px rgba(var(--primary),0.1); }
          50% { box-shadow: 0 4px 20px 2px rgba(var(--primary),0.2); }
        }
        @keyframes shooting-star {
          0% { transform: translateX(0) translateY(0); opacity: 0; }
          5% { opacity: 1; }
          30% { opacity: 1; }
          50% { transform: translateX(600px) translateY(80px); opacity: 0; }
          100% { transform: translateX(600px) translateY(80px); opacity: 0; }
        }
        @keyframes spin-slow {
          from { transform: rotate(0deg); }
          to { transform: rotate(360deg); }
        }
        @keyframes tab-indicator {
          from { transform: scaleX(0); }
          to { transform: scaleX(1); }
        }
        @keyframes btn-glow {
          0%, 100% { opacity: 0.3; }
          50% { opacity: 0.6; }
        }
        @keyframes btn-shimmer {
          0% { background-position: 200% center; }
          100% { background-position: -200% center; }
        }
        @keyframes success-pop {
          0% { transform: scale(0); opacity: 0; }
          50% { transform: scale(1.2); }
          100% { transform: scale(1); opacity: 1; }
        }
        @keyframes circle-draw {
          to { stroke-dashoffset: 0; }
        }
        @keyframes check-draw {
          to { stroke-dashoffset: 0; }
        }
        @keyframes gradient-text {
          0%, 100% { background-position: 0% 50%; }
          50% { background-position: 100% 50%; }
        }

        .animate-float-slow { animation: float-slow 12s ease-in-out infinite; }
        .animate-float-medium { animation: float-medium 10s ease-in-out infinite; }
        .animate-float-fast { animation: float-fast 8s ease-in-out infinite; }
        .animate-particle { animation: particle 8s ease-in-out infinite; }
        .animate-ripple { animation: ripple 0.6s ease-out forwards; }
        .animate-slide-down { animation: slide-down 0.3s ease-out; }
        .animate-fade-in { animation: fade-in 0.4s ease-out; }
        .animate-shake { animation: shake 0.4s ease-out; }
        .animate-gradient-shift { animation: gradient-shift 6s ease-in-out infinite; }
        .animate-aurora { animation: aurora 8s ease-in-out infinite; background-size: 200% 200%; }
        .animate-blink { animation: blink 1s step-end infinite; }
        .animate-logo-glow { animation: logo-glow 3s ease-in-out infinite; }
        .animate-logo-glow-light { animation: logo-glow-light 3s ease-in-out infinite; }
        .animate-shooting-star { animation: shooting-star 6s ease-out infinite; }
        .animate-spin-slow { animation: spin-slow 20s linear infinite; }
        .animate-tab-indicator { animation: tab-indicator 0.3s ease-out; transform-origin: left; }
        .animate-btn-glow { animation: btn-glow 2s ease-in-out infinite; }
        .animate-btn-shimmer { animation: btn-shimmer 3s linear infinite; background-size: 200% 100%; }
        .animate-success-pop { animation: success-pop 0.4s ease-out; }
        .animate-circle-draw { animation: circle-draw 0.4s ease-out 0.1s forwards; }
        .animate-check-draw { animation: check-draw 0.3s ease-out 0.3s forwards; }
        .animate-gradient-text {
          background-size: 200% auto;
          animation: gradient-text 4s ease infinite;
        }
      `}</style>
    </div>
  )
}
