/**
 * DemoPage — NusantaraExport.AI (dengan Subscription Gating)
 * Setiap fitur di-wrap dengan ProtectedFeature sesuai tier yang dibutuhkan.
 * Chatbot tab menggunakan token tracking dari SubscriptionContext.
 */
import { useEffect, useRef, useState } from 'react'
import { ScanLine, FileText, Camera, TrendingUp, Tag, ClipboardCheck, Bell, Handshake, CalendarDays, AlertOctagon, AlertTriangle, Lock, Zap, Crown, Star, Loader2 } from 'lucide-react'
import DocumentGenerator from '../components/DocumentGenerator'
import MarketAnalysisCard from '../components/MarketAnalysisCard'
import PackagingChecker from '../components/PackagingChecker'
import HSCodeOptimizer from '../components/HSCodeOptimizer'
import ExportSimulator from '../components/ExportSimulator'
import RegulatoryAlerts from '../components/RegulatoryAlerts'
import NegoCoach from '../components/NegoCoach'
import SmartExportCalendar from '../components/SmartExportCalendar'
import PostExportSolver from '../components/PostExportSolver'
import PhotoAnalyzer from '../components/PhotoAnalyzer'
import ProtectedFeature from '../components/ProtectedFeature'
import { useSubscription } from '../context/SubscriptionContext'
import { Link, useSearchParams } from 'react-router-dom'
import NextStepBanner from '../components/NextStepBanner'
import ExportJourneyStepper from '../components/ExportJourneyStepper'
import { useAuth } from '../context/AuthContext'
import ActiveProductBar from '../components/ActiveProductBar'
import { useActiveProduct } from '../context/ActiveProductContext'
import { useAssistant } from '../context/AssistantContext'
import { featureOfTab, lockReason } from '../lib/featureAccess'

