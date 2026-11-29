/**
 * DemoPage — NusantaraExport.AI (dengan Subscription Gating)
 * Setiap fitur di-wrap dengan ProtectedFeature sesuai tier yang dibutuhkan.
 * Chatbot tab menggunakan token tracking dari SubscriptionContext.
 */
import { useEffect, useRef, useState } from 'react'
import { Bot, ScanLine, Mic, FileText, Camera, TrendingUp, Tag, ClipboardCheck, Bell, Handshake, CalendarDays, AlertOctagon, Zap, Crown, Star } from 'lucide-react'
import VoiceDemoSection from '../components/VoiceDemoSection'
import DocumentGenerator from '../components/DocumentGenerator'
import MarketAnalysisCard from '../components/MarketAnalysisCard'
import PackagingChecker from '../components/PackagingChecker'
import HSCodeOptimizer from '../components/HSCodeOptimizer'
import ExportSimulator from '../components/ExportSimulator'
import RegulatoryAlerts from '../components/RegulatoryAlerts'
import NegoCoach from '../components/NegoCoach'
import SmartExportCalendar from '../components/SmartExportCalendar'
import PostExportSolver from '../components/PostExportSolver'
import ExportAgentPanel from '../components/ExportAgentPanel'
import PhotoAnalyzer from '../components/PhotoAnalyzer'
import ProtectedFeature from '../components/ProtectedFeature'
import ExportJourneyStepper from '../components/ExportJourneyStepper'
import { useSubscription } from '../context/SubscriptionContext'
import { useAuth } from '../context/AuthContext'
import { getMyJourneys } from '../services/api'
import { Link, useSearchParams } from 'react-router-dom'
import NextStepBanner from '../components/NextStepBanner'
import PageLoader from '../components/PageLoader'

// ── Definisi Tab dengan featureKey ────────────────────────────────────────────
const TABS = [
  { key: 'agent',     label: 'Export Agent',   icon: <Bot size={18} />,          desc: 'Rencana ekspor otomatis',   featureKey: 'agent',     isNew: true },
  { key: 'photo',     label: 'Foto Produk',    icon: <ScanLine size={18} />,     desc: 'HS Code & konsep kemasan',  featureKey: 'photo',     isNew: true },
  { key: 'assistant', label: 'Konsultasi AI',  icon: <Mic size={18} />,          desc: 'Tanya regulasi & biaya',    featureKey: 'chatbot' },
  { key: 'market',    label: 'Peluang Pasar',  icon: <TrendingUp size={18} />,   desc: 'Analisis data COMTRADE',    featureKey: 'market' },
  { key: 'docs',      label: 'Buat Dokumen',   icon: <FileText size={18} />,     desc: '9 dokumen ekspor',          featureKey: 'docs' },
  { key: 'packaging', label: 'Audit Kemasan',  icon: <Camera size={18} />,       desc: 'Cek kepatuhan label',       featureKey: 'packaging' },
  { key: 'hscode',    label: 'HS Code & FTA',  icon: <Tag size={18} />,          desc: 'Klasifikasi & tarif',       featureKey: 'hscode' },
  { key: 'simulator', label: 'Simulasi Ekspor',icon: <ClipboardCheck size={18} />,desc: 'Kesiapan & rute ekspor',   featureKey: 'simulator' },
  { key: 'nego',      label: 'Nego Coach',     icon: <Handshake size={18} />,    desc: 'Analisis tawaran buyer',    featureKey: 'nego',      isNew: true },
  { key: 'calendar',  label: 'Kalender Ekspor',icon: <CalendarDays size={18} />, desc: 'Jadwal panen & demand',     featureKey: 'calendar',  isNew: true },
  { key: 'postexport',label: 'Problem Solver', icon: <AlertOctagon size={18} />, desc: 'Masalah pasca ekspor',      featureKey: 'postexport',isNew: true },
  { key: 'alerts',    label: 'Notifikasi',     icon: <Bell size={18} />,         desc: 'Perubahan regulasi',        featureKey: 'alerts' },
]

