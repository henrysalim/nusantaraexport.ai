import { useRef, useState } from 'react'
import { Bot, Tag, BookOpen, Globe2, ClipboardCheck, Calculator, Package, CheckCircle2, XCircle, Loader2, AlertTriangle, ArrowRight, Square } from 'lucide-react'
import { runExportAgentStream } from '../services/api'
import AIConfidenceBadge from './AIConfidenceBadge'
import ListenButton from './ListenButton'
import NextStepBanner from './NextStepBanner'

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
 * ExportAgentPanel — menjalankan Export Agent dan menampilkan langkah tool secara live,
 * lalu rencana ekspor akhir (HS Code, langkah, risiko, sitasi).
 *
 * Props:
 *   onNavigate : (tabKey: string) => void — pindah ke tab fitur terkait di DemoPage
 */
export default function ExportAgentPanel({ onNavigate }) {
  const [task, setTask] = useState('')
  const [owned, setOwned] = useState(['NIB'])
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
    if (!task.trim() || running) return
    setRunning(true); setSteps([]); setResult(null); setError(''); setStatus('Memulai agen...')
    const ctrl = new AbortController()
    abortRef.current = ctrl
    try {
      await runExportAgentStream({ task: task.trim(), owned_documents: owned }, handleEvent, ctrl.signal)
    } catch (e) {
      if (e.name !== 'AbortError') setError(e.message || 'Agen gagal dijalankan.')
    } finally {
      setRunning(false); setStatus('')
    }
  }

  const stop = () => abortRef.current?.abort()
  const plan = result?.plan
  const meta = result?.ai_metadata

  return (
    <div className="bg-white danantara-card rounded-2xl sm:rounded-[2rem] p-4 sm:p-8">
      <div className="flex items-center gap-3 mb-6">
        <div className="w-10 h-10 bg-secondary rounded-xl flex items-center justify-center text-white"><Bot size={20} /></div>
        <div>
          <h2 className="text-xl font-black text-secondary">Export Agent</h2>
          <p className="text-xs text-secondary/50 font-medium">AI menjalankan pengecekan nyata (HS Code, regulasi, pasar, dokumen, kemasan, biaya) lalu menyusun rencana ekspor.</p>
        </div>
      </div>

      <label htmlFor="agent-task" className="block text-sm font-bold text-secondary mb-2">Apa rencana ekspor Anda?</label>
      <textarea
        id="agent-task"
        rows={3}
        value={task}
        onChange={(e) => setTask(e.target.value)}
        placeholder="Contoh: Saya mau ekspor kopi gayo 2 ton ke Jerman"
        className="w-full px-5 py-4 bg-slate-soft border border-slate-200 rounded-2xl font-bold text-secondary outline-none focus:border-accent focus:ring-2 focus:ring-accent/20"
      />

      <fieldset className="mt-4">
        <legend className="text-sm font-bold text-secondary mb-2">Dokumen yang sudah Anda punya</legend>
        <div className="flex flex-wrap gap-2">
          {DOC_OPTIONS.map((d) => (
            <button key={d} type="button" onClick={() => toggleDoc(d)} aria-pressed={owned.includes(d)}
              className={`px-3 py-1.5 rounded-full text-xs font-bold border ${owned.includes(d) ? 'bg-accent text-white border-accent' : 'bg-white text-secondary/70 border-slate-200'}`}>
              {d}
            </button>
          ))}
        </div>
      </fieldset>

      <div className="flex gap-2 mt-5">
        <button type="button" onClick={run} disabled={running || !task.trim()} className="btn-primary px-6 py-3 flex items-center gap-2 disabled:opacity-50">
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
                    </div>
                    {s.feature && FEATURE_TAB[s.feature] && onNavigate && (
                      <button type="button" onClick={() => onNavigate(FEATURE_TAB[s.feature])}
                        className="self-center text-xs font-black text-accent flex items-center gap-1 hover:underline whitespace-nowrap">
                        Buka <ArrowRight size={12} />
                      </button>
                    )}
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

          {result?.next_best_action && <NextStepBanner action={result.next_best_action} />}
          {meta && (
            <AIConfidenceBadge tier={meta.ai_tier} confidence={meta.confidence} modelUsed={meta.model_used}
              responseTimeMs={meta.response_time_ms} inferenceId={meta.inference_id} />
          )}
        </section>
      )}
    </div>
  )
}
