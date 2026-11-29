import { useEffect, useState } from 'react'
import { FlaskConical } from 'lucide-react'
import { getEvalResults } from '../services/api'

const pct = (v) => (v == null ? '-' : `${Math.round(v * 100)}%`)

/**
 * EvalResultsCard — ringkasan evaluasi AI terukur (server/eval/results.json), apa adanya,
 * termasuk jumlah kasus gagal dan catatan keterbatasan dataset. Tanpa props.
 */
export default function EvalResultsCard() {
  const [d, setD] = useState(null)
  useEffect(() => { getEvalResults().then((r) => setD(r.data)).catch(() => setD({ available: false })) }, [])
  if (!d) return null
  if (!d.available) return <p className="text-sm text-secondary/60">Evaluasi belum dijalankan.</p>
  const s = d.sections
  const rows = [
    ['HS Code', s.hs_code.n, 'Akurasi 4 digit', s.hs_code.acc4, s.hs_code.latency],
    ['', '', 'Akurasi 6 digit', s.hs_code.acc6, null],
    ['', s.hs_code.n_unambiguous, '6 digit (kasus tidak ambigu)', s.hs_code.acc6_unambiguous, null],
    ['Regulasi (RAG)', s.regulation.n, 'Sumber acuan terambil', s.regulation.retrieval_hit, s.regulation.latency],
    ['', '', 'Jawaban sesuai acuan', s.regulation.answer_match, null],
    ['', '', 'Sitasi valid', s.regulation.citation_valid, null],
    ...(s.traps ? [['Pertanyaan jebakan', s.traps.n, 'Menolak menebak dengan benar', s.traps.refusal_correct, s.traps.latency]] : []),
  ]
  return (
    <section className="bg-white rounded-2xl p-6 mb-8 border border-slate-200" aria-labelledby="eval-title">
      <h2 id="eval-title" className="text-xl font-black text-secondary flex items-center gap-2 mb-1"><FlaskConical size={20} /> Evaluasi AI terukur</h2>
      <p className="text-xs text-secondary/60 mb-4">Set <b>{d.split}</b> · dijalankan {String(d.started_at).slice(0, 10)} · model {d.gemini_model}. Angka dilaporkan apa adanya, termasuk yang buruk.</p>
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead><tr className="text-left text-xs text-secondary/50"><th className="py-1">Modul</th><th>N</th><th>Metrik</th><th>Hasil</th><th>Latensi p50/p95</th></tr></thead>
          <tbody>
            {rows.map((r, i) => (
              <tr key={i} className="border-t border-slate-100">
                <td className="py-2 font-bold text-secondary">{r[0]}</td><td>{r[1]}</td><td className="text-secondary/80">{r[2]}</td>
                <td className="font-black text-accent">{pct(r[3])}</td><td className="text-xs">{r[4] ? `${r[4].p50}s / ${r[4].p95}s` : ''}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="text-xs text-secondary/60 mt-3">
        Kasus gagal: HS {s.hs_code.failures_count}, regulasi {s.regulation.failures_count}{s.traps ? `, jebakan ${s.traps.failures_count}` : ''} (daftar lengkap di server/eval/results.md).
      </p>
      <ul className="text-[11px] text-secondary/50 list-disc pl-4 mt-2 space-y-0.5">{d.caveats.map((c) => <li key={c}>{c}</li>)}</ul>
    </section>
  )
}
