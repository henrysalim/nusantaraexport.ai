# Prompt Implementasi (untuk Claude Code)

Cara pakai: buka Claude Code di root repo `nusantaraexport.ai`, tempel satu prompt per sesi, dan kerjakan sesuai urutan. Prompt 0 wajib pertama.
Aturan umum yang sudah tertanam di tiap prompt: tiru konvensi kode yang ada, jangan menyentuh `.env`, jangan commit rahasia, tulis test, jalankan test, laporkan apa yang belum selesai secara jujur.

---

## Prompt 0 — Audit jalan (Hari 1)

```
Konteks: repo NusantaraExport.AI (FastAPI di server/, React+Vite di frontend/, PostgreSQL+pgvector, ChromaDB, Gemini via server/app/services/cendol_service.py). Folder ai-services/ hanya berisi stub.

Tugas: audit yang sebenarnya dijalankan, bukan hanya dibaca.
1. Jalankan database (docker/docker-compose.yml), backend, dan frontend secara lokal. Jangan membaca atau mencetak isi .env.
2. Untuk setiap router di server/app/api/ (auth, chat, rag, market, umkm, docs, simulator, compliance, community, marketplace, webhook_fonnte, ai_transparency, subscription), panggil endpoint utamanya dengan curl atau skrip Python, dan catat: jalan / error / butuh kredensial.
3. Periksa nilai GEMINI_MODEL terhadap daftar model yang tersedia dari API Gemini (list models) dan laporkan apakah valid.
4. Periksa apakah migrasi di database/schema dan database/migrations bisa diterapkan berurutan pada DB kosong tanpa error, dan apakah ada nomor ganda (ada dua file berawalan 008).
5. Tulis hasilnya ke docs/lomba/AUDIT.md sebagai tabel (fitur | status | bukti | perbaikan yang disarankan).
6. Perbaiki hanya bug yang menghalangi alur: login → chat → HS Code → readiness → dokumen PDF. Jangan menambah fitur.
7. Hapus klaim ai-services (Whisper, XGBoost, Cendol) dari README.md; tulis bahwa AI berjalan di server/ memakai Gemini.
Laporkan jujur bila ada yang tidak bisa dijalankan dan alasannya.
```

## Prompt 1 — Export Agent (function calling)

```
Konteks: server/app/services/cendol_service.py memanggil Gemini; layanan lain sudah ada: hscode_service.py, readiness_service.py, comtrade_service.py, packaging_service.py, rag_service.py/vector_store.py, simulator.py (api), nego_service.py, pdf_service.py.

Tugas: bangun "Export Agent" yang menjalankan loop tool-calling, bukan chatbot sekali jawab.
- Buat server/app/services/export_agent.py. Gunakan function calling Gemini (deklarasi fungsi + loop sampai model berhenti memanggil tool, batas maksimal 8 langkah).
- Tool yang dibungkus dari layanan yang sudah ada: classify_hs_code, search_regulations (RAG, harus mengembalikan sumber), get_trade_data (Comtrade, dengan fallback market_fallback.json), score_readiness, simulate_cost, check_packaging.
- Endpoint baru POST /api/agent/run di server/app/api/agent.py (daftarkan di main.py), memakai get_current_user dan rate limit seperti router lain. Dukung streaming (SSE) event: tool_call, tool_result, final.
- Output akhir terstruktur (Pydantic): ringkasan, hs_code + keyakinan, daftar langkah berurutan, risiko, sitasi[], dokumen yang disarankan.
- Anti-halusinasi: setiap klaim regulasi harus berasal dari hasil tool search_regulations; jika kosong, agen harus berkata tidak tahu dan menyarankan eskalasi ke instansi resmi. Catat tiap run lewat ai_metadata_service.log_inference.
- Frontend: komponen ExportAgentPanel.jsx di frontend/src/components/ yang menampilkan langkah tool secara live (ikon + nama tool + hasil ringkas), lalu rencana akhir. Tambahkan ke DemoPage.
- Test: pytest dengan Gemini di-mock; uji loop berhenti, batas langkah, dan kasus RAG kosong.
Kriteria selesai: perintah "kopi gayo 2 ton ke Jerman" menghasilkan rencana dengan ≥4 tool terpanggil dan sitasi.
```

