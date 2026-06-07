'use client'

import { useState, useCallback, useMemo, memo, useEffect } from 'react'
import ReactFlow, {
  Node,
  Edge,
  Background,
  Controls,
  MiniMap,
  useNodesState,
  useEdgesState,
  Handle,
  Position,
  MarkerType,
  NodeProps,
  BackgroundVariant,
} from 'reactflow'
import 'reactflow/dist/style.css'
import { Card, CardContent } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Progress } from '@/components/ui/progress'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'
import { API_BASE } from '@/lib/constants'
import { getAuthToken, getStudentId } from '@/lib/api'
import {
  getKnowledgeGraph,
  getKnowledgeGaps,
  buildKnowledgeGraph,
  KGNode,
  KGEdge,
  KGGapsData,
  KGGapPath,
} from '@/lib/api'

type MasteryStatus = 'mastered' | 'learning' | 'not_started'

const MASTERY_CONFIG: Record<MasteryStatus, { color: string; bg: string; border: string; label: string; glow: string }> = {
  mastered:    { color: '#15803d', bg: '#dcfce7', border: '#86efac', label: '已掌握', glow: 'rgba(34,197,94,0.3)' },
  learning:    { color: '#ca8a04', bg: '#fef9c3', border: '#fde047', label: '学习中', glow: 'rgba(234,179,8,0.3)' },
  not_started: { color: '#dc2626', bg: '#fee2e2', border: '#fca5a5', label: '未掌握', glow: 'rgba(239,68,68,0.3)' },
}

const RELATION_COLORS: Record<string, string> = {
  prerequisite: '#6366f1',
  contains: '#8b5cf6',
  contrasts: '#f97316',
  similar_to: '#06b6d4',
  enables: '#22c55e',
  applies: '#3b82f6',
}

const RELATION_LABELS: Record<string, string> = {
  prerequisite: '前置依赖',
  contains: '包含',
  contrasts: '对比',
  similar_to: '相似',
  enables: '使能',
  applies: '应用',
}

const NODE_TYPE_COLORS: Record<string, { bg: string; border: string; color: string }> = {
  concept:     { bg: '#eff6ff', border: '#93c5fd', color: '#1d4ed8' },
  principle:   { bg: '#f0fdf4', border: '#86efac', color: '#15803d' },
  process:     { bg: '#fefce8', border: '#fde047', color: '#a16207' },
  technology:  { bg: '#faf5ff', border: '#d8b4fe', color: '#7e22ce' },
  application: { bg: '#fff7ed', border: '#fdba74', color: '#c2410c' },
}

interface KGNodeDetail {
  node_id: string
  title: string
  description: string
  node_type: string
  mastery_status: MasteryStatus
  course_name: string
  related_nodes: Array<{ node_id: string; title: string; relation: string }>
}

function KGConceptNode({ data }: NodeProps) {
  const mastery = (data.mastery_status as MasteryStatus) || 'not_started'
  const mCfg = MASTERY_CONFIG[mastery]
  const tCfg = NODE_TYPE_COLORS[data.node_type as string] || NODE_TYPE_COLORS.concept
  const isSelected = data.isSelected as boolean
  const isOnGapPath = data.isOnGapPath as boolean

  return (
    <div
      onClick={data.onClick as () => void}
      className={cn(
        'px-3 py-2 rounded-lg border shadow-sm cursor-pointer transition-all duration-200 hover:shadow-md select-none',
        isSelected && 'ring-2 ring-offset-1 ring-[rgb(var(--primary))]',
        isOnGapPath && 'ring-2 ring-offset-1 ring-red-400',
      )}
      style={{
        background: mCfg.bg,
        borderColor: isSelected ? 'rgb(var(--primary))' : isOnGapPath ? '#f87171' : mCfg.border,
        minWidth: 80,
        boxShadow: isSelected
          ? `0 0 0 3px rgba(var(--primary),0.15), 0 2px 8px ${mCfg.glow}`
          : isOnGapPath
            ? `0 0 0 3px rgba(248,113,113,0.2), 0 2px 8px ${mCfg.glow}`
            : `0 1px 6px ${mCfg.glow}`,
      }}
    >
      <Handle type="target" position={Position.Top} style={{ background: mCfg.border, width: 6, height: 6, top: -3 }} />
      <Handle type="source" position={Position.Bottom} style={{ background: mCfg.border, width: 6, height: 6, bottom: -3 }} />
      <div className="text-xs font-medium text-center" style={{ color: mCfg.color }}>
        {data.label as string}
      </div>
      <div className="mt-1 flex items-center justify-center gap-1">
        <div
          className="w-2 h-2 rounded-full"
          style={{ background: mCfg.color }}
        />
        <span className="text-[10px]" style={{ color: mCfg.color }}>
          {mCfg.label}
        </span>
      </div>
    </div>
  )
}

