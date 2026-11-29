import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowRight, Lock, Route } from 'lucide-react'
import { getNextAction } from '../services/api'

/**
 * NextStepBanner — SATU langkah berikutnya dari Export Journey, ditaruh di akhir setiap fitur
 * agar tidak ada jalan buntu ("habis ini ngapain?").
 *
 * Props:
 *   action     : object | undefined — next_best_action yang sudah ada (mis. dari respons agen); bila kosong, diambil dari API
 *   refreshKey : any — ubah nilainya untuk memuat ulang (mis. tab aktif / hasil baru)
 *   productName: string | undefined — untuk memilih perjalanan produk yang tepat
 *   disabled   : boolean — true: tombol tidak bisa diklik (mis. langkah saat ini belum selesai)
 *   disabledReason: string | undefined — alasan yang ditampilkan saat disabled
 */
export default function NextStepBanner({ action, refreshKey, productName, disabled = false, disabledReason }) {
  const [fetched, setFetched] = useState(null)
  useEffect(() => {
    if (action) return
    let alive = true // abaikan respons usang bila props berubah / komponen dilepas
    getNextAction(productName).then((r) => alive && setFetched(r.data)).catch(() => alive && setFetched(null))
    return () => { alive = false }
  }, [action, productName, refreshKey])

  const a = action || fetched
  if (!a) return null
  return (
    <aside className="mt-6 p-5 rounded-2xl bg-secondary text-white flex flex-col sm:flex-row sm:items-center gap-4" aria-label="Langkah berikutnya">
      <div className="flex-1">
        <p className="text-[11px] font-black uppercase tracking-widest text-white/60 flex items-center gap-1"><Route size={12} /> Langkah berikutnya</p>
        <p className="text-lg font-black">{a.title}</p>
        <p className="text-xs text-white/80">{a.reason}{a.estimated_minutes ? ` · ±${a.estimated_minutes} menit` : ''}</p>
      </div>
      {disabled ? (
        <div className="flex flex-col items-stretch sm:items-end gap-1">
          <button type="button" disabled aria-disabled="true" className="px-5 py-3 rounded-xl bg-accent font-black text-sm flex items-center justify-center gap-2 whitespace-nowrap opacity-50">
            <Lock size={14} /> Lanjut <ArrowRight size={14} />
          </button>
          {disabledReason && <p className="text-[11px] text-white/70">{disabledReason}</p>}
        </div>
      ) : (
        <Link to={a.link || '/perjalanan'} className="px-5 py-3 rounded-xl bg-accent font-black text-sm flex items-center justify-center gap-2 whitespace-nowrap">
          {a.blocked ? <Lock size={14} /> : null}{a.step_key ? 'Lanjut' : 'Lihat perjalanan'} <ArrowRight size={14} />
        </Link>
      )}
    </aside>
  )
}