## Prompt 2 — Foto produk → HS Code + audit kemasan + generate gambar kemasan ideal

```
Konteks: packaging_service.py sudah melakukan audit kemasan (baca dulu cara kerjanya dan packaging_regulations.json); hscode_service.py mengklasifikasi dari teks. Gemini mendukung input gambar dan juga pembuatan gambar (model image generation Gemini; periksa nama model yang tersedia lewat list-models API dan simpan di env GEMINI_IMAGE_MODEL, jangan hardcode).

Tugas A — analisis:
- Endpoint POST /api/vision/analyze (multipart, jpg/png, maks 5 MB, validasi tipe dan ukuran) di server/app/api/vision.py. Foto boleh kosong: jika pengguna belum punya kemasan, terima deskripsi teks produk saja.
- Kirim gambar ke Gemini dengan skema JSON terstruktur: jenis_produk, bahan, teks_label_terbaca, bahasa_label, perkiraan_hs_code (+ keyakinan 0-1), temuan_kemasan[], kekurangan_label[] untuk negara tujuan (parameter negara opsional).
- Validasi/koreksi HS Code lewat hscode_service dan periksa aturan negara tujuan lewat packaging_service. Jika keyakinan < 0.6 tandai "perlu verifikasi manusia".
- Catat di ai_inference_logs dan kembalikan id analisis (dipakai badge, Prompt 5).

Tugas B — generate gambar kemasan ideal (BARU):
- Dipicu bila: (a) pengguna belum punya kemasan, atau (b) audit menemukan ketidaksesuaian. Endpoint POST /api/vision/packaging-concept.
- Langkah 1: susun spesifikasi kemasan terstruktur (Pydantic) dari hasil audit + aturan negara tujuan: jenis kemasan, bahan, ukuran/berat bersih, elemen label wajib (nama produk, negara asal "Product of Indonesia", berat bersih, tanggal kedaluwarsa, nomor izin/sertifikasi, bahasa label, bar/QR bila perlu, peringatan alergen), tata letak tiap sisi, simbol/penanganan, dan alasan tiap elemen dengan sumber aturan.
- Langkah 2: dari spesifikasi itu bangun prompt gambar dan panggil model gambar Gemini untuk membuat 1-3 mockup kemasan. Teks pada mockup harus berasal dari spesifikasi (nama produk, berat), bukan karangan model.
- Langkah 3: kembalikan gambar (simpan di storage yang sudah dipakai app untuk dokumen/ekspor, bukan base64 besar di DB) + checklist kepatuhan + spesifikasi.
- WAJIB beri label di respons dan UI: "Ilustrasi konsep AI, bukan desain final. Teks pada gambar dapat salah; verifikasi dengan percetakan dan regulasi resmi." Model gambar bisa salah mengeja teks, jadi tampilkan spesifikasi teks yang benar berdampingan dengan gambar.
- Batasi pemakaian (rate limit per pengguna dan kuota harian sesuai paket di subscription.py) karena biaya.
- Fallback: bila model gambar gagal/tidak tersedia, kembalikan spesifikasi + checklist tanpa gambar, dengan pesan jelas.

Frontend: PhotoAnalyzer.jsx (unggah/ambil foto di ponsel, pratinjau, hasil berupa kartu HS Code + temuan berwarna). Bila ada kekurangan atau tidak ada kemasan, tombol "Buat konsep kemasan ideal" menampilkan galeri mockup + checklist + spesifikasi + tombol unduh PDF (pakai pdf_service). Tambahkan ke DemoPage.

Test: mock Gemini; file terlalu besar, tipe salah, JSON tidak valid, model gambar gagal (fallback), dan teks pada spesifikasi sama persis dengan yang dikirim ke prompt gambar.
Kriteria selesai: (1) foto kemasan kopi yang kurang label → HS Code, temuan kemasan, dan mockup kemasan yang diperbaiki; (2) tanpa foto, deskripsi "kopi bubuk 250g ke Jerman" → mockup + spesifikasi.
```

