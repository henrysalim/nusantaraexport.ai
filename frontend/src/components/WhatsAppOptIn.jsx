import { useEffect, useState } from 'react'
import { MessageCircle, Loader2 } from 'lucide-react'
import { getWhatsAppOptIn, setWhatsAppOptIn } from '../services/api'

/**
 * WhatsAppOptIn — persetujuan eksplisit notifikasi WhatsApp (RFQ baru, pembeli cocok, pengingat).
 * Tanpa props.
 */
export default function WhatsAppOptIn() {
  const [state, setState] = useState(null)
  const [phone, setPhone] = useState('')
  const [msg, setMsg] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    getWhatsAppOptIn().then((r) => { setState(r.data); setPhone(r.data.phone || '') }).catch(() => setState({ opt_in: false }))
  }, [])

  const save = async (optIn) => {
    if (busy) return
    setBusy(true); setMsg('')
    try { const r = await setWhatsAppOptIn({ opt_in: optIn, phone }); setState(r.data); setMsg(optIn ? 'Notifikasi WhatsApp aktif.' : 'Notifikasi WhatsApp dimatikan.') }
    catch (e) { setMsg(e?.response?.data?.detail || 'Gagal menyimpan.') }
    finally { setBusy(false) }
  }

  if (!state) return null
  return (
    <section className="bg-white danantara-card rounded-2xl p-5 mt-6" aria-labelledby="wa-optin-title">
      <h2 id="wa-optin-title" className="font-black text-secondary flex items-center gap-2"><MessageCircle size={18} /> Notifikasi WhatsApp</h2>
      <p className="text-xs text-secondary/60 mb-3">
        Kabari saya lewat WhatsApp saat ada permintaan penawaran baru atau pembeli yang cocok. Maksimal {state.max_per_day ?? 3} pesan per hari. Bisa dimatikan kapan saja.
      </p>
      <div className="flex flex-wrap gap-2">
        <label htmlFor="wa-phone" className="sr-only">Nomor WhatsApp</label>
        <input id="wa-phone" value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="0812xxxxxxx"
          className="flex-1 min-w-[180px] px-3 py-2 border border-slate-200 rounded-xl font-bold text-secondary" />
        {state.opt_in ? (
          <button type="button" disabled={busy} onClick={() => save(false)} className="px-4 py-2 rounded-xl border border-slate-200 text-sm font-bold flex items-center gap-2 disabled:opacity-60">{busy && <Loader2 size={16} className="animate-spin" aria-hidden="true" />} Matikan</button>
        ) : (
          <button type="button" disabled={busy} onClick={() => save(true)} className="btn-primary px-4 py-2 text-sm">{busy && <Loader2 size={16} className="animate-spin" aria-hidden="true" />} Saya setuju, aktifkan</button>
        )}
      </div>
      <p className="text-xs font-bold mt-2 text-secondary/70" aria-live="polite">{state.opt_in ? `Aktif untuk ${state.phone}. ` : ''}{msg}</p>
    </section>
  )
}
