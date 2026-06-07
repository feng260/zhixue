'use client'

import { useState, useRef, useCallback } from 'react'
import { Camera, Upload, X, Loader2, Check } from 'lucide-react'
import { Avatar, AvatarFallback, AvatarImage } from '@/components/ui/avatar'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'
import { uploadAvatar } from '@/lib/api'

interface AvatarUploadProps {
  currentAvatar?: string
  name: string
  onAvatarChange?: (avatarUrl: string) => void
  className?: string
  size?: 'sm' | 'md' | 'lg'
}

const sizeClasses = {
  sm: 'w-12 h-12',
  md: 'w-20 h-20',
  lg: 'w-28 h-28',
}

const iconSizes = {
  sm: 'w-4 h-4',
  md: 'w-5 h-5',
  lg: 'w-6 h-6',
}

export default function AvatarUpload({
  currentAvatar,
  name,
  onAvatarChange,
  className,
  size = 'md',
}: AvatarUploadProps) {
  const [isUploading, setIsUploading] = useState(false)
  const [preview, setPreview] = useState<string | null>(null)
  const [isDragOver, setIsDragOver] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [success, setSuccess] = useState(false)
  const fileInputRef = useRef<HTMLInputElement>(null)

  const avatarChar = name?.charAt(0)?.toUpperCase() || '?'

  const handleFileSelect = useCallback((file: File) => {
    setError(null)
    setSuccess(false)

    if (!file.type.startsWith('image/')) {
      setError('请选择图片文件')
      return
    }

    if (file.size > 2 * 1024 * 1024) {
      setError('图片大小不能超过2MB')
      return
    }

    const reader = new FileReader()
    reader.onload = (e) => {
      const dataUrl = e.target?.result as string
      setPreview(dataUrl)
    }
    reader.readAsDataURL(file)
  }, [])

  const handleInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (file) {
      handleFileSelect(file)
    }
  }

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault()
    setIsDragOver(true)
  }

  const handleDragLeave = (e: React.DragEvent) => {
    e.preventDefault()
    setIsDragOver(false)
  }

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault()
    setIsDragOver(false)
    const file = e.dataTransfer.files?.[0]
    if (file) {
      handleFileSelect(file)
    }
  }

  const handleUpload = async () => {
    if (!preview) return

    setIsUploading(true)
    setError(null)

    try {
      const [header, base64] = preview.split(',', 2)
      let contentType = 'image/png'
      if (header.includes('jpeg') || header.includes('jpg')) {
        contentType = 'image/jpeg'
      } else if (header.includes('gif')) {
        contentType = 'image/gif'
      } else if (header.includes('webp')) {
        contentType = 'image/webp'
      }

      const result = await uploadAvatar(base64, contentType)
      
      if (result.success) {
        setSuccess(true)
        onAvatarChange?.(result.avatar)
        setTimeout(() => {
          setPreview(null)
          setSuccess(false)
        }, 1500)
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : '上传失败')
    } finally {
      setIsUploading(false)
    }
  }

  const handleCancel = () => {
    setPreview(null)
    setError(null)
    setSuccess(false)
  }

  const displayAvatar = preview || currentAvatar

  return (
    <div className={cn('flex flex-col items-center gap-3', className)}>
      <div
        className={cn(
          'relative group cursor-pointer rounded-full transition-all',
          sizeClasses[size],
          isDragOver && 'ring-2 ring-primary-500 ring-offset-2'
        )}
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
        onClick={() => !preview && fileInputRef.current?.click()}
      >
        <Avatar className={cn(sizeClasses[size], 'transition-opacity', isUploading && 'opacity-50')}>
          {displayAvatar && <AvatarImage src={displayAvatar} alt={name} />}
          <AvatarFallback className="bg-primary-500 text-white text-lg font-medium">
            {avatarChar}
          </AvatarFallback>
        </Avatar>

        {!preview && !isUploading && (
          <div className="absolute inset-0 flex items-center justify-center rounded-full bg-black/40 opacity-0 group-hover:opacity-100 transition-opacity">
            <Camera className={cn('text-white', iconSizes[size])} />
          </div>
        )}

        {isUploading && (
          <div className="absolute inset-0 flex items-center justify-center rounded-full bg-black/40">
            <Loader2 className={cn('text-white animate-spin', iconSizes[size])} />
          </div>
        )}

        {success && (
          <div className="absolute inset-0 flex items-center justify-center rounded-full bg-green-500/80">
            <Check className={cn('text-white', iconSizes[size])} />
          </div>
        )}
      </div>

      <input
        ref={fileInputRef}
        type="file"
        accept="image/png,image/jpeg,image/gif,image/webp"
        className="hidden"
        onChange={handleInputChange}
      />

      {preview && !isUploading && !success && (
        <div className="flex items-center gap-2">
          <Button size="sm" onClick={handleUpload} className="gap-1.5">
            <Upload className="w-3.5 h-3.5" />
            上传
          </Button>
          <Button size="sm" variant="outline" onClick={handleCancel} className="gap-1.5">
            <X className="w-3.5 h-3.5" />
            取消
          </Button>
        </div>
      )}

      {!preview && (
        <p className="text-xs text-[rgb(var(--muted-foreground))]">
          点击或拖拽图片上传
        </p>
      )}

      {error && (
        <p className="text-xs text-red-500">{error}</p>
      )}
    </div>
  )
}