// ── Definisi Tab dengan featureKey ────────────────────────────────────────────
const TABS = [
  { key: 'photo',     label: 'Foto Produk',    icon: <ScanLine size={18} />,     desc: 'HS Code & konsep kemasan',  featureKey: 'photo',     isNew: true },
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
// Akses fitur per paket TETAP ditentukan canAccess(featureKey) — aturan ini hanya mengurutkan.
const STEP_DONE_RULE = {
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
  const [searchParams, setSearchParams] = useSearchParams()
  const tabParam = searchParams.get('tab')
  const [activeTab, setActiveTab] = useState(() => TABS.some((t) => t.key === tabParam) ? tabParam : 'photo')
  const [lockedAlert, setLockedAlert] = useState(null) // { label, reason } — klik langkah yang butuh paket lebih tinggi
  const { tier, canAccess, tokensUsed, tokenQuota } = useSubscription()
  const { user } = useAuth()
  const { journey, loaded, refresh, product } = useActiveProduct()
  const { openAssistant, runCount } = useAssistant()
  // Hanya penjual yang punya Export Journey; selain itu urutan tidak dikunci.
  const gated = !!user && user.role !== 'buyer'
  const steps = journey?.steps ?? null // null = belum ada perjalanan / gagal dimuat → urutan tidak dikunci
  const ready = !gated || loaded

  // Muat ulang progres perjalanan saat pindah tab atau setelah agen selesai (bukan saat mount pertama)
  const prevKey = useRef(`${activeTab}-${runCount}`)
  useEffect(() => {
    const k = `${activeTab}-${runCount}`
    if (prevKey.current === k) return
    prevKey.current = k
    if (gated) refresh()
  }, [activeTab, runCount, gated, refresh])

  // Langkah tanpa data Journey: selesai setelah dibuka (per user)
  const storageKey = `${VISITED_KEY}_${user?.id ? String(user.id).slice(0, 16) : 'guest'}`
  const [visitedState, setVisitedState] = useState(() => ({ key: storageKey, items: loadVisited(storageKey) }))
  const visited = visitedState.key === storageKey ? visitedState.items : loadVisited(storageKey)
  useEffect(() => {
    localStorage.setItem(visitedState.key, JSON.stringify(visitedState.items))
  }, [visitedState])

  // Deep link dari "Langkah berikutnya" (mis. /demo?tab=photo) saat sudah di halaman ini
  const [prevTabParam, setPrevTabParam] = useState(tabParam)
  if (tabParam !== prevTabParam) {
    setPrevTabParam(tabParam)
    if (tabParam && TABS.some((t) => t.key === tabParam)) setActiveTab(tabParam)
  }

  // Tautan lama ?tab=agent / ?tab=assistant → buka panel Asisten AI (tombol mengambang), bukan tab
  useEffect(() => {
    if (tabParam !== 'agent' && tabParam !== 'assistant') return
    openAssistant(tabParam === 'agent' ? 'rencana' : 'tanya')
    setSearchParams({ tab: 'photo' }, { replace: true })
  }, [tabParam, openAssistant, setSearchParams])

  // ── Rantai langkah berurutan: hanya fitur yang boleh diakses paket aktif ──
  const chain = TABS.filter((t) => canAccess(t.featureKey))
  const statusOf = (k) => steps?.find((s) => s.key === k)?.status
  const isDone = (t) => {
    const rule = STEP_DONE_RULE[t.key]
    return rule ? rule.statuses.includes(statusOf(rule.journeyKey)) : visited.includes(t.key)
  }
  const doneFlags = chain.map(isDone)
  const firstPending = doneFlags.indexOf(false) // -1 = semua selesai
  const sequenced = gated && ready && steps !== null
  // Langkah terakhir yang boleh dibuka: sampai langkah pertama yang belum selesai
  const unlockedUpTo = !sequenced || firstPending === -1 ? chain.length - 1 : firstPending

  // Navigasi ke langkah yang masih terkunci urutan dialihkan ke langkah saat ini.
  // Tab yang terkunci paket (tidak ada di rantai) tetap diteruskan agar ProtectedFeature menampilkan alasannya.
  const requestedIdx = chain.findIndex((t) => t.key === activeTab)
  const effectiveTab = requestedIdx === -1 || requestedIdx <= unlockedUpTo ? activeTab : chain[unlockedUpTo].key

  // Banner "Langkah berikutnya" terkunci sampai langkah pada tab ini selesai
  const currentIdx = chain.findIndex((t) => t.key === effectiveTab)
  const bannerLocked = sequenced && currentIdx !== -1 && !doneFlags[currentIdx]
  // Selama terkunci, cek progres tiap 8 dtk (hanya saat tab browser terlihat) agar banner terbuka begitu langkah selesai
  useEffect(() => {
    if (!bannerLocked) return
    const id = setInterval(() => { if (!document.hidden) refresh() }, 8000)
    return () => clearInterval(id)
  }, [bannerLocked, refresh])

  // Tandai langkah tanpa data Journey sebagai selesai setelah dibuka
  if (ready && chain.some((t) => t.key === effectiveTab) && !STEP_DONE_RULE[effectiveTab] && !visited.includes(effectiveTab)) {
    setVisitedState({ key: storageKey, items: [...visited, effectiveTab] })
  }

  const stepperSteps = TABS.map((t) => {
    const ci = chain.findIndex((c) => c.key === t.key)
    const tierLocked = ci === -1
    const seqLocked = !tierLocked && ci > unlockedUpTo
    return {
      key: t.key, label: t.label, desc: t.desc, icon: t.icon,
      done: !tierLocked && doneFlags[ci],
      active: !tierLocked && t.key === effectiveTab,
      isNext: sequenced && !tierLocked && ci === firstPending,
      locked: seqLocked,
      tierLocked,
      lockReason: tierLocked ? lockReason(featureOfTab(t.featureKey), tier)
        : seqLocked ? `Selesaikan dulu: ${chain[unlockedUpTo].label}` : undefined,
      isNew: t.isNew,
      badge: t.key === 'alerts' ? 4 : 0,
    }
  })

  const goToTab = (key) => {
    const tab = TABS.find((t) => t.key === key)
    if (!tab) return
    if (!canAccess(tab.featureKey)) {
      // Langkah butuh paket lebih tinggi: tampilkan alert alasannya, tab tidak berpindah
      setLockedAlert({ label: tab.label, reason: lockReason(featureOfTab(tab.featureKey), tier) })
      return
    }
    if (chain.findIndex((t) => t.key === key) > unlockedUpTo) return // terkunci urutan
    setLockedAlert(null)
    setActiveTab(key)
    setSearchParams({ tab: key }, { replace: true }) // URL selalu mengikuti tab, agar tautan "lanjut" ke tab yang sama tetap berfungsi
  }

  const renderContent = () => {
    switch (effectiveTab) {
      case 'photo': return (
        <ProtectedFeature featureKey="photo">
          <PhotoAnalyzer />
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
      default: return null
    }
  }

  const tierBadge = TIER_BADGE[tier]

  return (
    <div className="min-h-screen bg-slate-soft">
      <main className="max-w-6xl mx-auto px-4 sm:px-6 pt-28 sm:pt-36 pb-28 sm:pb-20">

        {/* Header */}
        <header className="mb-5 flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4 animate-fadeInUp">
          <div>
            <h1 className="text-2xl sm:text-3xl font-display font-black text-secondary">Dashboard Ekspor</h1>
            <p className="text-secondary/60 font-medium text-sm mt-1">{TABS.length} modul AI untuk membantu UMKM Indonesia siap ekspor</p>
          </div>
          <div className="flex items-center gap-3 flex-wrap">
            <Link
              to="/langganan"
              id="link-tier-badge-demo"
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded-full text-[11px] font-black shadow-sm hover:opacity-90 transition-opacity ${tierBadge ? `${tierBadge.bg} text-white` : 'bg-slate-200 text-secondary'}`}
            >
              {tierBadge ? <>{tierBadge.icon} Paket {tierBadge.label}</> : 'Paket Free · Upgrade'}
            </Link>
            <TokenMeter tokensUsed={tokensUsed} tokenQuota={tokenQuota} tier={tier} />
          </div>
        </header>

        {/* Produk aktif (terkunci untuk semua fitur) */}
        <ActiveProductBar />

        {/* Disclaimer AI */}
        <div role="note" aria-label="Disclaimer penggunaan AI"
          className="mb-6 flex items-start gap-3 px-4 py-3 bg-amber-50 border border-amber-200 rounded-2xl">
          <AlertTriangle size={16} className="text-amber-500 shrink-0 mt-0.5" aria-hidden="true" />
          <p className="text-xs font-semibold text-amber-800 leading-relaxed">
            Fitur AI berfungsi sebagai alat bantu dan tidak menggantikan keputusan profesional. Informasi dapat mengandung ketidakakuratan; verifikasi ke sumber resmi sebelum bertindak.
          </p>
        </div>

        {/* Tab Navigation */}
        {/* Alur langkah ekspor — tiap langkah = satu fitur; terkunci sampai langkah sebelumnya selesai */}
        <section aria-label="Alur langkah ekspor" className="mb-4 bg-white border border-slate-200 rounded-2xl shadow-sm px-4 sm:px-6 py-5">
          <ExportJourneyStepper steps={stepperSteps} onSelect={goToTab} />
        </section>

        {/* Alert saat tab terkunci diklik: jelaskan alasannya, tanpa modal */}
        {lockedAlert && (
          <div role="alert" className="mb-6 flex items-start gap-3 px-4 py-3 bg-amber-50 border border-amber-200 rounded-2xl">
            <Lock size={16} className="text-amber-600 shrink-0 mt-0.5" aria-hidden="true" />
            <p className="flex-1 text-sm font-bold text-amber-800">
              {lockedAlert.label} terkunci. {lockedAlert.reason}{' '}
              <Link to="/langganan" className="underline text-accent">Lihat paket</Link>
            </p>
            <button type="button" onClick={() => setLockedAlert(null)} aria-label="Tutup peringatan" className="text-amber-700 font-black px-1">×</button>
          </div>
        )}

        {/* Tab Content */}
        <div id={`panel-${effectiveTab}`} role="tabpanel" aria-label={TABS.find((t) => t.key === effectiveTab)?.label} className="animate-fadeInUp" key={effectiveTab}>
          {/* Tahan konten sampai progres perjalanan dimuat: mencegah fitur terpasang lalu dialihkan */}
          {!ready ? <div className="py-24 flex justify-center"><Loader2 className="animate-spin text-secondary/40" /></div> : renderContent()}
        </div>

        {/* SATU banner "Langkah berikutnya" untuk seluruh Dashboard */}
        {ready && (
          <NextStepBanner refreshKey={`${effectiveTab}-${runCount}`} productName={product || undefined} currentTab={effectiveTab}
            disabled={bannerLocked} disabledReason="Selesaikan langkah ini dulu agar bisa lanjut." />
        )}
      </main>

    </div>
  )
}
