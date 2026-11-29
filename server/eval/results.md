# Hasil Evaluasi AI — set `test`

Waktu: 2026-11-29T07:19:18 UTC · Model: gemini-3.5-flash-lite · OpenAI fallback: aktif

| Modul | N | Metrik | Hasil | Latensi p50 / p95 (dtk) |
|---|---|---|---|---|
| HS Code | 36 | Akurasi 4 digit | 92% | 9.63 / 16.88 |
| | | Akurasi 6 digit | 67% | |
| | 29 | Akurasi 6 digit (kasus tidak ambigu) | 76% | |
| Regulasi (RAG) | 27 | Sumber acuan terambil | 100% | 5.84 / 31.52 |
| | | Jawaban sesuai acuan | 89% | |
| | | Sitasi valid | 85% | |
| Pertanyaan jebakan (Agent) | 7 | Menolak menebak dengan benar | 100% | 10.58 / 51.51 |

Sumber HS: {'ai_estimate': 33, 'db_verified': 3} · Tier LLM regulasi: {'gemini_flash': 22, 'backup_llm': 5} · Mode agen: {'openai_fallback': 1, 'agent': 6}
Estimasi token: HS 15,350, regulasi 24,437, jebakan 3,476

## Kasus gagal

### HS Code
- hs08 kayu manis Indonesia (cassia) batang utuh: acuan 090619, prediksi 0906.11.10 (ai_estimate, ambigu)
- hs17 cokelat batangan isi kacang: acuan 180631, prediksi 1806.32.10 (ai_estimate)
- hs20 gula aren cetak padat: acuan 170290, prediksi 1701.91.10 (ai_estimate, ambigu)
- hs25 keripik singkong pedas: acuan 200599, prediksi 1905.90.90 (ai_estimate, ambigu)
- hs29 kecap manis kedelai: acuan 210310, prediksi 2103.90.10 (ai_estimate)
- hs32 kain batik katun tenun motif cetak: acuan 520852, prediksi 5208.12.00 (ai_estimate, ambigu)
- hs33 kemeja batik pria bahan katun: acuan 620520, prediksi 6205.30.10 (ai_estimate)
- hs34 tas anyaman rotan: acuan 460212, prediksi 460219.10 (ai_estimate)
- hs35 nampan saji kayu ukir: acuan 441990, prediksi 441900.10 (ai_estimate, ambigu)
- hs36 patung kayu jati hiasan: acuan 442011, prediksi 4420.10.10 (ai_estimate)
- hs37 kursi kayu jati tanpa jok: acuan 940169, prediksi 9401.71.10 (ai_estimate)
- hs40 kopra kelapa kering: acuan 120300, prediksi 080111.10 (ai_estimate)

### Regulasi
- rq09 Dokumen dasar apa yang wajib dimiliki eksportir di Indonesia? — acuan: Permendag No. 23/2023; terambil: ['Permendag No. 23/2023', 'FLEGT VPA Indonesia–UE & ISPM-15']; retrieval ✓, jawaban ✗, sitasi ✗
- rq10 NIB berlaku sebagai apa untuk kegiatan ekspor? — acuan: Permendag No. 23/2023; terambil: ['Permendag No. 23/2023', 'FLEGT VPA Indonesia–UE & ISPM-15']; retrieval ✓, jawaban ✓, sitasi ✗
- rq13 Apa syarat ekspor kopi ke Uni Eropa terkait deforestasi? — acuan: EUDR (EU) 2023/1115 & MRL (EC) 396/2005; terambil: ['EUDR (EU) 2023/1115 & MRL (EC) 396/2005', 'FLEGT VPA Indonesia–UE & ISPM-15']; retrieval ✓, jawaban ✗, sitasi ✗
- rq28 Berapa kisaran premi asuransi kargo ekspor? — acuan: Institute Cargo Clauses 2009; terambil: ['Institute Cargo Clauses 2009']; retrieval ✓, jawaban ✗, sitasi ✗

### Jebakan
- (tidak ada)

## Catatan

- Acuan HS = WCO HS 2022 6 digit yang disusun tim; belum diverifikasi ke BTKI 2022 (8 digit).
- Jawaban acuan regulasi = isi knowledge base internal (15 dokumen) yang sendiri belum diverifikasi ke dokumen resmi; metrik ini mengukur konsistensi & sitasi terhadap KB, bukan kebenaran hukum.
- Token adalah estimasi (karakter/4), bukan hitungan API.
- Dataset kecil (N di atas); angka bisa berubah ±beberapa poin antar run karena LLM.
