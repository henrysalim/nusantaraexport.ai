import { FEATURE_TIER, TIERS } from '../context/SubscriptionContext'

/** Kunci tab Dashboard → kunci fitur langganan (hanya yang namanya berbeda). */
export const TAB_FEATURE = { assistant: 'chatbot' }
export const featureOfTab = (tab) => TAB_FEATURE[tab] || tab

/** Alasan terkunci dalam bahasa sederhana: paket apa yang dibutuhkan dan paket pengguna saat ini. */
export function lockReason(featureKey, currentTier) {
  const need = FEATURE_TIER[featureKey]
  if (!need || need === 'free') return null
  return `Butuh paket ${TIERS[need]?.label}. Paket Anda saat ini ${TIERS[currentTier]?.label || 'Free'}.`
}
