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
