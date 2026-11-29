-- ============================================================
-- 009: Hasil analisis foto produk & konsep kemasan (Prompt 2)
-- Dipakai juga oleh badge terverifikasi (packaging_audit_id).
-- ============================================================
CREATE TABLE IF NOT EXISTS vision_analyses (
    id              UUID PRIMARY KEY,
    user_id         TEXT,
    kind            VARCHAR(20) NOT NULL DEFAULT 'analysis',  -- 'analysis' | 'concept'
    product         TEXT,
    destination     VARCHAR(10),
    hs_code         VARCHAR(20),
    hs_confidence   NUMERIC(4,3),
    needs_human_review BOOLEAN DEFAULT TRUE,
    critical_findings INTEGER DEFAULT 0,
    compliance_score INTEGER,
    result_json     JSONB NOT NULL,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_vision_analyses_user ON vision_analyses(user_id);
CREATE INDEX IF NOT EXISTS idx_vision_analyses_kind ON vision_analyses(kind, created_at DESC);
