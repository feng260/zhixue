import * as React from 'react'
import { cn } from '@/lib/utils'

interface BadgeProps extends React.HTMLAttributes<HTMLDivElement> {
  variant?: 'default' | 'primary' | 'accent' | 'success' | 'warning' | 'danger' | 'outline'
  size?: 'sm' | 'md'
}

const variantClasses: Record<NonNullable<BadgeProps['variant']>, string> = {
  default: 'bg-[rgb(var(--muted))] text-[rgb(var(--muted-foreground))]',
  primary: 'bg-primary-50 text-primary-700 dark:bg-primary-900/40 dark:text-primary-100',
  accent: 'bg-accent-50 text-accent-700 dark:bg-accent-900/40 dark:text-accent-100',
  success: 'bg-success-50 text-success-700 dark:bg-success-900/40 dark:text-success-100',
  warning: 'bg-warning-50 text-warning-700 dark:bg-warning-900/40 dark:text-warning-100',
  danger: 'bg-danger-50 text-danger-700 dark:bg-danger-900/40 dark:text-danger-100',
  outline: 'border border-[rgb(var(--border))] text-[rgb(var(--foreground))]',
}

const sizeClasses: Record<NonNullable<BadgeProps['size']>, string> = {
  sm: 'px-2 py-0.5 text-xs',
  md: 'px-2.5 py-1 text-xs',
}

function Badge({
  className,
  variant = 'default',
  size = 'md',
  ...props
}: BadgeProps) {
  return (
    <div
      className={cn(
        'inline-flex items-center gap-1 rounded-full font-medium transition-colors',
        variantClasses[variant],
        sizeClasses[size],
        className
      )}
      {...props}
    />
  )
}

export { Badge }