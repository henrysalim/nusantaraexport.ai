-- ============================================================
-- 007: Opt-in notifikasi WhatsApp (Prompt 8) + transaksi pembayaran sandbox (Prompt 9)
-- Idempoten.
-- ============================================================
ALTER TABLE users ADD COLUMN IF NOT EXISTS wa_phone VARCHAR(20);
ALTER TABLE users ADD COLUMN IF NOT EXISTS wa_opt_in BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE users ADD COLUMN IF NOT EXISTS wa_opt_in_at TIMESTAMPTZ;

-- Log notifikasi terkirim (untuk batas frekuensi & audit)
CREATE TABLE IF NOT EXISTS wa_notifications (
    id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id    UUID REFERENCES users(id) ON DELETE CASCADE,
    kind       VARCHAR(30) NOT NULL,          -- 'rfq_new' | 'match_found' | 'journey_reminder'
    ref_id     TEXT,
    status     VARCHAR(20) NOT NULL,          -- 'sent' | 'failed' | 'skipped'
    detail     TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_wa_notifications_user_day ON wa_notifications(user_id, created_at DESC);

-- Transaksi langganan (Midtrans Snap sandbox). TIDAK menyimpan data kartu.
CREATE TABLE IF NOT EXISTS payment_transactions (
    order_id        VARCHAR(64) PRIMARY KEY,
    user_id         UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    tier            VARCHAR(20) NOT NULL,
    gross_amount    INTEGER NOT NULL,
    provider        VARCHAR(20) NOT NULL DEFAULT 'midtrans',
    status          VARCHAR(20) NOT NULL DEFAULT 'pending',  -- pending|settlement|capture|deny|cancel|expire|failure|refund
    snap_token      TEXT,
    activated_at    TIMESTAMPTZ,                              -- diisi sekali → idempoten
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_payment_tx_user ON payment_transactions(user_id, created_at DESC);

-- Jejak audit setiap notifikasi webhook
CREATE TABLE IF NOT EXISTS payment_events (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    order_id        VARCHAR(64),
    transaction_status VARCHAR(30),
    fraud_status    VARCHAR(20),
    signature_valid BOOLEAN NOT NULL,
    payload_json    JSONB NOT NULL,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_payment_events_order ON payment_events(order_id, created_at);
