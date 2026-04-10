import { useEffect, useRef, useState } from "react"
import * as d3 from "d3"
import type { CountrySummary, StressTier } from "../../types"
import { TIER_COLOURS, C } from "../../lib/colours"

interface Props {
  countries: CountrySummary[]
  onSelect: (iso2: string) => void
  selectedIso2?: string
}

// Natural Earth projection TopoJSON — loaded from CDN
const WORLD_TOPO_URL = "https://cdn.jsdelivr.net/npm/world-atlas@2/countries-110m.json"

// ISO numeric → ISO 2 mapping for the 62 countries we track
const NUM_TO_ISO2: Record<number, string> = {
  840:"US", 826:"GB", 276:"DE", 250:"FR", 392:"JP", 380:"IT", 124:"CA",
  36:"AU",  410:"KR", 528:"NL", 752:"SE", 578:"NO", 756:"CH", 724:"ES",
  616:"PL", 554:"NZ", 156:"CN", 356:"IN", 76:"BR",  643:"RU", 484:"MX",
  710:"ZA", 682:"SA", 32:"AR", 360:"ID", 792:"TR",  818:"EG", 586:"PK",
  566:"NG", 404:"KE", 288:"GH", 231:"ET", 422:"LB", 144:"LK", 894:"ZM",
  788:"TN", 50:"BD",  170:"CO", 152:"CL", 604:"PE", 862:"VE", 218:"EC",
  68:"BO",  704:"VN", 764:"TH", 608:"PH", 458:"MY", 104:"MM", 504:"MA",
  400:"JO", 368:"IQ", 634:"QA", 784:"AE", 834:"TZ", 508:"MZ", 120:"CM",
  384:"CI", 686:"SN", 800:"UG", 804:"UA", 348:"HU", 642:"RO", 398:"KZ",
}

