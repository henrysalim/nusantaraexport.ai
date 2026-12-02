import { useEffect, useState } from 'react'
import { Camera, Loader2, Tag, CheckCircle2, AlertTriangle, XCircle, Sparkles, Download, ImageOff, X } from 'lucide-react'
import ListenButton from './ListenButton'
import { useActiveProduct } from '../context/ActiveProductContext'
import { analyzeProductPhoto, createPackagingConcept, downloadPackagingConceptPDF, conceptImageUrl } from '../services/api'

const DESTINATIONS = [
  { value: 'de', label: 'Jerman' }, { value: 'us', label: 'Amerika Serikat' }, { value: 'jp', label: 'Jepang' },
  { value: 'cn', label: 'Tiongkok' }, { value: 'au', label: 'Australia' }, { value: 'kr', label: 'Korea Selatan' },
  { value: 'sg', label: 'Singapura' }, { value: 'nl', label: 'Belanda' }, { value: 'gb', label: 'Inggris' },
]

const STATUS = {
  pass: { cls: 'bg-green-50 border-green-200 text-green-800', Icon: CheckCircle2, label: 'Sesuai' },
  warning: { cls: 'bg-yellow-50 border-yellow-200 text-yellow-800', Icon: AlertTriangle, label: 'Belum jelas' },
  fail: { cls: 'bg-red-50 border-red-200 text-red-700', Icon: XCircle, label: 'Kurang' },
}

const MAX_MB = 5

/**
 * PhotoAnalyzer — unggah/ambil foto produk (atau deskripsi saja) → HS Code + audit kemasan,
 * lalu "Buat konsep kemasan ideal" (spesifikasi + checklist + mockup AI + PDF).
 * Tanpa props.
 */
