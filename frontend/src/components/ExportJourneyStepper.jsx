import { Check, Lock } from 'lucide-react'

/**
 * ExportJourneyStepper — langkah-langkah ekspor berurutan (1 … n) dengan garis penghubung.
 * Setiap langkah adalah satu fitur (Export Agent, Foto Produk, dst.). Langkah yang belum
 * boleh dibuka (langkah sebelumnya belum selesai) tampil abu-abu, terkunci, dan tidak bisa diklik.
 *
 * Props:
 *   steps    : Array<{
 *                key: string, label: string, desc: string, icon: ReactNode,
 *                done: boolean,        // sudah selesai → hijau + centang
 *                active: boolean,      // sedang dibuka → warna aksen
 *                isNext: boolean,      // langkah berikutnya yang harus dikerjakan
 *                locked: boolean,      // belum boleh dibuka (urutan) → disabled
 *                tierLocked?: boolean, // butuh paket lebih tinggi → tampil terkunci tapi tetap bisa diklik (onSelect menampilkan alasannya)
 *                lockReason?: string,  // penjelasan singkat saat terkunci
 *                isNew?: boolean, badge?: number
 *              }>
 *   onSelect : (stepKey: string) => void — dipanggil saat langkah yang tidak terkunci diklik
 *
 * Garis penghubung berwarna hijau bila langkah di sebelah kirinya sudah selesai.
 */
export default function ExportJourneyStepper({ steps, onSelect }) {
  return (
    <nav aria-label="Alur langkah ekspor" className="overflow-x-auto">
      <ol className="flex items-start min-w-max pb-2">
        {steps.map((step, i) => {
          const isLast = i === steps.length - 1
          const showLock = step.locked || step.tierLocked
          const stateLabel = step.tierLocked ? 'butuh paket lebih tinggi' : step.locked ? 'terkunci' : step.active ? 'sedang dibuka' : step.done ? 'selesai' : step.isNext ? 'langkah berikutnya' : 'tersedia'

          const circle = showLock
            ? 'bg-slate-100 text-secondary/30 border-slate-200 border-dashed'
            : step.active
            ? 'bg-accent text-white border-accent shadow-lg ring-4 ring-accent-light'
            : step.done
            ? 'bg-green-500 text-white border-green-500'
            : step.isNext
            ? 'bg-white text-accent border-accent'
            : 'bg-white text-secondary/50 border-slate-300'

          const labelColor = showLock
            ? 'text-secondary/30'
            : step.active
            ? 'text-secondary'
            : step.done
            ? 'text-green-700'
            : 'text-secondary/70'

          return (
            <li key={step.key} className="flex items-start">
              <button
                type="button"
                id={`step-${step.key}`}
                disabled={step.locked}
                aria-disabled={step.locked}
                aria-current={step.active ? 'step' : undefined}
                aria-controls={`panel-${step.key}`}
                title={showLock ? step.lockReason : undefined}
                onClick={() => onSelect(step.key)}
                className={`relative flex flex-col items-center gap-1.5 w-28 text-center group ${step.locked ? 'cursor-not-allowed' : 'cursor-pointer'}`}
              >
                <span className={`w-11 h-11 rounded-full border-2 flex items-center justify-center font-black text-sm transition-all ${circle}`}>
                  {showLock ? <Lock size={16} aria-hidden="true" /> : step.done ? <Check size={18} strokeWidth={3} aria-hidden="true" /> : i + 1}
                </span>
                {step.isNew && !showLock && (
                  <span className="absolute top-0 right-3 px-1.5 py-0.5 bg-accent text-white rounded-full text-[8px] font-black">NEW</span>
                )}
                {step.badge > 0 && !showLock && (
                  <span className="absolute top-0 right-3 w-5 h-5 bg-red-500 text-white rounded-full flex items-center justify-center text-[9px] font-black">{step.badge}</span>
                )}
                <span className={`flex items-center gap-1 text-xs font-black leading-tight ${labelColor} ${showLock ? '' : 'group-hover:text-secondary'}`}>
                  <span aria-hidden="true" className="opacity-70">{step.icon}</span>
                  {step.label}
                </span>
                <span className="text-[10px] font-medium text-secondary/40 leading-tight px-1">{step.desc}</span>
                {step.isNext && !step.active && !showLock && (
                  <span className="text-[10px] font-black text-accent">Langkah berikutnya</span>
                )}
                <span className="sr-only">
                  Langkah {i + 1} dari {steps.length}, {stateLabel}.{showLock && step.lockReason ? ` ${step.lockReason}` : ''}
                </span>
              </button>
              {!isLast && (
                <span
                  aria-hidden="true"
                  className={`w-6 h-0.5 mt-[22px] rounded-full transition-colors duration-500 ${step.done ? 'bg-green-500' : 'bg-slate-200'}`}
                />
              )}
            </li>
          )
        })}
      </ol>
    </nav>
  )
}
