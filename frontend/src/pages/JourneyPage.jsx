import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { CheckCircle2, Circle, Loader, Lock, PlayCircle, Plus, Route } from 'lucide-react'
import { createJourney, getMyJourneys, getMyProducts, updateJourney, updateJourneyStep } from '../services/api'
import { useAuth } from '../context/AuthContext'
import PageLoader from '../components/PageLoader'

const DESTINATIONS = [['de', 'Jerman'], ['us', 'Amerika Serikat'], ['jp', 'Jepang'], ['cn', 'Tiongkok'], ['nl', 'Belanda'],
  ['kr', 'Korea Selatan'], ['au', 'Australia'], ['sg', 'Singapura'], ['gb', 'Inggris']]
const STATUS = {
  selesai: { Icon: CheckCircle2, cls: 'text-green-600', label: 'Selesai' },
  berjalan: { Icon: PlayCircle, cls: 'text-yellow-600', label: 'Berjalan' },
  belum: { Icon: Circle, cls: 'text-secondary/30', label: 'Belum' },
  terblokir: { Icon: Lock, cls: 'text-secondary/30', label: 'Terkunci' },
}
const MANUAL = { pengiriman: 'Konfirmasi barang sudah dikirim', pasca_ekspor: 'Tandai selesai' }

/** Ringkasan hasil tersimpan per langkah (HS Code, skor, badge, RFQ). */
function ResultLine({ step }) {
  const r = step.result || {}
  const parts = []
  if (r.hs_code) parts.push(`HS ${r.hs_code}`)
  if (r.score != null) parts.push(`skor ${r.score}`)
  if (r.critical_findings != null) parts.push(`${r.critical_findings} temuan kritis`)
  if (r.missing?.length) parts.push(`kurang: ${r.missing.slice(0, 3).join(', ')}`)
  if (r.rfq_count) parts.push(`${r.rfq_count} RFQ masuk`)
  if (r.waiting) parts.push(`${r.waiting} RFQ menunggu balasan`)
  if (r.badge_id) parts.push(<Link key="b" to={`/verifikasi/${r.badge_id}`} className="underline">lihat badge</Link>)
  if (r.doc_type) parts.push(`dokumen ${r.doc_type}`)
  if (!parts.length) return null
  return <p className="text-[11px] text-secondary/60">{parts.map((p, i) => <span key={i}>{i ? ' · ' : ''}{p}</span>)}</p>
}

