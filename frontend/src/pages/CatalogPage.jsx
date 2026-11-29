import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ShieldCheck, Search, Loader2, ArrowLeft, Send } from 'lucide-react'
import { getCatalog, getCatalogItem, createRFQ } from '../services/api'
import { useAuth } from '../context/AuthContext'

const CATEGORIES = ['', 'Coffee', 'Spices', 'Handicraft']

/** VerifiedChip — chip "Verified Export-Ready" yang menautkan ke halaman verifikasi publik. */
function VerifiedChip({ badgeId }) {
  return (
    <Link to={`/verifikasi/${badgeId}`} className="inline-flex items-center gap-1 text-[11px] font-black px-2 py-1 rounded-full bg-green-100 text-green-800 hover:underline">
      <ShieldCheck size={12} /> Verified Export-Ready
    </Link>
  )
}

/**
 * CatalogPage — public English catalog for international buyers (/katalog).
 * Filters: search, category, HS code, verified only.
 */
export default function CatalogPage() {
  const [items, setItems] = useState([])
  const [loading, setLoading] = useState(true)
  const [filters, setFilters] = useState({ q: '', category: '', hs_code: '', verified: false })

  useEffect(() => {
    const t = setTimeout(() => {
      setLoading(true)
      const params = Object.fromEntries(Object.entries(filters).filter(([, v]) => v))
      getCatalog(params).then((r) => setItems(r.data)).catch(() => setItems([])).finally(() => setLoading(false))
    }, 250)
    return () => clearTimeout(t)
  }, [filters])

  const set = (k) => (e) => setFilters((f) => ({ ...f, [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.value }))

  return (
    <div className="min-h-screen bg-slate-soft" lang="en">
      <main className="max-w-6xl mx-auto px-4 sm:px-6 pt-24 sm:pt-28 pb-20">
        <h1 className="text-3xl font-black text-secondary">Indonesian Export Catalog</h1>
        <p className="text-sm text-secondary/60 mb-6">Products from Indonesian SMEs. Look for the <b>Verified Export-Ready</b> badge — readiness, HS code and packaging checked and signed.</p>

        <div className="bg-white danantara-card rounded-2xl p-4 grid sm:grid-cols-4 gap-3 mb-6">
          <label className="relative sm:col-span-2">
            <span className="sr-only">Search</span>
            <Search size={16} className="absolute left-3 top-3.5 text-secondary/40" />
            <input value={filters.q} onChange={set('q')} placeholder="Search products" className="w-full pl-9 pr-3 py-3 bg-slate-soft border border-slate-200 rounded-xl font-bold text-secondary" />
          </label>
          <label>
            <span className="sr-only">Category</span>
            <select value={filters.category} onChange={set('category')} className="w-full px-3 py-3 bg-slate-soft border border-slate-200 rounded-xl font-bold text-secondary">
              {CATEGORIES.map((c) => <option key={c} value={c}>{c || 'All categories'}</option>)}
            </select>
          </label>
          <div className="flex gap-3 items-center">
            <label className="flex-1"><span className="sr-only">HS code</span>
              <input value={filters.hs_code} onChange={set('hs_code')} placeholder="HS code" className="w-full px-3 py-3 bg-slate-soft border border-slate-200 rounded-xl font-bold text-secondary" />
            </label>
            <label className="text-xs font-bold text-secondary flex items-center gap-1 whitespace-nowrap">
              <input type="checkbox" checked={filters.verified} onChange={set('verified')} /> Verified only
            </label>
          </div>
        </div>

        {loading ? <Loader2 className="animate-spin mx-auto text-secondary/40" /> : (
          <ul className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {items.map((p) => (
              <li key={p.id} className="bg-white danantara-card rounded-2xl p-5 flex flex-col">
                <div className="flex items-start justify-between gap-2 mb-2">
                  <h2 className="font-black text-secondary">{p.name}</h2>
                  {p.verified && <VerifiedChip badgeId={p.badge_id} />}
                </div>
                <p className="text-xs text-secondary/60 flex-1">{p.description}</p>
                <p className="text-xs text-secondary/50 mt-2">HS {p.hs_code || '-'} · {p.category} · MOQ {p.min_order_qty || '-'}</p>
                <div className="flex items-center justify-between mt-3">
                  <span className="font-black text-accent">USD {p.price_usd?.toFixed(2)}/kg</span>
                  <Link to={`/katalog/${p.id}`} className="text-xs font-black text-secondary hover:underline">Details →</Link>
                </div>
              </li>
            ))}
            {!items.length && <li className="text-sm text-secondary/50">No products found.</li>}
          </ul>
        )}
      </main>
    </div>
  )
}

/** CatalogDetailPage — product detail + "Request Quote" form for buyers (/katalog/:id). */
export function CatalogDetailPage() {
  const { id } = useParams()
  const navigate = useNavigate()
  const { user, isAuthenticated } = useAuth()
  const [p, setP] = useState(null)
  const [form, setForm] = useState({ quantity: '', quantity_unit: 'kg', target_price_usd: '', destination_country: '', incoterm: 'FOB', message: '' })
  const [state, setState] = useState({ sending: false, error: '', done: false })

  useEffect(() => { getCatalogItem(id).then((r) => setP(r.data)).catch(() => setP(false)) }, [id])

  const submit = async (e) => {
    e.preventDefault()
    setState({ sending: true, error: '', done: false })
    try {
      await createRFQ({ ...form, product_id: id, quantity: Number(form.quantity), target_price_usd: form.target_price_usd ? Number(form.target_price_usd) : null })
      setState({ sending: false, error: '', done: true })
    } catch (err) {
      setState({ sending: false, error: err?.response?.data?.detail || 'Failed to send request.', done: false })
    }
  }

  if (p === false) return <main className="pt-28 text-center text-secondary">Product not found.</main>
  if (!p) return <main className="pt-28"><Loader2 className="animate-spin mx-auto text-secondary/40" /></main>
  const f = (k) => (e) => setForm({ ...form, [k]: e.target.value })
  const input = 'w-full px-3 py-3 bg-slate-soft border border-slate-200 rounded-xl font-bold text-secondary'

  return (
    <div className="min-h-screen bg-slate-soft" lang="en">
      <main className="max-w-4xl mx-auto px-4 sm:px-6 pt-24 sm:pt-28 pb-20">
        <Link to="/katalog" className="text-xs font-bold text-secondary/60 flex items-center gap-1 mb-4"><ArrowLeft size={14} /> Back to catalog</Link>
        <div className="bg-white danantara-card rounded-2xl p-6 mb-6">
          <div className="flex flex-wrap items-center gap-3 mb-2">
            <h1 className="text-2xl font-black text-secondary">{p.name}</h1>
            {p.verified && <VerifiedChip badgeId={p.badge_id} />}
          </div>
          <p className="text-sm text-secondary/70 mb-4">{p.description}</p>
          <dl className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-xs">
            {[['Price', `USD ${p.price_usd?.toFixed(2)}/kg`], ['HS code', p.hs_code], ['MOQ', p.min_order_qty], ['Lead time', p.lead_time], ['Origin', p.location], ['Packaging', p.packaging], ['Seller', p.seller_name]].map(([k, v]) => (
              <div key={k}><dt className="text-secondary/50 font-bold">{k}</dt><dd className="font-black text-secondary">{v || '-'}</dd></div>
            ))}
          </dl>
        </div>

        <section className="bg-white danantara-card rounded-2xl p-6" aria-labelledby="rfq-title">
          <h2 id="rfq-title" className="text-lg font-black text-secondary mb-3">Request Quote</h2>
          {!isAuthenticated ? (
            <button type="button" onClick={() => navigate('/login', { state: { from: `/katalog/${id}` } })} className="btn-primary px-6 py-3">Sign in as buyer to request a quote</button>
          ) : user?.role !== 'buyer' ? (
            <p className="text-sm text-secondary/60">Only buyer accounts can request quotes.</p>
          ) : state.done ? (
            <p className="text-sm font-bold text-green-700">Request sent. Track replies in <Link to="/rfq" className="underline">My RFQs</Link>.</p>
          ) : (
            <form onSubmit={submit} className="grid sm:grid-cols-2 gap-3">
              <label className="text-xs font-bold text-secondary">Quantity
                <div className="flex gap-2 mt-1">
                  <input required type="number" min="0.01" step="any" value={form.quantity} onChange={f('quantity')} className={input} />
                  <select value={form.quantity_unit} onChange={f('quantity_unit')} className="px-2 rounded-xl border border-slate-200 font-bold">
                    <option value="kg">kg</option><option value="ton">ton</option><option value="pcs">pcs</option>
                  </select>
                </div>
              </label>
              <label className="text-xs font-bold text-secondary">Target price (USD/unit)
                <input type="number" min="0.01" step="any" value={form.target_price_usd} onChange={f('target_price_usd')} className={`${input} mt-1`} />
              </label>
              <label className="text-xs font-bold text-secondary">Destination country
                <input value={form.destination_country} onChange={f('destination_country')} placeholder="e.g. Germany" className={`${input} mt-1`} />
              </label>
              <label className="text-xs font-bold text-secondary">Incoterm
                <select value={form.incoterm} onChange={f('incoterm')} className={`${input} mt-1`}>
                  {['FOB', 'CIF', 'CFR', 'EXW', 'DAP'].map((x) => <option key={x}>{x}</option>)}
                </select>
              </label>
              <label className="text-xs font-bold text-secondary sm:col-span-2">Message
                <textarea rows={3} value={form.message} onChange={f('message')} className={`${input} mt-1`} />
              </label>
              {state.error && <p role="alert" className="text-sm font-bold text-red-600 sm:col-span-2">{state.error}</p>}
              <button type="submit" disabled={state.sending} className="btn-primary px-6 py-3 flex items-center gap-2 sm:col-span-2 justify-center disabled:opacity-50">
                {state.sending ? <Loader2 size={16} className="animate-spin" /> : <Send size={16} />} Send request
              </button>
            </form>
          )}
        </section>
      </main>
    </div>
  )
}
