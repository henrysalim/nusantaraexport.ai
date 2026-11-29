import { useState } from 'react'
import { Loader2, TrendingUp, Info } from 'lucide-react'
import { getMarketOpportunity } from '../services/api'

const COMPONENT_LABEL = {
  market_size: 'Ukuran pasar', trend: 'Tren impor', share_gap: 'Celah pangsa Indonesia',
  regulatory: 'Kemudahan regulasi', margin: 'Margin',
}
const fmtUsd = (v) => (v == null ? '-' : v >= 1e9 ? `USD ${(v / 1e9).toFixed(2)} M` : `USD ${(v / 1e6).toFixed(1)} jt`)
const pct = (v, d = 1) => (v == null ? '-' : `${(v * 100).toFixed(d)}%`)
const idr = (v) => (v == null ? '-' : `Rp ${Math.round(v).toLocaleString('id-ID')}`)

/**
 * MarketOpportunityV2 — peringkat top-5 negara tujuan dengan skor transparan (rumus tertimbang),
 * komponen skor, sumber & tahun per angka, label data live vs cadangan, dan margin/ROI bila HPP diisi.
 * Tanpa props.
 */
export default function MarketOpportunityV2() {
  const [form, setForm] = useState({ hs_code: '', product_name: '', hpp_idr_per_kg: '', market_price_usd_per_kg: '', tariff_pct: '' })
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const f = (k) => (e) => setForm({ ...form, [k]: e.target.value })
  const num = (v) => (v === '' ? null : Number(String(v).replace(/\./g, '').replace(',', '.')))

  const run = async () => {
    setLoading(true); setError(''); setData(null)
    try {
      const r = await getMarketOpportunity({
        hs_code: form.hs_code, product_name: form.product_name || 'produk',
        hpp_idr_per_kg: num(form.hpp_idr_per_kg), market_price_usd_per_kg: num(form.market_price_usd_per_kg),
        tariff_pct: num(form.tariff_pct) || 0,
      })
      setData(r.data)
    } catch (e) {
      setError(e?.response?.data?.detail || 'Gagal menganalisis peluang pasar.')
    } finally { setLoading(false) }
  }

  const input = 'w-full px-3 py-2 bg-slate-soft border border-slate-200 rounded-xl font-bold text-secondary text-sm'
  return (
    <section className="flex flex-col gap-4" aria-labelledby="mo2-title">
      <h3 id="mo2-title" className="text-lg font-black text-secondary flex items-center gap-2"><TrendingUp size={18} /> Negara tujuan terbaik (per negara)</h3>
      <div className="grid sm:grid-cols-5 gap-2">
        <label className="text-xs font-bold text-secondary">HS Code (6 digit)<input value={form.hs_code} onChange={f('hs_code')} placeholder="0901.21" className={input} /></label>
        <label className="text-xs font-bold text-secondary">Produk<input value={form.product_name} onChange={f('product_name')} placeholder="kopi sangrai" className={input} /></label>
        <label className="text-xs font-bold text-secondary">HPP (Rp/kg)<input value={form.hpp_idr_per_kg} onChange={f('hpp_idr_per_kg')} placeholder="opsional" className={input} /></label>
        <label className="text-xs font-bold text-secondary">Harga pasar (USD/kg)<input value={form.market_price_usd_per_kg} onChange={f('market_price_usd_per_kg')} placeholder="otomatis" className={input} /></label>
        <label className="text-xs font-bold text-secondary">Bea masuk (%)<input value={form.tariff_pct} onChange={f('tariff_pct')} placeholder="0" className={input} /></label>
      </div>
      <button type="button" onClick={run} disabled={loading || form.hs_code.replace(/\D/g, '').length < 6} className="btn-primary px-5 py-3 self-start flex items-center gap-2 disabled:opacity-50">
        {loading && <Loader2 size={16} className="animate-spin" />} Cari negara tujuan
      </button>
      {error && <p role="alert" className="text-sm font-bold text-red-600">{error}</p>}

      {data && (
        <div className="space-y-4" aria-live="polite">
          <p className="text-xs text-secondary/60 flex items-start gap-1"><Info size={14} className="shrink-0" />{data.method_note} Bobot: {Object.entries(data.weights).map(([k, v]) => `${COMPONENT_LABEL[k]} ${Math.round(v * 100)}%`).join(', ')}.</p>
          {data.ai_summary && <p className="p-4 rounded-xl bg-slate-soft text-sm text-secondary">{data.ai_summary}</p>}
          <ol className="space-y-3">
            {data.top.map((c, i) => (
              <li key={c.country} className="p-4 rounded-2xl border border-slate-200">
                <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
                  <p className="font-black text-secondary">{i + 1}. {c.country_name}</p>
                  <div className="flex items-center gap-2">
                    <span className={`text-[10px] font-black px-2 py-0.5 rounded-full ${c.live_data ? 'bg-green-100 text-green-800' : 'bg-yellow-100 text-yellow-800'}`}>{c.live_data ? 'data live' : 'data cadangan'}</span>
                    <span className="text-lg font-black text-accent">{c.score}</span>
                  </div>
                </div>
                <div className="space-y-1 mb-3">
                  {Object.entries(c.components).map(([k, v]) => (
                    <div key={k} className="flex items-center gap-2 text-[11px]">
                      <span className="w-40 text-secondary/70">{COMPONENT_LABEL[k]} {c.weights_used[k] != null ? `(${Math.round(c.weights_used[k] * 100)}%)` : '(tidak dihitung)'}</span>
                      <div className="flex-1 h-2 bg-slate-100 rounded-full overflow-hidden" role="img" aria-label={`${COMPONENT_LABEL[k]} ${v == null ? 'tidak ada data' : Math.round(v * 100)}`}>
                        <div className="h-full bg-accent" style={{ width: `${v == null ? 0 : v * 100}%` }} />
                      </div>
                      <span className="w-8 text-right font-bold text-secondary">{v == null ? '-' : Math.round(v * 100)}</span>
                    </div>
                  ))}
                </div>
                <ul className="text-[11px] text-secondary/70 grid sm:grid-cols-2 gap-x-4">
                  <li>Impor: <b>{fmtUsd(c.facts.import_usd?.value)}</b> ({c.facts.import_usd?.year ?? '-'})</li>
                  <li>Pangsa Indonesia: <b>{pct(c.facts.idn_share?.value, 2)}</b></li>
                  <li>Tren (CAGR {c.facts.cagr?.years ?? '-'}): <b>{pct(c.facts.cagr?.value)}</b></li>
                  <li>Harga impor rata-rata: <b>{c.facts.avg_import_price_usd_kg?.value ? `USD ${c.facts.avg_import_price_usd_kg.value}/kg` : '-'}</b></li>
                  <li>Elemen kemasan wajib: <b>{c.required_packaging_items}</b></li>
                  {c.margin && <li>Margin: <b>{pct(c.margin.margin)}</b> · ROI <b>{pct(c.margin.roi)}</b> · laba {idr(c.margin.profit_idr_kg)}/kg</li>}
                </ul>
                <p className="text-[10px] text-secondary/40 mt-2">Sumber: {c.facts.import_usd?.source}</p>
                {c.notes.length > 0 && <p className="text-[10px] text-secondary/50">{c.notes.join(' ')}</p>}
              </li>
            ))}
          </ol>
          {data.top[0]?.margin && <p className="text-[10px] text-secondary/40">Asumsi margin: {data.top[0].margin.assumptions.join('; ')}.</p>}
        </div>
      )}
    </section>
  )
}
