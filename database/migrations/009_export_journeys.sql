-- ============================================================
-- 009: Export Journey — jalur ekspor tersimpan per produk (Prompt 13)
-- ============================================================
CREATE TABLE IF NOT EXISTS export_journeys (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id             UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    product_id          UUID REFERENCES marketplace_products(id) ON DELETE SET NULL,
    product_name        VARCHAR(255) NOT NULL,
    destination_country VARCHAR(10) NOT NULL,
    status              VARCHAR(20) NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'done', 'archived')),
    last_activity_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_at          TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_journeys_user ON export_journeys(user_id, last_activity_at DESC);

CREATE TABLE IF NOT EXISTS journey_steps (
    id             UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    journey_id     UUID NOT NULL REFERENCES export_journeys(id) ON DELETE CASCADE,
    step_key       VARCHAR(30) NOT NULL,
    status         VARCHAR(20) NOT NULL DEFAULT 'belum' CHECK (status IN ('belum', 'berjalan', 'selesai', 'terblokir')),
    result_ref     TEXT,           -- id hasil fitur (analysis_id, badge_id, rfq_id, doc_id, ...)
    result_json    JSONB,          -- ringkasan hasil untuk ditampilkan
    blocked_reason TEXT,
    completed_at   TIMESTAMPTZ,
    updated_at     TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE (journey_id, step_key)
);
CREATE INDEX IF NOT EXISTS idx_journey_steps_journey ON journey_steps(journey_id);
