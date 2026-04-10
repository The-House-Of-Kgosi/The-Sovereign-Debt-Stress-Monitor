import { useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { api } from "../lib/api"
import { TIER_COLOURS, C } from "../lib/colours"
import {
  TierBadge, ScoreDisplay, Spinner, Card, IMFBadge,
  SeverityBadge, DSAStatus, ScoreBar,
} from "../components/ui/index"
import IndicatorChart from "../components/charts/IndicatorChart"
import RadarScore from "../components/charts/RadarScore"
import type { IndicatorSeries, DSAThreshold } from "../types"

interface Props {
  iso2: string
  onBack: () => void
}

const INDICATOR_GROUPS = [
  {
    title: "Fiscal Sustainability",
    desc: "Reinhart-Rogoff debt overhang thresholds",
    codes: ["debt_gdp_pct","imf_debt_gdp","fiscal_balance_gdp","imf_fiscal_balance_gdp","interest_revenue_pct"],
  },
  {
    title: "External Vulnerability",
    desc: "Kaminsky-Reinhart early warning indicators",
    codes: ["reserves_months","imf_reserves_months","current_account_gdp","imf_current_account","external_debt_gdp","debt_service_exports"],
  },
  {
    title: "Growth & Employment",
    desc: "GDP trajectory and labour market",
    codes: ["gdp_growth","imf_gdp_growth","gdp_per_capita_usd","unemployment_rate","imf_unemployment"],
  },
  {
    title: "Monetary Stability",
    desc: "Inflation and credit dynamics",
    codes: ["inflation_cpi","imf_inflation","broad_money_growth","domestic_credit_gdp"],
  },
]

// Warn/stress thresholds for chart reference lines
const CHART_THRESHOLDS: Record<string, { warn?: number; stress?: number }> = {
  "debt_gdp_pct":         { warn: 55, stress: 75 },
  "imf_debt_gdp":         { warn: 55, stress: 75 },
  "fiscal_balance_gdp":   { warn: -3.5, stress: -6 },
  "reserves_months":      { warn: 3.5, stress: 2 },
  "current_account_gdp":  { warn: -5, stress: -9 },
  "inflation_cpi":        { warn: 7, stress: 15 },
  "imf_inflation":        { warn: 7, stress: 15 },
  "interest_revenue_pct": { warn: 15, stress: 35 },
}

export default function CountryProfilePage({ iso2, onBack }: Props) {
  const [activeTab, setActiveTab] = useState<"overview" | "indicators" | "dsa" | "warnings">("overview")
  const [indicatorGroup, setIndicatorGroup] = useState(0)

  const { data: country, isLoading: countryLoading } = useQuery({
    queryKey: ["country", iso2],
    queryFn: () => api.country(iso2),
  })
  const { data: indicators, isLoading: indLoading } = useQuery({
    queryKey: ["indicators", iso2],
    queryFn: () => api.countryIndicators(iso2, 2010, 2029),
    enabled: activeTab === "indicators",
  })
  const { data: dsa, isLoading: dsaLoading } = useQuery({
    queryKey: ["dsa", iso2],
    queryFn: () => api.dsa(iso2),
    enabled: activeTab === "dsa",
  })

  if (countryLoading) return <Spinner />
  if (!country) return <div style={{ color: C.muted, padding: 40 }}>Country not found.</div>

  const tier = country.stress_tier

  const seriesMap: Record<string, IndicatorSeries> = Object.fromEntries(
    (indicators?.series ?? []).map((s: IndicatorSeries) => [s.code, s])
  )

  return (
    <div>
      {/* Header */}
      <div style={{ display: "flex", gap: 14, alignItems: "flex-start", marginBottom: 24 }}>
        <button onClick={onBack} style={{
          background: "none", border: `1px solid ${C.border}`, borderRadius: 6,
          padding: "8px 14px", color: C.muted, fontSize: 13, cursor: "pointer",
        }}>← Back</button>

        <div style={{ flex: 1 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 4 }}>
            <span style={{ fontFamily: "monospace", fontSize: 14, color: C.gold }}>{country.iso2}</span>
            <h1 style={{ fontSize: 22, fontWeight: 700, color: C.text, margin: 0 }}>{country.name}</h1>
            {country.is_g20_member && <span style={{ fontSize: 10, color: C.muted, border: `1px solid ${C.border}`, borderRadius: 4, padding: "1px 6px" }}>G20</span>}
            {country.is_g7_member  && <span style={{ fontSize: 10, color: C.gold, border: "1px solid rgba(201,168,76,0.3)", borderRadius: 4, padding: "1px 6px" }}>G7</span>}
            {country.is_oecd_member&& <span style={{ fontSize: 10, color: C.muted, border: `1px solid ${C.border}`, borderRadius: 4, padding: "1px 6px" }}>OECD</span>}
          </div>
          <div style={{ fontSize: 13, color: C.muted }}>
            {country.region}
            {country.sub_region ? ` · ${country.sub_region}` : ""}
            {country.income_group ? ` · ${country.income_group.replace(/_/g," ")}` : ""}
          </div>
        </div>

        <div style={{ display: "flex", gap: 10, alignItems: "center" }}>
          <div style={{ textAlign: "right" }}>
            <ScoreDisplay score={country.composite_stress_score} size="lg" />
            <div style={{ marginTop: 4 }}><TierBadge tier={tier} /></div>
          </div>
          {(country.imf_programme_type && country.imf_programme_type !== "none") && (
            <IMFBadge programme={country.imf_programme_type} />
          )}
        </div>
      </div>

      {/* Tabs */}
      <div style={{ display: "flex", gap: 2, marginBottom: 20, borderBottom: `1px solid ${C.border}`, paddingBottom: 0 }}>
        {([
          ["overview",   "Overview"],
          ["indicators", "Indicators"],
          ["dsa",        "Debt Sustainability Analysis"],
          ["warnings",   "Early Warnings"],
        ] as const).map(([tab, label]) => (
          <button key={tab} onClick={() => setActiveTab(tab)} style={{
            background: "none", border: "none", cursor: "pointer",
            padding: "8px 18px", fontSize: 13,
            fontWeight: activeTab === tab ? 600 : 400,
            color: activeTab === tab ? C.text : C.muted,
            borderBottom: activeTab === tab ? `2px solid ${C.gold}` : "2px solid transparent",
            marginBottom: -1,
            transition: "all 0.15s",
          }}>{label}
          {tab === "warnings" && country.n_active_warnings > 0 &&
            <span style={{ marginLeft: 6, background: "#e05252", color: "#fff", fontSize: 9, borderRadius: 10, padding: "1px 5px" }}>
              {country.n_active_warnings}
            </span>}
          </button>
        ))}
      </div>

      {/* ── OVERVIEW TAB ─────────────────────────────────────────────────── */}
      {activeTab === "overview" && (
        <div style={{ display: "grid", gridTemplateColumns: "auto 1fr", gap: 16 }}>
          {/* Radar + profile info */}
          <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
            <Card title="Five-Dimension Risk Radar">
              <div style={{ display: "flex", justifyContent: "center" }}>
                <RadarScore scores={{
                  fiscal:   country.fiscal_score,
                  external: country.external_score,
                  growth:   country.growth_score,
                  monetary: country.monetary_score,
                  debt:     country.debt_score,
                }} size={240} />
              </div>
            </Card>

            <Card title="Country Profile">
              {[
                ["ISO codes",      `${country.iso2} / ${country.iso3}`],
                ["Region",         country.region],
                ["Income group",   country.income_group?.replace(/_/g," ")],
                ["WB lending",     country.wb_lending_cat],
                ["OECD risk class",country.oecd_risk_class !== null ? `${country.oecd_risk_class}/7` : "—"],
                ["Population",     country.population ? `${(country.population/1e6).toFixed(1)}M` : "—"],
                ["Last Article IV",country.last_article_iv?.slice(0,10) ?? "—"],
                ["Last updated",   country.last_updated?.slice(0,10) ?? "—"],
              ].map(([k, v]) => v && (
                <div key={String(k)} style={{ display: "flex", justifyContent: "space-between", padding: "5px 0", borderBottom: `1px solid rgba(24,37,56,0.5)` }}>
                  <span style={{ fontSize: 12, color: C.muted }}>{k}</span>
                  <span style={{ fontSize: 12, color: C.text }}>{v}</span>
                </div>
              ))}
            </Card>
          </div>

          {/* Dimension scores + structural risk */}
          <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
            <Card title="Dimension Scores (IMF DSA Framework)">
              <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
                {[
                  { label: "Fiscal Sustainability",  score: country.fiscal_score,   desc: "Debt/GDP · Fiscal balance · Interest burden (Reinhart-Rogoff)" },
                  { label: "External Vulnerability", score: country.external_score,  desc: "Reserves · Current account · External debt (Kaminsky-Reinhart)" },
                  { label: "Growth Trajectory",      score: country.growth_score,   desc: "Real GDP growth · Employment · Per capita income" },
                  { label: "Monetary Stability",     score: country.monetary_score, desc: "Inflation · Credit growth · Broad money" },
                  { label: "Debt Sustainability",    score: country.debt_score,     desc: "Debt affordability · Restructuring risk · Paris Club history" },
                ].map(d => {
                  const t = d.score >= 55 ? TIER_COLOURS.stressed.hex : d.score >= 38 ? TIER_COLOURS.elevated.hex : d.score >= 20 ? TIER_COLOURS.watch.hex : TIER_COLOURS.stable.hex
                  return (
                    <div key={d.label}>
                      <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 5 }}>
                        <div>
                          <div style={{ fontSize: 13, fontWeight: 600, color: C.text }}>{d.label}</div>
                          <div style={{ fontSize: 11, color: C.muted, marginTop: 1 }}>{d.desc}</div>
                        </div>
                        <span style={{ fontSize: 20, fontWeight: 700, color: t }}>{d.score.toFixed(1)}</span>
                      </div>
                      <ScoreBar score={d.score} color={t} />
                    </div>
                  )
                })}
              </div>
            </Card>

            <Card title="Structural Risk Factors">
              {[
                { label: "Debt restructuring since 2000", flag: country.has_restructured_since_2000,
                  detail: country.last_restructuring_year ? `Last: ${country.last_restructuring_year}` : undefined },
                { label: "Paris Club debtor", flag: country.paris_club_debtor },
                { label: "Active IMF programme", flag: country.imf_programme_type !== "none",
                  detail: country.imf_programme_type !== "none" ? country.imf_programme_type : undefined },
                { label: "G20 member", flag: country.is_g20_member },
                { label: "OECD member", flag: country.is_oecd_member },
              ].map(({ label, flag, detail }) => (
                <div key={label} style={{ display: "flex", alignItems: "center", gap: 10, padding: "7px 0", borderBottom: `1px solid rgba(24,37,56,0.5)` }}>
                  <div style={{ width: 8, height: 8, borderRadius: "50%", flexShrink: 0,
                    background: flag ? (label.includes("restructuring") || label.includes("Paris") ? "#e05252" : "#3aad6e") : C.border }} />
                  <span style={{ flex: 1, fontSize: 12, color: flag ? C.text : C.muted }}>{label}</span>
                  {detail && <span style={{ fontSize: 11, color: C.gold }}>{detail}</span>}
                </div>
              ))}
            </Card>
          </div>
        </div>
      )}

      {/* ── INDICATORS TAB ────────────────────────────────────────────────── */}
      {activeTab === "indicators" && (
        <div>
          {indLoading ? <Spinner /> : (
            <>
              {/* Group tabs */}
              <div style={{ display: "flex", gap: 6, marginBottom: 20 }}>
                {INDICATOR_GROUPS.map((g, i) => (
                  <button key={i} onClick={() => setIndicatorGroup(i)} style={{
                    padding: "7px 16px", borderRadius: 20, fontSize: 12, cursor: "pointer",
                    border: `1px solid ${indicatorGroup === i ? C.gold : C.border}`,
                    background: indicatorGroup === i ? "rgba(201,168,76,0.1)" : "none",
                    color: indicatorGroup === i ? C.gold : C.muted,
                  }}>{INDICATOR_GROUPS[i].title}</button>
                ))}
              </div>

              <div style={{ marginBottom: 8 }}>
                <div style={{ fontSize: 13, color: C.muted }}>{INDICATOR_GROUPS[indicatorGroup].desc}</div>
              </div>

              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 16 }}>
                {INDICATOR_GROUPS[indicatorGroup].codes
                  .map(code => seriesMap[code])
                  .filter(Boolean)
                  .map(series => {
                    const thresh = CHART_THRESHOLDS[series.code]
                    return (
                      <Card key={series.code} title={`${series.name} (${series.source})`}>
                        <div style={{ fontSize: 11, color: C.muted, marginBottom: 8 }}>Unit: {series.unit}</div>
                        <IndicatorChart
                          series={series}
                          warnThreshold={thresh?.warn}
                          stressThreshold={thresh?.stress}
                          height={180}
                        />
                      </Card>
                    )
                  })}
              </div>
            </>
          )}
        </div>
      )}

      {/* ── DSA TAB ───────────────────────────────────────────────────────── */}
      {activeTab === "dsa" && (
        <div>
          {dsaLoading ? <Spinner /> : dsa && (
            <>
              {/* Overall assessment banner */}
              <div style={{
                padding: "14px 20px", borderRadius: 10, marginBottom: 20,
                background: dsa.overall_assessment === "high_risk" ? "rgba(224,82,82,0.08)" :
                            dsa.overall_assessment === "moderate_risk" ? "rgba(212,147,58,0.08)" : "rgba(58,173,110,0.08)",
                border: `1px solid ${dsa.overall_assessment === "high_risk" ? "rgba(224,82,82,0.3)" :
                                      dsa.overall_assessment === "moderate_risk" ? "rgba(212,147,58,0.3)" : "rgba(58,173,110,0.3)"}`,
              }}>
                <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                  <span style={{ fontSize: 20 }}>
                    {dsa.overall_assessment === "high_risk" ? "🔴" : dsa.overall_assessment === "moderate_risk" ? "🟡" : "🟢"}
                  </span>
                  <div>
                    <div style={{ fontSize: 14, fontWeight: 700, color: C.text }}>
                      DSA Assessment: {dsa.overall_assessment.replace(/_/g," ").toUpperCase()}
                    </div>
                    <div style={{ fontSize: 12, color: C.muted, marginTop: 3 }}>{dsa.narrative}</div>
                  </div>
                </div>
              </div>

              {/* Threshold table */}
              <Card title="IMF DSA Threshold Assessment">
                <table style={{ width: "100%", borderCollapse: "collapse" }}>
                  <thead>
                    <tr>
                      {["Indicator","Current Value","Warn Threshold","Stress Threshold","Score","Status"].map(h => (
                        <th key={h} style={{ padding: "8px 12px", fontSize: 10, fontWeight: 600, color: C.muted,
                          textTransform: "uppercase", textAlign: "left", borderBottom: `1px solid ${C.border}` }}>
                          {h}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {(dsa.thresholds as DSAThreshold[]).map(t => (
                      <tr key={t.indicator}
                        style={{ background: t.status === "stress" ? "rgba(224,82,82,0.04)" : t.status === "warn" ? "rgba(212,147,58,0.04)" : "none" }}>
                        <td style={{ padding: "10px 12px", borderBottom: "1px solid rgba(24,37,56,0.7)" }}>
                          <div style={{ fontSize: 13, color: C.text }}>{t.label}</div>
                          <div style={{ fontSize: 10, color: C.muted, marginTop: 1 }}>{t.unit}</div>
                        </td>
                        <td style={{ padding: "10px 12px", borderBottom: "1px solid rgba(24,37,56,0.7)", fontFamily: "monospace",
                          fontSize: 13, color: C.text, fontWeight: 600 }}>
                          {t.current_value != null ? t.current_value.toFixed(2) : "—"}
                        </td>
                        <td style={{ padding: "10px 12px", borderBottom: "1px solid rgba(24,37,56,0.7)", fontFamily: "monospace",
                          fontSize: 12, color: "#d4933a" }}>
                          {t.warn_threshold.toFixed(1)}
                        </td>
                        <td style={{ padding: "10px 12px", borderBottom: "1px solid rgba(24,37,56,0.7)", fontFamily: "monospace",
                          fontSize: 12, color: "#e05252" }}>
                          {t.stress_threshold.toFixed(1)}
                        </td>
                        <td style={{ padding: "10px 12px", borderBottom: "1px solid rgba(24,37,56,0.7)" }}>
                          <ScoreDisplay score={t.score} size="sm" />
                        </td>
                        <td style={{ padding: "10px 12px", borderBottom: "1px solid rgba(24,37,56,0.7)" }}>
                          <DSAStatus status={t.status} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </Card>

              <div style={{ marginTop: 14, padding: "12px 16px", borderRadius: 8,
                background: C.surface, border: `1px solid ${C.border}`, fontSize: 11, color: C.muted, lineHeight: 1.7 }}>
                <strong style={{ color: C.text }}>Methodology:</strong> Thresholds are income-group-specific per the IMF Debt Sustainability Framework
                (MAC DSA for market-access countries; LIC DSA for low-income countries). Warn thresholds follow
                Reinhart &amp; Rogoff (2010) debt overhang evidence and Kaminsky &amp; Reinhart (1999) external vulnerability signals.
                IMF forecasts from the World Economic Outlook database are included where available.
              </div>
            </>
          )}
        </div>
      )}

      {/* ── EARLY WARNINGS TAB ───────────────────────────────────────────── */}
      {activeTab === "warnings" && (
        <div>
          {country.early_warnings.length === 0 ? (
            <div style={{ padding: 40, textAlign: "center", color: C.muted }}>
              No active early warnings for {country.name}
            </div>
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
              {country.early_warnings.map(w => (
                <div key={w.id} style={{
                  background: w.severity === "high" ? "rgba(224,82,82,0.05)" : "rgba(212,147,58,0.04)",
                  border: `1px solid ${w.severity === "high" ? "rgba(224,82,82,0.2)" : "rgba(212,147,58,0.2)"}`,
                  borderRadius: 10, padding: "14px 18px",
                }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: 6 }}>
                    <div>
                      <div style={{ fontSize: 14, fontWeight: 600, color: C.text }}>{w.signal_label}</div>
                      <div style={{ fontSize: 12, color: C.muted, marginTop: 3 }}>{w.description}</div>
                    </div>
                    <SeverityBadge severity={w.severity} />
                  </div>
                  {w.current_value != null && (
                    <div style={{ display: "flex", gap: 20, marginTop: 8, fontSize: 12 }}>
                      <span style={{ color: C.muted }}>Current: <strong style={{ color: C.text }}>{w.current_value.toFixed(2)}</strong></span>
                      {w.threshold_value != null && (
                        <span style={{ color: C.muted }}>Threshold: <strong style={{ color: "#d4933a" }}>{w.threshold_value.toFixed(2)}</strong></span>
                      )}
                    </div>
                  )}
                  <div style={{ fontSize: 10, color: C.muted, marginTop: 6 }}>
                    {w.triggered_at?.slice(0, 10)} · Signal code: {w.signal_type}
                  </div>
                </div>
              ))}
            </div>
          )}
          <div style={{ marginTop: 16, fontSize: 11, color: C.muted, lineHeight: 1.7 }}>
            Early warning signals follow the Kaminsky &amp; Reinhart (1999) signal approach.
            Signals are triggered when indicators cross income-group-specific thresholds or
            show rapid deterioration exceeding defined year-on-year change rates.
          </div>
        </div>
      )}
    </div>
  )
}
