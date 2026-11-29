import { Lock } from 'lucide-react'

/** ProductLockNote — catatan kecil di bawah kolom produk yang terkunci ke produk aktif. Tanpa props. */
export default function ProductLockNote() {
  return (
    <p className="mt-1.5 text-[11px] font-medium text-secondary/50 flex items-center gap-1">
      <Lock size={10} /> Terkunci ke produk aktif. Ganti lewat bagian “Produk aktif” di atas.
    </p>
  )
}
