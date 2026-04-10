import { useState, useEffect } from "react"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { useAuthStore } from "./stores/authStore"
import { api } from "./lib/api"
import { C } from "./lib/colours"
import LoginPage         from "./pages/LoginPage"
import DashboardPage     from "./pages/DashboardPage"
import CountryListPage   from "./pages/CountryListPage"
import CountryProfilePage from "./pages/CountryProfilePage"
import ContagionPage     from "./pages/ContagionPage"
import EarlyWarningPage  from "./pages/EarlyWarningPage"
import DataPage          from "./pages/DataPage"

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 5 * 60 * 1000,  // 5 min
      retry: 2,
    },
  },
})

type Page = "dashboard" | "countries" | "contagion" | "warnings" | "data"

function Nav({ page, setPage, logout, user }: {
  page: Page
  setPage: (p: Page) => void
  logout: () => void
  user: any
}) {
  const NAV: { key: Page; label: string }[] = [
    { key: "dashboard",  label: "Dashboard"       },
    { key: "countries",  label: "Country Risk"    },
    { key: "contagion",  label: "Contagion Network"},
    { key: "warnings",   label: "Early Warnings"  },
    { key: "data",       label: "Data Pipeline"   },
  ]

  return (
    <nav style={{
      background: C.surface, borderBottom: `1px solid ${C.border}`,
      padding: "0 28px", display: "flex", alignItems: "center", height: 56, gap: 4,
      position: "sticky", top: 0, zIndex: 100,
    }}>
      <div style={{ fontSize: 15, fontWeight: 700, color: C.gold, letterSpacing: "-0.02em", marginRight: 20, flexShrink: 0 }}>
        Sovereign Stress
      </div>

      {NAV.map(({ key, label }) => (
        <button key={key} onClick={() => setPage(key)} style={{
          background: "none", border: "none", padding: "0 14px", height: 56,
          cursor: "pointer", fontSize: 13,
          fontWeight: page === key ? 600 : 400,
          color: page === key ? C.text : C.muted,
          borderBottom: page === key ? `2px solid ${C.gold}` : "2px solid transparent",
          flexShrink: 0,
        }}>{label}</button>
      ))}

      <div style={{ marginLeft: "auto", display: "flex", alignItems: "center", gap: 12 }}>
        <span style={{ fontSize: 12, color: C.muted }}>{user?.full_name}</span>
        <span style={{
          fontSize: 10, padding: "2px 8px", borderRadius: 12,
          background: "rgba(201,168,76,0.1)", color: C.gold, border: "1px solid rgba(201,168,76,0.2)",
        }}>{user?.role}</span>
        <button onClick={logout} style={{
          padding: "6px 14px", borderRadius: 6, fontSize: 12, cursor: "pointer",
          background: "none", border: `1px solid ${C.border}`, color: C.muted,
        }}>Sign out</button>
      </div>
    </nav>
  )
}

function AppShell() {
  const { user, accessToken, setAuth, logout } = useAuthStore()
  const [page,     setPage]     = useState<Page>("dashboard")
  const [selectedCountry, setSelectedCountry] = useState<string | null>(null)
  const [hydrated, setHydrated] = useState(false)

  // Hydrate user from token on load
  useEffect(() => {
    if (accessToken && !user) {
      api.me()
        .then(u => { if (u) setAuth(u, accessToken, localStorage.getItem("refresh_token") || "") })
        .catch(() => logout())
        .finally(() => setHydrated(true))
    } else {
      setHydrated(true)
    }
  }, [])

  if (!hydrated) return (
    <div style={{ minHeight: "100vh", background: C.bg, display: "flex", alignItems: "center", justifyContent: "center" }}>
      <div style={{ width: 28, height: 28, border: `2px solid ${C.border}`, borderTopColor: C.gold,
        borderRadius: "50%", animation: "spin 0.7s linear infinite" }} />
      <style>{`@keyframes spin{to{transform:rotate(360deg)}}`}</style>
    </div>
  )

  if (!user || !accessToken) return <LoginPage />

  function selectCountry(iso2: string) {
    setSelectedCountry(iso2)
    setPage("countries")
  }

  function clearCountry() {
    setSelectedCountry(null)
  }

  return (
    <div style={{ minHeight: "100vh", background: C.bg, color: C.text, fontFamily: "-apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif", fontSize: 14 }}>
      <Nav page={page} setPage={(p) => { setPage(p); clearCountry() }} logout={logout} user={user} />

      <main style={{ maxWidth: 1440, margin: "0 auto", padding: "28px 28px" }}>
        {page === "countries" && selectedCountry ? (
          <CountryProfilePage iso2={selectedCountry} onBack={clearCountry} />
        ) : page === "dashboard" ? (
          <DashboardPage onSelectCountry={selectCountry} />
        ) : page === "countries" ? (
          <CountryListPage onSelectCountry={selectCountry} />
        ) : page === "contagion" ? (
          <ContagionPage onSelectCountry={selectCountry} />
        ) : page === "warnings" ? (
          <EarlyWarningPage onSelectCountry={selectCountry} />
        ) : (
          <DataPage />
        )}
      </main>
    </div>
  )
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AppShell />
    </QueryClientProvider>
  )
}