## Prompt 3 — Skema buyer, RFQ, dan badge

```
Konteks: database/migrations/002_marketplace_schema.sql memiliki marketplace_products dan marketplace_buyers; users ada di database/schema/005_users.sql; auth di server/app/api/auth.py dan middleware.py. Periksa dulu apakah tabel users sudah punya kolom role.

Tugas:
- Migrasi baru database/migrations/005_buyer_rfq_badges.sql (cek nomor berikutnya yang bebas): tambah role ('umkm' | 'buyer' | 'admin') di users bila belum ada; tabel rfq (id, buyer_id, product_id, quantity, target_price_usd, destination_country, message, status, created_at), rfq_messages (id, rfq_id, sender_id, body, is_ai_draft, created_at), verification_badges (id, product_id, readiness_score, hs_code, packaging_audit_id, payload_json, payload_hash, issued_at, expires_at, revoked). Indeks pada kolom pencarian dan foreign key.
- Perbarui registrasi dan login: pilihan peran buyer; JWT memuat role; buat dependency require_role(...) di middleware.py. Jangan merusak pengguna lama (default 'umkm').
- Perbarui seed demo: 1 buyer, 2 UMKM, 5 produk dengan teks Inggris.
- Test migrasi pada DB kosong dan idempotensi.
Kriteria selesai: migrasi berjalan dua kali tanpa error; buyer bisa register dan token memuat role.
```

## Prompt 4 — Sisi buyer: katalog Inggris, RFQ, inbox, draf balasan AI

```
Konteks: Prompt 3 sudah selesai. marketplace.py melayani produk; nego_service.py (Nego Coach) menghasilkan saran negosiasi; frontend/src/pages/MarketplacePage.jsx adalah halaman penjual.

Tugas backend (server/app/api/rfq.py, daftarkan di main.py):
- POST /api/rfq (buyer), GET /api/rfq/mine (buyer), GET /api/rfq/inbox (umkm), GET /api/rfq/{id}, POST /api/rfq/{id}/messages, PATCH /api/rfq/{id}/status.
- POST /api/rfq/{id}/ai-draft (umkm): buat draf balasan dalam bahasa Inggris memakai nego_service (ulang pakai, jangan duplikasi) dengan konteks produk, jumlah, harga target, data pasar; beri keluaran ringkas 3 varian (tegas/ramah/kompromi) dan alasan singkat. Draf disimpan is_ai_draft=true dan tidak pernah terkirim otomatis; UMKM harus menyetujui.
- Otorisasi ketat: buyer hanya melihat RFQ miliknya, UMKM hanya RFQ untuk produknya.
Tugas frontend:
- /katalog (publik, Inggris): daftar produk dengan filter negara, kategori, HS Code, badge terverifikasi; /katalog/:id detail + tombol "Request Quote".
- Dashboard buyer: daftar RFQ, percakapan.
- Inbox UMKM di ProfilePage atau halaman baru: daftar RFQ, tombol "Draf balasan AI", edit, kirim.
- Navigasi berdasarkan role (ProtectedRoute).
- Test API (otorisasi lintas pengguna harus ditolak) dan satu alur uji end-to-end.
Kriteria selesai: buyer mengirim RFQ → UMKM melihat di inbox → draf AI → UMKM kirim → buyer melihat balasan.
```

## Prompt 5 — Badge Terverifikasi Siap Ekspor (hash + QR)

