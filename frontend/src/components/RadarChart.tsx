'use client'

interface RadarChartProps {
  labels: string[]
  data: number[]
  size?: number
  radius?: number
  showGlow?: boolean
}

export default function RadarChart({ labels, data, size = 500, radius = 140, showGlow = false }: RadarChartProps) {
  const center = size / 2
  const levels = 5

  const getPoint = (i: number, value: number) => {
    const angle = (Math.PI * 2 * i) / labels.length - Math.PI / 2
    const r = (value / 100) * radius
    return {
      x: center + r * Math.cos(angle),
      y: center + r * Math.sin(angle),
    }
  }

  const polygonPoints = data
    .map((v, i) => {
      const p = getPoint(i, v)
      return `${p.x},${p.y}`
    })
    .join(' ')

  return (
    <svg viewBox={`0 0 ${size} ${size}`} className="w-full max-w-[500px]">
      <defs>
        <linearGradient id="radarFillGrad" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor="#818cf8" stopOpacity="0.25" />
          <stop offset="100%" stopColor="#a78bfa" stopOpacity="0.12" />
        </linearGradient>
        <linearGradient id="radarStrokeGrad" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor="#6366f1" />
          <stop offset="100%" stopColor="#8b5cf6" />
        </linearGradient>
        <filter id="radarGlow">
          <feGaussianBlur stdDeviation="2" result="blur" />
          <feMerge>
            <feMergeNode in="blur" />
            <feMergeNode in="SourceGraphic" />
          </feMerge>
        </filter>
      </defs>

      {Array.from({ length: levels }, (_, l) => {
        const r = ((l + 1) / levels) * radius
        const pts = data
          .map((_, i) => {
            const angle = (Math.PI * 2 * i) / labels.length - Math.PI / 2
            return `${center + r * Math.cos(angle)},${center + r * Math.sin(angle)}`
          })
          .join(' ')
        return (
          <polygon
            key={l}
            points={pts}
            fill="none"
            stroke="#c4b5fd"
            strokeWidth="0.5"
            opacity={0.5}
          />
        )
      })}

      {labels.map((_, i) => {
        const angle = (Math.PI * 2 * i) / labels.length - Math.PI / 2
        return (
          <line
            key={i}
            x1={center}
            y1={center}
            x2={center + radius * Math.cos(angle)}
            y2={center + radius * Math.sin(angle)}
            stroke="#c4b5fd"
            strokeWidth="0.5"
            opacity={0.35}
          />
        )
      })}

      <polygon
        points={polygonPoints}
        fill="url(#radarFillGrad)"
        stroke="url(#radarStrokeGrad)"
        strokeWidth="2"
        filter={showGlow ? "url(#radarGlow)" : undefined}
      />

      {data.map((v, i) => {
        const p = getPoint(i, v)
        return (
          <circle
            key={i}
            cx={p.x}
            cy={p.y}
            r="4"
            fill="#6366f1"
            stroke="white"
            strokeWidth="2"
            style={{ filter: 'drop-shadow(0 1px 2px rgba(99,102,241,0.3))' }}
          />
        )
      })}

      {labels.map((label, i) => {
        const angle = (Math.PI * 2 * i) / labels.length - Math.PI / 2
        const labelR = radius + 60
        const x = center + labelR * Math.cos(angle)
        const y = center + labelR * Math.sin(angle)
        return (
          <text
            key={i}
            x={x}
            y={y}
            textAnchor="middle"
            dominantBaseline="middle"
            className="text-[11px] font-medium"
            fill="#6b7280"
          >
            {label}
          </text>
        )
      })}
    </svg>
  )
}
