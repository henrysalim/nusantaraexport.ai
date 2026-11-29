"""
Gabungkan seluruh SQL (schema → migrations → tabel runtime + knowledge base → seeds → RLS) menjadi SATU file
untuk project Supabase BARU: database/supabase_full_setup.sql

Pemakaian (dari root repo):  python3 database/build_supabase_setup.py
Jalankan ulang setiap kali ada file SQL baru agar file gabungan tetap sinkron.
"""
import ast
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent
OUT = ROOT / "supabase_full_setup.sql"

HEADER = f"""-- =====================================================================
-- NusantaraExport.AI — SETUP LENGKAP DATABASE SUPABASE (project baru)
-- Dibangkitkan otomatis oleh database/build_supabase_setup.py ({date.today().isoformat()})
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
"""

RUNTIME_DDL = """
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
"""

RLS = """
-- Aktifkan RLS di semua tabel public tanpa policy → anon/authenticated key Supabase tidak bisa
-- membaca/menulis lewat REST. Role owner (koneksi DATABASE_URL backend) tetap bisa akses penuh.
DO $$
DECLARE t record;
BEGIN
    FOR t IN SELECT tablename FROM pg_tables WHERE schemaname = 'public' LOOP
        EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY', t.tablename);
    END LOOP;
END $$;
"""

FOOTER = """
COMMIT;

-- Cek cepat: daftar tabel yang terbentuk
SELECT table_name FROM information_schema.tables
WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
ORDER BY table_name;
"""


def sql_str(v: str) -> str:
    return "'" + v.replace("'", "''") + "'"


def load_regulations() -> list:
    tree = ast.parse((REPO / "server/app/services/vector_store.py").read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "BOOTSTRAP_REGULATIONS" for t in node.targets):
            return ast.literal_eval(node.value)
    raise SystemExit("BOOTSTRAP_REGULATIONS tidak ditemukan")


def section(title: str) -> str:
    return f"\n-- =====================================================================\n-- {title}\n-- =====================================================================\n"


def main():
    parts = [HEADER]
    groups = [("1. SCHEMA", "schema"), ("2. MIGRATIONS", "migrations")]
    for title, folder in groups:
        parts.append(section(title))
        for f in sorted((ROOT / folder).glob("*.sql")):
            if f.name == "001_extensions.sql":
                continue  # digantikan blok ekstensi Supabase di header
            parts.append(f"\n-- ---- {folder}/{f.name} ----\n{f.read_text(encoding='utf-8').strip()}\n")

    parts.append(section("3. TABEL RUNTIME + KNOWLEDGE BASE REGULASI"))
    parts.append(RUNTIME_DDL)
    for r in load_regulations():
        parts.append(
            "INSERT INTO regulations (id, text, source, category) VALUES "
            f"({sql_str(r['id'])}, {sql_str(r['text'])}, {sql_str(r['source'])}, {sql_str(r['category'])})\n"
            "ON CONFLICT (id) DO UPDATE SET text = EXCLUDED.text, source = EXCLUDED.source, category = EXCLUDED.category;\n")

    parts.append(section("4. SEED DATA DEMO (hapus bagian ini bila tidak ingin akun demo)"))
    for f in sorted((ROOT / "seeds").glob("*.sql")):
        parts.append(f"\n-- ---- seeds/{f.name} ----\n{f.read_text(encoding='utf-8').strip()}\n")

    parts.append(section("5. ROW LEVEL SECURITY"))
    parts.append(RLS)
    parts.append(FOOTER)
    OUT.write_text("".join(parts), encoding="utf-8")
    print(f"Tulis {OUT.relative_to(REPO)} ({sum(p.count(chr(10)) for p in parts)} baris)")


if __name__ == "__main__":
    main()