```
Konteks: readiness_service.py menghitung skor kesiapan; Prompt 2 menghasilkan HS Code dan audit kemasan; tabel verification_badges ada dari Prompt 3. Tidak memakai blockchain.

Tugas:
- POST /api/badges/issue (umkm, per produk): syarat terbit: skor readiness ≥ ambang (konfigurasi), HS Code terverifikasi, audit kemasan tanpa temuan kritis. Jika tidak terpenuhi kembalikan daftar syarat yang belum dipenuhi.
- payload_json = {product_id, seller_id, hs_code, readiness_score, audit_summary, issued_at, expires_at}; payload_hash = SHA-256 dari JSON kanonik (kunci terurut); tambahkan tanda tangan HMAC-SHA256 memakai kunci BADGE_SIGNING_KEY dari environment (tambahkan ke .env.example, jangan isi nilai nyata).
- GET /api/badges/verify/{id} publik tanpa login: hitung ulang hash dan tanda tangan, kembalikan valid / dimodifikasi / dicabut / kedaluwarsa.
- QR (library qrcode) mengarah ke /verifikasi/:id di frontend. Halaman publik menampilkan status, ringkasan, dan tanggal.
- Badge tampil di kartu produk katalog dan di PDF dokumen (pdf_service) bila tersedia.
- Test: hash stabil, manipulasi payload terdeteksi, badge kedaluwarsa/dicabut.
Kriteria selesai: scan QR dari ponsel membuka halaman valid; mengubah satu field di DB membuat verifikasi gagal.
```

## Prompt 6 — Matchmaking buyer–produk (embedding + penjelasan)

```
Konteks: pgvector aktif (database/schema/003_pgvector_tables.sql), vector_store.py menyediakan embedding. marketplace.py memiliki /buyers dan /cooperative-match (hanya prefix HS Code).

Tugas:
- Tambah kolom embedding vector ke marketplace_products dan marketplace_buyers (migrasi baru, dimensi mengikuti model embedding yang sudah dipakai di vector_store.py), isi lewat skrip backfill.
- Layanan matchmaking_service.py: skor gabungan = kemiripan embedding (minat buyer vs produk) + kecocokan HS Code 4 digit + negara tujuan + bobot tren impor dari comtrade_service (dengan fallback). Bobot di konfigurasi.
- GET /api/match/products-for-buyer dan GET /api/match/buyers-for-product, masing-masing top-N dengan field alasan[] yang disusun dari faktor skor (contoh: "HS 0901 cocok; impor Jerman naik X% menurut Comtrade 20XX"). Jangan membuat angka yang tidak berasal dari data; bila data tidak ada, katakan.
- Opsional: kalimat penjelasan dari Gemini yang hanya boleh memakai faktor skor yang diberikan.
- Frontend: kartu "Pembeli yang cocok" di dashboard UMKM dan "Produk yang cocok" di dashboard buyer, dengan alasan terlihat.
- Test: urutan skor deterministik pada seed.
Kriteria selesai: untuk skenario demo, buyer Jerman muncul di puncak untuk produk kopi dengan alasan yang benar.
```

## Prompt 7 — Evaluasi AI terukur

```
Konteks: butuh angka nyata untuk PDF dan slide juri (kriteria diferensiasi AI).

Tugas:
- Buat server/eval/ berisi dataset JSONL: (a) 40 produk dengan HS Code acuan (6 digit, dari sumber resmi/BTKI; tandai sumbernya dan tandai kasus ambigu), (b) 30 pertanyaan regulasi dengan jawaban acuan + dokumen sumber yang diharapkan, (c) 10 pertanyaan jebakan di luar cakupan/tidak ada datanya (agen harus menolak menebak).
- Skrip server/eval/run_eval.py: jalankan terhadap agen dan hscode_service, hitung: akurasi HS Code 4 dan 6 digit, tingkat sitasi (jawaban dengan sumber valid), tingkat penolakan benar untuk pertanyaan jebakan, latensi p50/p95, biaya token. Keluarkan eval/results.json dan tabel Markdown.
- Jangan menyetel prompt khusus untuk lulus dataset uji; pisahkan 10 contoh sebagai set pengembangan dan sisanya sebagai set uji yang tidak boleh dilihat saat tuning.
- Tampilkan ringkasan hasil di halaman ai_transparency yang sudah ada.
- Laporkan angka apa adanya, termasuk yang buruk, dan daftar kasus gagal.
Kriteria selesai: tabel hasil dengan angka nyata dan daftar kegagalan.
```