const nodeTypes = {
  kgConcept: KGConceptNode,
}

function buildKGGraphData(
  nodes: KGNode[],
  edges: KGEdge[],
  masteryMap: Record<string, MasteryStatus>,
  gapPathNodeIds: Set<string>,
  selectedNodeId: string | null,
  onNodeClick: (detail: KGNodeDetail) => void,
) {
  const rfNodes: Node[] = []
  const rfEdges: Edge[] = []

  if (nodes.length === 0) return { nodes: rfNodes, edges: rfEdges }

  const nodeIdToIdx: Record<string, number> = {}
  const adjacency: Record<string, string[]> = {}

  nodes.forEach((n, i) => {
    nodeIdToIdx[n.node_id] = i
    adjacency[n.node_id] = []
  })

  edges.forEach(e => {
    const src = e.source_node_id
    const tgt = e.target_node_id
    if (src in adjacency) adjacency[src].push(tgt)
    if (tgt in adjacency) adjacency[tgt].push(src)
  })

  const positions = computeLayout(nodes, edges, nodeIdToIdx)

  const nodeRelations: Record<string, Array<{ node_id: string; title: string; relation: string }>> = {}
  nodes.forEach(n => { nodeRelations[n.node_id] = [] })
  edges.forEach(e => {
    const src = e.source_node_id
    const tgt = e.target_node_id
    const rel = e.relation_type
    if (nodeRelations[src]) {
      nodeRelations[src].push({ node_id: tgt, title: e.target_title, relation: rel })
    }
    if (nodeRelations[tgt]) {
      nodeRelations[tgt].push({ node_id: src, title: e.source_title, relation: rel })
    }
  })

  nodes.forEach((n) => {
    const pos = positions[n.node_id] || { x: 0, y: 0 }
    const mastery = masteryMap[n.node_id] || 'not_started'
    const isOnGapPath = gapPathNodeIds.has(n.node_id)

    rfNodes.push({
      id: n.node_id,
      type: 'kgConcept',
      position: pos,
      data: {
        label: n.title,
        node_type: n.node_type,
        mastery_status: mastery,
        isOnGapPath,
        isSelected: selectedNodeId === n.node_id,
        onClick: () => onNodeClick({
          node_id: n.node_id,
          title: n.title,
          description: n.description,
          node_type: n.node_type,
          mastery_status: mastery,
          course_name: n.course_name,
          related_nodes: nodeRelations[n.node_id] || [],
        }),
      },
      draggable: true,
    })
  })

  edges.forEach((e, i) => {
    const relColor = RELATION_COLORS[e.relation_type] || '#94a3b8'
    const isGapEdge = gapPathNodeIds.has(e.source_node_id) && gapPathNodeIds.has(e.target_node_id)

    rfEdges.push({
      id: `e-${e.id}`,
      source: e.source_node_id,
      target: e.target_node_id,
      type: 'smoothstep',
      animated: isGapEdge,
      label: RELATION_LABELS[e.relation_type] || e.relation_type,
      style: {
        stroke: isGapEdge ? '#ef4444' : relColor,
        strokeWidth: isGapEdge ? 2.5 : 1.5,
        strokeOpacity: isGapEdge ? 0.9 : 0.5,
      },
      labelStyle: {
        fill: isGapEdge ? '#ef4444' : relColor,
        fontSize: 10,
        fontWeight: isGapEdge ? 600 : 400,
      },
      labelBgStyle: {
        fill: '#fff',
        fillOpacity: 0.8,
      },
      markerEnd: {
        type: MarkerType.ArrowClosed,
        color: isGapEdge ? '#ef4444' : relColor,
        width: 12,
        height: 12,
      },
    })
  })

  return { nodes: rfNodes, edges: rfEdges }
}

