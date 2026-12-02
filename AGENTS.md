# AGENTS.md — NusantaraExport.AI

Panduan untuk agen AI (Claude Code, Codex, Cursor, Copilot, dll.) yang bekerja di repositori ini. Baca seluruh file ini sebelum mengubah kode.

---

## ⚠️ Aturan Wajib: Tanya Dulu Jika Ragu

**Jika ada keraguan sedikit pun, agen WAJIB bertanya ke user sebelum mengeksekusi atau mengimplementasikan apa pun.** Jangan berasumsi lalu langsung mengubah kode.

Situasi yang mewajibkan bertanya terlebih dahulu:

- Permintaan ambigu, kurang detail, atau bisa ditafsirkan lebih dari satu cara.
- Perubahan menyentuh area sensitif: skema database/migrasi, autentikasi (JWT, cookie), subscription/tier/pembayaran, konfigurasi CORS, atau konfigurasi deploy (Vercel, Docker).
- Ada konflik antara README, pitch deck, dan kode yang memengaruhi keputusan implementasi.
- Aksi yang sulit atau tidak bisa dibatalkan: menghapus file/data, menjalankan migrasi, `git push`, force-push, rewrite history.
- Menambah, menghapus, atau meng-upgrade dependency.
- Mengubah perilaku AI (system prompt, urutan tier fallback, guardrail anti-halusinasi).
- Ruang lingkup perubahan melebar di luar yang diminta.

Cara bertanya: ajukan pertanyaan singkat dan spesifik, sertakan opsi yang tersedia beserta **rekomendasi** Anda dan alasannya. Setelah user menjawab, baru eksekusi.

---

## 1. Ringkasan Produk

**NusantaraExport.AI** — *Compliance Autopilot & Export Ecosystem berbasis AI untuk UMKM Indonesia.* Dibangun untuk Hackathon Pusat Inovasi Digital Indonesia (PIDI). Prototipe live di **nusantaraexportai.id**.

**Masalah yang diselesaikan** (dari pitch deck):

- Hanya ~4% UMKM tembus pasar global; hanya 267 dari 100.000 UMKM siap ekspor.
- **Regulasi & dokumen**: puluhan dokumen spesifik per negara tujuan (PEB, COO/SKA, Phytosanitary, dll.).
- **Biaya konsultan**: Rp2–5 juta per engagement — tidak masuk akal untuk UMKM mikro.
- **Jaringan & literasi**: UMKM buta data tren pasar global dan tidak punya jaringan buyer.

**Persona pengguna**: pelaku UMKM mikro (fokus awal F&B kemasan & kerajinan tangan), literasi digital terbatas, lebih nyaman **bicara (voice-first)** atau mengetik dengan bahasa sehari-hari/daerah. Semua teks UI dan jawaban AI harus **Bahasa Indonesia yang sederhana dan ramah**.

**Alur pengguna**: Tanya (teks/suara) → Analisis AI (intent + validasi regulasi) → Dokumen otomatis (PDF) → Simulasi risiko (dry run, nego, kalender) → Terhubung dengan buyer (marketplace & komunitas).

**Model bisnis**: langganan bertingkat — `free`, `starter` (Rp49.000), `pro` (Rp79.000), `premium` (Rp99.000) per bulan. Lihat `frontend/src/context/SubscriptionContext.jsx`.

---

## 2. Fitur Utama → Lokasi Kode

