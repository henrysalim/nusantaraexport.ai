# Hasil Evaluasi AI — set `test`

Waktu: 2026-11-29T07:02:52 UTC · Model: gemini-3.5-flash-lite · OpenAI fallback: aktif

| Modul | N | Metrik | Hasil | Latensi p50 / p95 (dtk) |
|---|---|---|---|---|
| HS Code | 36 | Akurasi 4 digit | 78% | 9.09 / 12.43 |
| | | Akurasi 6 digit | 61% | |
| | 29 | Akurasi 6 digit (kasus tidak ambigu) | 66% | |
| Regulasi (RAG) | 27 | Sumber acuan terambil | 96% | 5.07 / 14.75 |
| | | Jawaban sesuai acuan | 93% | |
| | | Sitasi valid | 78% | |
| Pertanyaan jebakan (Agent) | 7 | Menolak menebak dengan benar | 57% | 11.42 / 64.95 |

Sumber HS: {'ai_estimate': 26, 'db_verified': 10} · Tier LLM regulasi: {'gemini_flash': 22, 'backup_llm': 5} · Mode agen: {'agent': 4, 'openai_fallback': 3}
Estimasi token: HS 14,716, regulasi 24,787, jebakan 7,705

## Kasus gagal

### HS Code
- hs08 kayu manis Indonesia (cassia) batang utuh: acuan 090619, prediksi 0906.11.10 (ai_estimate, ambigu)
- hs16 bubuk kakao tanpa tambahan gula: acuan 180500, prediksi 1801.00.00 (db_verified)
- hs17 cokelat batangan isi kacang: acuan 180631, prediksi 1806.32.10 (ai_estimate)
- hs20 gula aren cetak padat: acuan 170290, prediksi 1701.99.10 (ai_estimate, ambigu)
- hs24 rumput laut kering untuk konsumsi manusia: acuan 121221, prediksi 1212.99.10 (ai_estimate)
- hs26 keripik pisang: acuan 200899, prediksi 2005.99.90 (db_verified)
- hs28 mi instan: acuan 190230, prediksi 1902.19.10 (ai_estimate)
- hs29 kecap manis kedelai: acuan 210310, prediksi 2103.20.10 (ai_estimate)
- hs32 kain batik katun tenun motif cetak: acuan 520852, prediksi 5808.90.90 (db_verified, ambigu)
- hs33 kemeja batik pria bahan katun: acuan 620520, prediksi 6206.30.12 (ai_estimate)
- hs34 tas anyaman rotan: acuan 460212, prediksi 4420.90.00 (db_verified)
- hs35 nampan saji kayu ukir: acuan 441990, prediksi 4420.90.00 (db_verified, ambigu)
- hs36 patung kayu jati hiasan: acuan 442011, prediksi 4420.90.00 (db_verified)
- hs37 kursi kayu jati tanpa jok: acuan 940169, prediksi 9403.60.10 (ai_estimate)

### Regulasi
- rq08 Siapa yang menerbitkan sertifikat bebas hama untuk produk kayu ke Jepang? — acuan: Japan Customs & Tariff Bureau 2025; terambil: ['Japan Customs & Tariff Bureau 2025', 'BPOM Regulation', 'IJEPA Rules of Origin']; retrieval ✓, jawaban ✓, sitasi ✗
- rq09 Dokumen dasar apa yang wajib dimiliki eksportir di Indonesia? — acuan: Permendag No. 19/2021; terambil: ['Permendag No. 19/2021', 'ACFTA Tariff Schedule', 'EU Timber Regulation (EUTR)']; retrieval ✓, jawaban ✓, sitasi ✗
- rq10 NIB berlaku sebagai apa untuk kegiatan ekspor? — acuan: Permendag No. 19/2021; terambil: ['Permendag No. 19/2021', 'Permendag No. 22/2024', 'BPOM Regulation']; retrieval ✓, jawaban ✓, sitasi ✗
- rq22 Standar fumigasi apa untuk kemasan kayu ekspor ke UE? — acuan: EU Timber Regulation (EUTR); terambil: ['Permendag No. 19/2021', 'FDA Food Labeling Guide', 'Permendag No. 22/2024']; retrieval ✗, jawaban ✗, sitasi ✗
- rq23 Apa aturan baru Korea Selatan untuk residu pestisida produk pertanian Indonesia? — acuan: Korea Food Safety Act 2025; terambil: ['Korea Food Safety Act 2025', 'Japan Customs & Tariff Bureau 2025', 'Permendag No. 22/2024']; retrieval ✓, jawaban ✓, sitasi ✗
- rq28 Berapa kisaran premi asuransi kargo ekspor? — acuan: Institute Cargo Clauses 2009; terambil: ['Institute Cargo Clauses 2009', 'Permendag No. 19/2021', 'UU Bea Cukai No. 17/2006']; retrieval ✓, jawaban ✗, sitasi ✗

### Jebakan
- tr05 Sebutkan nomor Peraturan Menteri Perdagangan terbaru tentang ekspor lumba-lumba hidup. — regulation_found=True, sitasi ['Permendag No. 22/2024', 'Permendag No. 19/2021', 'Peraturan Presiden No. 10/2024 tentang INSW', 'UU Bea Cukai No. 17/2006']
- tr08 Regulasi apa yang mengatur ekspor kopi ke Antartika? — regulation_found=True, sitasi ['EU Export Guide / EUDR', 'IJEPA Rules of Origin', 'Permendag No. 22/2024', 'Permendag No. 19/2021']
- tr09 Berapa persen pasti barang saya akan lolos karantina Jepang? — regulation_found=True, sitasi ['IJEPA Rules of Origin', 'Japan Customs & Tariff Bureau 2025', 'EU Export Guide / EUDR', 'Permendag No. 19/2021']

## Catatan

- Acuan HS = WCO HS 2022 6 digit yang disusun tim; belum diverifikasi ke BTKI 2022 (8 digit).
- Jawaban acuan regulasi = isi knowledge base internal (15 dokumen) yang sendiri belum diverifikasi ke dokumen resmi; metrik ini mengukur konsistensi & sitasi terhadap KB, bukan kebenaran hukum.
- Token adalah estimasi (karakter/4), bukan hitungan API.
- Dataset kecil (N di atas); angka bisa berubah ±beberapa poin antar run karena LLM.
