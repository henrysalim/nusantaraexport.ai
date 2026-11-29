-- ============================================================
-- NusantaraExport.AI — Migration 005: Role pengguna (umkm / buyer / admin)
-- Jalankan di Supabase SQL Editor SEBELUM deploy kode backend baru.
-- Akun yang sudah ada otomatis menjadi 'umkm'.
-- ============================================================

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name = 'users' AND column_name = 'role'
    ) THEN
        ALTER TABLE users ADD COLUMN role VARCHAR(20) NOT NULL DEFAULT 'umkm';
        ALTER TABLE users
            ADD CONSTRAINT chk_users_role CHECK (role IN ('umkm', 'buyer', 'admin'));
    END IF;
END $$;

CREATE INDEX IF NOT EXISTS idx_users_role ON users(role);
