import { Loader } from 'lucide-react'

/**
 * PageLoader — spinner loading standar (gaya halaman /profil).
 *
 * @param {Object} props
 * @param {boolean} [props.fullPage=true] - true: isi satu layar penuh (min-h-screen, bg slate-soft).
 *   false: hanya blok spinner di tengah, untuk loader level section.
 * @param {string} [props.className=''] - class tambahan (mis. padding vertikal untuk varian section).
 * @param {number} [props.size=40] - ukuran ikon spinner.
 */
export default function PageLoader({ fullPage = true, className = '', size = 40 }) {
  const wrapper = fullPage
    ? 'min-h-screen bg-slate-soft flex items-center justify-center'
    : 'flex items-center justify-center'
  return (
    <div className={`${wrapper} ${className}`.trim()} role="status" aria-live="polite">
      <Loader className="animate-spin text-accent" size={size} aria-hidden="true" />
      <span className="sr-only">Memuat...</span>
    </div>
  )
}
