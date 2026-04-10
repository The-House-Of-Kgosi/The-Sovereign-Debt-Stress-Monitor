import { useEffect, useRef, useState } from "react"
import * as d3 from "d3"
import type { ContagionNetwork, NetworkNode } from "../../types"
import { TIER_COLOURS, C } from "../../lib/colours"

interface Props {
  data: ContagionNetwork
  onSelectCountry: (iso2: string) => void
  width?: number
  height?: number
}

export default function ContagionGraph({ data, onSelectCountry, width = 900, height = 520 }: Props) {
  const svgRef  = useRef<SVGSVGElement>(null)
  const [hoveredNode, setHoveredNode] = useState<NetworkNode | null>(null)

  useEffect(() => {
    if (!data.nodes.length) return
    const svg = d3.select(svgRef.current!)
    svg.selectAll("*").remove()

    const defs = svg.append("defs")

    // Arrow marker
    defs.append("marker")
      .attr("id", "arrow")
      .attr("viewBox", "0 -4 8 8")
      .attr("refX", 14).attr("refY", 0)
      .attr("markerWidth", 6).attr("markerHeight", 6)
      .attr("orient", "auto")
      .append("path")
      .attr("d", "M0,-4L8,0L0,4")
      .attr("fill", C.muted)

    const g    = svg.append("g")
    const zoom = d3.zoom<SVGSVGElement, unknown>()
      .scaleExtent([0.3, 4])
      .on("zoom", e => g.attr("transform", e.transform))
    svg.call(zoom)

    // D3 force simulation
    const simulation = d3.forceSimulation(data.nodes as any[])
      .force("link", d3.forceLink(data.edges as any[])
        .id((d: any) => d.id)
        .distance((d: any) => 80 + (1 - (d.weight || 0.5)) * 60)
        .strength(0.3))
      .force("charge", d3.forceManyBody().strength(-320))
      .force("center", d3.forceCenter(width / 2, height / 2))
      .force("collision", d3.forceCollide(22))

    // Edges
    const link = g.append("g").selectAll("line")
      .data(data.edges)
      .join("line")
      .attr("stroke", C.border)
      .attr("stroke-width", (d: any) => 0.5 + (d.weight || 0.3) * 2)
      .attr("stroke-opacity", 0.6)
      .attr("marker-end", "url(#arrow)")

    // Nodes
    const node = g.append("g").selectAll("g.node")
      .data(data.nodes)
      .join("g")
      .attr("class", "node")
      .style("cursor", "pointer")

    // Node circles
    node.append("circle")
      .attr("r", (d: any) => 7 + Math.min(d.stress_score / 14, 8))
      .attr("fill", (d: any) => {
        const t = TIER_COLOURS[d.stress_tier as keyof typeof TIER_COLOURS]
        return t?.hex ?? C.muted
      })
      .attr("fill-opacity", 0.8)
      .attr("stroke", (d: any) => {
        const t = TIER_COLOURS[d.stress_tier as keyof typeof TIER_COLOURS]
        return t?.hex ?? C.muted
      })
      .attr("stroke-width", 1.5)

    // IMF programme ring
    node.filter((d: any) => d.imf_programme !== "none")
      .append("circle")
      .attr("r", (d: any) => 10 + Math.min(d.stress_score / 14, 8))
      .attr("fill", "none")
      .attr("stroke", "#C9A84C")
      .attr("stroke-width", 1)
      .attr("stroke-dasharray", "3 2")

    // G20 badge
    node.filter((d: any) => d.is_g20)
      .append("circle")
      .attr("r", 3).attr("cy", (d: any) => -(8 + Math.min(d.stress_score / 14, 8)))
      .attr("fill", "#C9A84C")

    // Labels
    node.append("text")
      .attr("dy", (d: any) => 14 + Math.min(d.stress_score / 14, 8))
      .attr("text-anchor", "middle")
      .attr("fill", C.muted)
      .attr("font-size", 9)
      .text((d: any) => d.id)

    // Events
    node
      .on("mouseenter", (_, d: any) => {
        setHoveredNode(d)
        d3.select(_.currentTarget as Element).select("circle")
          .attr("fill-opacity", 1)
          .attr("stroke-width", 2.5)
      })
      .on("mouseleave", (_, d: any) => {
        setHoveredNode(null)
        d3.select(_.currentTarget as Element).select("circle")
          .attr("fill-opacity", 0.8)
          .attr("stroke-width", 1.5)
      })
      .on("click", (_, d: any) => onSelectCountry(d.id))

    // Drag behaviour
    const drag = d3.drag<SVGGElement, any>()
      .on("start", (event, d) => {
        if (!event.active) simulation.alphaTarget(0.3).restart()
        d.fx = d.x; d.fy = d.y
      })
      .on("drag", (event, d) => { d.fx = event.x; d.fy = event.y })
      .on("end", (event, d) => {
        if (!event.active) simulation.alphaTarget(0)
        d.fx = null; d.fy = null
      })
    node.call(drag as any)

    // Tick
    simulation.on("tick", () => {
      link
        .attr("x1", (d: any) => d.source.x)
        .attr("y1", (d: any) => d.source.y)
        .attr("x2", (d: any) => d.target.x)
        .attr("y2", (d: any) => d.target.y)
      node.attr("transform", (d: any) => `translate(${d.x},${d.y})`)
    })

    return () => { simulation.stop() }
  }, [data])

  return (
    <div className="relative">
      <svg ref={svgRef} width="100%" viewBox={`0 0 ${width} ${height}`}
        style={{ background: "#060d18", borderRadius: 8, cursor: "grab" }} />

      {/* Hovered node info */}
      {hoveredNode && (
        <div className="absolute top-3 right-3 p-3 rounded-lg"
          style={{ background: C.surface, border: `1px solid ${C.border}`, minWidth: 180, pointerEvents: "none" }}>
          <div style={{ fontWeight: 700, color: C.text, fontSize: 13 }}>{hoveredNode.label}</div>
          <div style={{ fontSize: 11, color: C.muted, marginTop: 2 }}>{hoveredNode.region}</div>
          <div className="flex items-center gap-2 mt-2">
            <span style={{ fontSize: 18, fontWeight: 700, color: TIER_COLOURS[hoveredNode.stress_tier].text }}>
              {hoveredNode.stress_score.toFixed(1)}
            </span>
            <span style={{
              fontSize: 10, padding: "1px 6px", borderRadius: 3, fontWeight: 700,
              background: TIER_COLOURS[hoveredNode.stress_tier].bg,
              color: TIER_COLOURS[hoveredNode.stress_tier].text,
              textTransform: "uppercase",
            }}>{hoveredNode.stress_tier}</span>
          </div>
          {hoveredNode.imf_programme !== "none" && (
            <div style={{ fontSize: 10, color: "#C9A84C", marginTop: 3 }}>
              IMF {hoveredNode.imf_programme}
            </div>
          )}
          {hoveredNode.is_g20 && (
            <div style={{ fontSize: 10, color: C.muted, marginTop: 2 }}>G20 member ●</div>
          )}
        </div>
      )}

      {/* Legend */}
      <div className="absolute bottom-3 left-3 flex gap-4" style={{ fontSize: 10, color: C.muted }}>
        <span>Node size = stress score</span>
        <span style={{ color: "#C9A84C" }}>Dashed ring = IMF programme</span>
        <span style={{ color: "#C9A84C" }}>● = G20 member</span>
      </div>
    </div>
  )
}