// ── Aturan "selesai" tiap langkah (menentukan kapan langkah berikutnya terbuka) ─
// Langkah dengan data nyata memakai status Export Journey (server/app/services/journey_service.py);
// langkah lain dianggap selesai setelah dibuka sekali (disimpan per user di localStorage).
// Akses fitur per tier TETAP ditentukan canAccess(featureKey) — aturan ini hanya mengurutkan.
const STEP_DONE_RULE = {
  agent: { journeyKey: 'kesiapan',      statuses: ['berjalan', 'selesai'] }, // Export Agent sudah dijalankan
  photo: { journeyKey: 'kemasan_label', statuses: ['berjalan', 'selesai'] }, // Foto produk sudah dianalisis
  docs:  { journeyKey: 'dokumen',       statuses: ['selesai'] },             // minimal 1 dokumen dibuat
}
const VISITED_KEY = 'ne_demo_visited'
function loadVisited(key) {
  try {
    const parsed = JSON.parse(localStorage.getItem(key))
    return Array.isArray(parsed) ? parsed : []
  } catch {
    return []
  }
}

// ── Tier badge config ─────────────────────────────────────────────────────────
const TIER_BADGE = {
  starter: { icon: <Zap size={10} />,   label: 'Starter', bg: 'bg-blue-500' },
  pro:     { icon: <Star size={10} />,  label: 'Pro',     bg: 'bg-violet-500' },
  premium: { icon: <Crown size={10} />, label: 'Premium', bg: 'bg-amber-500' },
}

// ── Token Usage Meter ─────────────────────────────────────────────────────────
function TokenMeter({ tokensUsed, tokenQuota, tier }) {
  if (tier === 'premium' || tokenQuota === Infinity) return null
  const pct = Math.min(100, (tokensUsed / tokenQuota) * 100)
  const remaining = tokenQuota - tokensUsed

  return (
    <div className="flex items-center gap-3 px-4 py-2 bg-white border border-slate-200 rounded-2xl shadow-sm">
      <div className="flex-1 min-w-[120px]">
        <div className="flex justify-between items-center mb-1">
          <span className="text-[10px] font-black text-secondary/40 uppercase tracking-widest">Token Hari Ini</span>
          <span className="text-[10px] font-black text-secondary">{tokensUsed.toLocaleString('id-ID')}/{tokenQuota.toLocaleString('id-ID')}</span>
        </div>
        <div className="h-1.5 bg-slate-100 rounded-full overflow-hidden">
          <div
            className={`h-full rounded-full transition-all duration-500 ${pct > 80 ? 'bg-red-500' : pct > 50 ? 'bg-amber-400' : 'bg-green-500'}`}
            style={{ width: `${pct}%` }}
          />
        </div>
      </div>
      <Link to="/langganan" className="text-[10px] font-black text-accent hover:underline whitespace-nowrap">
        {remaining <= 0 ? 'Upgrade →' : `${remaining.toLocaleString('id-ID')} sisa`}
      </Link>
    </div>
  )
}

