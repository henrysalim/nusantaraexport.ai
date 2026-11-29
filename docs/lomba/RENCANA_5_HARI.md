# Rencana Kerja 5 Hari — Innovation in AIction

Deadline PDF: **Kamis 3 Des 2026, 23.59 WIB** (kirim Rabu malam, Kamis hanya cadangan).
Pengumuman 10 tim: 4 Des. Demo: **8 Des** (5 menit + 3 menit tanya jawab).
Hari 1 = Sabtu 28 Nov. Hari 5 = Rabu 2 Des. Setelah itu Kamis 3 Des cadangan kirim, lalu 4–7 Des persiapan demo bila lolos.

## Status audit (dari kode, belum dijalankan)

| Area | Status |
|---|---|
| Chatbot Gemini + RAG ChromaDB + `<thinking>` + guard halusinasi | Ada di kode, **perlu diuji jalan** |
| HS Code, Readiness, Audit Kemasan, Nego Coach, DocGen PDF, Simulator, Comtrade | Ada di kode, perlu diuji |
| Bot WhatsApp (Fonnte webhook) | Ada. `FONNTE_TOKEN` tidak ada di `.env`, kemungkinan belum aktif |
| Marketplace (produk, buyers, cooperative-match) | Ada, tapi hanya sisi penjual |
| **`ai-services/` (ASR, TTS, HS Code, Market Gap XGBoost, LLM)** | **Stub semua (254 baris, isi `pass`).** Jangan dijual di pitch |
| Market Gap Score versi dasar (`comtrade_service`, `api/market.py`) | Ada (rumus sederhana, permintaan global dari JSON statis, tahun hardcode 2022/2023). Ditingkatkan di Prompt 11 |
| **Export Journey (jalur "habis ini ke mana")** | **Belum ada.** Ini jawaban atas "bedanya apa dengan ChatGPT" (Prompt 13) |
| Peran buyer, RFQ/inquiry, inbox | **Belum ada** |
| Badge Terverifikasi + hash/QR | **Belum ada** |
| Agen (function calling) | **Belum ada** (saat ini chatbot) |
| Multimodal foto → HS Code | **Belum ada** |
| Voice note WhatsApp | **Belum ada** (voice di web memakai API browser) |
| Matchmaking embedding | **Belum ada** (cooperative-match hanya prefix HS Code) |
| Evaluasi AI terukur | **Belum ada** |
| Payment gateway | **Belum ada** (`subscription.py` dummy) |
| Test | Hanya skrip manual `test_*.py` |

Keputusan: `ai-services/` tidak dikerjakan. Semua AI dijalankan di `server/` memakai Gemini (teks, gambar, audio). Hapus atau tandai "deprecated" di README agar tidak ada klaim palsu.

## Pembagian peran (tim maks. 4)
- **A – Backend AI:** agen, multimodal, voice, matchmaking, evaluasi
- **B – Backend/DB:** buyer, RFQ, badge, payment
- **C – Frontend:** halaman buyer, badge, UI agen, alur demo
- **D – Validasi & pitch:** wawancara, PDF, slide, skrip demo (tidak menulis kode)

Jika tim lebih kecil, urutan potong dari bawah: TTS → payment → voice note → matchmaking. **Jangan memotong Export Journey.**

## Hari 1 — Sabtu 28 Nov: fondasi dan validasi dimulai
- [ ] Jalankan seluruh sistem lokal. Catat tiap fitur: jalan / rusak / belum ada (isi tabel di atas dengan fakta). *(A, B, C)*
- [ ] Perbaiki bug yang menghalangi alur utama. Cek nama model `GEMINI_MODEL` valid (`gemini-3.5-flash-lite` perlu dipastikan lewat daftar model API). *(A)*
- [ ] Hapus klaim `ai-services` dari README. *(B)*
- [ ] **D: kirim ajakan wawancara ke 10 UMKM + 3 pembeli.** Target selesai 5 UMKM + 2 pembeli sebelum Selasa. Siapkan 5 pertanyaan: pernah ekspor? hambatan terbesar? biaya konsultan? cara cari buyer? apa yang membuat Anda percaya pada pemasok baru?
- [ ] Pilih **satu skenario demo** (contoh: kopi/ rempah ke Jerman) dan siapkan data uji.
- Selesai bila: daftar status fitur terisi, skenario demo dipilih, jadwal wawancara terkonfirmasi.

