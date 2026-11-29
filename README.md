# NusantaraExport.AI

**Compliance Autopilot & Export Ecosystem berbasis AI untuk UMKM Indonesia**: cek HS Code, kesiapan ekspor, audit kemasan, dokumen ekspor otomatis (PDF), analisis peluang pasar (UN Comtrade), dan konsultasi regulasi lewat web atau WhatsApp.

Dibangun untuk Hackathon Pusat Inovasi Digital Indonesia (PIDI).

## Arsitektur

```
┌──────────────┐  HTTPS + JWT   ┌──────────────────────────┐
│  Frontend    │ ─────────────▶ │  Backend (server/)       │
│  React+Vite  │                │  FastAPI, port 8081      │
└──────────────┘                └────┬───────────┬─────────┘
                                     │           │
                    ┌────────────────▼──┐   ┌────▼──────────────────────┐
                    │ PostgreSQL 16     │   │ Google Gemini (teks,      │
                    │ + pgvector, Redis │   │ gambar, grounding search) │
                    └───────────────────┘   │ → fallback rule-based     │
                                            └───────────────────────────┘
```

Semua logika AI berjalan di `server/app/services/` memakai **Google Gemini**, dengan fallback rule-based agar fitur tidak pernah crash. Tidak ada layanan AI terpisah.

## Tech Stack

| Layer       | Teknologi                                                                     |
| ----------- | ----------------------------------------------------------------------------- |
| Frontend    | React 19 + Vite, Tailwind (CDN)                                               |
| Backend API | FastAPI (Python)                                                              |
| AI          | Google Gemini (`llm_service.py`) + RAG PostgreSQL full-text search + fallback rule-based |
| Data pasar  | UN Comtrade API (dengan data cadangan `market_fallback.json`)                 |
| WhatsApp    | Fonnte                                                                        |
| Database    | PostgreSQL 16 + pgvector, Redis                                               |
| Scraper     | Playwright (Python)                                                           |

## Quick Start

```bash
# 1. Database & Redis lokal (image pgvector/pgvector:pg16)
cd docker && docker compose up -d
database/apply_local.sh          # terapkan schema → migrations → seeds (lokal saja)

# 2. Backend (http://localhost:8081, docs di /docs)
cd server && pip install -r requirements.txt && python -m app.main

# 3. Frontend (http://localhost:5173)
cd frontend && npm install && npm run dev
```

## Struktur Folder

```
├── server/           # Backend FastAPI (semua fitur & AI)
├── frontend/         # React + Vite
├── ai-services/      # DEPRECATED: stub lama, tidak dipakai
├── scraper/          # Playwright pipeline
├── database/         # schema/, migrations/, seeds/, apply_local.sh
└── docker/           # Docker Compose (PostgreSQL + Redis)
```

## Environment Variables

Salin `.env.example` (root) dan `server/.env.example` menjadi `.env`, lalu isi nilainya. Jangan commit `.env`.