export default function WorldMap({ countries, onSelect, selectedIso2 }: Props) {
  const svgRef    = useRef<SVGSVGElement>(null)
  const [tooltip, setTooltip] = useState<{ x: number; y: number; country: CountrySummary } | null>(null)
  const countryMap = Object.fromEntries(countries.map(c => [c.iso2, c]))

  useEffect(() => {
    const svg = d3.select(svgRef.current!)
    svg.selectAll("*").remove()

    const W = svgRef.current!.clientWidth  || 900
    const H = svgRef.current!.clientHeight || 480

    const projection = d3.geoNaturalEarth1()
      .scale(W / 6.3)
      .translate([W / 2, H / 2])

    const path = d3.geoPath().projection(projection)

    const g = svg.append("g")

    // Zoom + pan
    const zoom = d3.zoom<SVGSVGElement, unknown>()
      .scaleExtent([0.8, 8])
      .on("zoom", e => g.attr("transform", e.transform))
    svg.call(zoom)

    // Graticule
    g.append("path")
      .datum(d3.geoGraticule()())
      .attr("d", path as any)
      .attr("fill", "none")
      .attr("stroke", "#182538")
      .attr("stroke-width", 0.3)

    // Sphere
    g.append("path")
      .datum({ type: "Sphere" } as any)
      .attr("d", path as any)
      .attr("fill", "#060d18")
      .attr("stroke", "#182538")
      .attr("stroke-width", 0.5)

    d3.json(WORLD_TOPO_URL).then((topo: any) => {
      const { feature } = require("topojson-client")
      const geojson = feature(topo, topo.objects.countries)

      g.selectAll("path.country")
        .data((geojson as any).features)
        .join("path")
        .attr("class", "country")
        .attr("d", path as any)
        .attr("fill", (d: any) => {
          const iso2    = NUM_TO_ISO2[+d.id]
          const country = iso2 ? countryMap[iso2] : undefined
          if (!country) return "#0e1a26"
          const tier = country.stress_tier as StressTier
          return TIER_COLOURS[tier]?.hex ?? "#0e1a26"
        })
        .attr("stroke", "#182538")
        .attr("stroke-width", 0.4)
        .attr("opacity", (d: any) => {
          const iso2 = NUM_TO_ISO2[+d.id]
          if (selectedIso2 && iso2 !== selectedIso2) return 0.5
          return 1
        })
        .style("cursor", (d: any) => NUM_TO_ISO2[+d.id] && countryMap[NUM_TO_ISO2[+d.id]] ? "pointer" : "default")
        .on("mouseenter", function(event, d: any) {
          const iso2    = NUM_TO_ISO2[+d.id]
          const country = iso2 ? countryMap[iso2] : undefined
          if (!country) return
          d3.select(this).attr("stroke", C.gold).attr("stroke-width", 1.2)
          const [mx, my] = d3.pointer(event, svgRef.current!)
          setTooltip({ x: mx, y: my, country })
        })
        .on("mousemove", function(event) {
          const [mx, my] = d3.pointer(event, svgRef.current!)
          setTooltip(prev => prev ? { ...prev, x: mx, y: my } : null)
        })
        .on("mouseleave", function(_, d: any) {
          d3.select(this).attr("stroke", "#182538").attr("stroke-width", 0.4)
          setTooltip(null)
        })
        .on("click", (_, d: any) => {
          const iso2 = NUM_TO_ISO2[+d.id]
          if (iso2 && countryMap[iso2]) onSelect(iso2)
        })

      // Highlight selected country
      if (selectedIso2) {
        g.selectAll<SVGPathElement, any>("path.country")
          .filter((d: any) => NUM_TO_ISO2[+d.id] === selectedIso2)
          .attr("stroke", C.gold)
          .attr("stroke-width", 1.5)
      }
    })

    return () => { svg.on(".zoom", null) }
  }, [countries, selectedIso2])

  return (
    <div className="relative w-full" style={{ height: 480 }}>
      <svg ref={svgRef} className="w-full h-full" style={{ background: C.bg }} />

      {/* Legend */}
      <div className="absolute bottom-3 left-3 flex gap-3">
        {(["stable","watch","elevated","stressed","critical"] as StressTier[]).map(tier => (
          <div key={tier} className="flex items-center gap-1.5">
            <div className="w-3 h-3 rounded-sm" style={{ background: TIER_COLOURS[tier].hex }} />
            <span style={{ fontSize: 10, color: C.muted, textTransform: "capitalize" }}>{tier}</span>
          </div>
        ))}
        <div className="flex items-center gap-1.5">
          <div className="w-3 h-3 rounded-sm" style={{ background: "#0e1a26" }} />
          <span style={{ fontSize: 10, color: C.muted }}>No data</span>
        </div>
      </div>

      {/* Tooltip */}
      {tooltip && (
        <div className="pointer-events-none absolute z-10 rounded-lg p-3"
          style={{
            left: tooltip.x + 14,
            top: tooltip.y - 60,
            background: C.surface,
            border: `1px solid ${C.border}`,
            minWidth: 180,
            boxShadow: "0 8px 32px rgba(0,0,0,0.5)",
          }}>
          <div style={{ fontWeight: 700, color: C.text, fontSize: 13 }}>{tooltip.country.name}</div>
          <div style={{ fontSize: 11, color: C.muted, marginTop: 2 }}>
            {tooltip.country.region} · {tooltip.country.income_group?.replace(/_/g," ")}
          </div>
          <div className="flex items-center gap-2 mt-2">
            <span style={{ fontSize: 20, fontWeight: 700, color: TIER_COLOURS[tooltip.country.stress_tier].text }}>
              {tooltip.country.composite_stress_score.toFixed(1)}
            </span>
            <span style={{
              fontSize: 10, fontWeight: 700, padding: "2px 7px", borderRadius: 4,
              background: TIER_COLOURS[tooltip.country.stress_tier].bg,
              color: TIER_COLOURS[tooltip.country.stress_tier].text,
              border: `1px solid ${TIER_COLOURS[tooltip.country.stress_tier].border}`,
              textTransform: "uppercase",
            }}>{tooltip.country.stress_tier}</span>
          </div>
          {tooltip.country.imf_programme_type !== "none" && (
            <div style={{ fontSize: 10, color: "#C9A84C", marginTop: 4 }}>
              IMF {tooltip.country.imf_programme_type} Programme
            </div>
          )}
          {tooltip.country.n_active_warnings > 0 && (
            <div style={{ fontSize: 10, color: "#e05252", marginTop: 2 }}>
              ⚠ {tooltip.country.n_active_warnings} active warning{tooltip.country.n_active_warnings > 1 ? "s" : ""}
            </div>
          )}
          <div style={{ fontSize: 10, color: C.muted, marginTop: 4 }}>Click for full profile →</div>
        </div>
      )}
    </div>
  )
}
