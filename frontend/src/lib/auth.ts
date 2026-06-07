import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import { API_BASE } from '@/lib/constants'

interface User {
  id: number
  username: string
  email: string
  role: string
  name: string
  avatar: string
  major: string
  grade_level: string
  is_active: boolean
  is_verified: boolean
}

interface AuthState {
  user: User | null
  accessToken: string | null
  refreshToken: string | null
  isAuthenticated: boolean
  isLoading: boolean
  _hasHydrated: boolean
  
  setUser: (user: User | null) => void
  setTokens: (accessToken: string, refreshToken: string) => void
  setLoading: (loading: boolean) => void
  login: (accessToken: string, refreshToken: string, user: User) => void
  logout: () => void
  updateUser: (updates: Partial<User>) => void
  setHasHydrated: (state: boolean) => void
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set, get) => ({
      user: null,
      accessToken: null,
      refreshToken: null,
      isAuthenticated: false,
      isLoading: true,
      _hasHydrated: false,
      
      setUser: (user) => set({ user, isAuthenticated: !!user }),
      
      setTokens: (accessToken, refreshToken) => 
        set({ accessToken, refreshToken }),
      
      setLoading: (loading) => set({ isLoading: loading }),
      
      login: (accessToken, refreshToken, user) => 
        set({
          accessToken,
          refreshToken,
          user,
          isAuthenticated: true,
          isLoading: false,
          _hasHydrated: true,
        }),
      
      logout: () => 
        set({
          user: null,
          accessToken: null,
          refreshToken: null,
          isAuthenticated: false,
          isLoading: false,
          _hasHydrated: true,
        }),
      
      updateUser: (updates) => {
        const currentUser = get().user
        if (currentUser) {
          set({ user: { ...currentUser, ...updates } })
        }
      },
      
      setHasHydrated: (state: boolean) => set({ _hasHydrated: state }),
    }),
    {
      name: 'zhixue-auth',
      partialize: (state) => ({
        accessToken: state.accessToken,
        refreshToken: state.refreshToken,
        user: state.user,
      }),
      onRehydrateStorage: () => (state) => {
        state?.setHasHydrated(true)
        state?.setLoading(false)
      },
    }
  )
)

export function useHydration() {
  const hasHydrated = useAuthStore((state) => state._hasHydrated)
  return hasHydrated
}

export async function refreshAccessToken(): Promise<string | null> {
  const { refreshToken } = useAuthStore.getState()
  
  if (!refreshToken) {
    return null
  }
  
  try {
    const response = await fetch(`${API_BASE}/api/auth/refresh`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ refresh_token: refreshToken }),
    })
    
    if (!response.ok) {
      useAuthStore.getState().logout()
      return null
    }
    
    const data = await response.json()
    useAuthStore.getState().login(
      data.access_token,
      data.refresh_token,
      data.user
    )
    
    return data.access_token
  } catch {
    useAuthStore.getState().logout()
    return null
  }
}

export function isTokenExpiringSoon(token: string): boolean {
  try {
    const payload = JSON.parse(atob(token.split('.')[1]))
    const exp = payload.exp * 1000
    const now = Date.now()
    const fiveMinutes = 5 * 60 * 1000
    return exp - now < fiveMinutes
  } catch {
    return true
  }
}

export async function getValidToken(): Promise<string | null> {
  const { accessToken } = useAuthStore.getState()

  if (!accessToken) {
    return null
  }

  if (isTokenExpiringSoon(accessToken)) {
    return await refreshAccessToken()
  }

  return accessToken
}

export async function fetchWithAuth(
  url: string,
  options: RequestInit = {}
): Promise<Response> {
  let accessToken = await getValidToken()
  
  const headers = new Headers(options.headers || {})
  
  if (accessToken) {
    headers.set('Authorization', `Bearer ${accessToken}`)
  }
  
  if (!headers.has('Content-Type') && options.body) {
    headers.set('Content-Type', 'application/json')
  }
  
  let response = await fetch(url, { ...options, headers })
  
  if (response.status === 401 && accessToken) {
    const newToken = await refreshAccessToken()
    
    if (newToken) {
      headers.set('Authorization', `Bearer ${newToken}`)
      response = await fetch(url, { ...options, headers })
    }
  }
  
  return response
}