/** JourneyPage — dasbor utama setelah login (/perjalanan): progres, satu langkah berikutnya, daftar langkah. */
export default function JourneyPage() {
  const { user } = useAuth()
  const [journeys, setJourneys] = useState(null)
  const [activeId, setActiveId] = useState(null)
  const [products, setProducts] = useState([])
  const [form, setForm] = useState({ product_name: '', destination: 'de', product_id: '' })
  const [busy, setBusy] = useState(false)
  const [updating, setUpdating] = useState(false) // konfirmasi langkah / hubungkan produk
  const [error, setError] = useState('')

  const load = useCallback(() => {
    return getMyJourneys().then((r) => { setJourneys(r.data); setActiveId((a) => a || r.data[0]?.id || null) }).catch(() => setJourneys([]))
  }, [])
  useEffect(() => { load() }, [load])
  useEffect(() => { if (user?.role !== 'buyer') getMyProducts().then((r) => setProducts(r.data)).catch(() => {}) }, [user])

  const create = async (e) => {
    e.preventDefault(); setBusy(true); setError('')
    try {
      const r = await createJourney({ ...form, product_id: form.product_id || undefined })
      setActiveId(r.data.id); setForm({ product_name: '', destination: 'de', product_id: '' }); await load()
    } catch (err) { setError(err?.response?.data?.detail || 'Gagal membuat perjalanan.') }
    finally { setBusy(false) }
  }
  const runUpdate = async (fn, failMsg) => {
    if (updating) return
    setUpdating(true); setError('')
    try { await fn(); await load() }
    catch (err) { setError(err?.response?.data?.detail || failMsg) }
    finally { setUpdating(false) }
  }
  const confirm = (j, key) => runUpdate(() => updateJourneyStep(j.id, key, { status: 'selesai' }), 'Gagal memperbarui langkah.')
  const linkProduct = (j, pid) => runUpdate(() => updateJourney(j.id, { product_id: pid }), 'Gagal menghubungkan produk.')

  if (user?.role === 'buyer') {
    return <main className="pt-28 px-4 text-center text-secondary">Perjalanan ekspor untuk penjual. Buyer: lihat <Link to="/katalog" className="underline">katalog</Link> & <Link to="/rfq" className="underline">RFQ</Link>.</main>
  }
  const j = journeys?.find((x) => x.id === activeId)
  const nba = j?.next_best_action
  const input = 'w-full px-3 py-3 bg-slate-soft border border-slate-200 rounded-xl font-bold text-secondary'

  return (
    <div className="min-h-screen bg-slate-soft">
      <main className="max-w-5xl mx-auto px-4 sm:px-6 pt-24 sm:pt-28 pb-20">
        <h1 className="text-3xl font-black text-secondary flex items-center gap-2"><Route /> Perjalanan Ekspor</h1>
        <p className="text-sm text-secondary/60 mb-6">Satu jalur dari produk sampai pembeli. Hasil setiap fitur tersimpan otomatis di sini.</p>

        {!journeys ? <PageLoader fullPage={false} className="py-24" /> : (<>
        {journeys.length > 1 && (
          <div className="flex flex-wrap gap-2 mb-4" role="tablist" aria-label="Pilih perjalanan">
            {journeys.map((x) => (
              <button key={x.id} type="button" role="tab" aria-selected={x.id === activeId} onClick={() => setActiveId(x.id)}
                className={`px-3 py-2 rounded-xl text-xs font-bold border ${x.id === activeId ? 'bg-accent text-white border-accent' : 'bg-white border-slate-200 text-secondary'}`}>
                {x.product_name} → {x.destination_name} ({x.progress.pct}%)
              </button>
            ))}
          </div>
        )}

        {busy && (
          <section className="journey-reveal bg-white danantara-card rounded-2xl p-5 mb-4" aria-live="polite">
            <PageLoader fullPage={false} className="py-6" />
            <p className="text-center text-sm font-bold text-secondary/60">Menyiapkan perjalanan ekspor Anda...</p>
          </section>
        )}

        {j && (
          <div key={j.id} className="journey-reveal">
            <section className="bg-white danantara-card rounded-2xl p-5 mb-4">
              <div className="flex justify-between text-xs font-bold text-secondary mb-2">
                <span>{j.product_name} → {j.destination_name}</span><span>{j.progress.done}/{j.progress.total} langkah</span>
              </div>
              <div className="h-3 bg-slate-100 rounded-full overflow-hidden" role="progressbar" aria-valuenow={j.progress.pct} aria-valuemin={0} aria-valuemax={100} aria-label="Progres perjalanan">
                <div className="h-full bg-accent transition-all" style={{ width: `${j.progress.pct}%` }} />
              </div>
            </section>

            {nba && (
              <section className="p-6 rounded-2xl bg-secondary text-white mb-6" aria-label="Langkah berikutnya">
                <p className="text-[11px] font-black uppercase tracking-widest text-white/60">Langkah berikutnya</p>
                <p className="text-2xl font-black mb-1">{nba.title}</p>
                <p className="text-sm text-white/80 mb-4">{nba.reason}{nba.estimated_minutes ? ` · ±${nba.estimated_minutes} menit` : ''}</p>
                {MANUAL[nba.step_key] ? (
                  <button type="button" onClick={() => confirm(j, nba.step_key)} disabled={updating} className="px-6 py-4 rounded-xl bg-accent font-black text-lg inline-flex items-center gap-2 disabled:opacity-60">{updating && <Loader size={20} className="animate-spin" aria-hidden="true" />}{MANUAL[nba.step_key]}</button>
                ) : (
                  <Link to={nba.link} className="inline-block px-6 py-4 rounded-xl bg-accent font-black text-lg">Mulai: {nba.title} →</Link>
                )}
              </section>
            )}

            {!j.product_id && products.length > 0 && (
              <label className="block text-xs font-bold text-secondary mb-4">Hubungkan dengan produk di Marketplace (untuk badge & pembeli)
                <select onChange={(e) => e.target.value && linkProduct(j, e.target.value)} defaultValue="" disabled={updating} className={`${input} mt-1 disabled:opacity-60 disabled:cursor-not-allowed`}>
                  <option value="">Pilih produk…</option>
                  {products.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
                </select>
              </label>
            )}

            <ol className="bg-white danantara-card rounded-2xl p-5 space-y-3 mb-8">
              {j.steps.map((s, i) => {
                const st = STATUS[s.status]
                return (
                  <li key={s.key} className="journey-reveal flex items-start gap-3" style={{ animationDelay: `${Math.min(i, 10) * 60}ms` }}>
                    <st.Icon size={20} className={`${st.cls} shrink-0 mt-0.5`} aria-hidden="true" />
                    <div className="flex-1">
                      <p className={`text-sm font-black ${s.status === 'terblokir' ? 'text-secondary/40' : 'text-secondary'}`}>{i + 1}. {s.title} <span className="sr-only">({st.label})</span></p>
                      <ResultLine step={s} />
                      {s.blocked_reason && <p className="text-[11px] text-secondary/40">{s.blocked_reason}</p>}
                    </div>
                    {s.status !== 'terblokir' && s.status !== 'selesai' && !MANUAL[s.key] && (
                      <Link to={s.link} className="text-xs font-black text-accent whitespace-nowrap">Buka →</Link>
                    )}
                  </li>
                )
              })}
            </ol>
          </div>
        )}

        <section className="bg-white danantara-card rounded-2xl p-5" aria-labelledby="new-journey">
          <h2 id="new-journey" className="font-black text-secondary mb-3 flex items-center gap-2"><Plus size={16} /> {journeys.length ? 'Perjalanan baru' : 'Mulai perjalanan ekspor pertama Anda'}</h2>
          <form onSubmit={create} className="grid sm:grid-cols-4 gap-3">
            <label className="text-xs font-bold text-secondary sm:col-span-2">Produk
              <input required minLength={2} value={form.product_name} onChange={(e) => setForm({ ...form, product_name: e.target.value })} placeholder="Contoh: kopi gayo bubuk 250g" className={`${input} mt-1`} />
            </label>
            <label className="text-xs font-bold text-secondary">Negara tujuan
              <select value={form.destination} onChange={(e) => setForm({ ...form, destination: e.target.value })} className={`${input} mt-1`}>
                {DESTINATIONS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
              </select>
            </label>
            <button type="submit" disabled={busy} className="btn-primary px-4 py-3 self-end disabled:opacity-60 flex items-center justify-center gap-2">{busy ? <><Loader size={16} className="animate-spin" aria-hidden="true" /> Membuat...</> : 'Mulai'}</button>
          </form>
          {error && <p role="alert" className="text-sm font-bold text-red-600 mt-2">{error}</p>}
        </section>
        </>)}
      </main>
    </div>
  )
}
