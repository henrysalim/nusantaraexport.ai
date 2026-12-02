/**
 * ActiveProductContext — produk & negara tujuan AKTIF, diambil dari Perjalanan Ekspor (server).
 * Semua fitur membaca produk dari sini sehingga pengguna tidak mengetik ulang dan tidak bisa
 * "berpindah produk" di tengah jalan; ganti produk = mulai perjalanan baru.
 */
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { createJourney, getMyJourneys } from '../services/api'
import { useAuth } from './AuthContext'

const ActiveProductContext = createContext(null)
const storageKey = (uid) => `ne_active_journey_${String(uid || 'guest').slice(0, 16)}`

export function ActiveProductProvider({ children }) {
  const { user, isAuthenticated } = useAuth()
  const uid = user?.id ?? null
  const isSeller = isAuthenticated && user?.role !== 'buyer'
  const [journeys, setJourneys] = useState([])
  const [activeId, setActiveId] = useState(null)
  const [loading, setLoading] = useState(false)
  const [loadedFor, setLoadedFor] = useState(null) // uid yang daftar perjalanannya sudah selesai dimuat

  const refresh = useCallback(async () => {
    if (!isSeller) { setJourneys([]); return [] }
    try {
      const r = await getMyJourneys()
      setJourneys(r.data)
      return r.data
    } catch {
      setJourneys([])
      return []
    }
  }, [isSeller])

  useEffect(() => {
    if (!isSeller) return
    let alive = true
    getMyJourneys()
      .then((r) => { if (alive) { setJourneys(r.data); setLoading(false); setLoadedFor(uid) } })
      .catch(() => { if (alive) { setJourneys([]); setLoading(false); setLoadedFor(uid) } })
    return () => { alive = false }
  }, [isSeller, uid])

  const savedId = (() => { try { return localStorage.getItem(storageKey(uid)) } catch { return null } })()
  const journey = isSeller
    ? (journeys.find((j) => j.id === (activeId || savedId)) || journeys[0] || null)
    : null

  const setActive = useCallback((id) => {
    setActiveId(id)
    try { localStorage.setItem(storageKey(uid), id) } catch { /* abaikan */ }
  }, [uid])

  /** Mulai perjalanan baru (= ganti produk) dan jadikan aktif. Melempar error dengan pesan siap tampil. */
  const startJourney = useCallback(async ({ product_name, destination }) => {
    setLoading(true)
    try {
      const r = await createJourney({ product_name, destination })
      await refresh()
      setActive(r.data.id)
      return r.data
    } catch (e) {
      throw new Error(e?.response?.data?.detail || 'Gagal membuat perjalanan ekspor.')
    } finally { setLoading(false) }
  }, [refresh, setActive])

  const value = useMemo(() => ({
    journey, journeys, loading, refresh, loaded: !isSeller || loadedFor === uid, setActive, startJourney,
    product: journey?.product_name || '',
    destination: journey?.destination || '',
    destinationName: journey?.destination_name || '',
    hasProduct: !!journey,
  }), [journey, journeys, loading, refresh, setActive, startJourney, isSeller, loadedFor, uid])

  return <ActiveProductContext.Provider value={value}>{children}</ActiveProductContext.Provider>
}

export function useActiveProduct() {
  const ctx = useContext(ActiveProductContext)
  if (!ctx) throw new Error('useActiveProduct must be used within ActiveProductProvider')
  return ctx
}
