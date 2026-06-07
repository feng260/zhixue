'use client'

import { useState } from 'react'
import {
  MessageSquare,
  UserCircle,
  BookOpen,
  Map,
  HelpCircle,
  BarChart3,
  GraduationCap,
  PanelLeftClose,
  PanelLeft,
  LogOut,
  Settings,
  ChevronDown,
  Library,
  LayoutDashboard,
  GitBranch,
  Crown,
} from 'lucide-react'
import { cn } from '@/lib/utils'
import { Avatar, AvatarFallback, AvatarImage } from '@/components/ui/avatar'
import { useAuthStore, logoutApi } from '@/lib/auth'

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

interface SidebarProps {
  activeView: ActiveView
  onViewChange: (view: ActiveView) => void
  isOpen: boolean
  onToggle: () => void
}

const navItems: {
  id: ActiveView
  label: string
  icon: React.ElementType
  group: string
}[] = [
  { id: 'chat', label: '学习对话', icon: MessageSquare, group: '学习' },
  { id: 'tutoring', label: '智能辅导', icon: HelpCircle, group: '学习' },
  { id: 'knowledge', label: '知识库', icon: Library, group: '学习' },
  { id: 'profile', label: '学习画像', icon: UserCircle, group: '分析' },
  { id: 'evaluation', label: '学习评估', icon: BarChart3, group: '分析' },
  { id: 'dashboard', label: '学习仪表盘', icon: LayoutDashboard, group: '分析' },
  { id: 'resources', label: '学习资源', icon: BookOpen, group: '规划' },
  { id: 'learning-path', label: '学习路径', icon: Map, group: '规划' },
  { id: 'knowledge-graph', label: '知识图谱', icon: GitBranch, group: '规划' },
  { id: 'pricing', label: '定价方案', icon: Crown, group: '规划' },
]