| Fitur | Backend (`server/app/`) | Frontend (`frontend/src/`) |
| --- | --- | --- |
| Chatbot AI (teks/suara) + RAG + sitasi | `api/chat.py`, `api/rag.py`, `services/llm_service.py`, `services/rag_service.py`, `services/vector_store.py` | `components/VoiceDemoSection.jsx` |
| Auto-DocGen (PDF dokumen ekspor) | `api/docs.py`, `services/pdf_service.py` | `components/DocumentGenerator.jsx`, `components/docs/Step*.jsx` |
| Audit Kemasan (Packaging Checker) | `api/compliance.py` (`/packaging-check`), `services/packaging_service.py`, `services/packaging_regulations.json` | `components/PackagingChecker.jsx` |
| HS Code & FTA Optimizer | `api/compliance.py` (`/hs-code`), `services/hscode_service.py`, `services/hs_code_db.json` | `components/HSCodeOptimizer.jsx` |
| Export Readiness & Dry Run | `api/simulator.py` (`/readiness`, `/dry-run`), `services/readiness_service.py` | `components/ExportSimulator.jsx` |
| Nego Coach | `api/simulator.py` (`/nego-coach`), `services/nego_service.py` | `components/NegoCoach.jsx` |
| Smart Export Calendar | `api/simulator.py` (`/smart-calendar`), `services/calendar_service.py` | `components/SmartExportCalendar.jsx` |
| Post-Export Problem Solver | `api/simulator.py` (`/post-export-solve`), `services/post_export_service.py` | `components/PostExportSolver.jsx` |
| Market Gap Analysis (UN Comtrade) | `api/market.py`, `services/comtrade_service.py`, `services/market_fallback.json` | `components/MarketAnalysisCard.jsx` |
| Komunitas B2B | `api/community.py` | `pages/CommunityPage.jsx`, `pages/PostDetailPage.jsx` |
| Marketplace | `api/marketplace.py` | `pages/MarketplacePage.jsx` |
| WhatsApp Bot (Fonnte) | `api/webhook_fonnte.py`, `services/fonnte_service.py` | `components/FloatingChatButtons.jsx` |
| AI Transparency & HITL feedback | `api/ai_transparency.py`, `services/ai_metadata_service.py` | `components/AIConfidenceBadge.jsx`, `AIThinkingPanel.jsx`, `AISourcesPanel.jsx`, `AIFeedbackWidget.jsx`, `pages/AITransparencyPage.jsx` |
| Auth (JWT) | `api/auth.py`, `services/auth_service.py`, `middleware.py` | `context/AuthContext.jsx`, `components/ProtectedRoute.jsx`, `pages/LoginPage.jsx` |
| Subscription / gating fitur | `api/subscription.py` | `context/SubscriptionContext.jsx`, `components/ProtectedFeature.jsx`, `components/UpgradeModal.jsx`, `pages/PricingPage.jsx` |
| Profil UMKM | `api/umkm.py` | `pages/ProfilePage.jsx` |

Halaman utama semua fitur demo: `frontend/src/pages/DemoPage.jsx` (tab per fitur, masing-masing dibungkus `ProtectedFeature`).

**Asisten AI** (Export Agent + Konsultasi AI) bukan tab, melainkan satu tombol mengambang: `components/FloatingAssistant.jsx` (state di `context/AssistantContext.jsx`). **Produk aktif** diambil dari Perjalanan Ekspor lewat `context/ActiveProductContext.jsx` dan terkunci di semua fitur (`ActiveProductBar.jsx`); agen juga memaksa argumen tool memakai produk/negara terkunci (`export_agent.py`, `_PRODUCT_ARGS`). Alasan fitur terkunci langganan: `lib/featureAccess.js`. Mockup kemasan: GPT (`OPENAI_IMAGE_MODEL`) lebih dulu, Gemini image sebagai cadangan.

---

## 3. Arsitektur Aktual

> **Kode adalah sumber kebenaran.** README dan pitch deck menggambarkan arsitektur awal/konseptual; beberapa bagian sudah berbeda dari implementasi. Jika ragu, cek kode — dan bila perbedaannya memengaruhi keputusan, **tanyakan ke user**.

```
┌─────────────────────┐   axios (JWT)   ┌────────────────────────────┐
│ frontend/            │ ─────────────▶ │ server/  (FastAPI, :8081)  │
│ React 19 + Vite 8    │                │  api/ → services/ → config/│
│ Vercel (SPA)         │                │  Vercel serverless         │
└─────────────────────┘                └──────┬──────────┬──────────┘
                                               │          │
                         ┌─────────────────────▼──┐   ┌───▼──────────────────────┐
                         │ PostgreSQL (Supabase / │   │ LLM: Gemini (Tier 1)     │
                         │ Docker lokal) + Redis  │   │ → Rule-based (Tier 2)    │
                         │ (Upstash)              │   │                          │
                         └────────────────────────┘   └──────────────────────────┘
```