// ── Main Component ────────────────────────────────────────────────────────────
export default function DemoPage() {
  const [searchParams] = useSearchParams()
  const [activeTab, setActiveTab] = useState(() => TABS.some((t) => t.key === searchParams.get('tab')) ? searchParams.get('tab') : 'agent')
  const { tier, canAccess, tokensUsed, tokenQuota } = useSubscription()
  const { user } = useAuth()
  // Hanya penjual yang punya Export Journey; selain itu urutan tidak dikunci.
  const gated = !!user && user.role !== 'buyer'

  // Progres Export Journey: steps === null berarti belum ada perjalanan / gagal dimuat.
  // nba = next_best_action dari /mine yang sama, jadi banner tidak perlu memanggil /next-action lagi.
  const [journey, setJourney] = useState({ ready: false, steps: null, nba: null })
  const refreshJourney = useRef(null)
  useEffect(() => {
    if (!gated) return
    let alive = true
    let inFlight = false // satu request /mine pada satu waktu
    let again = false    // ada permintaan baru saat request berjalan -> ulang sekali setelah selesai
    let lastAt = 0
    const run = () => {
      if (inFlight) { again = true; return }
      inFlight = true
      lastAt = Date.now()
      getMyJourneys()
        .then((r) => {
          const j = r.data?.[0]
          if (alive) setJourney({ ready: true, steps: j?.steps ?? null, nba: j?.next_best_action ?? null })
        })
        // gagal sesaat: pertahankan progres terakhir, jangan mengunci ulang semua langkah
        .catch(() => alive && setJourney((prev) => (prev.ready ? prev : { ready: true, steps: null, nba: null })))
        .finally(() => { inFlight = false; if (alive && again) { again = false; run() } })
    }
    refreshJourney.current = run
    run()
    // Tidak ada polling interval; saat kembali ke tab browser, muat ulang hanya bila data sudah > 15 dtk
    const onFocus = () => { if (Date.now() - lastAt > 15000) run() }
    window.addEventListener('focus', onFocus)
    return () => { alive = false; refreshJourney.current = null; window.removeEventListener('focus', onFocus) }
  }, [gated])
  // Muat ulang progres hanya saat pindah tab (bukan saat mount pertama, sudah dimuat di atas)
  const prevTab = useRef(activeTab)
  useEffect(() => {
    if (prevTab.current === activeTab) return
    prevTab.current = activeTab
    refreshJourney.current?.()
  }, [activeTab])

  // Langkah tanpa data Journey: selesai setelah dibuka (per user)
  const storageKey = `${VISITED_KEY}_${user?.id ? String(user.id).slice(0, 16) : 'guest'}`
  const [visitedState, setVisitedState] = useState(() => ({ key: storageKey, items: loadVisited(storageKey) }))
  const visited = visitedState.key === storageKey ? visitedState.items : loadVisited(storageKey)
  useEffect(() => {
    localStorage.setItem(visitedState.key, JSON.stringify(visitedState.items))
  }, [visitedState])

  // Deep link dari "Langkah berikutnya" (mis. /demo?tab=photo) saat sudah di halaman ini
  const tabParam = searchParams.get('tab')
  const [prevTabParam, setPrevTabParam] = useState(tabParam)
  if (tabParam !== prevTabParam) {
    setPrevTabParam(tabParam)
    if (tabParam && TABS.some((t) => t.key === tabParam)) setActiveTab(tabParam)
  }

  // ── Rantai langkah: hanya fitur yang boleh diakses tier aktif (yang terkunci tier disembunyikan) ──
  const ready = !gated || journey.ready
  const chain = TABS.filter((t) => canAccess(t.featureKey))
  const statusOf = (k) => journey.steps?.find((s) => s.key === k)?.status
  const isDone = (t) => {
    const rule = STEP_DONE_RULE[t.key]
    return rule ? rule.statuses.includes(statusOf(rule.journeyKey)) : visited.includes(t.key)
  }
  const doneFlags = chain.map(isDone)
  const firstPending = doneFlags.indexOf(false) // -1 = semua selesai
  // Langkah terakhir yang boleh dibuka: sampai langkah pertama yang belum selesai
  const unlockedUpTo = !gated || !ready || firstPending === -1 ? chain.length - 1 : firstPending

  // Tab yang benar-benar ditampilkan: deep link / navigasi ke langkah terkunci dialihkan ke langkah saat ini.
  // Tab yang terkunci tier (tidak ada di rantai) tetap diteruskan agar ProtectedFeature menampilkan overlay.
  const requestedIdx = chain.findIndex((t) => t.key === activeTab)
  const effectiveTab = requestedIdx === -1 || requestedIdx <= unlockedUpTo ? activeTab : chain[unlockedUpTo].key

  // Banner "Langkah berikutnya" terkunci sampai langkah pada tab ini selesai (hasil tersimpan di perjalanan)
  const currentIdx = chain.findIndex((t) => t.key === effectiveTab)
  const bannerLocked = gated && ready && journey.steps !== null && currentIdx !== -1 && !doneFlags[currentIdx]
  // Selama terkunci, cek progres tiap 8 dtk (hanya saat tab browser terlihat) agar banner terbuka begitu langkah selesai
  useEffect(() => {
    if (!bannerLocked) return
    const id = setInterval(() => { if (!document.hidden) refreshJourney.current?.() }, 8000)
    return () => clearInterval(id)
  }, [bannerLocked])

  // Tandai langkah tanpa data Journey sebagai selesai setelah dibuka
  if (ready && chain.some((t) => t.key === effectiveTab) && !STEP_DONE_RULE[effectiveTab] && !visited.includes(effectiveTab)) {
    setVisitedState({ key: storageKey, items: [...visited, effectiveTab] })
  }

  const noJourney = gated && ready && journey.steps === null
  const hiddenFeatureCount = TABS.length - chain.length
  const stepperSteps = chain.map((t, i) => ({
    key: t.key,
    label: t.label,
    desc: t.desc,
    icon: t.icon,
    done: doneFlags[i],
    active: t.key === effectiveTab,
    isNext: gated && ready && i === firstPending,
    locked: i > unlockedUpTo,
    lockReason: i > unlockedUpTo ? `Selesaikan dulu: ${chain[unlockedUpTo].label}` : undefined,
    isNew: t.isNew,
    badge: t.key === 'alerts' ? 4 : 0,
  }))

  const goToTab = (key) => {
    const idx = chain.findIndex((t) => t.key === key)
    if (idx > unlockedUpTo) return // langkah masih terkunci
    setActiveTab(key)
  }

  const renderContent = () => {
    switch (effectiveTab) {
      case 'photo': return (
        <ProtectedFeature featureKey="photo">
          <PhotoAnalyzer />
        </ProtectedFeature>
      )
      case 'agent': return (
        <ProtectedFeature featureKey="agent">
          <ExportAgentPanel onNavigate={goToTab} />
        </ProtectedFeature>
      )
      case 'assistant': return (
        <ProtectedFeature featureKey="chatbot">
          <VoiceDemoSection />
        </ProtectedFeature>
      )
      case 'market': return (
        <ProtectedFeature featureKey="market">
          <div className="bg-white danantara-card rounded-2xl sm:rounded-[2rem] p-4 sm:p-8">
            <MarketAnalysisCard />
          </div>
        </ProtectedFeature>
      )
      case 'docs': return (
        <ProtectedFeature featureKey="docs">
          <div className="bg-white danantara-card rounded-2xl sm:rounded-[2rem] p-4 sm:p-8">
            <DocumentGenerator />
          </div>
        </ProtectedFeature>
      )
      case 'packaging': return (
        <ProtectedFeature featureKey="packaging">
          <PackagingChecker />
        </ProtectedFeature>
      )
      case 'hscode': return (
        <ProtectedFeature featureKey="hscode">
          <HSCodeOptimizer />
        </ProtectedFeature>
      )
      case 'simulator': return (
        <ProtectedFeature featureKey="simulator">
          <ExportSimulator />
        </ProtectedFeature>
      )
      case 'nego': return (
        <ProtectedFeature featureKey="nego">
          <NegoCoach />
        </ProtectedFeature>
      )
      case 'calendar': return (
        <ProtectedFeature featureKey="calendar">
          <SmartExportCalendar />
        </ProtectedFeature>
      )
      case 'postexport': return (
        <ProtectedFeature featureKey="postexport">
          <PostExportSolver />
        </ProtectedFeature>
      )
      case 'alerts': return (
        <ProtectedFeature featureKey="alerts">
          <RegulatoryAlerts />
        </ProtectedFeature>
      )
      default: return (
        <ProtectedFeature featureKey="chatbot">
          <VoiceDemoSection />
        </ProtectedFeature>
      )
    }
  }

  const tierBadge = TIER_BADGE[tier]

  return (
    <div className="min-h-screen bg-slate-soft">
      <main className="max-w-6xl mx-auto px-4 sm:px-6 pt-24 sm:pt-28 pb-28 sm:pb-20">

        {/* Header */}
        <div className="mb-6 animate-fadeInUp">
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 mb-2">
            <div className="flex items-center gap-4">
              <div className="w-12 h-12 bg-accent rounded-2xl flex items-center justify-center text-white text-2xl shadow-lg" aria-hidden="true">
                <svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M3 3v16a2 2 0 0 0 2 2h16" /><path d="m19 9-5 5-4-4-3 3" /></svg>
              </div>
              <div>
                <h1 className="text-3xl font-display font-black text-secondary">Dashboard Ekspor</h1>
                <p className="text-secondary/50 font-medium text-sm">{TABS.length} modul AI untuk membantu UMKM Indonesia siap ekspor</p>
              </div>
            </div>

            {/* Tier badge + token meter */}
            <div className="flex items-center gap-3 flex-wrap">
              {tierBadge && (
                <Link
                  to="/langganan"
                  id="link-tier-badge-demo"
                  className={`flex items-center gap-1.5 px-3 py-1.5 rounded-full ${tierBadge.bg} text-white text-[11px] font-black shadow-md hover:opacity-90 transition-opacity`}
                >
                  {tierBadge.icon}
                  Paket {tierBadge.label}
                </Link>
              )}
              {!tierBadge && (
                <Link
                  to="/langganan"
                  id="link-free-badge-demo"
                  className="flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-slate-200 text-secondary text-[11px] font-black hover:bg-slate-300 transition-colors"
                >
                  Paket Free → Upgrade
                </Link>
              )}
              <TokenMeter tokensUsed={tokensUsed} tokenQuota={tokenQuota} tier={tier} />
            </div>
          </div>
        </div>

        {/* Disclaimer AI */}
        <div
          role="note"
          aria-label="Disclaimer penggunaan AI"
          className="mb-6 flex items-start gap-3 px-4 py-3 bg-amber-50 border border-amber-200 rounded-2xl"
        >
          <svg
            xmlns="http://www.w3.org/2000/svg"
            width="16"
            height="16"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2.5"
            strokeLinecap="round"
            strokeLinejoin="round"
            className="text-amber-500 shrink-0 mt-0.5"
            aria-hidden="true"
          >
            <path d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z" />
            <line x1="12" y1="9" x2="12" y2="13" />
            <line x1="12" y1="17" x2="12.01" y2="17" />
          </svg>
          <p className="text-xs font-bold text-amber-700 leading-relaxed">
            Seluruh fitur AI dalam platform ini berfungsi sebagai alat bantu dan tidak menggantikan keputusan profesional. Informasi yang diberikan dapat mengandung ketidakakuratan. Verifikasi manual terhadap sumber resmi tetap diperlukan sebelum mengambil tindakan ekspor.
          </p>
        </div>

        {/* Alur langkah ekspor — tiap langkah = satu fitur, terkunci sampai langkah sebelumnya selesai */}
        <section aria-label="Alur langkah ekspor" className="mb-8 bg-white border border-slate-200 rounded-2xl shadow-sm px-4 sm:px-6 py-5">
          <ExportJourneyStepper steps={stepperSteps} onSelect={goToTab} />
          {noJourney && (
            <p role="status" className="mt-3 px-4 py-3 bg-amber-50 border border-amber-200 rounded-xl text-xs font-bold text-amber-700">
              Belum ada perjalanan ekspor, jadi langkah berikutnya belum bisa dibuka.{' '}
              <Link to="/perjalanan" className="underline text-accent">Buat perjalanan ekspor →</Link>
            </p>
          )}
          {hiddenFeatureCount > 0 && (
            <p className="mt-3 text-[11px] font-medium text-secondary/50 text-center">
              {hiddenFeatureCount} fitur lain tersedia di paket yang lebih tinggi.{' '}
              <Link to="/langganan" className="font-black text-accent hover:underline">Lihat paket →</Link>
            </p>
          )}
        </section>

        {/* Tab Content */}
        <div
          id={`panel-${effectiveTab}`}
          role="tabpanel"
          aria-label={TABS.find(t => t.key === effectiveTab)?.label}
          className="animate-fadeInUp"
          key={effectiveTab}
        >
          {/* Tahan konten sampai progres perjalanan dimuat: mencegah fitur terpasang lalu dialihkan (request ganda) */}
          {!ready ? <PageLoader fullPage={false} className="py-24" /> : renderContent()}
          {ready && (!gated || journey.steps === null
            ? <NextStepBanner refreshKey={effectiveTab} />
            : journey.nba && <NextStepBanner action={journey.nba} disabled={bannerLocked} disabledReason="Selesaikan langkah ini dulu agar bisa lanjut." />)}
        </div>
      </main>
    </div>
  )
}