export async function loginApi(
  username: string,
  password: string,
  rememberMe: boolean = false
): Promise<{ success: boolean; message: string; user?: User }> {
  try {
    const response = await fetch(`${API_BASE}/api/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        username,
        password,
        remember_me: rememberMe,
      }),
    })
    
    const data = await response.json()
    
    if (!response.ok) {
      return { success: false, message: data.detail || '登录失败' }
    }
    
    useAuthStore.getState().login(
      data.access_token,
      data.refresh_token,
      data.user
    )
    
    return { success: true, message: '登录成功', user: data.user }
  } catch (error) {
    return { success: false, message: '网络错误，请稍后重试' }
  }
}

export async function registerApi(
  username: string,
  email: string,
  password: string,
  name?: string,
  major?: string,
  gradeLevel?: string
): Promise<{ success: boolean; message: string; user?: User }> {
  try {
    const response = await fetch(`${API_BASE}/api/auth/register`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        username,
        email,
        password,
        name: name || '',
        major: major || '',
        grade_level: gradeLevel || '',
      }),
    })
    
    const data = await response.json()
    
    if (!response.ok) {
      return { success: false, message: data.detail || '注册失败' }
    }
    
    useAuthStore.getState().login(
      data.access_token,
      data.refresh_token,
      data.user
    )
    
    return { success: true, message: '注册成功', user: data.user }
  } catch {
    return { success: false, message: '网络错误，请稍后重试' }
  }
}

export async function logoutApi(): Promise<void> {
  const { accessToken } = useAuthStore.getState()
  
  if (accessToken) {
    try {
      await fetchWithAuth(`${API_BASE}/api/auth/logout`, {
        method: 'POST',
      })
    } catch {
    }
  }
  
  useAuthStore.getState().logout()
}

export async function checkUsernameApi(username: string): Promise<{ available: boolean; message: string }> {
  try {
    const response = await fetch(`${API_BASE}/api/auth/check-username/${encodeURIComponent(username)}`)
    return await response.json()
  } catch {
    return { available: false, message: '检查失败' }
  }
}

export async function checkEmailApi(email: string): Promise<{ available: boolean; message: string }> {
  try {
    const response = await fetch(`${API_BASE}/api/auth/check-email/${encodeURIComponent(email)}`)
    return await response.json()
  } catch {
    return { available: false, message: '检查失败' }
  }
}

export async function updateProfileApi(updates: {
  name?: string
  avatar?: string
  major?: string
  grade_level?: string
}): Promise<{ success: boolean; message: string; user?: User }> {
  try {
    const response = await fetchWithAuth(`${API_BASE}/api/auth/profile`, {
      method: 'PUT',
      body: JSON.stringify(updates),
    })
    
    const data = await response.json()
    
    if (!response.ok) {
      return { success: false, message: data.detail || '更新失败' }
    }
    
    useAuthStore.getState().updateUser(data.user)
    
    return { success: true, message: '更新成功', user: data.user }
  } catch {
    return { success: false, message: '网络错误，请稍后重试' }
  }
}

export async function changePasswordApi(
  oldPassword: string,
  newPassword: string
): Promise<{ success: boolean; message: string }> {
  try {
    const response = await fetchWithAuth(`${API_BASE}/api/auth/change-password`, {
      method: 'POST',
      body: JSON.stringify({
        old_password: oldPassword,
        new_password: newPassword,
      }),
    })
    
    const data = await response.json()
    
    if (!response.ok) {
      return { success: false, message: data.detail || '修改失败' }
    }
    
    return { success: true, message: '密码修改成功' }
  } catch {
    return { success: false, message: '网络错误，请稍后重试' }
  }
}

export async function requestPasswordResetApi(email: string): Promise<{ success: boolean; message: string }> {
  try {
    const response = await fetch(`${API_BASE}/api/auth/password-reset`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email }),
    })
    
    const data = await response.json()
    
    return { success: true, message: data.message }
  } catch {
    return { success: false, message: '网络错误，请稍后重试' }
  }
}

export async function confirmPasswordResetApi(
  token: string,
  newPassword: string
): Promise<{ success: boolean; message: string }> {
  try {
    const response = await fetch(`${API_BASE}/api/auth/password-reset/confirm`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        token,
        new_password: newPassword,
      }),
    })
    
    const data = await response.json()
    
    if (!response.ok) {
      return { success: false, message: data.detail || '重置失败' }
    }
    
    return { success: true, message: data.message }
  } catch {
    return { success: false, message: '网络错误，请稍后重试' }
  }
}
