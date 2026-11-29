import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { ShieldCheck, ShieldAlert, ShieldX, Loader2 } from 'lucide-react'
import { verifyBadge, badgeQrUrl } from '../services/api'

const STATUS = {
  valid: { Icon: ShieldCheck, cls: 'bg-green-50 border-green-300 text-green-800', title: 'Badge VALID', desc: 'Data badge utuh dan ditandatangani NusantaraExport.AI.' },
  dimodifikasi: { Icon: ShieldX, cls: 'bg-red-50 border-red-300 text-red-700', title: 'Data TELAH DIUBAH', desc: 'Isi badge tidak cocok dengan tanda tangan aslinya. Jangan dipercaya.' },
  dicabut: { Icon: ShieldX, cls: 'bg-red-50 border-red-300 text-red-700', title: 'Badge DICABUT', desc: 'Badge ini sudah tidak berlaku.' },
  kedaluwarsa: { Icon: ShieldAlert, cls: 'bg-yellow-50 border-yellow-300 text-yellow-800', title: 'Badge KEDALUWARSA', desc: 'Masa berlaku badge sudah habis.' },
  tidak_ditemukan: { Icon: ShieldAlert, cls: 'bg-slate-50 border-slate-300 text-secondary', title: 'Badge tidak ditemukan', desc: 'Periksa kembali tautan atau QR.' },
}

/** VerifyBadgePage — halaman publik verifikasi badge (/verifikasi/:id), dibuka dari QR. */
export default function VerifyBadgePage() {
  const { id } = useParams()
  const [data, setData] = useState(null)

  useEffect(() => {
    verifyBadge(id).then((r) => setData(r.data)).catch(() => setData({ status: 'tidak_ditemukan' }))
  }, [id])

  if (!data) return <main className="pt-28"><Loader2 className="animate-spin mx-auto text-secondary/40" /></main>
  const st = STATUS[data.status] || STATUS.tidak_ditemukan
  const fmt = (d) => (d ? new Date(d).toLocaleDateString('id-ID', { day: 'numeric', month: 'long', year: 'numeric' }) : '-')

  return (
    <div className="min-h-screen bg-slate-soft">
      <main className="max-w-xl mx-auto px-4 pt-24 sm:pt-28 pb-20">
        <div className={`rounded-2xl border-2 p-6 text-center ${st.cls}`} role="status">
          <st.Icon size={48} className="mx-auto mb-2" />
          <h1 className="text-2xl font-black">{st.title}</h1>
          <p className="text-sm font-bold">{st.desc}</p>
        </div>
        {data.summary && (
          <div className="bg-white danantara-card rounded-2xl p-6 mt-4 space-y-2 text-sm">
            <p><b>Produk:</b> {data.summary.product_name}</p>
            <p><b>HS Code:</b> {data.summary.hs_code}</p>
            <p><b>Skor kesiapan dokumen:</b> {data.summary.readiness_score}/100 (tujuan: {String(data.summary.destination).toUpperCase()})</p>
            {data.audit_summary && <p><b>Audit kemasan:</b> skor {data.audit_summary.compliance_score ?? '-'}, temuan kritis {data.audit_summary.critical_findings}</p>}
            <p><b>Diterbitkan:</b> {fmt(data.issued_at)} · <b>Berlaku hingga:</b> {fmt(data.expires_at)}</p>
            {data.revoked_reason && <p><b>Alasan dicabut:</b> {data.revoked_reason}</p>}
            <p className="text-[11px] text-secondary/50 break-all">SHA-256: {data.payload_hash}</p>
            <img src={badgeQrUrl(id)} alt="QR verifikasi badge" className="w-32 h-32 mx-auto mt-3" />
            <p className="text-[11px] text-secondary/50 text-center">Diverifikasi dengan hash SHA-256 dan tanda tangan HMAC (bukan blockchain).</p>
          </div>
        )}
      </main>
    </div>
  )
}