export default function Sidebar({
  activeView,
  onViewChange,
  isOpen,
  onToggle,
}: SidebarProps) {
  const { user } = useAuthStore()
  const [showUserMenu, setShowUserMenu] = useState(false)

  const displayName = user?.name || user?.username || '同学'
  const displayMajor = user?.major || '尚未设置专业'
  const avatarChar = displayName.charAt(0).toUpperCase()

  const handleLogout = async () => {
    await logoutApi()
    window.location.reload()
  }

  const groups = ['学习', '分析', '规划']

  return (
    <>
      {isOpen && (
        <div
          className="fixed inset-0 bg-black/25 backdrop-blur-[2px] z-20 lg:hidden"
          onClick={onToggle}
        />
      )}

      <aside
        className={cn(
          'fixed lg:relative z-30 h-full flex flex-col transition-all duration-400 ease-[cubic-bezier(0.16,1,0.3,1)]',
          isOpen ? 'w-[240px] translate-x-0' : 'w-0 -translate-x-full lg:-translate-x-full overflow-hidden',
        )}
      >
        {/* Background layers */}
        <div className="absolute inset-0 bg-gradient-to-b from-[rgb(var(--card))] via-[rgb(var(--card))]/95 to-[rgb(var(--background))]" />
        <div className="absolute top-0 right-0 w-32 h-32 rounded-full bg-primary-500/[0.03] blur-3xl pointer-events-none" />
        <div className="absolute bottom-24 left-0 w-24 h-24 rounded-full bg-accent-500/[0.02] blur-2xl pointer-events-none" />

        {/* Subtle right border */}
        <div className="absolute top-0 bottom-0 right-0 w-px bg-gradient-to-b from-transparent via-[rgb(var(--border))/60] to-transparent" />

        {/* Logo */}
        <div className="relative flex items-center gap-3 px-5 h-16 shrink-0">
          <div className="relative flex items-center justify-center w-9 h-9 rounded-xl bg-gradient-to-br from-primary-500 via-primary-600 to-primary-700 shadow-lg shadow-primary-500/20">
            <GraduationCap className="w-[18px] h-[18px] text-white" strokeWidth={2.2} />
            <div className="absolute -top-0.5 -right-0.5 w-2.5 h-2.5 rounded-full bg-accent-400 border-2 border-[rgb(var(--card))]" />
          </div>
          <div className="flex-1 min-w-0">
            <h1 className="text-base font-serif font-bold tracking-tight text-[rgb(var(--foreground))]">
              智学
            </h1>
            <p className="text-[10px] font-medium tracking-wider text-primary-500/60 uppercase">AI Learning</p>
          </div>
          <button
            onClick={onToggle}
            className="hidden lg:flex items-center justify-center w-7 h-7 rounded-lg text-[rgb(var(--muted-foreground))]/70 hover:bg-[rgb(var(--muted))]/50 hover:text-[rgb(var(--foreground))] transition-all duration-200"
          >
            <PanelLeftClose className="w-3.5 h-3.5" />
          </button>
        </div>

        {/* Navigation */}
        <nav className="relative flex-1 py-4 px-3 overflow-y-auto overflow-x-hidden">
          {groups.map((group, groupIdx) => (
            <div key={group} className={cn(groupIdx > 0 && 'mt-6')}>
              <p className="px-4 mb-2 text-[10px] font-bold tracking-[0.14em] uppercase text-[rgb(var(--muted-foreground))]/40 select-none">
                {group}
              </p>
              <div className="space-y-[3px]">
                {navItems
                  .filter((item) => item.group === group)
                  .map((item) => {
                    const Icon = item.icon
                    const isActive = activeView === item.id
                    return (
                      <button
                        key={item.id}
                        onClick={() => onViewChange(item.id)}
                        className={cn(
                          'w-full flex items-center gap-2.5 px-3 py-[8px] rounded-xl text-[13px] transition-all duration-250 relative group',
                          isActive
                            ? 'text-primary-700 dark:text-primary-300 font-semibold'
                            : 'text-[rgb(var(--muted-foreground))] hover:text-[rgb(var(--foreground))]'
                        )}
                      >
                        {/* Active background */}
                        {isActive && (
                          <div className="absolute inset-0 rounded-xl bg-primary-500/8 shadow-sm" />
                        )}
                        {/* Hover background (only when not active) */}
                        {!isActive && (
                          <div className="absolute inset-0 rounded-xl bg-[rgb(var(--muted))]/30 opacity-0 group-hover:opacity-100 transition-opacity duration-200" />
                        )}

                        <Icon
                          className={cn(
                            'w-[17px] h-[17px] shrink-0 relative z-10 transition-colors duration-200',
                            isActive ? 'text-primary-600 dark:text-primary-400' : ''
                          )}
                          strokeWidth={isActive ? 2.2 : 1.75}
                        />
                        <span className="relative z-10">{item.label}</span>

                        {isActive && (
                          <div className="ml-auto relative z-10 w-1.5 h-1.5 rounded-full bg-primary-500 shadow-sm shadow-primary-500/50" />
                        )}
                      </button>
                    )
                  })}
              </div>
            </div>
          ))}
        </nav>

        {/* User Section */}
        <div className="relative p-3 shrink-0">
          <div className="absolute top-0 left-3 right-3 h-px bg-gradient-to-r from-transparent via-[rgb(var(--border))/50] to-transparent" />
          <div className="pt-3">
            <div className="relative">
              <button
                onClick={() => setShowUserMenu(!showUserMenu)}
                className="w-full flex items-center gap-2.5 p-2.5 rounded-xl hover:bg-[rgb(var(--muted))]/35 transition-all duration-200 group"
              >
                <Avatar className="w-8 h-8 ring-2 ring-[rgb(var(--border))]/60 ring-offset-1 ring-offset-[rgb(var(--card))]">
                  {user?.avatar && <AvatarImage src={user.avatar} alt={displayName} />}
                  <AvatarFallback className="bg-gradient-to-br from-primary-500 to-primary-600 text-white text-[11px] font-bold shadow-sm">
                    {avatarChar}
                  </AvatarFallback>
                </Avatar>
                <div className="flex-1 min-w-0 text-left">
                  <p className="text-[13px] font-semibold text-[rgb(var(--foreground))] truncate leading-tight">
                    {displayName}
                  </p>
                  <p className="text-[10.5px] text-[rgb(var(--muted-foreground))] truncate mt-0.5">
                    {displayMajor}
                  </p>
                </div>
                <ChevronDown className={cn(
                  'w-3.5 h-3.5 text-[rgb(var(--muted-foreground))]/60 transition-transform duration-250',
                  showUserMenu && 'rotate-180'
                )} />
              </button>

              {showUserMenu && (
                <>
                  <div
                    className="fixed inset-0 z-40"
                    onClick={() => setShowUserMenu(false)}
                  />
                  <div className="fixed z-50 bg-[rgb(var(--card))] border border-[rgb(var(--border))] rounded-xl shadow-2xl shadow-black/12 overflow-hidden animate-slide-up"
                       style={{
                         bottom: '76px',
                         left: '12px',
                         width: '216px',
                       }}>
                    <div className="p-3 border-b border-[rgb(var(--border))]/60 bg-[rgb(var(--muted))]/15">
                      <p className="text-xs text-[rgb(var(--muted-foreground))] truncate">
                        {user?.email}
                      </p>
                    </div>
                    <div className="p-1.5 space-y-0.5">
                      <button
                        onClick={() => {
                          onViewChange('profile')
                          setShowUserMenu(false)
                        }}
                        className="w-full flex items-center gap-2 px-3 py-2 text-sm text-[rgb(var(--foreground))] hover:bg-[rgb(var(--muted))]/45 rounded-lg transition-colors"
                      >
                        <Settings className="w-3.5 h-3.5 text-[rgb(var(--muted-foreground))]" />
                        个人设置
                      </button>
                      <button
                        onClick={handleLogout}
                        className="w-full flex items-center gap-2 px-3 py-2 text-sm text-danger-600 hover:bg-danger-50/80 rounded-lg transition-colors"
                      >
                        <LogOut className="w-3.5 h-3.5" />
                        退出登录
                      </button>
                    </div>
                  </div>
                </>
              )}
            </div>
          </div>
        </div>
      </aside>

      {!isOpen && (
        <button
          onClick={onToggle}
          className="fixed left-4 top-4 z-40 flex items-center justify-center w-9 h-9 rounded-xl bg-[rgb(var(--card))] border border-[rgb(var(--border))]/80 text-[rgb(var(--muted-foreground))] hover:text-[rgb(var(--foreground))] shadow-md shadow-black/4 hover:shadow-lg transition-all duration-200"
        >
          <PanelLeft className="w-4 h-4" />
        </button>
      )}
    </>
  )
}
