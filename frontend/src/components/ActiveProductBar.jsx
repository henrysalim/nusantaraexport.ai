import { useState } from 'react'
import { Package, Pencil, Loader2, Lock } from 'lucide-react'
import { useActiveProduct } from '../context/ActiveProductContext'
import { DESTINATIONS } from '../lib/destinations'

/**
 * ActiveProductBar — menampilkan produk & negara tujuan AKTIF (terkunci) untuk seluruh fitur di Dashboard.
 * Belum ada produk → form singkat untuk memulai. Sudah ada → "Ganti produk" membuat perjalanan baru
 * (produk lama tetap tersimpan di halaman Perjalanan). Tanpa props.
 */
export default function ActiveProductBar() {
  const { hasProduct, product, destinationName, loading, startJourney } = useActiveProduct()
  const [editing, setEditing] = useState(false)
  const [name, setName] = useState('')
  const [dest, setDest] = useState('de')
  const [error, setError] = useState('')

  const submit = async (e) => {
    e.preventDefault()
    setError('')
    try {
      await startJourney({ product_name: name.trim(), destination: dest })
      setEditing(false); setName('')
    } catch (err) { setError(err.message) }
  }

  const showForm = !hasProduct || editing
  const field = 'w-full px-3 py-2.5 bg-white border border-slate-200 rounded-xl text-sm font-bold text-secondary outline-none focus:border-accent'

  return (
    <section aria-label="Produk aktif" className="mb-6 p-4 bg-white border border-slate-200 rounded-2xl shadow-sm">
      {showForm ? (
        <form onSubmit={submit} className="grid gap-3 sm:grid-cols-[1fr_200px_auto] sm:items-end">
          <div className="sm:col-span-3">
            <p className="text-sm font-black text-secondary">{hasProduct ? 'Ganti produk' : 'Mulai dari satu produk'}</p>
            <p className="text-xs text-secondary/60">
              {hasProduct
                ? 'Ini membuat perjalanan ekspor baru. Perjalanan sebelumnya tetap tersimpan di halaman Perjalanan.'
                : 'Isi sekali di sini. Semua fitur akan memakai produk dan negara ini, jadi Anda tidak perlu mengetik ulang.'}
            </p>
          </div>
          <label className="text-xs font-bold text-secondary">Nama produk
            <input required minLength={2} maxLength={200} value={name} onChange={(e) => setName(e.target.value)}
              placeholder="Contoh: kerupuk kemplang 250 g" className={`${field} mt-1`} />
          </label>
          <label className="text-xs font-bold text-secondary">Negara tujuan
            <select value={dest} onChange={(e) => setDest(e.target.value)} className={`${field} mt-1`}>
              {DESTINATIONS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </select>
          </label>
          <div className="flex gap-2">
            <button type="submit" disabled={loading || name.trim().length < 2} className="btn-primary px-5 py-2.5 text-sm disabled:opacity-50 flex items-center gap-2">
              {loading && <Loader2 size={14} className="animate-spin" />} Mulai
            </button>
            {hasProduct && (
              <button type="button" onClick={() => { setEditing(false); setError('') }}
                className="px-4 py-2.5 rounded-xl border border-slate-200 text-sm font-bold text-secondary">Batal</button>
            )}
          </div>
          {error && <p role="alert" className="sm:col-span-3 text-sm font-bold text-red-600">{error}</p>}
        </form>
      ) : (
        <div className="flex flex-wrap items-center gap-3">
          <span className="w-9 h-9 rounded-xl bg-accent-light text-accent flex items-center justify-center shrink-0"><Package size={18} /></span>
          <div className="flex-1 min-w-[180px]">
            <p className="text-[11px] font-black uppercase tracking-widest text-secondary/40 flex items-center gap-1">
              <Lock size={10} /> Produk aktif
            </p>
            <p className="text-sm font-black text-secondary">{product} <span className="text-secondary/40">→</span> {destinationName}</p>
          </div>
          <button type="button" onClick={() => setEditing(true)}
            className="px-3 py-2 rounded-xl border border-slate-200 text-xs font-bold text-secondary flex items-center gap-1.5 hover:border-slate-300">
            <Pencil size={12} /> Ganti produk
          </button>
        </div>
      )}
    </section>
  )
}
