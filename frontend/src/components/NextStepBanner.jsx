import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowRight, Lock, Route } from 'lucide-react'
import { getNextAction } from '../services/api'
import { useSubscription } from '../context/SubscriptionContext'
import { featureOfTab, lockReason } from '../lib/featureAccess'

/**
 * NextStepBanner — SATU langkah berikutnya dari Export Journey. Ditampilkan satu kali per halaman
 * (di DemoPage), bukan di setiap fitur, supaya tidak muncul ganda.
 *
 * Props:
 *   refreshKey : any — ubah nilainya untuk memuat ulang (mis. setelah agen selesai / pindah tab)
 *   productName: string | undefined — memilih perjalanan produk yang tepat
 *   currentTab : string | undefined — tab aktif; bila tujuannya tab yang sama, tombol mengarah ke Perjalanan
 *   disabled   : boolean — true: tombol tidak bisa diklik (langkah pada tab ini belum selesai)
 *   disabledReason: string | undefined — alasan yang ditampilkan saat disabled
 */
export default function NextStepBanner({ refreshKey, productName, currentTab, disabled = false, disabledReason }) {
  const [action, setAction] = useState(null)
  const { tier } = useSubscription()
  useEffect(() => {
    let alive = true // abaikan respons usang bila props berubah / komponen dilepas
    getNextAction(productName).then((r) => alive && setAction(r.data)).catch(() => alive && setAction(null))
    return () => { alive = false }
  }, [productName, refreshKey])

  if (!action) return null
  const link = action.link || '/perjalanan'
  const tab = (link.split('tab=')[1] || '').split('&')[0]
  // Tujuan sama dengan tab yang sedang dibuka → arahkan ke Perjalanan, bukan memuat ulang halaman yang sama
  const sameTab = tab && tab === currentTab
  const to = sameTab ? '/perjalanan' : link
  const reasonLocked = tab ? lockReason(featureOfTab(tab), tier) : null
  const label = sameTab ? 'Lihat perjalanan' : (action.link_label || 'Lanjut')

  return (
    <aside className="mt-8 p-5 rounded-2xl bg-secondary text-white" aria-label="Langkah berikutnya">
      <div className="flex flex-col sm:flex-row sm:items-center gap-4">
        <div className="flex-1 min-w-0">
          <p className="text-[11px] font-black uppercase tracking-widest text-white/60 flex items-center gap-1"><Route size={12} /> Langkah berikutnya</p>
          <p className="text-lg font-black">{action.title}</p>
          <p className="text-xs text-white/80">{action.reason}{action.estimated_minutes ? ` · ±${action.estimated_minutes} menit` : ''}</p>
          {reasonLocked && !sameTab && (
            <p className="text-xs font-bold text-amber-300 mt-2 flex items-start gap-1.5">
              <Lock size={12} className="mt-0.5 shrink-0" /> Fitur ini terkunci. {reasonLocked}
            </p>
          )}
        </div>
        {disabled ? (
          <div className="flex flex-col items-stretch sm:items-end gap-1">
            <button type="button" disabled aria-disabled="true" className="px-5 py-3 rounded-xl bg-accent font-black text-sm flex items-center justify-center gap-2 whitespace-nowrap opacity-50">
              <Lock size={14} /> Lanjut <ArrowRight size={14} />
            </button>
            {disabledReason && <p className="text-[11px] text-white/70">{disabledReason}</p>}
          </div>
        ) : (
          <Link to={reasonLocked && !sameTab ? '/langganan' : to}
            className="px-5 py-3 rounded-xl bg-accent font-black text-sm flex items-center justify-center gap-2 whitespace-nowrap">
            {reasonLocked && !sameTab ? <>Lihat paket <ArrowRight size={14} /></> : <>{label} <ArrowRight size={14} /></>}
          </Link>
        )}
      </div>
    </aside>
  )
}
