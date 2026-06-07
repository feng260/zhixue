'use client'

import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { cn } from '@/lib/utils'

interface MarkdownRendererProps {
  content: string
  className?: string
  isStreaming?: boolean
}

function MarkdownRenderer({ content, className, isStreaming }: MarkdownRendererProps) {
  return (
    <div
      className={cn(
        'markdown-content text-sm leading-relaxed',
        isStreaming && 'streaming-cursor',
        className
      )}
    >
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          code({ className: codeClassName, children, ...props }) {
            const match = /language-(\w+)/.exec(codeClassName || '')
            const isInline = !match && !codeClassName
            const codeString = String(children).replace(/\n$/, '')
            
            if (!isInline) {
              return (
                <div className="relative my-3">
                  <div className="flex items-center justify-between px-4 py-1.5 bg-slate-800 dark:bg-slate-900 rounded-t-lg text-xs text-slate-400">
                    <span>{match ? match[1] : '代码'}</span>
                  </div>
                  <pre className="!mt-0 !rounded-t-none bg-slate-800 dark:bg-slate-900 p-4 overflow-x-auto">
                    <code className={codeClassName} {...props}>
                      {children}
                    </code>
                  </pre>
                </div>
              )
            }
            
            return (
              <code className="px-1.5 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-slate-800 dark:text-slate-200 text-xs font-mono" {...props}>
                {children}
              </code>
            )
          },
          pre({ children }) {
            return <>{children}</>
          },
          table({ children }) {
            return (
              <div className="overflow-x-auto my-3 rounded-lg border border-[rgb(var(--border))]">
                <table className="min-w-full">{children}</table>
              </div>
            )
          },
          thead({ children }) {
            return <thead className="bg-[rgb(var(--muted))]">{children}</thead>
          },
          th({ children }) {
            return <th className="px-4 py-2 text-left text-sm font-medium">{children}</th>
          },
          td({ children }) {
            return <td className="px-4 py-2 text-sm border-t border-[rgb(var(--border))]">{children}</td>
          },
          a({ href, children }) {
            return (
              <a
                href={href}
                target="_blank"
                rel="noopener noreferrer"
                className="text-[rgb(var(--primary))] hover:underline"
              >
                {children}
              </a>
            )
          },
          img({ src, alt }) {
            return (
              <img
                src={src}
                alt={alt}
                className="rounded-lg shadow-md max-w-full"
                loading="lazy"
              />
            )
          },
          ul({ children }) {
            return <ul className="list-disc list-inside my-2 space-y-1">{children}</ul>
          },
          ol({ children }) {
            return <ol className="list-decimal list-inside my-2 space-y-1">{children}</ol>
          },
          li({ children }) {
            return <li className="text-sm">{children}</li>
          },
          blockquote({ children }) {
            return (
              <blockquote className="border-l-4 border-[rgb(var(--primary))] pl-4 my-3 italic text-[rgb(var(--muted-foreground))]">
                {children}
              </blockquote>
            )
          },
          h1({ children }) {
            return <h1 className="text-xl font-bold my-3">{children}</h1>
          },
          h2({ children }) {
            return <h2 className="text-lg font-bold my-2">{children}</h2>
          },
          h3({ children }) {
            return <h3 className="text-base font-semibold my-2">{children}</h3>
          },
          p({ children }) {
            return <p className="my-2">{children}</p>
          },
        }}
      >
        {content}
      </ReactMarkdown>
    </div>
  )
}

export { MarkdownRenderer }
