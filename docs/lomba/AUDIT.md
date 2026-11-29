# Audit Jalan — NusantaraExport.AI

Tanggal: 29 Nov 2026. Branch `livi`, setelah pull `origin/main` (01ed6ad).
Cara: sistem **benar-benar dijalankan** di lokal (Docker `pgvector/pgvector:pg16` + Redis 7, backend FastAPI, build frontend), lalu setiap endpoint dipanggil dengan skrip Python. Backend diarahkan ke DB lokal, **bukan** Supabase produksi. `FONNTE_TOKEN` dikosongkan agar tidak ada WhatsApp sungguhan terkirim.

## Ringkasan

- Alur utama **login → chat → HS Code → readiness → dokumen PDF** sekarang jalan dari ujung ke ujung (sebelumnya PDF selalu gagal 500).
- `GEMINI_MODEL=gemini-3.5-flash-lite` **valid** (dicek lewat list-models API).
- Tier Cendol/HuggingFace **dihapus**. Fallback sekarang Gemini → rule-based.
- Semua migrasi lolos pada DB kosong dan idempoten (dijalankan 2 kali tanpa error).
- 15 test regresi (`server/tests/`) lulus.

## Hasil per fitur

| Fitur | Status | Bukti | Perbaikan yang disarankan |
|---|---|---|---|
| Health / root | Jalan | `GET /health` 200 | Teks fitur sudah dikoreksi (bukan lagi "Cendol NLP" / "ChromaDB") |
| Auth (register, login, me) | Jalan | 201 / 200 / 200, token JWT terbit | Belum ada peran `buyer` (Prompt 3) |
| Chatbot `/api/chatbot/send` | Jalan (Gemini) | 200, 8,6 dtk, `data_sources` Gemini + RAG, ada tautan sumber | Endpoint **publik tanpa login dan tanpa rate limit**, sehingga ada risiko biaya Gemini. `referenced_sources` berupa string, bukan list |
| RAG `/api/rag/query` | Jalan (Gemini) | 200, 9,3 dtk | Knowledge base hanya **15 dokumen** (system card dulu mengklaim 127, sudah dikoreksi jadi dinamis) |
| HS Code `/api/compliance/hs-code` | Jalan | 200, 2,3 dtk. "kopi arabika sangrai bubuk" → 0901.21.10 | "keripik singkong pedas" → 2005.99.90 dengan keyakinan 0,49: perlu label "perlu verifikasi" dan evaluasi (Prompt 7) |
| Audit kemasan `/api/compliance/packaging-check` | Jalan (rule-based) | 200, sumber `packaging_regulations.json` | Tanpa foto, hasil hanya checklist umum. Prompt 2 menambah analisis foto dan mockup |
| Readiness `/api/simulator/readiness` | Jalan **setelah diperbaiki** | 200, 7–31 dtk | **Bug diperbaiki:** dokumen milik pengguna ("NIB") tidak cocok dengan nama dari Gemini ("NIB (Nomor Induk Berusaha)"), sehingga dihitung belum ada. Masih lambat: 4 panggilan Gemini berurutan dengan timeout 25 dtk |
| Dry run | Jalan | 200, sampai 25 dtk | Lambat. Sebaiknya paralel atau di-cache untuk demo |
| Nego Coach, Kalender, Post-export | Jalan | 200, 2,6–5,2 dtk | — |
| Market Gap `/api/market/analyze`, `/gap-analysis` | Jalan, sebagian data statis | 200, 12–22 dtk. `global_demand_usd` 8,5 M dari JSON cadangan, sumber "Comtrade Live 2023 + Fallback" | Prompt 11: per negara, tahun dinamis, cache, skor transparan |
| Profil UMKM | Jalan | save/get 200 | — |
| Draft dokumen (save/list/get) | Jalan | 200 | — |
| **PDF `/api/docs/generate/{type}`** | Jalan **setelah diperbaiki** | Sebelumnya **500** `'NoneType' object has no attribute 'split'`. Sekarang 200 `application/pdf` (invoice, packing list, perhitungan biaya) | **Bug diperbaiki:** kolom NULL dari DB menimpa default template |
| Komunitas | Jalan | categories/posts 200. Create 422 karena konten uji < 10 karakter (validasi benar) | — |
| Marketplace | Jalan | products/create/buyers/coop 200/201 | Hanya sisi penjual. Matchmaking = prefix HS Code (Prompt 4 dan 6) |
| AI Transparency | Jalan | system-card/metrics 200 | Klaim system card dikoreksi (2 tier, 15 dokumen, PostgreSQL FTS) |
| Subscription | Dummy | plans/my 200. `check/hs_code` 404 karena nama fitur uji tidak ada | Tidak ada pembayaran (Prompt 9) |
| Webhook Fonnte | Jalan secara logika | 200 `ignored: no_trigger_keyword` untuk "halo" | Butuh token Fonnte aktif dan Upstash untuk uji nyata (Prompt 8) |
| Frontend | Build jalan | `npm run build` sukses (bundle 678 kB). Semua path API di frontend cocok dengan route backend | `npm run lint`: **25 error lama** (unused vars, setState di effect, fast-refresh). Tidak menghalangi build |
| Rate limiting | **Tidak ada** | `slowapi` terpasang tetapi tidak ada `@limiter.limit` di endpoint mana pun | Tambahkan pada endpoint Gemini (dikerjakan bersama Prompt 1) |
| Redis | Fallback memori | Paket `redis` tidak ada di `requirements.txt`, sehingga cache selalu di memori | Tambahkan bila Redis dipakai di produksi |

