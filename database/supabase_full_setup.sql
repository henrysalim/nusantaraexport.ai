-- =====================================================================
-- NusantaraExport.AI — SETUP LENGKAP DATABASE SUPABASE (project baru)
-- Dibangkitkan otomatis oleh database/build_supabase_setup.py (2026-11-29)
-- JANGAN edit manual; ubah file sumbernya lalu bangkitkan ulang.
--
-- Cara pakai: Supabase Dashboard → SQL Editor → New query → tempel seluruh isi → Run.
-- Script ini idempoten (aman dijalankan ulang) dan berjalan dalam satu transaksi:
-- bila ada satu error, SEMUA dibatalkan sehingga database tidak setengah jadi.
--
-- Isi:
--   0. Ekstensi (pgvector, uuid-ossp) di schema `extensions` (konvensi Supabase)
--   1. Schema dasar           (database/schema/*.sql)
--   2. Migrasi berurutan      (database/migrations/*.sql)
--   3. Tabel runtime + knowledge base regulasi (dari server/app/services/vector_store.py)
--   4. Seed data demo         (database/seeds/*.sql) — akun demo berpassword "Demo12345!"
--   5. Row Level Security ON untuk semua tabel public (blokir akses anon via REST API Supabase;
--      backend memakai koneksi Postgres langsung sebagai owner sehingga tidak terpengaruh)
-- =====================================================================

BEGIN;

CREATE SCHEMA IF NOT EXISTS extensions;
CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA extensions;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp" WITH SCHEMA extensions;
SET LOCAL search_path = public, extensions;

-- =====================================================================
-- 1. SCHEMA
-- =====================================================================

-- ---- schema/002_star_schema.sql ----
-- =============================================
-- NusantaraExport.AI — Star Schema DDL
-- =============================================
-- Dimensi + Fakta untuk data pasar & UMKM.

-- ===================
-- DIMENSION TABLES
-- ===================

-- Dimensi Waktu
CREATE TABLE IF NOT EXISTS dim_time (
    time_id       SERIAL PRIMARY KEY,
    full_date     DATE        NOT NULL UNIQUE,
    day           SMALLINT    NOT NULL,
    month         SMALLINT    NOT NULL,
    quarter       SMALLINT    NOT NULL,
    year          SMALLINT    NOT NULL,
    month_name    VARCHAR(20) NOT NULL,
    is_weekend    BOOLEAN     DEFAULT FALSE
);

CREATE INDEX IF NOT EXISTS idx_dim_time_date ON dim_time (full_date);
CREATE INDEX IF NOT EXISTS idx_dim_time_year_month ON dim_time (year, month);

-- Dimensi Negara
CREATE TABLE IF NOT EXISTS dim_country (
    country_id       SERIAL PRIMARY KEY,
    country_code     VARCHAR(3)   NOT NULL UNIQUE,  -- ISO 3166-1 alpha-3
    country_name     VARCHAR(100) NOT NULL,
    region           VARCHAR(50),                    -- e.g. Asia, Europe
    sub_region       VARCHAR(50),                    -- e.g. Southeast Asia
    trade_agreements TEXT[],                          -- e.g. {RCEP, ACFTA}
    created_at       TIMESTAMPTZ  DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_dim_country_code ON dim_country (country_code);
CREATE INDEX IF NOT EXISTS idx_dim_country_region ON dim_country (region);

-- Dimensi Komoditas
CREATE TABLE IF NOT EXISTS dim_commodity (
    commodity_id    SERIAL PRIMARY KEY,
    commodity_name  VARCHAR(200) NOT NULL,
    category        VARCHAR(100),                     -- e.g. Rempah, Tekstil
    hs_code         VARCHAR(12),                      -- Harmonized System Code
    description     TEXT,
    unit            VARCHAR(20)  DEFAULT 'kg',         -- satuan ukur
    created_at      TIMESTAMPTZ  DEFAULT NOW(),
    updated_at      TIMESTAMPTZ  DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_dim_commodity_hs ON dim_commodity (hs_code);
CREATE INDEX IF NOT EXISTS idx_dim_commodity_category ON dim_commodity (category);

-- Dimensi UMKM
CREATE TABLE IF NOT EXISTS dim_umkm (
    umkm_id        SERIAL PRIMARY KEY,
    business_name  VARCHAR(200) NOT NULL,
    owner_name     VARCHAR(100),
    province       VARCHAR(100) NOT NULL,
    city           VARCHAR(100),
    product_types  TEXT[],                             -- array produk
    contact_phone  VARCHAR(20),
    contact_email  VARCHAR(100),
    created_at     TIMESTAMPTZ  DEFAULT NOW(),
    updated_at     TIMESTAMPTZ  DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_dim_umkm_province ON dim_umkm (province);

-- ===================
-- FACT TABLES
-- ===================

-- Fakta Harga Global (hasil scraping marketplace)
CREATE TABLE IF NOT EXISTS fact_global_price (
    id                SERIAL PRIMARY KEY,
    commodity_id      INT          NOT NULL REFERENCES dim_commodity(commodity_id),
    country_id        INT          NOT NULL REFERENCES dim_country(country_id),
    time_id           INT          NOT NULL REFERENCES dim_time(time_id),
    price_usd         NUMERIC(12,2) NOT NULL,
    currency_original VARCHAR(3),
    price_original    NUMERIC(14,2),
    source_url        TEXT,
    platform          VARCHAR(50),                      -- e.g. Amazon, Alibaba
    scraped_at        TIMESTAMPTZ  DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_fact_global_price_commodity ON fact_global_price (commodity_id);
CREATE INDEX IF NOT EXISTS idx_fact_global_price_country ON fact_global_price (country_id);
CREATE INDEX IF NOT EXISTS idx_fact_global_price_time ON fact_global_price (time_id);

-- Fakta HPP UMKM (Harga Pokok Produksi)
CREATE TABLE IF NOT EXISTS fact_umkm_hpp (
    id                     SERIAL PRIMARY KEY,
    commodity_id           INT          NOT NULL REFERENCES dim_commodity(commodity_id),
    umkm_id                INT          NOT NULL REFERENCES dim_umkm(umkm_id),
    time_id                INT          NOT NULL REFERENCES dim_time(time_id),
    hpp_idr                NUMERIC(14,2) NOT NULL,       -- dalam Rupiah
    production_capacity_kg NUMERIC(10,2),
    lead_time_days         SMALLINT,
    created_at             TIMESTAMPTZ  DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_fact_umkm_hpp_commodity ON fact_umkm_hpp (commodity_id);
CREATE INDEX IF NOT EXISTS idx_fact_umkm_hpp_umkm ON fact_umkm_hpp (umkm_id);

-- Fakta Tren Ekspor (data BPS/Kemendag)
CREATE TABLE IF NOT EXISTS fact_export_trend (
    id                SERIAL PRIMARY KEY,
    commodity_id      INT          NOT NULL REFERENCES dim_commodity(commodity_id),
    country_id        INT          NOT NULL REFERENCES dim_country(country_id),
    time_id           INT          NOT NULL REFERENCES dim_time(time_id),
    export_value_usd  NUMERIC(16,2),
    export_volume_kg  NUMERIC(14,2),
    growth_rate_pct   NUMERIC(6,2),                      -- pertumbuhan (%)
    source            VARCHAR(50),                        -- BPS / Kemendag
    created_at        TIMESTAMPTZ  DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_fact_export_trend_commodity ON fact_export_trend (commodity_id);
CREATE INDEX IF NOT EXISTS idx_fact_export_trend_country ON fact_export_trend (country_id);

-- Fakta Skor Market Gap (hasil analisis AI)
CREATE TABLE IF NOT EXISTS fact_market_gap_score (
    id                    SERIAL PRIMARY KEY,
    commodity_id          INT          NOT NULL REFERENCES dim_commodity(commodity_id),
    country_id            INT          NOT NULL REFERENCES dim_country(country_id),
    umkm_id               INT          NOT NULL REFERENCES dim_umkm(umkm_id),
    time_id               INT          NOT NULL REFERENCES dim_time(time_id),
    global_price_usd      NUMERIC(12,2),
    hpp_idr               NUMERIC(14,2),
    exchange_rate         NUMERIC(10,2),                  -- USD/IDR saat kalkulasi
    estimated_margin_pct  NUMERIC(6,2),                   -- estimasi margin (%)
    gap_score             NUMERIC(5,3),                   -- skor gap 0-1
    roi_score             NUMERIC(5,3),                   -- skor ROI 0-1
    recommendation        TEXT,                            -- ringkasan rekomendasi
    calculated_at         TIMESTAMPTZ  DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_fact_market_gap_commodity ON fact_market_gap_score (commodity_id);
CREATE INDEX IF NOT EXISTS idx_fact_market_gap_country ON fact_market_gap_score (country_id);
CREATE INDEX IF NOT EXISTS idx_fact_market_gap_umkm ON fact_market_gap_score (umkm_id);
CREATE INDEX IF NOT EXISTS idx_fact_market_gap_score_val ON fact_market_gap_score (gap_score DESC);

-- ---- schema/003_pgvector_tables.sql ----
-- =============================================
-- NusantaraExport.AI — pgvector Tables
-- =============================================
-- Tabel untuk embeddings: RAG documents & HS Code matching.

-- Dokumen RAG (untuk LLM context retrieval)
CREATE TABLE IF NOT EXISTS rag_documents (
    id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    title       VARCHAR(300)  NOT NULL,
    content     TEXT          NOT NULL,
    source_url  TEXT,
    doc_type    VARCHAR(50),                          -- e.g. regulasi, panduan_ekspor
    country     VARCHAR(3),                           -- ISO code negara terkait
    embedding   vector(1536),                         -- embedding vector
    metadata    JSONB         DEFAULT '{}',
    created_at  TIMESTAMPTZ   DEFAULT NOW(),
    updated_at  TIMESTAMPTZ   DEFAULT NOW()
);

-- HNSW index untuk pencarian approximate nearest neighbor
CREATE INDEX IF NOT EXISTS idx_rag_documents_embedding
    ON rag_documents
    USING hnsw (embedding vector_cosine_ops)
    WITH (m = 16, ef_construction = 64);

CREATE INDEX IF NOT EXISTS idx_rag_documents_type ON rag_documents (doc_type);
CREATE INDEX IF NOT EXISTS idx_rag_documents_country ON rag_documents (country);

-- Embeddings HS Code (untuk pencocokan semantik produk → kode HS)
CREATE TABLE IF NOT EXISTS hs_code_embeddings (
    id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    hs_code     VARCHAR(12)  NOT NULL,
    description TEXT         NOT NULL,
    section     VARCHAR(10),                           -- section HS (I-XXI)
    chapter     VARCHAR(10),                           -- chapter HS (01-97)
    embedding   vector(1536),                          -- embedding vector
    created_at  TIMESTAMPTZ  DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_hs_code_embedding
    ON hs_code_embeddings
    USING hnsw (embedding vector_cosine_ops)
    WITH (m = 16, ef_construction = 64);

CREATE UNIQUE INDEX IF NOT EXISTS idx_hs_code_unique ON hs_code_embeddings (hs_code);
CREATE INDEX IF NOT EXISTS idx_hs_code_chapter ON hs_code_embeddings (chapter);

-- ---- schema/004_umkm_profiles.sql ----
-- Table for UMKM Profiles
CREATE TABLE IF NOT EXISTS umkm_profiles (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id VARCHAR(255) UNIQUE NOT NULL, -- Logical user ID from Auth or Session
    business_name VARCHAR(255) NOT NULL,
    owner_name VARCHAR(255),
    product_category VARCHAR(100), -- e.g., 'Coffee', 'Spices', 'Handicraft'
    production_capacity_monthly DECIMAL(12, 2), -- in KG or units
    hpp_per_unit DECIMAL(12, 2), -- Harga Pokok Produksi
    description TEXT,
    location VARCHAR(255),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Index for faster profile lookup
CREATE INDEX IF NOT EXISTS idx_umkm_user_id ON umkm_profiles(user_id);

-- Placeholder for Export Document Logs
CREATE TABLE IF NOT EXISTS export_document_logs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    umkm_id UUID REFERENCES umkm_profiles(id),
    document_type VARCHAR(50), -- 'Commercial Invoice', 'Packing List'
    country_destination VARCHAR(100),
    file_path TEXT, -- S3/Local path to the generated PDF
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- ---- schema/005_users.sql ----
-- =============================================
-- NusantaraExport.AI — Users Table for JWT Auth
-- Database: nusantaraexport_ai (port 5432)
-- =============================================

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

CREATE TABLE IF NOT EXISTS users (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    full_name VARCHAR(255) NOT NULL,
    email VARCHAR(255) UNIQUE NOT NULL,
    password VARCHAR(255) NOT NULL,  -- bcrypt hashed, never plain text
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Index for fast email lookups during login
CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);

-- Auto-update updated_at on row modification
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

CREATE OR REPLACE TRIGGER update_users_updated_at
    BEFORE UPDATE ON users
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- ---- schema/006_community.sql ----
-- =======================================================
-- NusantaraExport.AI — Community Forum Schema
-- Database: nusantaraexport_ai (port 5432)
-- =======================================================

CREATE TABLE IF NOT EXISTS community_categories (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) UNIQUE NOT NULL,
    description TEXT,
    icon VARCHAR(50) DEFAULT 'MessageSquare', -- Nama Lucide React Icon
    slug VARCHAR(100) UNIQUE NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS community_posts (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    category_id INTEGER NOT NULL REFERENCES community_categories(id) ON DELETE RESTRICT,
    title VARCHAR(255) NOT NULL,
    content TEXT NOT NULL,
    tags VARCHAR(50)[], -- Array of tags, e.g., ['logistik', 'kopi']
    views_count INTEGER DEFAULT 0,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS community_comments (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    post_id UUID NOT NULL REFERENCES community_posts(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    parent_id UUID REFERENCES community_comments(id) ON DELETE CASCADE, -- Untuk nested replies
    content TEXT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS community_reactions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    post_id UUID NOT NULL REFERENCES community_posts(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    reaction_type VARCHAR(20) DEFAULT 'upvote',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (post_id, user_id, reaction_type)
);

CREATE TABLE IF NOT EXISTS community_bookmarks (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    post_id UUID NOT NULL REFERENCES community_posts(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (post_id, user_id)
);

-- Indeks untuk pencarian cepat dan join data
CREATE INDEX IF NOT EXISTS idx_community_posts_category ON community_posts(category_id);
CREATE INDEX IF NOT EXISTS idx_community_posts_user ON community_posts(user_id);
CREATE INDEX IF NOT EXISTS idx_community_comments_post ON community_comments(post_id);
CREATE INDEX IF NOT EXISTS idx_community_comments_parent ON community_comments(parent_id);
CREATE INDEX IF NOT EXISTS idx_community_reactions_post ON community_reactions(post_id);

-- Auto-update updated_at pada postingan
CREATE OR REPLACE FUNCTION update_community_posts_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

CREATE OR REPLACE TRIGGER update_posts_updated_at
    BEFORE UPDATE ON community_posts
    FOR EACH ROW
    EXECUTE FUNCTION update_community_posts_updated_at();

-- Auto-update updated_at pada komentar
CREATE OR REPLACE FUNCTION update_community_comments_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

CREATE OR REPLACE TRIGGER update_comments_updated_at
    BEFORE UPDATE ON community_comments
    FOR EACH ROW
    EXECUTE FUNCTION update_community_comments_updated_at();

-- ---- schema/007_ai_logs.sql ----
-- =============================================
-- NusantaraExport.AI — AI Inference Logs
-- Merekam setiap inferensi AI untuk metrik nyata
-- Database: nusantaraexport_ai (port 5432)
-- =============================================

CREATE TABLE IF NOT EXISTS ai_inference_logs (
    id               UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    module           VARCHAR(50)  NOT NULL,   -- "chat", "packaging", "nego_coach", "hs_code", "dry_run", dll.
    ai_tier          VARCHAR(30)  NOT NULL,   -- "gemini_flash" | "backup_llm" | "rule_based"
    model_used       VARCHAR(80),             -- "gemini-3.5-flash-lite"
    confidence       FLOAT,                   -- 0.0 – 1.0 estimasi
    finish_reason    VARCHAR(30),             -- "STOP" | "MAX_TOKENS" | "SAFETY" | "RECITATION"
    response_time_ms INTEGER,                 -- latency aktual dalam ms
    has_image        BOOLEAN      DEFAULT false,
    -- User feedback (human oversight)
    feedback         SMALLINT,                -- NULL = belum ada | +1 = membantu | -1 = salah/menyesatkan
    feedback_note    TEXT,                    -- catatan opsional dari user saat laporkan salah
    created_at       TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Index untuk query agregat per modul dan waktu
CREATE INDEX IF NOT EXISTS idx_ai_logs_module     ON ai_inference_logs(module);
CREATE INDEX IF NOT EXISTS idx_ai_logs_tier       ON ai_inference_logs(ai_tier);
CREATE INDEX IF NOT EXISTS idx_ai_logs_created    ON ai_inference_logs(created_at);
CREATE INDEX IF NOT EXISTS idx_ai_logs_feedback   ON ai_inference_logs(feedback) WHERE feedback IS NOT NULL;

-- View untuk agregat cepat (dipakai oleh /api/ai/transparency/metrics)
CREATE OR REPLACE VIEW ai_metrics_summary AS
SELECT
    module,
    COUNT(*)                                                    AS total_calls,
    ROUND(AVG(confidence)::NUMERIC, 3)                         AS avg_confidence,
    ROUND(AVG(response_time_ms)::NUMERIC, 0)                   AS avg_response_time_ms,
    COUNT(*) FILTER (WHERE ai_tier = 'gemini_flash')            AS gemini_calls,
    COUNT(*) FILTER (WHERE ai_tier = 'backup_llm')              AS backup_llm_calls,
    COUNT(*) FILTER (WHERE ai_tier = 'rule_based')              AS rule_based_calls,
    COUNT(*) FILTER (WHERE feedback = 1)                        AS helpful_count,
    COUNT(*) FILTER (WHERE feedback = -1)                       AS wrong_count
FROM ai_inference_logs
GROUP BY module;

-- ---- schema/008_export_documents.sql ----
-- =======================================================
-- NusantaraExport.AI — Export Documents Schema (9 Doc Types)
-- Database: nusantaraexport_ai (port 5432)
-- =======================================================

CREATE TABLE IF NOT EXISTS export_documents (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title VARCHAR(255) DEFAULT 'Draft Dokumen Ekspor',
    status VARCHAR(50) DEFAULT 'draft',
    
    -- Step 1: Profil UMKM (Auto-filled)
    company_logo_url TEXT,
    company_name VARCHAR(255),
    company_address TEXT,
    company_phone VARCHAR(100),
    company_email VARCHAR(255),
    company_website VARCHAR(255),
    owner_name VARCHAR(255),
    
    -- Step 2: Produk & Buyer
    product_name VARCHAR(255),
    hs_code VARCHAR(50),
    product_spec TEXT,
    items JSONB DEFAULT '[]'::jsonb,
    buyer_name VARCHAR(255),
    buyer_country VARCHAR(100),
    buyer_address TEXT,
    incoterm VARCHAR(50),
    payment_method VARCHAR(100),
    transaction_date DATE,
    invoice_ref_no VARCHAR(100),
    
    -- Step 3: Pengiriman
    port_loading VARCHAR(255),
    port_destination VARCHAR(255),
    vessel_name VARCHAR(255),
    etd_date DATE,
    eta_date DATE,
    container_no VARCHAR(100),
    seal_no VARCHAR(100),
    container_type VARCHAR(100),
    forwarder_name VARCHAR(255),
    pickup_address TEXT,
    
    -- Step 4: Keuangan
    usd_idr_rate NUMERIC(15, 2),
    price_at_warehouse NUMERIC(15, 2),
    qty_kg NUMERIC(15, 2),
    loading_cost NUMERIC(15, 2),
    trucking_cost NUMERIC(15, 2),
    thc_cost NUMERIC(15, 2),
    insurance_pct NUMERIC(5, 2),
    deposit_pct NUMERIC(5, 2),
    bank_account TEXT,
    
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_export_documents_user ON export_documents(user_id);
CREATE INDEX IF NOT EXISTS idx_export_documents_updated ON export_documents(updated_at DESC);

-- ---- schema/008_subscription.sql ----
-- =============================================
-- NusantaraExport.AI — Subscription Schema
-- Tambahkan kolom langganan ke tabel users
-- Database: nusantaraexport_ai (port 5432)
-- =============================================

-- Tambah kolom subscription_tier dan expires_at ke tabel users
ALTER TABLE users
  ADD COLUMN IF NOT EXISTS subscription_tier VARCHAR(20) DEFAULT 'free' NOT NULL,
  ADD COLUMN IF NOT EXISTS subscription_expires_at TIMESTAMP WITH TIME ZONE;

-- Index untuk query cepat berdasarkan tier
CREATE INDEX IF NOT EXISTS idx_users_subscription_tier ON users(subscription_tier);

-- Pastikan semua user yang sudah ada mendapat tier 'free' sebagai default
UPDATE users
SET subscription_tier = 'free'
WHERE subscription_tier IS NULL;

-- Verifikasi hasil migrasi
SELECT
  COUNT(*) AS total_users,
  COUNT(*) FILTER (WHERE subscription_tier = 'free')    AS free_tier,
  COUNT(*) FILTER (WHERE subscription_tier = 'starter') AS starter_tier,
  COUNT(*) FILTER (WHERE subscription_tier = 'pro')     AS pro_tier,
  COUNT(*) FILTER (WHERE subscription_tier = 'premium') AS premium_tier
FROM users;

-- ---- schema/009_vision_analyses.sql ----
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

-- =====================================================================
-- 2. MIGRATIONS
-- =====================================================================

-- ---- migrations/002_marketplace_schema.sql ----
-- ============================================================
-- NusantaraExport.AI — Migration 002: Marketplace Schema
-- Jalankan di Supabase SQL Editor atau psql:
--   psql $AUTH_DATABASE_URL -f 002_marketplace_schema.sql
-- ============================================================

-- marketplace_products: Produk UMKM siap ekspor
CREATE TABLE IF NOT EXISTS marketplace_products (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         UUID REFERENCES users(id) ON DELETE SET NULL,
    name            VARCHAR(255) NOT NULL,
    hs_code         VARCHAR(20),
    category        VARCHAR(100) NOT NULL,
    description     TEXT,
    price_usd       NUMERIC(12,2) NOT NULL CHECK (price_usd > 0),
    price_idr       NUMERIC(15,0),
    min_order_qty   VARCHAR(50),
    images          JSONB DEFAULT '[]'::jsonb,
    badges          JSONB DEFAULT '[]'::jsonb,
    location        VARCHAR(255),
    lead_time       VARCHAR(100),
    packaging       VARCHAR(255),
    status          VARCHAR(20) NOT NULL DEFAULT 'active'
                    CHECK (status IN ('active','draft','pending_review','archived')),
    seller_name     VARCHAR(255),
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

-- Auto-update updated_at trigger
CREATE OR REPLACE FUNCTION update_marketplace_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_marketplace_updated_at ON marketplace_products;
CREATE TRIGGER trg_marketplace_updated_at
    BEFORE UPDATE ON marketplace_products
    FOR EACH ROW EXECUTE FUNCTION update_marketplace_updated_at();

-- marketplace_buyers: Buyer internasional
CREATE TABLE IF NOT EXISTS marketplace_buyers (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id             UUID REFERENCES users(id) ON DELETE SET NULL,
    company_name        VARCHAR(255) NOT NULL,
    country             VARCHAR(100) NOT NULL,
    contact_email       VARCHAR(255),
    target_categories   JSONB DEFAULT '[]'::jsonb,
    interested_hs_codes JSONB DEFAULT '[]'::jsonb,
    annual_volume_usd   NUMERIC(15,2),
    is_verified         BOOLEAN NOT NULL DEFAULT FALSE,
    notes               TEXT,
    created_at          TIMESTAMPTZ DEFAULT NOW()
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_mp_products_status ON marketplace_products(status);
CREATE INDEX IF NOT EXISTS idx_mp_products_category ON marketplace_products(category);
CREATE INDEX IF NOT EXISTS idx_mp_products_hs_code ON marketplace_products(hs_code);
CREATE INDEX IF NOT EXISTS idx_mp_products_created ON marketplace_products(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_mp_buyers_country ON marketplace_buyers(country);
CREATE INDEX IF NOT EXISTS idx_mp_buyers_verified ON marketplace_buyers(is_verified);

-- ============================================================
-- SEED DATA: Lihat migration 004_marketplace_whatsapp.sql
-- Produk aktif marketplace dikelola via migration 004.
-- ============================================================

-- ============================================================
-- SEED DATA: Buyer Internasional
-- ============================================================
INSERT INTO marketplace_buyers
    (company_name, country, contact_email, target_categories,
     interested_hs_codes, annual_volume_usd, is_verified, notes)
VALUES
    ('Yamamoto Trading Co.',
     'Jepang',
     'sourcing@yamamoto-trading.co.jp',
     '["Makanan & Minuman","Minyak Atsiri"]',
     '["0901","0803","2101"]',
     2500000,
     TRUE,
     'Importir kopi dan teh premium Jepang. Prioritas produk organik bersertifikat.'),

    ('Global Craft Imports GmbH',
     'Jerman',
     'buy@globalcraft-imports.de',
     '["Kerajinan","Tekstil & Pakaian","Furniture"]',
     '["4602","6304","9401"]',
     1800000,
     TRUE,
     'Distributor produk artisanal Asia Tenggara ke pasar UE. Perlu bukti EUDR.'),

    ('Sunrise Aromatics Pte Ltd',
     'Singapura',
     'procurement@sunrise-aromatics.sg',
     '["Minyak Atsiri"]',
     '["3301","3302"]',
     900000,
     TRUE,
     'Hub distribusi minyak atsiri ke seluruh Asia. Payment L/C 90 hari.')
ON CONFLICT DO NOTHING;

-- Konfirmasi
SELECT 'marketplace_products table ready' as status
UNION ALL
SELECT 'marketplace_buyers created with ' || COUNT(*) || ' records' as status FROM marketplace_buyers;

-- ---- migrations/003_users_profile_columns.sql ----
-- ============================================================
-- NusantaraExport.AI — Migration 003: Tambah kolom profil users
-- Jalankan di Supabase SQL Editor:
-- ============================================================

-- Tambah kolom profil UMKM ke tabel users (jika belum ada)
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema='public' AND table_name='users' AND column_name='phone'
    ) THEN
        ALTER TABLE users ADD COLUMN phone VARCHAR(30);
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema='public' AND table_name='users' AND column_name='business_name'
    ) THEN
        ALTER TABLE users ADD COLUMN business_name VARCHAR(255);
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema='public' AND table_name='users' AND column_name='province'
    ) THEN
        ALTER TABLE users ADD COLUMN province VARCHAR(100);
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema='public' AND table_name='users' AND column_name='products'
    ) THEN
        ALTER TABLE users ADD COLUMN products TEXT;
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema='public' AND table_name='users' AND column_name='export_destinations'
    ) THEN
        ALTER TABLE users ADD COLUMN export_destinations TEXT;
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema='public' AND table_name='users' AND column_name='updated_at'
    ) THEN
        ALTER TABLE users ADD COLUMN updated_at TIMESTAMPTZ DEFAULT NOW();
    END IF;
END $$;

-- Konfirmasi
SELECT column_name, data_type
FROM information_schema.columns
WHERE table_name = 'users'
ORDER BY ordinal_position;

-- ---- migrations/004_marketplace_whatsapp.sql ----
-- ============================================================
-- NusantaraExport.AI — Migration 004: Tambah WhatsApp ke Marketplace
-- Jalankan di Supabase SQL Editor atau psql:
--   psql $AUTH_DATABASE_URL -f 004_marketplace_whatsapp.sql
-- ============================================================

-- Tambahkan kolom whatsapp_number ke marketplace_products (jika belum ada)
ALTER TABLE marketplace_products
    ADD COLUMN IF NOT EXISTS whatsapp_number VARCHAR(20);

COMMENT ON COLUMN marketplace_products.whatsapp_number IS
    'Nomor WhatsApp penjual dalam format internasional (tanpa +), contoh: 6281318756412';

-- ============================================================
-- Hapus semua produk seed lama (bersihkan data demo sebelumnya)
-- ============================================================
DELETE FROM marketplace_products
WHERE seller_name IN (
    'Koperasi Kopi Gayo',
    'Rotan Lestari Bali',
    'Batik Pusaka Solo',
    'Cokelat Nusantara',
    'Atsiri Alam Indonesia',
    'Jepara Woodcraft',
    'UMKM Lunelo',
    'Lunelo'
);

-- ============================================================
-- SEED DATA: Produk Lunelo — Keycap Fidget Keychain
-- IDR 25.000 ~ USD 1.56 → markup ekspor: USD 2.50
-- ============================================================
INSERT INTO marketplace_products
    (name, hs_code, category, description, price_usd, price_idr,
     min_order_qty, images, badges, location, lead_time, packaging,
     status, seller_name, whatsapp_number)
VALUES
    ('Lunelo Keycap Fidget Keychain',
     '3926.40',
     'Kerajinan',
     'Cute handmade keycap fidget keychain by Lunelo — little things, big smiles! Heart-shaped clicker keycap with kawaii custom sticker inside, paired with a red carabiner ring and adorable strawberry charm. Custom orders available. Handmade with love in Bandung, Indonesia.',
     2.50, 25000,
     '50 pcs',
     '["/lunelo-keychain.jpg"]',
     '["Handmade","Custom Order","Kawaii"]',
     'Bandung, Jawa Barat',
     '7-10 Hari Kerja',
     'Bubble Wrap + OPP Bag, 50 pcs per box',
     'active',
     'Lunelo',
     '6281318756412');

-- Konfirmasi
SELECT name, price_usd, price_idr, seller_name, whatsapp_number
FROM marketplace_products
WHERE seller_name = 'Lunelo';

-- ---- migrations/005_buyer_rfq_badges.sql ----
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

-- ---- migrations/006_matchmaking_embeddings.sql ----
-- ============================================================
-- 006: Embedding untuk matchmaking buyer–produk (Prompt 6)
-- Dimensi 768 = gemini-embedding-001 dengan outputDimensionality=768
-- (fallback OpenAI text-embedding-3-small dimensions=768). Diisi oleh
-- server/scripts/backfill_embeddings.py.
-- ============================================================
CREATE EXTENSION IF NOT EXISTS vector;
ALTER TABLE marketplace_products ADD COLUMN IF NOT EXISTS embedding vector(768);
ALTER TABLE marketplace_products ADD COLUMN IF NOT EXISTS embedding_model VARCHAR(60);
ALTER TABLE marketplace_buyers   ADD COLUMN IF NOT EXISTS embedding vector(768);
ALTER TABLE marketplace_buyers   ADD COLUMN IF NOT EXISTS embedding_model VARCHAR(60);
-- Kode negara ISO-2 pembeli (untuk mencocokkan data Comtrade), mis. 'de'
ALTER TABLE marketplace_buyers   ADD COLUMN IF NOT EXISTS country_code VARCHAR(2);

-- ---- migrations/007_wa_optin_payments.sql ----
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

-- ---- migrations/008_comtrade_cache.sql ----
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

-- ---- migrations/009_export_journeys.sql ----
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

-- =====================================================================
-- 3. TABEL RUNTIME + KNOWLEDGE BASE REGULASI
-- =====================================================================

-- Tabel knowledge base regulasi (sebelumnya hanya dibuat saat startup backend)
CREATE TABLE IF NOT EXISTS regulations (
    id VARCHAR(50) PRIMARY KEY,
    text TEXT NOT NULL,
    source VARCHAR(255),
    category VARCHAR(100),
    search_vector tsvector GENERATED ALWAYS AS
        (to_tsvector('indonesian', coalesce(text,'') || ' ' || coalesce(source,''))) STORED,
    created_at TIMESTAMP DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS regulations_search_idx ON regulations USING GIN(search_vector);
INSERT INTO regulations (id, text, source, category) VALUES ('reg_001', 'Untuk menikmati tarif preferensi perjanjian dagang, eksportir melampirkan Surat Keterangan Asal (SKA / Certificate of Origin) yang diajukan lewat sistem e-SKA Kementerian Perdagangan dan diterbitkan Instansi Penerbit SKA (IPSKA). Ke negara ASEAN dipakai SKA Form D (ATIGA); ke Tiongkok dipakai SKA Form E (ACFTA). Berlaku juga untuk kopi.', 'Kemendag — Surat Keterangan Asal (e-SKA)', 'Legal')
ON CONFLICT (id) DO UPDATE SET text = EXCLUDED.text, source = EXCLUDED.source, category = EXCLUDED.category;
INSERT INTO regulations (id, text, source, category) VALUES ('reg_002', 'Pemberitahuan Ekspor Barang (PEB) disampaikan secara elektronik ke Bea Cukai melalui sistem kepabeanan (CEISA) yang terintegrasi dengan INSW. PEB diajukan paling cepat 7 hari sebelum tanggal perkiraan ekspor dan paling lambat sebelum barang ekspor masuk ke kawasan pabean pelabuhan muat. Dasar hukum kepabeanan: UU No. 10/1995 jo. UU No. 17/2006 tentang Kepabeanan.', 'PMK 145/PMK.04/2014 jo. PMK 21/PMK.04/2019 (Ekspor)', 'Customs')
ON CONFLICT (id) DO UPDATE SET text = EXCLUDED.text, source = EXCLUDED.source, category = EXCLUDED.category;
INSERT INTO regulations (id, text, source, category) VALUES ('reg_003', 'FDA Amerika Serikat mengatur label makanan kemasan impor: wajib panel Nutrition Facts sesuai format FDA, deklarasi alergen utama (mis. susu, telur, kacang, gandum, kedelai, ikan, kerang, wijen), nama produk, berat bersih, daftar bahan, nama dan alamat produsen/distributor, serta negara asal (mis. ''Product of Indonesia''). Fasilitas produksi pangan juga wajib terdaftar di FDA (Food Facility Registration).', 'FDA Food Labeling Guide', 'Packaging')
ON CONFLICT (id) DO UPDATE SET text = EXCLUDED.text, source = EXCLUDED.source, category = EXCLUDED.category;
INSERT INTO regulations (id, text, source, category) VALUES ('reg_004', 'Jepang (Plant Protection Station, MAFF) mewajibkan sertifikat fitosanitari (Phytosanitary Certificate) dari otoritas karantina negara asal untuk tumbuhan dan produk tumbuhan segar seperti sayuran, buah, dan kayu tertentu. Di Indonesia sertifikat ini diterbitkan oleh Badan Karantina Indonesia (Barantin). Beberapa produk segar dilarang masuk Jepang dari negara tertentu karena risiko hama.', 'MAFF Japan — Plant Protection Station', 'Region')
ON CONFLICT (id) DO UPDATE SET text = EXCLUDED.text, source = EXCLUDED.source, category = EXCLUDED.category;
INSERT INTO regulations (id, text, source, category) VALUES ('reg_005', 'Permendag No. 23 Tahun 2023 tentang Kebijakan dan Pengaturan Ekspor (menggantikan Permendag No. 19/2021) mengatur bahwa eksportir wajib memiliki Nomor Induk Berusaha (NIB) dari sistem OSS. NIB berfungsi sebagai identitas pelaku usaha dan dokumen dasar untuk melakukan kegiatan ekspor.', 'Permendag No. 23/2023', 'Legal')
ON CONFLICT (id) DO UPDATE SET text = EXCLUDED.text, source = EXCLUDED.source, category = EXCLUDED.category;
INSERT INTO regulations (id, text, source, category) VALUES ('reg_006', 'Produk makanan olahan untuk ekspor: Sertifikat Kesehatan (Health Certificate) diperlukan bila dipersyaratkan oleh negara tujuan, dan untuk pangan olahan dapat diajukan ke BPOM. Label minimal memuat nama produk, daftar bahan, berat bersih, nama dan alamat produsen, tanggal kedaluwarsa, serta negara asal, dengan bahasa yang diminta negara tujuan.', 'BPOM — Sertifikat Ekspor Pangan Olahan', 'Health')
ON CONFLICT (id) DO UPDATE SET text = EXCLUDED.text, source = EXCLUDED.source, category = EXCLUDED.category;
INSERT INTO regulations (id, text, source, category) VALUES ('reg_007', 'Ekspor kopi ke Uni Eropa: residu pestisida tidak boleh melebihi batas maksimum (MRL) Regulasi (EC) No. 396/2005. EU Deforestation Regulation (EUDR, Regulasi (EU) 2023/1115) mewajibkan uji tuntas dan data geolokasi kebun untuk membuktikan kopi tidak berasal dari lahan deforestasi setelah 31 Desember 2020. Tanggal penerapan EUDR sudah ditunda beberapa kali; cek tanggal berlaku terbaru di situs Komisi Eropa.', 'EUDR (EU) 2023/1115 & MRL (EC) 396/2005', 'Region')
ON CONFLICT (id) DO UPDATE SET text = EXCLUDED.text, source = EXCLUDED.source, category = EXCLUDED.category;
INSERT INTO regulations (id, text, source, category) VALUES ('reg_008', 'Perjanjian IJEPA (Indonesia–Jepang) memberi tarif preferensi untuk banyak produk pertanian, termasuk kopi. Untuk memperoleh tarif preferensi, eksportir melampirkan SKA Form IJEPA yang diterbitkan IPSKA. Besaran tarif berbeda per pos HS; cek jadwal tarif Japan Customs untuk pos HS produk Anda.', 'IJEPA — Ketentuan Asal Barang', 'FTA')
ON CONFLICT (id) DO UPDATE SET text = EXCLUDED.text, source = EXCLUDED.source, category = EXCLUDED.category;
INSERT INTO regulations (id, text, source, category) VALUES ('reg_009', 'ACFTA (ASEAN–Tiongkok) membebaskan atau menurunkan bea masuk untuk sebagian besar pos tarif produk pangan olahan asal Indonesia, termasuk makanan ringan seperti keripik. Eksportir wajib melampirkan SKA Form E. Pastikan pos HS produk masuk daftar preferensi (normal track) Tiongkok.', 'ACFTA — Jadwal Tarif Tiongkok', 'FTA')
ON CONFLICT (id) DO UPDATE SET text = EXCLUDED.text, source = EXCLUDED.source, category = EXCLUDED.category;
INSERT INTO regulations (id, text, source, category) VALUES ('reg_010', 'RCEP (Regional Comprehensive Economic Partnership) mulai berlaku 1 Januari 2022 dan berlaku untuk Indonesia sejak 2 Januari 2023. Anggotanya 15 negara Asia-Pasifik (10 ASEAN, Tiongkok, Jepang, Korea Selatan, Australia, Selandia Baru). Tarif preferensi tergantung komoditas dan negara tujuan; eksportir memakai SKA Form RCEP.', 'RCEP Agreement', 'FTA')
ON CONFLICT (id) DO UPDATE SET text = EXCLUDED.text, source = EXCLUDED.source, category = EXCLUDED.category;
INSERT INTO regulations (id, text, source, category) VALUES ('reg_011', 'Ekspor kerajinan kayu ke Uni Eropa: dokumen V-Legal dari SVLK berlaku sebagai Lisensi FLEGT berdasarkan perjanjian VPA Indonesia–UE, sehingga dianggap memenuhi EU Timber Regulation (EUTR) dan ketentuan legalitas kayu. Kemasan kayu (palet, peti) wajib diberi perlakuan dan tanda ISPM-15. Indonesia adalah penerima GSP standar UE (bukan GSP+); tarif preferensi tergantung pos HS.', 'FLEGT VPA Indonesia–UE & ISPM-15', 'Region')
ON CONFLICT (id) DO UPDATE SET text = EXCLUDED.text, source = EXCLUDED.source, category = EXCLUDED.category;
INSERT INTO regulations (id, text, source, category) VALUES ('reg_012', 'Korea Selatan (MFDS) menerapkan Positive List System (PLS) untuk residu pestisida pada semua produk pertanian impor: pestisida yang belum punya batas maksimum residu (MRL) di Korea dikenai batas default 0,01 mg/kg. Eksportir kopi, teh, rempah-rempah, dan sayuran sebaiknya melakukan uji lab residu sebelum pengiriman.', 'MFDS Korea — Pesticide Positive List System', 'Health')
ON CONFLICT (id) DO UPDATE SET text = EXCLUDED.text, source = EXCLUDED.source, category = EXCLUDED.category;
INSERT INTO regulations (id, text, source, category) VALUES ('reg_013', 'Letter of Credit (L/C) adalah cara pembayaran ekspor yang paling aman bagi penjual. Bank penerbit menjamin pembayaran bila dokumen pengiriman sesuai syarat L/C. Dokumen yang biasa diminta: Bill of Lading, Commercial Invoice, Packing List, Certificate of Origin, dan Insurance Certificate.', 'UCP 600 - ICC Rules', 'Finance')
ON CONFLICT (id) DO UPDATE SET text = EXCLUDED.text, source = EXCLUDED.source, category = EXCLUDED.category;
INSERT INTO regulations (id, text, source, category) VALUES ('reg_014', 'Asuransi Kargo Ekspor (Marine Cargo Insurance) melindungi barang dari risiko kerusakan selama transit. Polis All Risks (Clause A) mencakup semua risiko kecuali yang dikecualikan secara spesifik. Premi umumnya berkisar 0.3-0.5% dari nilai CIF barang (estimasi pasar, tergantung barang dan rute).', 'Institute Cargo Clauses 2009', 'Finance')
ON CONFLICT (id) DO UPDATE SET text = EXCLUDED.text, source = EXCLUDED.source, category = EXCLUDED.category;
INSERT INTO regulations (id, text, source, category) VALUES ('reg_015', 'Indonesia National Single Window (INSW), dikelola Lembaga National Single Window (LNSW), mengintegrasikan layanan perizinan ekspor-impor dari berbagai kementerian/lembaga. Pengajuan PEB, SKA, dan sertifikat karantina terhubung lewat portal insw.go.id.', 'Perpres No. 44/2018 tentang INSW', 'Digital')
ON CONFLICT (id) DO UPDATE SET text = EXCLUDED.text, source = EXCLUDED.source, category = EXCLUDED.category;

-- =====================================================================
-- 4. SEED DATA DEMO (hapus bagian ini bila tidak ingin akun demo)
-- =====================================================================

-- ---- seeds/002_community_seeds.sql ----
-- =======================================================
-- NusantaraExport.AI — Community Forum Seed Data
-- =======================================================

INSERT INTO community_categories (name, description, icon, slug)
VALUES 
    ('Logistik & Kontainer', 'Diskusi mengenai pengiriman barang, pemilihan kargo, LCL/FCL, dokumen kepabeanan, dan tips pengapalan.', 'Truck', 'logistik-dan-kontainer'),
    ('Sertifikasi & Regulasi', 'Tanya jawab seputar sertifikasi Halal, HACCP, standar FDA, phytosanitary, dan bea cukai negara tujuan ekspor.', 'FileCheck', 'sertifikasi-dan-regulasi'),
    ('Pembayaran & Keuangan', 'Membahas Letter of Credit (L/C), metode pembayaran ekspor yang aman, asuransi ekspor, dan pendanaan ekspor.', 'DollarSign', 'pembayaran-dan-keuangan'),
    ('Pojok Curhat UMKM', 'Ruang santai sesama pelaku UMKM untuk berbagi perjuangan, hambatan, kegagalan, dan motivasi dalam perjalanan ekspor.', 'HeartHandshake', 'pojok-curhat-umkm')
ON CONFLICT (slug) DO UPDATE 
SET name = EXCLUDED.name,
    description = EXCLUDED.description,
    icon = EXCLUDED.icon;

-- ---- seeds/003_demo_buyer_umkm.sql ----
-- ============================================================
-- Seed demo (lokal/demo saja): 1 buyer, 2 UMKM, 5 produk berbahasa Inggris.
-- Password semua akun demo: Demo12345!  (JANGAN dipakai di produksi)
-- Idempoten: ON CONFLICT DO NOTHING dengan UUID tetap.
-- ============================================================
INSERT INTO users (id, full_name, email, password, role) VALUES
 ('d0000000-0000-4000-8000-000000000001', 'Gayo Highland Coffee', 'umkm.kopi@demo.nusantaraexport.id',
  '$2b$12$ko090JNMqteIf.9fPZcu8./G0Ri6UnbSYod7NRdGRWAa5v/PdaPUi', 'umkm'),
 ('d0000000-0000-4000-8000-000000000002', 'Jepara Craft Studio', 'umkm.kayu@demo.nusantaraexport.id',
  '$2b$12$ko090JNMqteIf.9fPZcu8./G0Ri6UnbSYod7NRdGRWAa5v/PdaPUi', 'umkm'),
 ('d0000000-0000-4000-8000-000000000003', 'Berlin Bean Import GmbH', 'buyer@demo.nusantaraexport.id',
  '$2b$12$ko090JNMqteIf.9fPZcu8./G0Ri6UnbSYod7NRdGRWAa5v/PdaPUi', 'buyer')
ON CONFLICT (id) DO NOTHING;

INSERT INTO marketplace_products
 (id, user_id, name, hs_code, category, description, price_usd, min_order_qty, location, lead_time, packaging, status, seller_name)
VALUES
 ('e0000000-0000-4000-8000-000000000001', 'd0000000-0000-4000-8000-000000000001',
  'Gayo Arabica Roasted Coffee 250g', '0901.21', 'Coffee',
  'Single-origin Arabica from the Gayo highlands, Aceh. Medium roast, whole bean or ground.',
  8.50, '500 kg', 'Aceh Tengah, Indonesia', '21 days', 'Aluminium foil stand-up pouch 250 g', 'active', 'Gayo Highland Coffee'),
 ('e0000000-0000-4000-8000-000000000002', 'd0000000-0000-4000-8000-000000000001',
  'Gayo Arabica Green Beans Grade 1', '0901.11', 'Coffee',
  'Wet-hulled green coffee beans, screen 16+, moisture max 12.5%.',
  5.20, '1 ton', 'Aceh Tengah, Indonesia', '30 days', 'Jute bag 60 kg with GrainPro liner', 'active', 'Gayo Highland Coffee'),
 ('e0000000-0000-4000-8000-000000000003', 'd0000000-0000-4000-8000-000000000001',
  'Ground Ginger Powder', '0910.12', 'Spices',
  'Sun-dried Indonesian ginger, finely ground, no additives.',
  4.10, '200 kg', 'Aceh Tengah, Indonesia', '14 days', 'Kraft paper bag 1 kg', 'active', 'Gayo Highland Coffee'),
 ('e0000000-0000-4000-8000-000000000004', 'd0000000-0000-4000-8000-000000000002',
  'Hand-carved Teak Serving Tray', '4420.90', 'Handicraft',
  'Hand-carved from legally sourced teak (SVLK). Food-safe finish.',
  18.00, '100 pcs', 'Jepara, Indonesia', '45 days', 'Individual carton box, fumigated pallet', 'active', 'Jepara Craft Studio'),
 ('e0000000-0000-4000-8000-000000000005', 'd0000000-0000-4000-8000-000000000002',
  'Carved Wooden Wall Ornament', '4420.90', 'Handicraft',
  'Traditional Jepara floral carving, mahogany wood, 40 x 60 cm.',
  32.00, '50 pcs', 'Jepara, Indonesia', '45 days', 'Bubble wrap + carton, ISPM-15 pallet', 'active', 'Jepara Craft Studio')
ON CONFLICT (id) DO NOTHING;

-- ---- seeds/004_demo_buyers_profiles.sql ----
-- Profil buyer demo untuk matchmaking (lokal/demo saja). Idempoten.
INSERT INTO marketplace_buyers (id, user_id, company_name, country, country_code, contact_email,
    target_categories, interested_hs_codes, annual_volume_usd, is_verified, notes) VALUES
 ('f0000000-0000-4000-8000-000000000001', 'd0000000-0000-4000-8000-000000000003', 'Berlin Bean Import GmbH',
  'Germany', 'de', 'buyer@demo.nusantaraexport.id', '["Coffee"]', '["0901"]', 450000, TRUE,
  'Specialty coffee roaster sourcing single-origin Arabica and green beans from Southeast Asia.'),
 ('f0000000-0000-4000-8000-000000000002', NULL, 'Tokyo Home Living Co.', 'Japan', 'jp', NULL,
  '["Handicraft"]', '["4420"]', 200000, TRUE,
  'Home decor retailer looking for hand-carved wooden trays and wall ornaments.'),
 ('f0000000-0000-4000-8000-000000000003', NULL, 'Amsterdam Spice Traders', 'Netherlands', 'nl', NULL,
  '["Spices"]', '["0910"]', 150000, FALSE,
  'Wholesaler of dried spices and ginger powder for EU food manufacturers.')
ON CONFLICT (id) DO NOTHING;

-- =====================================================================
-- 5. ROW LEVEL SECURITY
-- =====================================================================

-- Aktifkan RLS di semua tabel public tanpa policy → anon/authenticated key Supabase tidak bisa
-- membaca/menulis lewat REST. Role owner (koneksi DATABASE_URL backend) tetap bisa akses penuh.
DO $$
DECLARE t record;
BEGIN
    FOR t IN SELECT tablename FROM pg_tables WHERE schemaname = 'public' LOOP
        EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY', t.tablename);
    END LOOP;
END $$;

COMMIT;

-- Cek cepat: daftar tabel yang terbentuk
SELECT table_name FROM information_schema.tables
WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
ORDER BY table_name;
