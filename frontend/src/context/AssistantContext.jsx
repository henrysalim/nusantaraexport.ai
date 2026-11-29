/**
 * AssistantContext — status panel Asisten AI (tombol mengambang): terbuka/tertutup, mode aktif,
 * dan penghitung eksekusi agen (dipakai untuk menyegarkan banner "Langkah berikutnya").
 */
import { createContext, useCallback, useContext, useMemo, useState } from 'react'

const AssistantContext = createContext(null)
export const ASSISTANT_MODES = ['rencana', 'tanya']

export function AssistantProvider({ children }) {
  const [open, setOpen] = useState(false)
  const [mode, setMode] = useState('rencana')
  const [runCount, setRunCount] = useState(0)

  const openAssistant = useCallback((m) => {
    if (ASSISTANT_MODES.includes(m)) setMode(m)
    setOpen(true)
  }, [])
  const closeAssistant = useCallback(() => setOpen(false), [])
  const bumpRun = useCallback(() => setRunCount((n) => n + 1), [])

  const value = useMemo(() => ({ open, mode, setMode, openAssistant, closeAssistant, runCount, bumpRun }),
    [open, mode, openAssistant, closeAssistant, runCount, bumpRun])
  return <AssistantContext.Provider value={value}>{children}</AssistantContext.Provider>
}

export function useAssistant() {
  const ctx = useContext(AssistantContext)
  if (!ctx) throw new Error('useAssistant must be used within AssistantProvider')
  return ctx
}
