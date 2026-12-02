import { useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Bot, Tag, BookOpen, Globe2, ClipboardCheck, Calculator, Package, CheckCircle2, XCircle, Loader2, AlertTriangle, ArrowRight, Square, Lock } from 'lucide-react'
import { runExportAgentStream } from '../services/api'
import AIConfidenceBadge from './AIConfidenceBadge'
import ListenButton from './ListenButton'
import { useActiveProduct } from '../context/ActiveProductContext'
import { useAssistant } from '../context/AssistantContext'
import { useSubscription } from '../context/SubscriptionContext'
import { featureOfTab, lockReason } from '../lib/featureAccess'

const TOOL_ICONS = {
  classify_hs_code: Tag,
  search_regulations: BookOpen,
  get_trade_data: Globe2,
  score_readiness: ClipboardCheck,
  simulate_cost: Calculator,
  check_packaging: Package,
}

// feature dari agen → key tab DemoPage
const FEATURE_TAB = {
  hs_code: 'hscode', readiness: 'simulator', packaging: 'packaging', docs: 'docs',
  market: 'market', nego: 'nego', calendar: 'calendar',
}

const DOC_OPTIONS = ['NIB', 'Commercial Invoice', 'Packing List', 'SKA / Certificate of Origin', 'Phytosanitary Certificate', 'Sertifikat Halal']

const RISK_STYLE = {
  high: 'bg-red-50 border-red-200 text-red-700',
  medium: 'bg-yellow-50 border-yellow-200 text-yellow-800',
  low: 'bg-green-50 border-green-200 text-green-700',
}

/**
 * ExportAgentPanel — menjalankan Export Agent untuk PRODUK AKTIF (terkunci dari Perjalanan Ekspor) dan
 * menampilkan langkah tool secara live, lalu rencana ekspor (HS Code, langkah, risiko, sitasi).
 * Dipakai di dalam panel Asisten AI (tombol mengambang). Tanpa props.
 */
