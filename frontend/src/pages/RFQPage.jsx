import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Inbox, Loader2, Sparkles, Send, ShieldCheck, Users, Package } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import NextStepBanner from '../components/NextStepBanner'
import PageLoader from '../components/PageLoader'
import {
  getMyRFQs, getRFQInbox, getRFQ, postRFQMessage, createRFQDraft, sendRFQDraft,
  getMyProducts, getBuyersForProduct, getProductsForBuyer, issueBadge,
} from '../services/api'

const STATUS_LABEL = { open: 'Baru', replied: 'Dibalas', negotiating: 'Negosiasi', accepted: 'Diterima', declined: 'Ditolak', closed: 'Ditutup' }
const card = 'bg-white danantara-card rounded-2xl p-5'

/** MatchCard — satu hasil matchmaking dengan skor dan alasan yang terlihat. */
function MatchCard({ title, subtitle, score, reasons }) {
  return (
    <li className="p-4 rounded-xl border border-slate-200">
      <div className="flex justify-between gap-2"><p className="font-black text-secondary text-sm">{title}</p><span className="text-xs font-black text-accent">{score}/100</span></div>
      <p className="text-xs text-secondary/50 mb-2">{subtitle}</p>
      <ul className="text-[11px] text-secondary/70 list-disc pl-4 space-y-0.5">{reasons.map((r) => <li key={r}>{r}</li>)}</ul>
    </li>
  )
}

/** Conversation — percakapan RFQ; untuk penjual tersedia tombol draf AI (tidak terkirim otomatis). */
function Conversation({ rfqId, isSeller, onChanged }) {
  const [rfq, setRfq] = useState(null)
  const [text, setText] = useState('')
  const [drafts, setDrafts] = useState([])
  const [busy, setBusy] = useState(false)
  const [sending, setSending] = useState(false)
  const [sendingDraft, setSendingDraft] = useState(null)
  const [error, setError] = useState('')

  const load = useCallback(() => { getRFQ(rfqId).then((r) => setRfq(r.data)).catch(() => setError('Gagal memuat RFQ.')) }, [rfqId])
  useEffect(() => { load(); setDrafts([]) }, [load])

  const send = async () => {
    if (!text.trim() || sending) return
    setSending(true); setError('')
    try { await postRFQMessage(rfqId, text.trim()); setText(''); load(); onChanged?.() }
    catch (e) { setError(e?.response?.data?.detail || 'Gagal mengirim pesan.') }
    finally { setSending(false) }
  }
  const makeDraft = async () => {
    setBusy(true); setError('')
    try { const r = await createRFQDraft(rfqId); setDrafts(r.data.drafts.map((d) => ({ ...d, edited: d.body }))) }
    catch (e) { setError(e?.response?.data?.detail || 'Gagal membuat draf.') }
    finally { setBusy(false) }
  }
  const sendDraft = async (d) => {
    if (sendingDraft) return
    setSendingDraft(d.message_id); setError('')
    try { await sendRFQDraft(rfqId, d.message_id, d.edited); setDrafts([]); load(); onChanged?.() }
    catch (e) { setError(e?.response?.data?.detail || 'Gagal mengirim draf.') }
    finally { setSendingDraft(null) }
  }

  if (!rfq) return <PageLoader fullPage={false} className="py-10" />
  const msgs = rfq.messages.filter((m) => m.sent)
  return (
    <div>
      <h3 className="font-black text-secondary">{rfq.product_name}</h3>
      <p className="text-xs text-secondary/60 mb-3">
        {rfq.buyer_name} · {rfq.quantity} {rfq.quantity_unit} · target {rfq.target_price_usd ? `USD ${rfq.target_price_usd}` : '-'} · {rfq.incoterm} {rfq.destination_country} · {STATUS_LABEL[rfq.status]}
      </p>
      <ul className="space-y-2 max-h-80 overflow-y-auto mb-3" aria-live="polite">
        {msgs.map((m) => (
          <li key={m.id} className="p-3 rounded-xl bg-slate-soft text-xs whitespace-pre-line">
            <p className="font-black text-secondary mb-1">{m.sender_name}{m.is_ai_draft && <span className="ml-2 text-[10px] text-secondary/50">(dibantu AI, disetujui penjual)</span>}</p>
            {m.body}
          </li>
        ))}
        {!msgs.length && <li className="text-xs text-secondary/50">Belum ada pesan.</li>}
      </ul>

      {isSeller && (
        <div className="mb-3">
          <button type="button" onClick={makeDraft} disabled={busy} className="btn-primary px-4 py-2 text-sm flex items-center gap-2">
            {busy ? <Loader2 size={14} className="animate-spin" /> : <Sparkles size={14} />} Draf balasan AI
          </button>
          {drafts.length > 0 && (
            <div className="grid md:grid-cols-3 gap-3 mt-3">
              {drafts.map((d, i) => (
                <div key={d.message_id} className="p-3 rounded-xl border border-slate-200">
                  <p className="text-xs font-black text-secondary capitalize">{d.style} {d.price_usd ? `· USD ${d.price_usd}` : ''}</p>
                  <p className="text-[11px] text-secondary/60 mb-2">{d.reason}</p>
                  <label className="sr-only" htmlFor={`draft-${i}`}>Sunting draf {d.style}</label>
                  <textarea id={`draft-${i}`} rows={8} value={d.edited}
                    onChange={(e) => setDrafts((all) => all.map((x, j) => (j === i ? { ...x, edited: e.target.value } : x)))}
                    className="w-full text-xs p-2 border border-slate-200 rounded-lg" />
                  <button type="button" onClick={() => sendDraft(d)} disabled={!!sendingDraft}
                    className="mt-2 w-full text-xs font-black py-2 rounded-lg bg-secondary text-white flex items-center justify-center gap-1 disabled:opacity-60">
                    {sendingDraft === d.message_id ? <Loader2 size={12} className="animate-spin" /> : <Send size={12} />} Setujui & kirim
                  </button>
                </div>
              ))}
            </div>
          )}
          {drafts.length > 0 && <p className="text-[11px] text-secondary/50 mt-2">Draf AI tidak terkirim otomatis. Periksa harga dan isi sebelum mengirim.</p>}
        </div>
      )}
      {error && <p role="alert" className="text-xs font-bold text-red-600 mb-2">{error}</p>}
      <div className="flex gap-2">
        <label htmlFor="rfq-msg" className="sr-only">Tulis pesan</label>
        <input id="rfq-msg" value={text} onChange={(e) => setText(e.target.value)} placeholder="Tulis pesan..." className="flex-1 px-3 py-2 border border-slate-200 rounded-xl text-sm" />
        <button type="button" onClick={send} disabled={sending || !text.trim()} className="px-4 py-2 rounded-xl bg-accent text-white text-sm font-bold flex items-center gap-2 disabled:opacity-60">
          {sending && <Loader2 size={14} className="animate-spin" />} Kirim
        </button>
      </div>
    </div>
  )
}

