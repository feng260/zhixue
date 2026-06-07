import type { Metadata } from 'next'
import { Noto_Serif_SC, Noto_Sans_SC } from 'next/font/google'
import { ErrorBoundary } from '@/components/ErrorBoundary'
import './globals.css'

const serif = Noto_Serif_SC({
  subsets: ['latin'],
  weight: ['600', '700', '900'],
  variable: '--font-serif',
  display: 'swap',
})

const sans = Noto_Sans_SC({
  subsets: ['latin'],
  weight: ['300', '400', '500', '600', '700'],
  variable: '--font-sans',
  display: 'swap',
})

export const metadata: Metadata = {
  title: '智学 — 高等教育智能学习系统',
  description:
    '基于多智能体架构的高等教育智能学习平台，提供个性化学习画像构建、智能资源生成、学习路径规划、AI辅导和学习评估',
}

export default function RootLayout({
  children,
}: {
  children: React.ReactNode
}) {
  return (
    <html lang="zh-CN" className={`${serif.variable} ${sans.variable}`}>
      <body><ErrorBoundary>{children}</ErrorBoundary></body>
    </html>
  )
}