Poin penting:

- **`server/` adalah backend utama** (FastAPI, port `8081`). Entry lokal: `server/app/main.py`; entry Vercel: `server/api/index.py`.
- **`ai-services/` DEPRECATED** (stub ASR, TTS, HS code, market gap, llm; lihat `ai-services/DEPRECATED.md`). Logika AI yang dipakai ada di `server/app/services/`. Jangan menambah fitur ke `ai-services/`.
- **LLM fallback 3 tier** (lihat `server/app/services/llm_service.py` dan `openai_fallback.py`):
  1. Google Gemini (`GEMINI_MODEL`, default `gemini-3.5-flash-lite`; chat memakai `GEMINI_SEARCH_MODEL` untuk Google Search grounding, retry ke model Gemini cadangan bila 429/503) — primer.
  2. OpenAI (`OPENAI_MODEL`, default `gpt-5-mini`) bila Gemini gagal/429 — tier `backup_llm`.
  3. Rule-based engine — selalu jalan, tidak boleh crash.
  Tier Cendol/HuggingFace **sudah dihapus** atas keputusan tim (Nov 2026). Jangan menambahkannya kembali.
- **RAG** memakai **PostgreSQL full-text search (tsvector)** di `services/vector_store.py` dengan skor `relevance` (IDF) dan ambang `RAG_MIN_RELEVANCE`, lalu disaring `services/rag_guard.py` (LLM menilai relevansi & apakah pertanyaan bisa dijawab). Ambang hanya boleh disetel di set `dev` (`server/eval/`). Isi knowledge base & status verifikasinya: `docs/lomba/KB_REVIEW.md`.
- **Setup database Supabase baru**: `database/supabase_full_setup.sql` (dibangkitkan oleh `python3 database/build_supabase_setup.py` — jalankan ulang setiap menambah file SQL).
- **Database**: PostgreSQL via `psycopg2` dengan helper `execute_query` dan `execute_auth_query` di `server/app/config/db_config.py`. Redis (Upstash) di `server/app/config/redis_config.py`.
- **Frontend**: React 19, Vite 8, `react-router-dom` 7, `axios`, `lucide-react` (ikon), `gsap` (animasi). **Tailwind dimuat via CDN** di `frontend/index.html` (bukan paket npm) dengan tema kustom: `accent #C41E3A`, `accent-light #FEE2E2`, font *Google Sans*.

---

## 4. Struktur Folder

```
├── server/                     # Backend utama (FastAPI)
│   ├── app/
│   │   ├── main.py             # App, CORS, exception handler, startup, registrasi router
│   │   ├── middleware.py       # get_current_user / get_optional_user (JWT)
│   │   ├── api/                # Router per domain (chat, docs, simulator, compliance, ...)
│   │   ├── services/           # Logika bisnis & AI + data fallback .json
│   │   ├── config/             # db_config.py, redis_config.py
│   │   ├── models/             # database.py
│   │   └── utils/
│   ├── api/index.py            # Entry Vercel serverless
│   ├── test_*.py               # Skrip uji manual (bukan test suite)
│   ├── ingest_docs.py          # Ingest dokumen regulasi
│   └── vercel.json
├── frontend/                   # React + Vite
│   ├── index.html              # Tailwind CDN + konfigurasi tema
│   └── src/
│       ├── App.jsx             # Routing
│       ├── config.js           # API_BASE_URL
│       ├── services/api.js     # Axios client + refresh token (WAJIB dipakai untuk HTTP)
│       ├── context/            # AuthContext, SubscriptionContext
│       ├── pages/              # Halaman (route-level)
│       └── components/         # Komponen reusable; components/docs/ = wizard dokumen
├── ai-services/                # Modul AI terpisah (legacy)
├── scraper/scripts/            # Scraper tren ekspor & harga global
├── database/
│   ├── schema/                 # DDL awal (auto-run oleh Docker init)
│   ├── migrations/             # Perubahan skema berurutan
│   └── seeds/
├── docker/docker-compose.yml   # PostgreSQL 16 + Redis 7 lokal
└── .github/workflows/auto-pr.yml
```