## Prompt 8 — Voice note WhatsApp + notifikasi matchmaking

```
Konteks: webhook_fonnte.py menerima pesan WhatsApp (sesi di Redis, dedup, lock) dan fonnte_service.py mengirim balasan. ai-services/asr hanyalah stub; jangan dipakai.

Tugas:
- Di webhook, deteksi pesan audio (voice note): unduh file dari URL yang diberikan Fonnte (validasi domain dan ukuran maksimal, timeout), transkripsi memakai Gemini (input audio) ke teks Indonesia, lalu teruskan ke Export Agent (Prompt 1) seperti pesan teks. Balas ringkas dan terstruktur (maks ~1000 karakter, daftar langkah).
- Tambah notifikasi: saat matchmaking (Prompt 6) menemukan buyer dengan skor tinggi, atau RFQ baru masuk, kirim WhatsApp ke UMKM yang telah memberi persetujuan (kolom opt-in; tambahkan lewat migrasi). Batasi frekuensi (maks N per hari).
- FONNTE_TOKEN dan kunci lain hanya dari environment; tambahkan ke .env.example tanpa nilai.
- Test dengan payload webhook tiruan dan Gemini di-mock; uji pesan duplikat dan file terlalu besar.
Kriteria selesai: kirim voice note "mau ekspor kopi ke Jerman" → balasan teks dengan langkah. Laporkan jika token Fonnte tidak tersedia dan uji hanya dengan mock.
```

## Prompt 9 — Payment langganan (sandbox)

```
Konteks: server/app/api/subscription.py hanya dummy (PLANS: free/starter 49.000/pro). Tujuan: bukti kelayakan bisnis di mode sandbox, bukan produksi.

Tugas:
- Integrasi Midtrans Snap sandbox (atau Xendit test mode bila lebih mudah): POST /api/subscription/checkout membuat transaksi dan mengembalikan snap token; POST /api/subscription/notify menerima webhook, WAJIB memverifikasi signature_key (SHA512 order_id+status_code+gross_amount+server_key) dan idempotensi; baru setelah settlement mengaktifkan paket dan masa berlaku.
- Kunci hanya dari environment (MIDTRANS_SERVER_KEY, MIDTRANS_CLIENT_KEY, tambahkan ke .env.example tanpa nilai). Tampilkan banner "mode uji" di UI.
- Frontend: PricingPage memanggil checkout dan membuka Snap popup; halaman hasil.
- Tabel transaksi (migrasi) dengan status dan jejak audit. Jangan pernah menyimpan data kartu.
- Test: signature salah ditolak, webhook ganda tidak mengaktifkan dua kali.
Tidak termasuk: escrow antar-buyer dan UMKM (butuh perizinan; tulis di roadmap saja).
Kriteria selesai: pembayaran sandbox mengubah paket pengguna dari free ke starter.
```

## Prompt 10 — Pemoles demo (Hari 5)

