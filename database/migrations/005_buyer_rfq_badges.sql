-- ============================================================
-- 005: Peran buyer, RFQ (permintaan penawaran), dan badge terverifikasi
-- Idempoten: aman dijalankan berulang.
-- ============================================================

-- Peran pengguna (pengguna lama otomatis 'umkm')
ALTER TABLE users ADD COLUMN IF NOT EXISTS role VARCHAR(20) NOT NULL DEFAULT 'umkm';
DO $$ BEGIN
    ALTER TABLE users ADD CONSTRAINT users_role_check CHECK (role IN ('umkm', 'buyer', 'admin'));
EXCEPTION WHEN duplicate_object THEN NULL; END $$;
CREATE INDEX IF NOT EXISTS idx_users_role ON users(role);

-- RFQ: buyer meminta penawaran untuk satu produk
CREATE TABLE IF NOT EXISTS rfq (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    buyer_id            UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    product_id          UUID NOT NULL REFERENCES marketplace_products(id) ON DELETE CASCADE,
    quantity            NUMERIC(14,2) NOT NULL CHECK (quantity > 0),
    quantity_unit       VARCHAR(20) NOT NULL DEFAULT 'kg',
    target_price_usd    NUMERIC(12,2) CHECK (target_price_usd IS NULL OR target_price_usd > 0),
    destination_country VARCHAR(60),
    incoterm            VARCHAR(10),
    message             TEXT,
    status              VARCHAR(20) NOT NULL DEFAULT 'open'
                        CHECK (status IN ('open', 'replied', 'negotiating', 'accepted', 'declined', 'closed')),
    created_at          TIMESTAMPTZ DEFAULT NOW(),
    updated_at          TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_rfq_buyer ON rfq(buyer_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_rfq_product ON rfq(product_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_rfq_status ON rfq(status);

-- Pesan dalam percakapan RFQ (draf AI tidak pernah terkirim otomatis)
CREATE TABLE IF NOT EXISTS rfq_messages (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    rfq_id      UUID NOT NULL REFERENCES rfq(id) ON DELETE CASCADE,
    sender_id   UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    body        TEXT NOT NULL,
    is_ai_draft BOOLEAN NOT NULL DEFAULT FALSE,
    sent        BOOLEAN NOT NULL DEFAULT TRUE,
    created_at  TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_rfq_messages_rfq ON rfq_messages(rfq_id, created_at);

-- Badge "Terverifikasi Siap Ekspor" (hash + HMAC, tanpa blockchain)
CREATE TABLE IF NOT EXISTS verification_badges (
    id                 UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    product_id         UUID NOT NULL REFERENCES marketplace_products(id) ON DELETE CASCADE,
    seller_id          UUID REFERENCES users(id) ON DELETE SET NULL,
    readiness_score    INTEGER CHECK (readiness_score BETWEEN 0 AND 100),
    hs_code            VARCHAR(20),
    packaging_audit_id UUID,  -- vision_analyses.id (schema 009)
    payload_json       JSONB NOT NULL,
    payload_hash       CHAR(64) NOT NULL,
    signature          CHAR(64),
    issued_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at         TIMESTAMPTZ NOT NULL,
    revoked            BOOLEAN NOT NULL DEFAULT FALSE,
    revoked_reason     TEXT
);
CREATE INDEX IF NOT EXISTS idx_badges_product ON verification_badges(product_id, issued_at DESC);
CREATE INDEX IF NOT EXISTS idx_badges_seller ON verification_badges(seller_id);