export default function ExportAgentPanel() {
  const { hasProduct, product, destination, destinationName } = useActiveProduct()
  const { closeAssistant, bumpRun } = useAssistant()
  const { tier, canAccess } = useSubscription()
  const navigate = useNavigate()
  const [note, setNote] = useState('')
  const [owned, setOwned] = useState([])
  const [running, setRunning] = useState(false)
  const [steps, setSteps] = useState([])
  const [status, setStatus] = useState('')
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const abortRef = useRef(null)

  const toggleDoc = (d) => setOwned((prev) => prev.includes(d) ? prev.filter((x) => x !== d) : [...prev, d])

  const handleEvent = ({ event, data }) => {
    if (event === 'status') setStatus(data.message)
    else if (event === 'tool_call') {
      setSteps((prev) => [...prev, { key: `${data.step}-${data.name}-${prev.length}`, name: data.name, label: data.label, state: 'running' }])
    } else if (event === 'tool_result') {
      setSteps((prev) => {
        const next = [...prev]
        const i = next.findIndex((s) => s.name === data.name && s.state === 'running')
        if (i !== -1) next[i] = { ...next[i], state: data.ok ? 'done' : 'failed', brief: data.brief }
        return next
      })
    } else if (event === 'final') {
      setResult(data)
      setStatus('')
    } else if (event === 'error') setError(data.message)
  }

  const run = async () => {
    if (!hasProduct || running) return
    setRunning(true); setSteps([]); setResult(null); setError(''); setStatus('Memulai agen...')
    const ctrl = new AbortController()
    abortRef.current = ctrl
    try {
      const task = `Susun rencana ekspor ${product} ke ${destinationName}.${note.trim() ? ` Catatan: ${note.trim()}` : ''}`
      await runExportAgentStream({ task, product, destination, owned_documents: owned }, handleEvent, ctrl.signal)
    } catch (e) {
      if (e.name !== 'AbortError') setError(e.message || 'Agen gagal dijalankan.')
    } finally {
      setRunning(false); setStatus('')
      bumpRun()
    }
  }

  const stop = () => abortRef.current?.abort()
  const plan = result?.plan
  const meta = result?.ai_metadata

  const openTab = (tab) => { closeAssistant(); navigate(`/demo?tab=${tab}`) }

  if (!hasProduct) {
    return (
      <div className="p-5 rounded-2xl bg-slate-soft border border-slate-200 text-sm text-secondary">
        <p className="font-black mb-1">Pilih produk dulu</p>
        <p className="text-secondary/70">Export Agent bekerja untuk satu produk. Isi produk dan negara tujuan pada bagian <strong>Produk aktif</strong> di Dashboard, lalu buka lagi panel ini.</p>
        <Link to="/demo" onClick={closeAssistant} className="inline-block mt-3 px-4 py-2 rounded-xl bg-accent text-white font-black text-xs">Ke Dashboard</Link>
      </div>
    )
  }

  return (
    <div>
      <div className="flex items-start gap-3 mb-5">
        <div className="w-10 h-10 bg-secondary rounded-xl flex items-center justify-center text-white shrink-0"><Bot size={20} /></div>
        <div>
          <h2 className="text-lg font-black text-secondary leading-tight">Rencana Ekspor</h2>
          <p className="text-xs text-secondary/60 font-medium">AI mengecek HS Code, regulasi, pasar, dokumen, kemasan, dan biaya, lalu menyusun langkah.</p>
        </div>
      </div>

      <div className="p-3 mb-4 rounded-xl bg-slate-soft border border-slate-200 flex items-center gap-2 text-sm">
        <Lock size={14} className="text-secondary/40 shrink-0" />
        <span className="font-black text-secondary">{product}</span>
        <span className="text-secondary/40">→</span>
        <span className="font-bold text-secondary">{destinationName}</span>
      </div>

      <fieldset className="mb-4">
        <legend className="text-sm font-bold text-secondary mb-2">Dokumen yang sudah Anda punya</legend>
        <div className="grid sm:grid-cols-2 gap-2">
          {DOC_OPTIONS.map((d) => {
            const checked = owned.includes(d)
            return (
              <label key={d} className={`flex items-center gap-3 px-3 py-2.5 rounded-xl border cursor-pointer text-sm font-bold transition-colors ${checked ? 'border-accent bg-accent-light/50 text-secondary' : 'border-slate-200 bg-white text-secondary/80 hover:border-slate-300'}`}>
                <input type="checkbox" checked={checked} onChange={() => toggleDoc(d)} className="w-4 h-4 accent-[#C41E3A] shrink-0" />
                {d}
              </label>
            )
          })}
        </div>
      </fieldset>

      <label htmlFor="agent-note" className="block text-sm font-bold text-secondary mb-2">Catatan tambahan <span className="font-medium text-secondary/50">(opsional)</span></label>
      <textarea
        id="agent-note"
        rows={2}
        value={note}
        onChange={(e) => setNote(e.target.value)}
        placeholder="Contoh: jumlah 2 ton, kemasan 250 g"
        className="w-full px-4 py-3 bg-slate-soft border border-slate-200 rounded-xl text-sm font-bold text-secondary outline-none focus:border-accent focus:ring-2 focus:ring-accent/20"
      />

      <div className="flex gap-2 mt-4">
        <button type="button" onClick={run} disabled={running} className="btn-primary px-6 py-3 flex items-center gap-2 disabled:opacity-50">
          {running ? <Loader2 className="animate-spin" size={18} /> : <Bot size={18} />}
          {running ? 'Agen bekerja...' : 'Jalankan Agen'}
        </button>
        {running && (
          <button type="button" onClick={stop} className="px-4 py-3 rounded-xl border border-slate-200 text-sm font-bold text-secondary flex items-center gap-2">
            <Square size={14} /> Hentikan
          </button>
        )}
      </div>

      {error && <div role="alert" className="p-4 bg-red-50 border border-red-200 rounded-2xl mt-4 text-sm font-bold text-red-600">{error}</div>}

      {(steps.length > 0 || status) && (
        <section className="mt-6" aria-live="polite">
          <h3 className="text-sm font-black text-secondary mb-3">Langkah agen</h3>
          <ol className="space-y-2">
            {steps.map((s) => {
              const Icon = TOOL_ICONS[s.name] || Bot
              return (
                <li key={s.key} className="flex items-start gap-3 p-3 bg-slate-soft rounded-xl border border-slate-200">
                  <Icon size={18} className="text-secondary mt-0.5 shrink-0" />
                  <div className="flex-1 min-w-0">
                    <p className="text-sm font-bold text-secondary">{s.label}</p>
                    {s.brief && <p className="text-xs text-secondary/60 break-words">{s.brief}</p>}
                  </div>
                  {s.state === 'running' && <Loader2 size={16} className="animate-spin text-secondary/50" aria-label="berjalan" />}
                  {s.state === 'done' && <CheckCircle2 size={16} className="text-green-600" aria-label="selesai" />}
                  {s.state === 'failed' && <XCircle size={16} className="text-red-500" aria-label="gagal" />}
                </li>
              )
            })}
          </ol>
          {status && <p className="text-xs text-secondary/50 mt-2 flex items-center gap-2"><Loader2 size={12} className="animate-spin" />{status}</p>}
        </section>
      )}

      {plan && (
        <section className="mt-8 space-y-5 animate-fadeInUp">
          {plan.mode === 'openai_fallback' && (
            <p className="text-xs font-bold text-secondary/70 bg-slate-soft border border-slate-200 rounded-xl p-3">
              Gemini sedang sibuk; rencana ditulis oleh model cadangan (OpenAI) dari hasil pengecekan yang sama.
            </p>
          )}
          {plan.mode === 'rule_based' && (
            <p className="text-xs font-bold text-yellow-800 bg-yellow-50 border border-yellow-200 rounded-xl p-3">
              Mode cadangan: AI generatif tidak tersedia, rencana disusun otomatis dari data layanan.
            </p>
          )}

          <div className="p-5 bg-slate-soft rounded-2xl border border-slate-200">
            <div className="flex items-center justify-between gap-2 mb-2">
              <h3 className="text-lg font-black text-secondary">Rencana Ekspor</h3>
              <ListenButton text={[plan.summary, ...(plan.steps || []).map((s) => `Langkah ${s.order}: ${s.title}. ${s.detail}`)].join('\n')} />
            </div>
            <p className="text-sm text-secondary/80 whitespace-pre-line">{plan.summary}</p>
          </div>

          {plan.hs_code?.code && (
            <div className="p-4 rounded-2xl border border-slate-200 flex flex-wrap items-center gap-3">
              <Tag size={18} className="text-accent" />
              <span className="font-black text-secondary">HS {plan.hs_code.code}</span>
              <span className="text-xs text-secondary/60 flex-1 min-w-[200px]">{plan.hs_code.description}</span>
              {plan.hs_code.needs_verification && (
                <span className="text-[11px] font-black px-2 py-1 rounded-full bg-yellow-100 text-yellow-800">Perlu verifikasi manusia</span>
              )}
            </div>
          )}

          {plan.steps?.length > 0 && (
            <div>
              <h3 className="text-sm font-black text-secondary mb-3">Langkah berurutan</h3>
              <ol className="space-y-2">
                {plan.steps.map((s) => (
                  <li key={s.order} className="flex gap-3 p-4 rounded-xl border border-slate-200">
                    <span className="w-7 h-7 rounded-full bg-accent text-white text-xs font-black flex items-center justify-center shrink-0">{s.order}</span>
                    <div className="flex-1">
                      <p className="text-sm font-bold text-secondary">{s.title}</p>
                      <p className="text-xs text-secondary/70">{s.detail}</p>
                      {s.feature && FEATURE_TAB[s.feature] && lockReason(featureOfTab(FEATURE_TAB[s.feature]), tier) && (
                        <p className="text-[11px] font-bold text-amber-700 mt-1 flex items-start gap-1">
                          <Lock size={11} className="mt-0.5 shrink-0" />
                          Fitur ini terkunci. {lockReason(featureOfTab(FEATURE_TAB[s.feature]), tier)}
                        </p>
                      )}
                    </div>
                    {s.feature && FEATURE_TAB[s.feature] && (() => {
                      const tab = FEATURE_TAB[s.feature]
                      const locked = !canAccess(featureOfTab(tab))
                      return locked ? (
                        <Link to="/langganan" onClick={closeAssistant} className="self-center text-xs font-black text-amber-700 flex items-center gap-1 hover:underline whitespace-nowrap">
                          <Lock size={12} /> Terkunci
                        </Link>
                      ) : (
                        <button type="button" onClick={() => openTab(tab)}
                          className="self-center text-xs font-black text-accent flex items-center gap-1 hover:underline whitespace-nowrap">
                          Buka <ArrowRight size={12} />
                        </button>
                      )
                    })()}
                  </li>
                ))}
              </ol>
            </div>
          )}

          {plan.risks?.length > 0 && (
            <div>
              <h3 className="text-sm font-black text-secondary mb-3">Risiko</h3>
              <ul className="space-y-2">
                {plan.risks.map((r, i) => (
                  <li key={i} className={`p-3 rounded-xl border text-xs font-bold ${RISK_STYLE[r.level] || RISK_STYLE.medium}`}>{r.desc}</li>
                ))}
              </ul>
            </div>
          )}

          {plan.suggested_documents?.length > 0 && (
            <div>
              <h3 className="text-sm font-black text-secondary mb-2">Dokumen yang disarankan</h3>
              <div className="flex flex-wrap gap-2">
                {plan.suggested_documents.map((d) => (
                  <span key={d} className="px-3 py-1 rounded-full bg-slate-soft border border-slate-200 text-xs font-bold text-secondary">{d}</span>
                ))}
              </div>
              {lockReason('docs', tier) && (
                <p className="text-[11px] font-bold text-amber-700 mt-2 flex items-start gap-1">
                  <Lock size={11} className="mt-0.5 shrink-0" />
                  Pembuatan dokumen otomatis terkunci. {lockReason('docs', tier)} Dokumen tetap bisa Anda siapkan manual.
                </p>
              )}
            </div>
          )}

          {plan.escalation && (
            <div role="alert" className="p-4 rounded-2xl bg-red-50 border border-red-200 flex gap-3">
              <AlertTriangle size={18} className="text-red-600 shrink-0" />
              <p className="text-sm font-bold text-red-700">{plan.escalation}</p>
            </div>
          )}

          {plan.citations?.length > 0 && (
            <div>
              <h3 className="text-sm font-black text-secondary mb-2">Sumber rujukan</h3>
              <ul className="space-y-2">
                {plan.citations.map((c, i) => (
                  <li key={i} className="p-3 rounded-xl bg-slate-soft border border-slate-200">
                    <p className="text-xs font-black text-secondary">{c.source}</p>
                    <p className="text-xs text-secondary/60">{c.excerpt}</p>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {plan.data_notes?.length > 0 && (
            <ul className="text-[11px] text-secondary/50 space-y-1 list-disc pl-4">
              {plan.data_notes.map((n) => <li key={n}>{n}</li>)}
            </ul>
          )}

          {meta && (
            <AIConfidenceBadge tier={meta.ai_tier} confidence={meta.confidence} modelUsed={meta.model_used}
              responseTimeMs={meta.response_time_ms} inferenceId={meta.inference_id} />
          )}
        </section>
      )}
    </div>
  )
}