```
Tugas: siapkan alur demo 5 menit yang tidak bisa gagal.
- Skrip seed demo: akun UMKM, akun buyer, produk kopi dengan badge terbit, 1 RFQ siap, data Comtrade ter-cache untuk skenario (agar demo tidak bergantung jaringan).
- Cache hasil agen untuk skenario demo dengan tombol "mode demo" yang jelas terlihat (tidak menyamarkan sebagai live); bila API gagal, tampilkan hasil cache yang diberi label.
- Halaman /demo-flow dengan tombol per langkah: foto → agen → badge → RFQ → draf AI → WhatsApp.
- Periksa tampilan ponsel dan layar proyektor (kontras, ukuran font ≥ 18px untuk bagian demo).
- Skrip health-check yang memeriksa semua endpoint demo sebelum tampil.
- Jangan menambah fitur baru.
```

## Prompt 11 — Market Gap Scorer v2 (peningkatan dari yang sudah ada)

```
Konteks: skor dasar sudah ada. comtrade_service.calculate_market_gap menghitung gap_score = (impor global - ekspor Indonesia)/impor global; fetch_market_analysis memakai data ekspor Indonesia live dari Comtrade, tetapi permintaan global dari market_fallback.json (statis) dan tahun dikunci 2022/2023. api/market.py mengembalikan skor + ringkasan Gemini. Folder ai-services/market_gap hanyalah stub XGBoost; jangan dipakai dan jangan mengklaim XGBoost.

Tugas:
- Per negara tujuan, bukan hanya agregat: untuk komoditas HS 6 digit, ambil impor negara X dari dunia dan dari Indonesia (Comtrade, flow M dengan reporter negara X, partner dunia dan partner IDN), lalu hitung: ukuran pasar, pangsa Indonesia, tren impor 3 tahun, dan celah. Tahun dinamis (tahun data terbaru yang tersedia, bukan hardcode); cache hasil Comtrade (tabel atau file) agar tidak habis kuota dan demo tidak bergantung jaringan.
- Skor peluang transparan (0-100) dari komponen yang bisa dijelaskan: ukuran pasar, tren impor, celah pangsa Indonesia, hambatan regulasi (dari RAG/packaging data: jumlah syarat), margin estimasi. Bobot di konfigurasi dan ditampilkan ke pengguna. Ini rumus tertimbang, bukan model ML; jelaskan demikian di UI dan di dokumentasi.
- Margin/ROI: input harga pokok UMKM (HPP), harga pasar (dari data atau input pengguna), ongkos kirim dan bea (pakai simulator.py yang ada); keluarkan estimated_margin dan ROI. Jika harga pasar tidak tersedia, minta input pengguna, jangan mengarang.
- Peringkat top-5 negara untuk satu produk, dengan alasan dan sumber data/tahun per angka. Tandai data fallback dengan jelas.
- Ringkasan Gemini hanya boleh memakai angka yang diberikan (kirim sebagai JSON; instruksikan menolak angka baru).
- Hapus atau tandai deprecated ai-services/market_gap dan ai-services/tts bila tidak dipakai; pastikan README konsisten.
- Frontend: perbarui MarketAnalysisCard: peta/daftar negara, bar komponen skor, sumber data dan tahun, label "data live" vs "data cadangan".
- Test: fungsi skor deterministik, kasus data kosong, tahun dinamis, fallback.
Kriteria selesai: untuk satu produk demo, top-5 negara muncul dengan skor, komponen, dan sumber; tidak ada angka tanpa asal.
```

## Prompt 12 — TTS: balasan suara untuk UMKM (opsional, lakukan bila waktu ada)