## Migrasi database

| Pemeriksaan | Hasil awal | Setelah perbaikan |
|---|---|---|
| `001_extensions`, `003_pgvector_tables` | **Gagal**: image `postgres:16` tidak punya pgvector | Lolos: image diganti `pgvector/pgvector:pg16` |
| Idempotensi (jalan 2×) | **Gagal** di 002, 003, 005, 006 (index/trigger tanpa `IF NOT EXISTS`) | Lolos: `CREATE INDEX IF NOT EXISTS`, `CREATE OR REPLACE TRIGGER` |
| Nomor ganda `008_*` | `008_export_documents` dan `008_subscription` tidak saling bergantung, urutan alfabet aman | Dibiarkan. File baru mulai dari 009 / migrasi 005 |
| DB lokal lama | Hanya 2 tabel (init schema dulu berhenti di 001) | Semua schema diterapkan lewat `database/apply_local.sh` |

Catatan: mengganti image memicu *collation version mismatch* (glibc berbeda). Di DB lokal sudah diselesaikan dengan `REINDEX` + `REFRESH COLLATION VERSION`. Anggota tim lain yang memakai volume lama perlu melakukan hal yang sama atau menghapus `docker/postgres_data`.

## Perubahan yang dilakukan

1. `pdf_service.generate_doc`: buang kunci bernilai `None` sebelum render (memperbaiki semua 9 jenis PDF).
2. `readiness_service.doc_is_owned`: pencocokan nama dokumen yang dinormalisasi (alias NIB, SKA/COO, PEB, invoice), dipakai di `/readiness`.
3. `cendol_service.py` → `llm_service.py` (`CendolNLPService` → `LLMService`). Tier Cendol/HuggingFace dihapus. **Bug fallback diperbaiki:** tiga cabang rule-based mengembalikan string mentah, sehingga crash di pemanggil saat Gemini mati.
4. `load_dotenv(override=True)` → `load_dotenv()` di `db_config`, `llm_service`, dan `comtrade_service`. Dulu `.env` selalu menimpa env proses, sehingga test dan skrip lokal tidak bisa diarahkan dari produksi.
5. Teks "Cendol NLP" dan "ChromaDB" dihapus dari `main.py`, system card, dan docstring. Jumlah dokumen regulasi di system card sekarang dihitung dari DB.
6. README ditulis ulang tanpa klaim Whisper, XGBoost, atau Cendol. `ai-services/DEPRECATED.md` ditambahkan. `.env.example` dibersihkan dari variabel Cendol, Whisper, dan AI service. `AGENTS.md` diselaraskan.
7. `docker-compose.yml`: image pgvector, healthcheck memakai user yang benar. Schema dibuat idempoten. Ditambahkan `database/apply_local.sh`.
8. Test: `server/tests/` (pytest, `requirements-dev.txt`). Jalankan dengan `cd server && python -m pytest tests -q`.

## Belum bisa diuji / risiko

- **WhatsApp nyata**: token Fonnte sengaja dimatikan saat audit, dan Upstash tidak dipakai lokal.
- **`server/.env` mengarah ke Supabase produksi.** Skema produksi belum dicek terhadap migrasi baru. Migrasi ke produksi harus dijalankan manual setelah disetujui tim.
- **Latensi** readiness, dry-run, dan market (7–31 dtk) berisiko saat demo live. Perlu cache demo (Prompt 10).
- UI belum diuji klik demi klik di browser. Yang diverifikasi adalah API dan build frontend.