/** SellerTools — produk milik UMKM: terbitkan badge + buyer yang cocok. */
function SellerTools() {
  const [products, setProducts] = useState([])
  const [selected, setSelected] = useState('')
  const [matches, setMatches] = useState(null)
  const [badge, setBadge] = useState(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => { getMyProducts().then((r) => { setProducts(r.data); if (r.data[0]) setSelected(r.data[0].id) }).catch(() => {}) }, [])
  useEffect(() => {
    if (!selected) return
    setMatches(null); setBadge(null)
    getBuyersForProduct(selected).then((r) => setMatches(r.data.matches)).catch(() => setMatches([]))
  }, [selected])

  const issue = async () => {
    if (busy || !selected) return
    setBusy(true)
    const owned = JSON.parse(localStorage.getItem('ne_docs_ready') || '[]')
    try { const r = await issueBadge({ product_id: selected, destination: 'de', owned_documents: ['NIB', ...owned] }); setBadge(r.data) }
    catch (e) { setBadge({ issued: false, unmet: [e?.response?.data?.detail || 'Gagal menerbitkan badge.'] }) }
    finally { setBusy(false) }
  }

  if (!products.length) return <p className="text-sm text-secondary/60">Belum ada produk. Tambahkan di <Link to="/marketplace" className="underline">Marketplace</Link>.</p>
  return (
    <div className="space-y-4">
      <label className="text-xs font-bold text-secondary block">Produk
        <select value={selected} onChange={(e) => setSelected(e.target.value)} className="w-full mt-1 px-3 py-2 border border-slate-200 rounded-xl font-bold">
          {products.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
        </select>
      </label>
      <div>
        <button type="button" onClick={issue} disabled={busy || !selected} className="px-4 py-2 rounded-xl border border-slate-200 text-sm font-bold flex items-center gap-2 disabled:opacity-60">
          {busy ? <Loader2 size={14} className="animate-spin" /> : <ShieldCheck size={14} />} Terbitkan Badge Terverifikasi
        </button>
        {badge?.issued && <p className="text-xs font-bold text-green-700 mt-2">Badge terbit. <Link className="underline" to={`/verifikasi/${badge.badge_id}`}>Lihat & QR</Link></p>}
        {badge && !badge.issued && (
          <ul className="text-xs text-red-700 mt-2 list-disc pl-4">{badge.unmet.map((u) => <li key={u}>{u}</li>)}</ul>
        )}
      </div>
      <div>
        <h3 className="text-sm font-black text-secondary mb-2 flex items-center gap-1"><Users size={14} /> Pembeli yang cocok</h3>
        {!matches ? <PageLoader fullPage={false} className="py-10" /> : (
          <ul className="space-y-2">{matches.map((m) => (
            <MatchCard key={m.buyer.id} title={m.buyer.company_name} subtitle={`${m.buyer.country}${m.buyer.is_verified ? ' · terverifikasi' : ''}`} score={m.score} reasons={m.reasons} />
          ))}</ul>
        )}
      </div>
    </div>
  )
}

/** BuyerMatches — "Produk yang cocok" untuk buyer. */
function BuyerMatches() {
  const [data, setData] = useState(null)
  useEffect(() => { getProductsForBuyer().then((r) => setData(r.data)).catch(() => setData({ matches: [] })) }, [])
  if (!data) return <PageLoader fullPage={false} className="py-10" />
  if (!data.buyer) return <p className="text-xs text-secondary/60">{data.note || 'Profil minat belum diisi.'}</p>
  return (
    <ul className="space-y-2">{data.matches.map((m) => (
      <Link key={m.product.id} to={`/katalog/${m.product.id}`} className="block">
        <MatchCard title={m.product.name} subtitle={`${m.product.seller_name} · USD ${m.product.price_usd}`} score={m.score} reasons={m.reasons} />
      </Link>
    ))}</ul>
  )
}

/** RFQPage — dasbor RFQ (/rfq): buyer melihat RFQ-nya, UMKM melihat inbox + badge + pembeli yang cocok. */
export default function RFQPage() {
  const { user } = useAuth()
  const isBuyer = user?.role === 'buyer'
  const [list, setList] = useState([])
  const [active, setActive] = useState(null)

  const load = useCallback(() => {
    (isBuyer ? getMyRFQs() : getRFQInbox()).then((r) => { setList(r.data); setActive((a) => a || r.data[0]?.id || null) }).catch(() => setList([]))
  }, [isBuyer])
  useEffect(() => { load() }, [load])

  return (
    <div className="min-h-screen bg-slate-soft">
      <main className="max-w-6xl mx-auto px-4 sm:px-6 pt-24 sm:pt-28 pb-20">
        <h1 className="text-3xl font-black text-secondary mb-1">{isBuyer ? 'My RFQs' : 'Inbox Permintaan Penawaran'}</h1>
        <p className="text-sm text-secondary/60 mb-6">
          {isBuyer ? <>Request quotes from the <Link to="/katalog" className="underline">catalog</Link>.</> : 'Balas permintaan buyer dengan bantuan draf AI. Draf tidak pernah terkirim tanpa persetujuan Anda.'}
        </p>
        <div className="grid lg:grid-cols-3 gap-5">
          <section className={`${card} lg:col-span-1`} aria-label="Daftar RFQ">
            <h2 className="text-sm font-black text-secondary mb-3 flex items-center gap-1"><Inbox size={14} /> {list.length} RFQ</h2>
            <ul className="space-y-2">
              {list.map((r) => (
                <li key={r.id}>
                  <button type="button" onClick={() => setActive(r.id)} aria-current={active === r.id}
                    className={`w-full text-left p-3 rounded-xl border text-xs ${active === r.id ? 'border-accent bg-accent-light' : 'border-slate-200'}`}>
                    <p className="font-black text-secondary">{r.product_name}</p>
                    <p className="text-secondary/60">{isBuyer ? r.seller_name : r.buyer_name} · {r.quantity} {r.quantity_unit} · {STATUS_LABEL[r.status]}</p>
                  </button>
                </li>
              ))}
              {!list.length && <li className="text-xs text-secondary/50">Belum ada RFQ.</li>}
            </ul>
          </section>
          <section className={`${card} lg:col-span-2`} aria-label="Percakapan">
            {active ? <Conversation rfqId={active} isSeller={!isBuyer} onChanged={load} /> : <p className="text-sm text-secondary/50">Pilih RFQ.</p>}
          </section>
          <section className={`${card} lg:col-span-3`}>
            <h2 className="text-lg font-black text-secondary mb-3 flex items-center gap-2">
              {isBuyer ? <><Package size={18} /> Products matching your interests</> : <><ShieldCheck size={18} /> Produk saya</>}
            </h2>
            {isBuyer ? <BuyerMatches /> : <SellerTools />}
          </section>
        </div>
        {!isBuyer && <NextStepBanner refreshKey={list.length} />}
      </main>
    </div>
  )
}