## Hari 2 — Minggu 29 Nov: otak AI
- [ ] **Export Agent** dengan function calling (Prompt 1). *(A)*
- [ ] **Export Journey**: skema + layanan next-best-action (Prompt 13, bagian backend). *(B)*
- [ ] **Foto produk → HS Code + audit kemasan** (Prompt 2). *(A)*
- [ ] Skema DB: peran buyer, `rfq`, `rfq_messages`, `verification_badges` (Prompt 3). *(B)*
- [ ] Kerangka halaman buyer (Prompt 4). *(C)*
- [ ] D: wawancara, tulis catatan dan kutipan.
- Selesai bila: agen menjawab skenario demo dari satu perintah; foto menghasilkan HS Code.

## Hari 3 — Senin 30 Nov: sisi buyer dan badge
- [ ] API + UI RFQ, inbox, **draf balasan AI** memakai Nego Coach (Prompt 4). *(B, C)*
- [ ] **Export Journey**: dasbor /perjalanan dan integrasi ke fitur lain (Prompt 13, frontend). *(C)*
- [ ] **Market Gap v2** per negara (Prompt 11). *(A)*
- [ ] **Badge Terverifikasi** + hash + QR + halaman verifikasi publik (Prompt 5). *(B, C)*
- [ ] **Matchmaking embedding** + alasan (Prompt 6). *(A)*
- [ ] D: selesaikan wawancara, mulai isi placeholder PDF.
- Selesai bila: buyer bisa kirim RFQ → UMKM lihat inbox + draf AI → badge bisa dipindai.

## Hari 4 — Selasa 1 Des: evaluasi dan WhatsApp
- [ ] **Evaluasi AI** 40 soal, hasilkan angka akurasi (Prompt 7). *(A)* Angka ini masuk PDF dan slide.
- [ ] **Voice note + notifikasi WhatsApp** (Prompt 8). *(A, B)* Butuh token Fonnte aktif.
- [ ] TTS "Dengarkan" (Prompt 12) — hanya bila ada waktu. *(C)*
- [ ] Payment sandbox Midtrans (Prompt 9) — hanya bila fitur lain sudah stabil. *(B)*
- [ ] **D: finalisasi PDF** dengan data wawancara dan angka evaluasi.
- Selesai bila: tabel evaluasi punya angka nyata; PDF final terisi.

## Hari 5 — Rabu 2 Des: kunci dan kirim
- [ ] Deploy (Vercel + backend) dan uji alur demo penuh dari awal sampai akhir, 3 kali. *(semua)*
- [ ] Rekam **video cadangan demo** 2 menit bila jaringan venue buruk. *(C, D)*
- [ ] Tinjau PDF terhadap kriteria (di bawah). **Kirim Rabu malam** lewat halaman `/daftar` AIClub. *(D)*
- [ ] Bekukan fitur. Hanya perbaiki bug.
- Selesai bila: PDF terkirim, konfirmasi email diterima, demo live URL stabil.

## 3 Des (cadangan) dan 4–7 Des (bila lolos)
- 3 Des: cadangan kirim ulang. Jangan menambah fitur.
- 4 Des: lineup diumumkan. Latihan demo dengan timer 5 menit. Siapkan 10 pertanyaan juri dan jawabannya.
- 5–7 Des: latihan 3 kali, siapkan akun uji, pastikan kuota API cukup, bawa video cadangan.

## Pemetaan kriteria penilaian

| Kriteria | Bobot | Yang harus dibawa |
|---|---|---|
| Validasi masalah & pengguna | 20% | ≥5 UMKM + 2 pembeli, kutipan nyata di PDF dan slide |
| Solusi & diferensiasi AI | 20% | Agen bertindak, multimodal, matchmaking, badge, **angka evaluasi** |
| Kesiapan produk & bukti demo | 20% | URL live, satu skenario mulus, video cadangan |
| Potensi pasar | 15% | Angka pasar **bersumber** (BPS/Kemendag/ITC), bukan perkiraan sendiri |
| Tim & eksekusi | 15% | Peran jelas, riwayat commit, kecepatan membangun |
| Traksi/viabilitas | 10% | Pengguna uji, LOI, atau daftar tunggu; model langganan (+ payment sandbox) |

## Risiko
1. **Validasi tidak sempat** → paling merusak (20%) dan tidak bisa dipalsukan. Mulai hari 1.
2. **Terlalu banyak fitur** → alur demo rusak. Satu skenario saja.
3. **Kuota/ketersediaan Gemini** saat demo → siapkan cache jawaban untuk skenario demo dan video cadangan.
4. **Angka tidak bersumber** → jangan tulis statistik yang tidak bisa dibuktikan.