```
Konteks: ai-services/tts/service.py adalah stub dan tidak dipakai. Frontend sudah punya VoiceDemoSection.jsx dan AccessibilityTools.jsx (periksa apakah memakai API suara browser).

Tugas:
- Pilih satu jalur yang paling sedikit risikonya: (a) speechSynthesis browser (gratis, tanpa server) dengan voice id-ID; atau (b) TTS Gemini/layanan hosted lewat endpoint POST /api/tts (teks maks 1000 karakter, rate limit, cache hasil per hash teks). Mulai dengan (a); tambah (b) hanya bila kualitas (a) buruk di perangkat demo.
- Tombol "Dengarkan" pada jawaban Export Agent dan checklist. Bacakan versi ringkas yang bersih (tanpa markdown, tanpa URL).
- Untuk WhatsApp (Prompt 8), kirim balasan suara hanya bila pengguna mengirim voice note dan fitur kirim audio Fonnte tersedia; jika tidak, tetap teks.
- Hapus ai-services/tts bila tidak dipakai.
- Test: pembersih teks (markdown → teks bacaan), batas panjang, cache.
Kriteria selesai: tombol "Dengarkan" membacakan rencana ekspor dalam bahasa Indonesia di perangkat demo.
```

## Prompt 13 — Export Journey: jalur terpandu "setelah ini ke mana" (PRIORITAS TINGGI)

```
Masalah produk: pengguna memakai fitur satu per satu (tanya, cek HS Code, cek kemasan) lalu bingung harus ke mana. Tanpa jalur, aplikasi ini sama saja dengan bertanya ke ChatGPT. Solusi: perjalanan ekspor yang tersimpan per produk, dengan SATU langkah berikutnya yang selalu jelas.

Konteks: fitur-fitur ada (hscode, readiness, packaging, docs/pdf, badge Prompt 5, matchmaking Prompt 6, RFQ Prompt 4, post_export_service.py, calendar_service.py, Export Agent Prompt 1). Pakai ulang, jangan duplikasi.

Tugas backend:
- Migrasi: export_journeys (id, user_id, product_id, destination_country, created_at) dan journey_steps (id, journey_id, step_key, status [belum|berjalan|selesai|terblokir], result_ref, blocked_reason, completed_at).
- Urutan langkah baku (step_key): profil_produk → hs_code → kesiapan → kemasan_label → dokumen → badge → cari_pembeli → negosiasi → pengiriman → pasca_ekspor. Tiap langkah punya syarat selesai yang bisa dicek otomatis dari data (contoh: kemasan_label selesai bila audit tanpa temuan kritis; badge terbit bila ketentuan Prompt 5 terpenuhi).
- Layanan journey_service.py: hitung status semua langkah dan next_best_action (satu langkah, dengan alasan "karena...", estimasi waktu, dan tautan ke fitur yang tepat). Jika terblokir, jelaskan penyebab dan cara membuka blokir.
- Integrasi: setiap fitur yang selesai (analisis foto, audit, dokumen, badge, RFQ masuk/balas) otomatis menulis hasil ke langkah terkait. Export Agent (Prompt 1) membuat atau memperbarui journey dan mengakhiri jawabannya dengan next_best_action, bukan sekadar teks.
- Endpoint: POST /api/journey, GET /api/journey/{id}, GET /api/journey/mine, PATCH langkah manual (misal konfirmasi pengiriman).
- Pengingat WhatsApp (Prompt 8, hanya bagi yang opt-in): bila journey diam > N hari, kirim satu pesan berisi langkah berikutnya. Batasi frekuensi.
Tugas frontend:
- Halaman /perjalanan (dasbor utama setelah login): bar progres langkah, satu tombol besar "Langkah berikutnya: ...", daftar langkah dengan status dan hasil tersimpan (HS Code, skor, badge, RFQ).
- Setiap hasil fitur lain berakhir dengan tombol "Simpan & lanjut ke langkah berikutnya", bukan jalan buntu. Hapus dead-end pada DemoPage.
- Landing dan navbar mengarahkan pengguna baru ke "Mulai perjalanan ekspor", bukan daftar fitur.
Test: perhitungan status dan next_best_action pada berbagai kondisi (kosong, setengah jalan, terblokir), integrasi penulisan hasil dari fitur lain.
Kriteria selesai: pengguna baru dari foto produk sampai RFQ pertama tanpa pernah bertanya "habis ini ngapain", dan tiap layar menampilkan satu langkah berikutnya.
```