export default function PhotoAnalyzer() {
  const [files, setFiles] = useState([])
  const [previews, setPreviews] = useState([])
  const { product: activeProduct, destination: activeDest } = useActiveProduct()
  const [typedDesc, setDescription] = useState(null)
  const [typedDest, setDestination] = useState(null)
  // Deskripsi & negara terisi dari produk aktif (masih bisa ditambah detail kemasan)
  const description = typedDesc ?? activeProduct
  const destination = typedDest ?? (DESTINATIONS.some((d) => d.value === activeDest) ? activeDest : 'de')
  const [netWeight, setNetWeight] = useState('')
  const [brand, setBrand] = useState('')
  const [loading, setLoading] = useState(false)
  const [conceptLoading, setConceptLoading] = useState(false)
  const [downloadingPdf, setDownloadingPdf] = useState(false)
  const [analysis, setAnalysis] = useState(null)
  const [concept, setConcept] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    const urls = files.map((f) => URL.createObjectURL(f))
    setPreviews(urls)
    return () => urls.forEach((u) => URL.revokeObjectURL(u))
  }, [files])

  const onPick = (e) => {
    const picked = Array.from(e.target.files || [])
    const bad = picked.find((f) => !['image/jpeg', 'image/png'].includes(f.type) || f.size > MAX_MB * 1024 * 1024)
    if (bad) { setError(`"${bad.name}" harus JPG/PNG dan maksimal ${MAX_MB} MB.`); return }
    setError('')
    setFiles((prev) => [...prev, ...picked].slice(0, 4))
    e.target.value = ''
  }

  const errMsg = (e, fallback) => e?.response?.data?.detail || fallback

  const analyze = async () => {
    if (!files.length && description.trim().length < 3) { setError('Unggah foto atau isi deskripsi produk.'); return }
    setLoading(true); setError(''); setAnalysis(null); setConcept(null)
    try {
      const fd = new FormData()
      files.forEach((f) => fd.append('files', f))
      fd.append('description', description.trim())
      fd.append('destination', destination)
      const res = await analyzeProductPhoto(fd)
      setAnalysis(res.data)
    } catch (e) {
      setError(errMsg(e, 'Analisis gagal. Coba lagi.'))
    } finally { setLoading(false) }
  }

  const makeConcept = async () => {
    setConceptLoading(true); setError('')
    try {
      const res = await createPackagingConcept({
        analysis_id: analysis.analysis_id, net_weight: netWeight || undefined, brand: brand || undefined, n_images: 2,
      })
      setConcept(res.data)
    } catch (e) {
      setError(errMsg(e, 'Gagal membuat konsep kemasan.'))
    } finally { setConceptLoading(false) }
  }

  const downloadPdf = async () => {
    if (downloadingPdf) return
    setDownloadingPdf(true)
    try {
      const res = await downloadPackagingConceptPDF(concept.concept_id)
      const url = URL.createObjectURL(res.data)
      const a = document.createElement('a')
      a.href = url; a.download = `konsep_kemasan_${concept.product}.pdf`; a.click()
      URL.revokeObjectURL(url)
    } catch { setError('Gagal mengunduh PDF.') }
    finally { setDownloadingPdf(false) }
  }

  const hs = analysis?.hs
  const pkg = analysis?.packaging

  return (
    <div className="bg-white danantara-card rounded-2xl sm:rounded-[2rem] p-4 sm:p-8">
      <div className="flex items-center gap-3 mb-6">
        <div className="w-10 h-10 bg-secondary rounded-xl flex items-center justify-center text-white"><Camera size={20} /></div>
        <div>
          <h2 className="text-xl font-black text-secondary">Foto Produk → HS Code & Kemasan</h2>
          <p className="text-xs text-secondary/50 font-medium">Foto kemasan Anda, atau tulis deskripsi bila belum punya kemasan.</p>
        </div>
      </div>

      <div className="grid sm:grid-cols-2 gap-4">
        <div>
          <label htmlFor="photo-input" className="block text-sm font-bold text-secondary mb-2">Foto produk/kemasan (maks. 4)</label>
          <input id="photo-input" type="file" accept="image/jpeg,image/png" capture="environment" multiple onChange={onPick}
            className="block w-full text-sm text-secondary file:mr-3 file:py-2 file:px-4 file:rounded-xl file:border-0 file:bg-accent file:text-white file:font-bold" />
          {previews.length > 0 && (
            <div className="flex gap-2 mt-3 flex-wrap">
              {previews.map((u, i) => (
                <div key={u} className="relative">
                  <img src={u} alt={`Pratinjau foto ${i + 1}`} className="w-20 h-20 object-cover rounded-xl border border-slate-200" />
                  <button type="button" aria-label={`Hapus foto ${i + 1}`} onClick={() => setFiles((p) => p.filter((_, j) => j !== i))}
                    className="absolute -top-2 -right-2 bg-white border border-slate-200 rounded-full p-0.5"><X size={12} /></button>
                </div>
              ))}
            </div>
          )}
        </div>
        <div className="space-y-3">
          <div>
            <label htmlFor="photo-desc" className="block text-sm font-bold text-secondary mb-2">Deskripsi produk</label>
            <input id="photo-desc" value={description} onChange={(e) => setDescription(e.target.value)} placeholder="Contoh: kopi bubuk 250g"
              className="w-full px-4 py-3 bg-slate-soft border border-slate-200 rounded-xl font-bold text-secondary outline-none focus:border-accent" />
          </div>
          <div>
            <label htmlFor="photo-dest" className="block text-sm font-bold text-secondary mb-2">Negara tujuan</label>
            <select id="photo-dest" value={destination} onChange={(e) => setDestination(e.target.value)}
              className="w-full px-4 py-3 bg-slate-soft border border-slate-200 rounded-xl font-bold text-secondary">
              {DESTINATIONS.map((d) => <option key={d.value} value={d.value}>{d.label}</option>)}
            </select>
          </div>
        </div>
      </div>

      <button type="button" onClick={analyze} disabled={loading} className="btn-primary px-6 py-3 mt-5 flex items-center gap-2 disabled:opacity-50">
        {loading ? <Loader2 size={18} className="animate-spin" /> : <Camera size={18} />}
        {loading ? 'Menganalisis...' : 'Analisis'}
      </button>

      {error && <div role="alert" className="p-4 bg-red-50 border border-red-200 rounded-2xl mt-4 text-sm font-bold text-red-600">{error}</div>}

      {analysis && (
        <section className="mt-8 space-y-5 animate-fadeInUp" aria-live="polite">
          <div className="p-5 rounded-2xl border border-slate-200">
            <div className="flex items-center gap-2 mb-2"><Tag size={18} className="text-accent" /><h3 className="font-black text-secondary">HS Code</h3></div>
            <p className="text-2xl font-black text-secondary">{hs?.code || 'Belum dapat ditentukan'}</p>
            <p className="text-xs text-secondary/60">{hs?.description}</p>
            <p className="text-xs text-secondary/60 mt-1">Keyakinan {Math.round((hs?.confidence || 0) * 100)}% · {hs?.data_source}</p>
            {hs?.needs_human_review && (
              <span className="inline-block mt-2 text-[11px] font-black px-2 py-1 rounded-full bg-yellow-100 text-yellow-800">Perlu verifikasi manusia</span>
            )}
          </div>

          <div>
            <h3 className="font-black text-secondary mb-1">Audit kemasan untuk {analysis.destination_name}: {pkg.score}/100</h3>
            {!analysis.has_packaging && <p className="text-xs text-secondary/60 mb-2">Belum ada foto kemasan, jadi semua elemen wajib dianggap belum terpenuhi.</p>}
            {pkg.vision_summary && <p className="text-xs text-secondary/70 mb-2">{pkg.vision_summary}</p>}
            <ul className="grid sm:grid-cols-2 gap-2">
              {pkg.findings.map((f) => {
                const st = STATUS[f.status] || STATUS.warning
                return (
                  <li key={f.item} className={`p-3 rounded-xl border text-xs ${st.cls}`}>
                    <p className="font-black flex items-center gap-1"><st.Icon size={14} /> {f.item} — {st.label}</p>
                    <p className="opacity-80">{f.note}</p>
                  </li>
                )
              })}
            </ul>
          </div>

          {analysis.needs_concept && (
            <div className="p-5 rounded-2xl bg-slate-soft border border-slate-200">
              <h3 className="font-black text-secondary mb-3">Buat konsep kemasan ideal</h3>
              <div className="grid sm:grid-cols-2 gap-3 mb-3">
                <input aria-label="Berat bersih" value={netWeight} onChange={(e) => setNetWeight(e.target.value)} placeholder="Berat bersih, mis. 250 g"
                  className="px-4 py-3 bg-white border border-slate-200 rounded-xl font-bold text-secondary" />
                <input aria-label="Merek" value={brand} onChange={(e) => setBrand(e.target.value)} placeholder="Merek (opsional)"
                  className="px-4 py-3 bg-white border border-slate-200 rounded-xl font-bold text-secondary" />
              </div>
              <button type="button" onClick={makeConcept} disabled={conceptLoading} className="btn-primary px-6 py-3 flex items-center gap-2 disabled:opacity-50">
                {conceptLoading ? <Loader2 size={18} className="animate-spin" /> : <Sparkles size={18} />}
                {conceptLoading ? 'Membuat konsep...' : 'Buat konsep kemasan ideal'}
              </button>
            </div>
          )}
        </section>
      )}

      {concept && (
        <section className="mt-8 space-y-5 animate-fadeInUp">
          <p className="p-3 rounded-xl bg-yellow-50 border border-yellow-200 text-xs font-bold text-yellow-800">{concept.disclaimer}</p>
          <div className="grid lg:grid-cols-2 gap-5">
            <div>
              <h3 className="font-black text-secondary mb-3">Mockup AI</h3>
              {concept.images.length > 0 ? (
                <div className="grid grid-cols-2 gap-2">
                  {concept.images.map((src, i) => (
                    <img key={src} src={conceptImageUrl(src)} alt={`Mockup kemasan AI ${i + 1}`} className="rounded-xl border border-slate-200 w-full" />
                  ))}
                </div>
              ) : (
                <div className="p-6 rounded-xl border border-dashed border-slate-300 text-center text-xs text-secondary/60">
                  <ImageOff className="mx-auto mb-2" size={24} />{concept.image_message}
                </div>
              )}
            </div>
            <div>
              <h3 className="font-black text-secondary mb-3">Teks label yang benar</h3>
              <ul className="space-y-2">
                {concept.spec.label_elements.map((e) => (
                  <li key={e.element} className="p-3 rounded-xl border border-slate-200 text-xs">
                    <p className="font-black text-secondary">{e.element}</p>
                    <p className="text-secondary">{e.text}</p>
                    <p className="text-secondary/50">{e.reason}{e.source ? ` (${e.source})` : ''}</p>
                  </li>
                ))}
              </ul>
            </div>
          </div>
          <div>
            <div className="flex items-center justify-between gap-2 mb-2">
              <h3 className="font-black text-secondary">Checklist kepatuhan</h3>
              <ListenButton text={concept.checklist.map((c) => `${c.item}: ${c.covered ? 'sudah ada' : 'belum ada'}`).join('\n')} />
            </div>
            <ul className="space-y-1">
              {concept.checklist.map((c) => (
                <li key={c.item} className="text-xs flex items-center gap-2">
                  {c.covered ? <CheckCircle2 size={14} className="text-green-600" /> : <XCircle size={14} className="text-red-500" />}
                  <span className="font-bold text-secondary">{c.item}</span>
                  <span className="text-secondary/50">{c.regulation_ref}</span>
                </li>
              ))}
            </ul>
          </div>
          <p className="text-xs text-secondary/60">
            {concept.spec.packaging_type} · {concept.spec.material} · Bahasa label: {concept.spec.label_language} · Kuota hari ini {concept.quota.used}/{concept.quota.limit}
          </p>
          <button type="button" onClick={downloadPdf} disabled={downloadingPdf} className="px-5 py-3 rounded-xl border border-slate-200 font-bold text-secondary flex items-center gap-2 disabled:opacity-60">
            {downloadingPdf ? <Loader2 size={16} className="animate-spin" /> : <Download size={16} />} {downloadingPdf ? 'Mengunduh...' : 'Unduh PDF spesifikasi'}
          </button>
        </section>
      )}
    </div>
  )
}
