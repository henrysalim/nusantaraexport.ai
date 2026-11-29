-- ============================================================
-- 008: Cache respons UN Comtrade (Market Gap v2, Prompt 11)
-- Menghemat kuota API (500 panggilan/hari) dan membuat demo tidak bergantung jaringan.
-- ============================================================
CREATE TABLE IF NOT EXISTS comtrade_cache (
    cache_key   VARCHAR(200) PRIMARY KEY,   -- mis. 'M:276:090121:2021-2025'
    payload     JSONB NOT NULL,
    fetched_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_comtrade_cache_fetched ON comtrade_cache(fetched_at);