function computeLayout(
  nodes: KGNode[],
  edges: KGEdge[],
  nodeIdToIdx: Record<string, number>,
): Record<string, { x: number; y: number }> {
  const positions: Record<string, { x: number; y: number }> = {}
  const n = nodes.length

  if (n <= 12) {
    const radius = Math.max(200, n * 25)
    nodes.forEach((node, i) => {
      const angle = (2 * Math.PI * i) / n - Math.PI / 2
      positions[node.node_id] = {
        x: radius * Math.cos(angle),
        y: radius * Math.sin(angle),
      }
    })
    return positions
  }

  const inDegree: Record<string, number> = {}
  nodes.forEach(n => { inDegree[n.node_id] = 0 })
  edges.forEach(e => {
    if (e.target_node_id in inDegree) {
      inDegree[e.target_node_id]++
    }
  })

  const levels: string[][] = []
  const assigned = new Set<string>()

  const roots = nodes
    .filter(n => inDegree[n.node_id] === 0)
    .map(n => n.node_id)

  if (roots.length === 0 && nodes.length > 0) {
    roots.push(nodes[0].node_id)
  }

  let currentLevel = roots
  while (currentLevel.length > 0) {
    levels.push(currentLevel)
    currentLevel.forEach(id => assigned.add(id))

    const nextLevel: string[] = []
    currentLevel.forEach(srcId => {
      edges.forEach(e => {
        if (e.source_node_id === srcId && !assigned.has(e.target_node_id)) {
          nextLevel.push(e.target_node_id)
        }
      })
    })

    const unique = Array.from(new Set(nextLevel))
    currentLevel = unique
  }

  const unassigned = nodes.filter(n => !assigned.has(n.node_id)).map(n => n.node_id)
  if (unassigned.length > 0) {
    levels.push(unassigned)
  }

  const H_GAP = 180
  const V_GAP = 120

  levels.forEach((level, li) => {
    const totalWidth = (level.length - 1) * H_GAP
    level.forEach((nodeId, ni) => {
      positions[nodeId] = {
        x: ni * H_GAP - totalWidth / 2,
        y: li * V_GAP,
      }
    })
  })

  return positions
}