---

## 5. Menjalankan Proyek

```bash
# Database & Redis lokal (image pgvector/pgvector:pg16)
cd docker && docker compose up -d
database/apply_local.sh   # schema → migrations → seeds, hanya untuk DB lokal

# Backend (http://localhost:8081, docs di /docs, health di /health)
cd server && pip install -r requirements.txt && python -m app.main

# Frontend (http://localhost:5173)
cd frontend && npm install && npm run dev
npm run lint      # ESLint
npm run build     # Build produksi
```

Environment: salin `.env.example` (root) dan `server/.env.example` menjadi `.env`. Variabel penting: `DATABASE_URL`, `AUTH_DATABASE_URL`, `GEMINI_API_KEY`, `GEMINI_MODEL`, `GEMINI_SEARCH_MODEL`, `JWT_SECRET_KEY`, `COMTRADE_API_KEY`, `FONNTE_TOKEN`, `ALLOWED_ORIGINS`, `VITE_API_BASE_URL`.

---

## 6. Konvensi Kode

### Backend (Python / FastAPI)

- **Router per domain** di `app/api/<domain>.py` dengan `router = APIRouter()`, lalu daftarkan di `app/main.py` dengan prefix `/api/<domain>` dan `tags`.
- **Pydantic `BaseModel`** untuk request & response; pakai `response_model=` pada endpoint.
- **Logika bisnis di `app/services/`**, bukan di router. Router tipis: validasi → panggil service → bentuk response.
- **Logging**: `logger = logging.getLogger(__name__)`; jangan pakai `print` di kode aplikasi.
- **Docstring modul** di bagian atas setiap file menjelaskan tujuan modul.
- **Auth**: `Depends(get_current_user)` untuk endpoint wajib login, `Depends(get_optional_user)` untuk endpoint publik yang bisa personal.
- **Database**: gunakan helper `execute_query` / `execute_auth_query` dengan **query terparameterisasi** (`%s`), jangan string formatting.
- **Fallback wajib**: fitur tidak boleh crash. Bungkus panggilan eksternal (LLM, Comtrade, DB) dengan `try/except` dan sediakan fallback (rule-based atau data `.json` di `services/`).
- **Pesan error untuk user dalam Bahasa Indonesia** (contoh: `"Terjadi kesalahan internal server."`).
- Konfigurasi dari environment via `os.getenv(...)` + `load_dotenv()`; jangan hardcode secret.

### Frontend (React)

- Komponen fungsi `.jsx`, nama file & komponen **PascalCase**, `export default function NamaKomponen`, satu komponen utama per file.
- `pages/` untuk komponen level route, `components/` untuk reusable, `context/` untuk state global.
- **Semua HTTP lewat `services/api.js`** (sudah menangani JWT, cookie `withCredentials`, dan refresh token). Jangan membuat instance axios baru.
- Styling dengan **utility class Tailwind** dan warna tema (`accent`, `accent-light`, `secondary`, `slate-soft`). CSS kustom hanya bila perlu (`index.css`, `App.css`, `pages/community.css`).
- Ikon dari `lucide-react`.
- Dokumentasikan props dengan blok komentar JSDoc di atas komponen (lihat `AIConfidenceBadge.jsx`).
- **Teks UI Bahasa Indonesia**; komentar kode boleh Indonesia atau Inggris.
- **Aksesibilitas**: label yang jelas, `aria-*`, kelas `sr-only`, dukungan `AccessibilityTools.jsx`; target pengguna termasuk yang literasi digitalnya rendah.
- Fitur berbayar dibungkus `ProtectedFeature` dan didaftarkan di `FEATURE_TIER` (`SubscriptionContext.jsx`).
- Ikuti aturan ESLint (`eslint.config.js`): React Hooks rules, `no-unused-vars`.

### Database (SQL)

