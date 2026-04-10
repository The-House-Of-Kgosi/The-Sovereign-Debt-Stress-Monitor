import { useQuery } from "@tanstack/react-query"
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer, Cell,
} from "recharts"
import { api } from "../lib/api"
import { TIER_COLOURS, C } from "../lib/colours"
import { TierBadge, MetCard, Card, Spinner, ScoreDisplay, IMFBadge } from "../components/ui/index"
import WorldMap from "../components/map/WorldMap"
import type { CountrySummary, StressTier } from "../types"

interface Props {
  onSelectCountry: (iso2: string) => void
}

const REGION_ORDER = ["Europe","Asia","Africa","Latin America","North America","Oceania"]

export default function DashboardPage({ onSelectCountry }: Props) {
  const { data: stats,     isLoading: statsLoading }    = useQuery({ queryKey: ["dashboard"],  queryFn: api.dashboard })
  const { data: countries, isLoading: countriesLoading }= useQuery({ queryKey: ["countries-map"], queryFn: () => api.countries({ limit: 200 }) })

  if (statsLoading || countriesLoading) return <Spinner />

  const tierData = stats?.tier_distribution?.map((t: any) => ({
    tier: t.tier, count: t.count, pct: t.pct,
    color: TIER_COLOURS[t.tier as StressTier]?.hex ?? C.muted,
  })) ?? []

  const regionData = [...(stats?.region_summary ?? [])]
    .sort((a: any, b: any) => b.avg_score - a.avg_score)

  return (
    <div>
      <div className="mb-6">
        <h1 className="text-xl font-bold" style={{ color: C.text }}>Global Sovereign Stress Overview</h1>
        <p className="text-sm mt-1" style={{ color: C.muted }}>
          {stats?.total_countries} sovereigns monitored · Reinhart-Rogoff thresholds ·
          Kaminsky-Reinhart early warning signals · IMF DSA framework
        </p>
      </div>

      {/* KPI strip */}
      <div className="grid grid-cols-4 gap-3 mb-5" style={{ gridTemplateColumns: "repeat(4,1fr)" }}>
        <MetCard label="Critical" value={stats?.critical_count}
          color={TIER_COLOURS.critical.text} sub="Score ≥ 75" />
        <MetCard label="Stressed" value={stats?.stressed_count}
          color={TIER_COLOURS.stressed.text} sub="Score 55–74" />
        <MetCard label="IMF Programmes" value={stats?.countries_with_imf_programme}
          color={C.gold} sub="Active arrangements" />
        <MetCard label="Active Warnings" value={stats?.total_active_warnings}
          color="#e05252" sub="K-R signals triggered" />
        <MetCard label="Elevated" value={stats?.elevated_count}
          color={TIER_COLOURS.elevated.text} sub="Score 38–54" />
        <MetCard label="Watch" value={stats?.watch_count}
          color={TIER_COLOURS.watch.text} sub="Score 20–37" />
        <MetCard label="Stable" value={stats?.stable_count}
          color={TIER_COLOURS.stable.text} sub="Score < 20" />
        <MetCard label="Avg Global Score" value={stats?.avg_global_score?.toFixed(1)}
          color={C.gold} sub="Composite stress index" />
      </div>

      {/* World map */}
      <Card title="Sovereign Stress Choropleth — Click any country for full profile" style={{ marginBottom: 20, padding: 16 }}>
        <WorldMap
          countries={countries ?? []}
          onSelect={onSelectCountry}
        />
      </Card>

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 16, marginBottom: 20 }}>

        {/* Tier bar chart */}
        <Card title="Tier Distribution">
          <ResponsiveContainer width="100%" height={180}>
            <BarChart data={tierData} margin={{ top: 4, right: 8, bottom: 0, left: -16 }}>
              <CartesianGrid stroke={C.border} strokeDasharray="4 4" vertical={false} />
              <XAxis dataKey="tier" tick={{ fill: C.muted, fontSize: 9 }} tickLine={false}
                axisLine={{ stroke: C.border }} />
              <YAxis tick={{ fill: C.muted, fontSize: 9 }} tickLine={false} axisLine={false} />
              <Tooltip
                contentStyle={{ background: C.surface, border: `1px solid ${C.border}`, borderRadius: 8 }}
                labelStyle={{ color: C.text }} itemStyle={{ color: C.muted }} />
              <Bar dataKey="count" radius={[4, 4, 0, 0]}>
                {tierData.map((entry: any) => (
                  <Cell key={entry.tier} fill={entry.color} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </Card>

        {/* Region summary */}
        <Card title="Average Score by Region">
          <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
            {regionData.slice(0, 7).map((r: any) => (
              <div key={r.region} style={{ display: "flex", alignItems: "center", gap: 10 }}>
                <div style={{ fontSize: 11, color: C.muted, width: 120, flexShrink: 0, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                  {r.region}
                </div>
                <div style={{ flex: 1, height: 7, background: C.border, borderRadius: 4, overflow: "hidden" }}>
                  <div style={{
                    width: `${r.avg_score}%`, height: "100%", borderRadius: 4,
                    background: r.avg_score >= 55 ? TIER_COLOURS.stressed.hex :
                                r.avg_score >= 38 ? TIER_COLOURS.elevated.hex :
                                r.avg_score >= 20 ? TIER_COLOURS.watch.hex : TIER_COLOURS.stable.hex,
                  }} />
                </div>
                <span style={{ fontSize: 11, color: C.text, fontWeight: 600, width: 30, textAlign: "right" }}>
                  {r.avg_score?.toFixed(1)}
                </span>
              </div>
            ))}
          </div>
        </Card>

        {/* IMF programme countries */}
        <Card title="IMF Programme Countries">
          <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
            {(countries ?? [])
              .filter((c: CountrySummary) => c.imf_programme_type && c.imf_programme_type !== "none")
              .sort((a: CountrySummary, b: CountrySummary) => b.composite_stress_score - a.composite_stress_score)
              .slice(0, 8)
              .map((c: CountrySummary) => (
              <div key={c.iso2} onClick={() => onSelectCountry(c.iso2)}
                style={{ display: "flex", alignItems: "center", gap: 8, padding: "4px 6px", borderRadius: 6, cursor: "pointer" }}
                onMouseEnter={e => (e.currentTarget as HTMLElement).style.background = "rgba(255,255,255,0.03)"}
                onMouseLeave={e => (e.currentTarget as HTMLElement).style.background = "none"}>
                <span style={{ fontFamily: "monospace", fontSize: 11, color: C.gold, width: 24 }}>{c.iso2}</span>
                <span style={{ flex: 1, fontSize: 12, color: C.text, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                  {c.name}
                </span>
                <IMFBadge programme={c.imf_programme_type} />
                <ScoreDisplay score={c.composite_stress_score} size="sm" />
              </div>
            ))}
          </div>
        </Card>
      </div>

      {/* Most stressed table */}
      <Card title="Most Stressed Sovereigns">
        <div style={{ overflowX: "auto" }}>
          <table style={{ width: "100%", borderCollapse: "collapse" }}>
            <thead>
              <tr>
                {["Country","Region","Income Group","Score","Tier","IMF","Warnings"].map(h => (
                  <th key={h} style={{
                    padding: "8px 12px", fontSize: 10, fontWeight: 600, letterSpacing: "0.06em",
                    color: C.muted, textTransform: "uppercase", textAlign: "left",
                    borderBottom: `1px solid ${C.border}`, whiteSpace: "nowrap",
                  }}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {(stats?.most_deteriorated ?? []).map((c: CountrySummary) => (
                <tr key={c.iso2} style={{ cursor: "pointer" }}
                  onClick={() => onSelectCountry(c.iso2)}
                  onMouseEnter={e => (e.currentTarget as HTMLElement).style.background = "rgba(255,255,255,0.02)"}
                  onMouseLeave={e => (e.currentTarget as HTMLElement).style.background = "none"}>
                  <td style={{ padding: "10px 12px", borderBottom: `1px solid rgba(24,37,56,0.7)` }}>
                    <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                      <span style={{ fontFamily: "monospace", color: C.gold, fontSize: 11 }}>{c.iso2}</span>
                      <span style={{ fontSize: 13, fontWeight: 500, color: C.text }}>{c.name}</span>
                    </div>
                  </td>
                  <td style={{ padding: "10px 12px", borderBottom: `1px solid rgba(24,37,56,0.7)`, fontSize: 12, color: C.muted }}>{c.region}</td>
                  <td style={{ padding: "10px 12px", borderBottom: `1px solid rgba(24,37,56,0.7)`, fontSize: 11, color: C.muted }}>
                    {c.income_group?.replace(/_/g, " ") ?? "—"}
                  </td>
                  <td style={{ padding: "10px 12px", borderBottom: `1px solid rgba(24,37,56,0.7)` }}>
                    <ScoreDisplay score={c.composite_stress_score} size="md" />
                  </td>
                  <td style={{ padding: "10px 12px", borderBottom: `1px solid rgba(24,37,56,0.7)` }}>
                    <TierBadge tier={c.stress_tier} />
                  </td>
                  <td style={{ padding: "10px 12px", borderBottom: `1px solid rgba(24,37,56,0.7)` }}>
                    <IMFBadge programme={c.imf_programme_type} />
                  </td>
                  <td style={{ padding: "10px 12px", borderBottom: `1px solid rgba(24,37,56,0.7)`, textAlign: "center" }}>
                    {c.n_active_warnings > 0
                      ? <span style={{ color: "#e05252", fontSize: 11, fontWeight: 700 }}>⚠ {c.n_active_warnings}</span>
                      : <span style={{ color: C.border }}>—</span>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  )
}