export default function KnowledgeGraphView() {
  const [kgNodes, setKgNodes] = useState<KGNode[]>([])
  const [kgEdges, setKgEdges] = useState<KGEdge[]>([])
  const [masteryMap, setMasteryMap] = useState<Record<string, MasteryStatus>>({})
  const [gapPaths, setGapPaths] = useState<KGGapPath[]>([])
  const [isLoading, setIsLoading] = useState(true)
  const [isBuilding, setIsBuilding] = useState(false)
  const [selectedCourse, setSelectedCourse] = useState<string>('')
  const [courses, setCourses] = useState<string[]>([])
  const [selectedNode, setSelectedNode] = useState<KGNodeDetail | null>(null)
  const [showGaps, setShowGaps] = useState(false)

  useEffect(() => {
    const fetchCourses = async () => {
      setIsLoading(true)
      try {
        const token = getAuthToken() || ''
        const res = await fetch(`${API_BASE}/api/knowledge/courses`, {
          headers: { Authorization: `Bearer ${token}` },
        })
        const data = await res.json()
        const courseList: Array<{ course_name: string; entry_count: number }> = data.courses || []
        const names = courseList.map(c => c.course_name)
        setCourses(names)
        if (names.length > 0 && !selectedCourse) {
          setSelectedCourse(names[0])
        }
      } catch (err) {
        console.error('加载课程列表失败:', err)
      } finally {
        setIsLoading(false)
      }
    }
    fetchCourses()
  }, [])

  useEffect(() => {
    if (!selectedCourse) return

    const loadKGData = async () => {
      setIsLoading(true)
      try {
        const graphData = await getKnowledgeGraph(selectedCourse)
        setKgNodes(graphData.nodes || [])
        setKgEdges(graphData.edges || [])

        if (graphData.nodes && graphData.nodes.length > 0) {
          try {
            const gapsData = await getKnowledgeGaps(selectedCourse)
            const mMap: Record<string, MasteryStatus> = {}
            gapsData.gaps.forEach(g => {
              mMap[g.node_id] = g.mastery_status as MasteryStatus
            })
            graphData.nodes.forEach(n => {
              if (!(n.node_id in mMap)) {
                mMap[n.node_id] = 'mastered'
              }
            })
            setMasteryMap(mMap)
            setGapPaths(gapsData.gap_paths || [])
          } catch {
            const mMap: Record<string, MasteryStatus> = {}
            graphData.nodes.forEach(n => {
              mMap[n.node_id] = 'not_started'
            })
            setMasteryMap(mMap)
            setGapPaths([])
          }
        } else {
          setMasteryMap({})
          setGapPaths([])
        }
      } catch (err) {
        console.error('加载知识图谱失败:', err)
        setKgNodes([])
        setKgEdges([])
      } finally {
        setIsLoading(false)
      }
    }

    loadKGData()
  }, [selectedCourse])

  const handleNodeClick = useCallback((detail: KGNodeDetail) => {
    setSelectedNode(prev => prev?.node_id === detail.node_id ? null : detail)
  }, [])

  const handleBuildGraph = useCallback(async () => {
    if (!selectedCourse || isBuilding) return
    setIsBuilding(true)
    try {
      try {
        await buildKnowledgeGraph(selectedCourse)
      } catch (buildErr) {
        console.warn('构建请求异常，尝试获取已有图谱:', buildErr)
      }

      const graphData = await getKnowledgeGraph(selectedCourse)
      setKgNodes(graphData.nodes || [])
      setKgEdges(graphData.edges || [])

      if ((graphData.nodes || []).length > 0) {
        try {
          const gapsData = await getKnowledgeGaps(selectedCourse)
          const mMap: Record<string, MasteryStatus> = {}
          gapsData.gaps.forEach(g => {
            mMap[g.node_id] = g.mastery_status as MasteryStatus
          })
          graphData.nodes.forEach(n => {
            if (!(n.node_id in mMap)) {
              mMap[n.node_id] = 'mastered'
            }
          })
          setMasteryMap(mMap)
          setGapPaths(gapsData.gap_paths || [])
        } catch {
          const mMap: Record<string, MasteryStatus> = {}
          graphData.nodes.forEach(n => {
            mMap[n.node_id] = 'not_started'
          })
          setMasteryMap(mMap)
          setGapPaths([])
        }
      }
    } catch (err) {
      console.error('构建知识图谱失败:', err)
    } finally {
      setIsBuilding(false)
    }
  }, [selectedCourse, isBuilding])

  const gapPathNodeIds = useMemo(() => {
    if (!showGaps) return new Set<string>()
    const ids = new Set<string>()
    gapPaths.forEach(gp => {
      gp.path.forEach(nid => ids.add(nid))
    })
    return ids
  }, [showGaps, gapPaths])

  const graphResult = useMemo(() => {
    if (!selectedCourse || kgNodes.length === 0) return { nodes: [], edges: [] }
    return buildKGGraphData(
      kgNodes,
      kgEdges,
      masteryMap,
      gapPathNodeIds,
      selectedNode?.node_id ?? null,
      handleNodeClick,
    )
  }, [selectedCourse, kgNodes, kgEdges, masteryMap, gapPathNodeIds, selectedNode?.node_id, handleNodeClick])

  const initialNodes = graphResult.nodes
  const initialEdges = graphResult.edges

  const [nodes, setNodes, onNodesChange] = useNodesState(initialNodes)
  const [edges, setEdges, onEdgesChange] = useEdgesState(initialEdges)

  useEffect(() => {
    setNodes(initialNodes)
    setEdges(initialEdges)
  }, [initialNodes, initialEdges, setNodes, setEdges])

  const masteredCount = Object.values(masteryMap).filter(s => s === 'mastered').length
  const learningCount = Object.values(masteryMap).filter(s => s === 'learning').length
  const notStartedCount = Object.values(masteryMap).filter(s => s === 'not_started').length
  const totalNodes = kgNodes.length

  return (
    <div className="flex h-full">
      <div className="flex-1 flex flex-col overflow-hidden">
        <div className="px-6 py-4 border-b border-[rgb(var(--border))]">
          <h2 className="text-xl font-bold font-serif text-[rgb(var(--foreground))]">知识图谱</h2>
          <p className="text-sm text-[rgb(var(--muted-foreground))] mt-1">
            可视化课程知识体系，探索知识点之间的关联与依赖
          </p>

          <div className="flex items-center gap-3 mt-4 flex-wrap">
            <span className="text-sm text-[rgb(var(--muted-foreground))]">选择课程：</span>
            <div className="flex gap-1.5">
              {courses.map(c => (
                <button
                  key={c}
                  onClick={() => { setSelectedCourse(c); setSelectedNode(null) }}
                  className={cn(
                    'px-3 py-1.5 rounded-lg text-sm font-medium transition-all duration-200',
                    selectedCourse === c
                      ? 'bg-[rgb(var(--primary))] text-white shadow-md'
                      : 'bg-[rgb(var(--muted))] text-[rgb(var(--muted-foreground))] hover:bg-[rgb(var(--primary))]/10',
                  )}
                >
                  {c}
                </button>
              ))}
            </div>

            <div className="flex items-center gap-3 ml-4">
              {(Object.entries(MASTERY_CONFIG) as [MasteryStatus, typeof MASTERY_CONFIG[MasteryStatus]][]).map(
                ([key, cfg]) => (
                  <div key={key} className="flex items-center gap-1.5">
                    <div className="w-3 h-3 rounded-full border" style={{ background: cfg.bg, borderColor: cfg.border }} />
                    <span className="text-xs text-[rgb(var(--muted-foreground))]">{cfg.label}</span>
                  </div>
                ),
              )}
            </div>

            <Button
              variant="outline"
              size="sm"
              onClick={handleBuildGraph}
              disabled={isBuilding || !selectedCourse}
              className="ml-2"
            >
              {isBuilding ? '构建中...' : '构建图谱'}
            </Button>

            {gapPaths.length > 0 && (
              <Button
                variant={showGaps ? 'primary' : 'outline'}
                size="sm"
                onClick={() => setShowGaps(!showGaps)}
                className="ml-1"
              >
                {showGaps ? '隐藏缺口' : `显示缺口 (${gapPaths.length})`}
              </Button>
            )}
          </div>

          {totalNodes > 0 && (
            <div className="flex items-center gap-4 mt-3 text-xs text-[rgb(var(--muted-foreground))]">
              <span>总节点: {totalNodes}</span>
              <span style={{ color: MASTERY_CONFIG.mastered.color }}>已掌握: {masteredCount}</span>
              <span style={{ color: MASTERY_CONFIG.learning.color }}>学习中: {learningCount}</span>
              <span style={{ color: MASTERY_CONFIG.not_started.color }}>未掌握: {notStartedCount}</span>
              {gapPaths.length > 0 && <span className="text-red-500">知识缺口路径: {gapPaths.length}</span>}
            </div>
          )}
        </div>

        <div className="flex-1">
          {isLoading ? (
            <div className="flex items-center justify-center h-full">
              <div className="text-center">
                <div className="w-8 h-8 border-2 border-[rgb(var(--primary))] border-t-transparent rounded-full animate-spin mx-auto mb-3" />
                <p className="text-sm text-[rgb(var(--muted-foreground))]">正在加载知识图谱...</p>
              </div>
            </div>
          ) : courses.length === 0 ? (
            <div className="flex items-center justify-center h-full">
              <p className="text-sm text-[rgb(var(--muted-foreground))]">暂无知识库数据，请先导入知识库</p>
            </div>
          ) : kgNodes.length === 0 ? (
            <div className="flex items-center justify-center h-full">
              <div className="text-center">
                <p className="text-sm text-[rgb(var(--muted-foreground))] mb-3">
                  当前课程尚未构建知识图谱
                </p>
                <Button
                  variant="primary"
                  onClick={handleBuildGraph}
                  disabled={isBuilding}
                >
                  {isBuilding ? '构建中...' : '构建知识图谱'}
                </Button>
              </div>
            </div>
          ) : (
          <ReactFlow
            nodes={nodes}
            edges={edges}
            onNodesChange={onNodesChange}
            onEdgesChange={onEdgesChange}
            nodeTypes={nodeTypes}
            fitView
            fitViewOptions={{ padding: 0.25 }}
            minZoom={0.2}
            maxZoom={3}
            attributionPosition="bottom-left"
            proOptions={{ hideAttribution: true }}
            defaultEdgeOptions={{ type: 'smoothstep' }}
            connectionLineStyle={{ stroke: '#8b5cf6', strokeWidth: 2 }}
            snapToGrid
            snapGrid={[16, 16]}
          >
            <Background variant={BackgroundVariant.Dots} gap={20} size={1} color="rgb(var(--border))" />
            <Controls
              showInteractive={false}
              position="bottom-left"
              style={{ bottom: 16, left: 16 }}
            />
            <MiniMap
              nodeColor={(n) => {
                const mastery = n.data?.mastery_status as MasteryStatus | undefined
                if (mastery === 'mastered') return '#86efac'
                if (mastery === 'learning') return '#fde047'
                if (mastery === 'not_started') return '#fca5a5'
                return '#c4b5fd'
              }}
              maskColor="rgba(0,0,0,0.15)"
              position="bottom-right"
              style={{ bottom: 16, right: 16 }}
            />
          </ReactFlow>
          )}
        </div>
      </div>

      {selectedNode && (
        <div className="w-[340px] border-l border-[rgb(var(--border))] flex flex-col overflow-hidden bg-[rgb(var(--card))]">
          <div className="px-4 py-3 border-b border-[rgb(var(--border))] flex items-center justify-between">
            <h3 className="text-sm font-medium font-serif text-[rgb(var(--foreground))]">知识点详情</h3>
            <button
              onClick={() => setSelectedNode(null)}
              className="text-[rgb(var(--muted-foreground))] hover:text-[rgb(var(--foreground))] text-lg leading-none transition-colors"
            >
              ×
            </button>
          </div>

          <div className="flex-1 overflow-y-auto p-4 space-y-5">
            <div>
              <h4 className="text-base font-bold font-serif text-[rgb(var(--foreground))]">
                {selectedNode.title}
              </h4>
              <p className="text-xs text-[rgb(var(--muted-foreground))] mt-1">
                {selectedNode.course_name} · {NODE_TYPE_COLORS[selectedNode.node_type] ? selectedNode.node_type : '概念'}
              </p>
            </div>

            <div className="flex items-center gap-2">
              <span className="text-xs text-[rgb(var(--muted-foreground))]">掌握状态</span>
              <span
                className="px-2 py-0.5 rounded-full text-xs font-medium border"
                style={{
                  background: MASTERY_CONFIG[selectedNode.mastery_status].bg,
                  borderColor: MASTERY_CONFIG[selectedNode.mastery_status].border,
                  color: MASTERY_CONFIG[selectedNode.mastery_status].color,
                }}
              >
                {MASTERY_CONFIG[selectedNode.mastery_status].label}
              </span>
            </div>

            {selectedNode.description && (
              <Card>
                <CardContent>
                  <p className="text-sm text-[rgb(var(--foreground))] leading-relaxed">
                    {selectedNode.description}
                  </p>
                </CardContent>
              </Card>
            )}

            {selectedNode.related_nodes.length > 0 && (
              <div>
                <span className="text-sm font-medium text-[rgb(var(--foreground))] block mb-2">
                  关联知识点
                </span>
                <div className="space-y-1.5">
                  {selectedNode.related_nodes.map((rel, i) => (
                    <div key={i} className="flex items-center gap-2">
                      <Badge
                        variant="outline"
                        size="sm"
                        style={{
                          borderColor: RELATION_COLORS[rel.relation] || '#94a3b8',
                          color: RELATION_COLORS[rel.relation] || '#64748b',
                        }}
                      >
                        {RELATION_LABELS[rel.relation] || rel.relation}
                      </Badge>
                      <span className="text-xs text-[rgb(var(--foreground))]">{rel.title}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {showGaps && gapPathNodeIds.has(selectedNode.node_id) && (
              <div className="p-3 rounded-lg bg-red-50 border border-red-200">
                <p className="text-xs font-medium text-red-700">
                  此节点位于知识缺口路径上
                </p>
                {gapPaths
                  .filter(gp => gp.path.includes(selectedNode.node_id))
                  .slice(0, 3)
                  .map((gp, i) => (
                    <p key={i} className="text-xs text-red-600 mt-1">
                      → 目标: {gp.target_title} (距离: {gp.gap_length})
                    </p>
                  ))}
              </div>
            )}

            <Button variant="primary" className="w-full" onClick={() => {
              const question = `请帮我学习${selectedNode.title}，详细讲解这个知识点${selectedNode.description ? '：' + selectedNode.description : ''}`
              window.dispatchEvent(new CustomEvent('navigate', { detail: 'tutoring' }))
              setTimeout(() => {
                window.dispatchEvent(new CustomEvent('tutoring-ask', { detail: { question } }))
              }, 300)
            }}>
              开始学习
            </Button>
          </div>
        </div>
      )}
    </div>
  )
}