- Tabel/skema baru → `database/schema/NNN_nama.sql`.
- Perubahan skema yang sudah ada → `database/migrations/NNN_nama.sql` dengan nomor berurutan.
- Sebelum membuat atau menjalankan migrasi, **konfirmasi ke user**.

### Git

- **Conventional Commits** dalam bahasa Inggris: `feat:`, `fix:`, `refactor:`, `chore:`, `docs:` (opsional scope, mis. `fix(db): ...`).
- Kerjakan di branch fitur. Push ke branch selain `main` otomatis membuat PR via `.github/workflows/auto-pr.yml`.
- Jangan commit/push tanpa diminta user.

---

## 7. Prinsip AI & Guardrail Anti-Halusinasi

Produk ini memberi informasi regulasi ekspor — kesalahan bisa merugikan UMKM. Saat mengubah logika AI:

- **Grounding**: jawaban harus berbasis konteks RAG dan/atau pencarian ke sumber resmi (INSW, Bea Cukai, Kemendag, Badan Karantina, BPOM, FDA, dll.).
- **Sitasi wajib**: sertakan sumber rujukan (lihat `grounding_sources` di `api/chat.py`).
- **Jangan mengarang** nomor regulasi, tarif, atau syarat. Jika tidak tahu, katakan tidak tahu.
- **Temperature rendah** (≈0.2) untuk jawaban regulasi.
- **Explainable AI**: blok `<thinking>` diekstrak dan ditampilkan sebagai "Proses Berpikir AI".
- **Metadata transparansi**: kembalikan `ai_metadata` (tier, confidence, model, latency) dan `inference_id` untuk feedback Human-in-the-loop (`AIFeedbackWidget`).
- Pertahankan **fallback 3 tier** (Gemini → OpenAI → rule-based) — jangan hapus tier tanpa persetujuan user.

---

## 8. Testing & Verifikasi

- Belum ada test suite formal (tidak ada pytest/vitest terkonfigurasi). Skrip di `server/test_*.py` adalah uji manual (`python test_rag.py "pertanyaan"`).
- Frontend: minimal jalankan `npm run lint` dan `npm run build` setelah perubahan.
- Backend: jalankan server lalu cek `/health` dan uji endpoint via Swagger di `/docs`.
- Jika ingin menambah framework testing, tanyakan ke user terlebih dahulu.

---

## 9. Hal yang Perlu Diwaspadai

- **CORS** dikonfigurasi di `server/app/main.py` (daftar origin + regex + handler OPTIONS + global exception handler yang ikut mengirim header CORS). Origin baru sebaiknya via env `ALLOWED_ORIGINS`.
- **Vercel serverless**: filesystem read-only — tulis file sementara ke `tempfile.gettempdir()` (lihat `api/docs.py`); ukuran lambda maks 50MB, jadi hindari dependency berat (model ML) di `server/requirements.txt`.
- **Secret**: jangan commit `.env`. Ada kredensial default yang ter-hardcode di `docker/docker-compose.yml` dan `server/app/config/db_config.py` — jangan disalin ke tempat lain, jangan ditampilkan, dan jangan ditiru di kode baru.
- **Startup**: `@app.on_event("startup")` mem-bootstrap data regulasi dan tabel dokumen; perubahan di sana berdampak ke cold start Vercel.
- **Data fallback** `.json` di `server/app/services/` dipakai saat API eksternal/DB gagal — jaga formatnya tetap kompatibel.
- Ada dua file dengan nomor `008_*` di `database/schema/` — perhatikan urutan eksekusi.
- Versi API tercantum di `main.py` (`2.3.0`) di beberapa tempat.

---

## 10. Roadmap (Konteks Prioritas)

Dari pitch deck:

- **Sedang dikembangkan**: ekspansi knowledge base, Auto-DocGen format PEB, integrasi payment gateway untuk langganan.
- **Direncanakan**: integrasi portal INSW & e-SKA, Export Credit Scoring (LPEI), matchmaking buyer, deployment produksi ke Alibaba Cloud, ekspansi ASEAN.
- **Mitigasi risiko**: deteksi perubahan regulasi via hash comparison harian + cron job; auto-fallback LLM agar latensi rendah.
