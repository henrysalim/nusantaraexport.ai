# Review Knowledge Base Regulasi & HS Code DB (Nov 2026)

Sumber: `server/app/services/vector_store.py` (`BOOTSTRAP_REGULATIONS`, 15 entri) dan `server/app/services/hs_code_db.json` (9 entri).
Koreksi di bawah disusun dari pengetahuan umum regulasi ekspor. **Belum dicocokkan ke dokumen resmi.**
Kolom "Cek ke" menunjukkan dokumen yang wajib dibuka tim sebelum angka eval atau isi KB dipakai di materi lomba.

Saat startup, backend kini melakukan **upsert**: koreksi otomatis menimpa isi lama di DB yang sudah terisi.

## Knowledge base regulasi

| ID | Masalah sebelumnya | Koreksi | Keyakinan | Cek ke |
|---|---|---|---|---|
| reg_001 | "Permendag 22/2024 tentang Kebijakan Ekspor Produk UMKM Pertanian" — tidak ditemukan, diduga karangan | Ditulis ulang tanpa nomor peraturan: SKA via e-SKA/IPSKA, Form D (ATIGA), Form E (ACFTA) | Tinggi (isi) | e-ska.kemendag.go.id |
| reg_002 | PEB "paling lambat 7 hari sebelum kapal datang" — arah aturan terbalik; UU 17/2006 tidak mengatur tenggat PEB | PEB paling cepat 7 hari sebelum perkiraan ekspor, paling lambat sebelum barang masuk kawasan pabean; lewat CEISA/INSW; sumber PMK 145/2014 jo. PMK 21/2019 | Sedang–tinggi | PMK 145/PMK.04/2014 & perubahannya, beacukai.go.id |
| reg_003 | Klaim "format vertikal standar" & "alergen dicetak tebal" tidak tepat untuk FDA | Elemen label FDA umum + Food Facility Registration | Tinggi | fda.gov Food Labeling Guide |
| reg_004 | "Bea Cukai Jepang (JAS Standard)" — JAS bukan aturan karantina; penerbit Indonesia sudah berganti | MAFF Plant Protection Station; penerbit Badan Karantina Indonesia (Barantin) | Tinggi | maff.go.jp/pps, karantinaindonesia.go.id |
| reg_005 | Permendag 19/2021 sudah dicabut; "NIB sebagai API-P/API-U" adalah konsep impor | Permendag 23/2023; NIB dari OSS sebagai identitas eksportir | Sedang–tinggi | jdih.kemendag.go.id |
| reg_006 | Cukup umum | Dirapikan, tambah tanggal kedaluwarsa & bahasa label | Sedang | pom.go.id |
| reg_007 | EUDR "mulai 30 Des 2024" sudah usang (ditunda); kewajiban fitosanitari untuk kopi tidak umum | EUDR 2023/1115 + cut-off 31 Des 2020 + catatan penundaan; MRL (EC) 396/2005 | Tinggi (isi), tanggal berlaku harus dicek | environment.ec.europa.eu (EUDR) |
| reg_008 | Klaim tarif 0% spesifik untuk 0901.21.10 & penerbit "Dinas Perindag" | Umum: preferensi IJEPA + Form IJEPA dari IPSKA; tarif cek per pos HS | Sedang | customs.go.jp tariff schedule |
| reg_009 | Klaim tarif 0% untuk 2005.99.90 (HS keripik singkong sendiri ambigu) | Umum: preferensi ACFTA + Form E; cek pos HS | Sedang | Jadwal tarif ACFTA Tiongkok |
| reg_010 | Tidak menyebut tanggal berlaku untuk Indonesia | RCEP berlaku 1 Jan 2022; untuk Indonesia sejak 2 Jan 2023 | Tinggi | asean.org / Kemendag |
| reg_011 | **"GSP+ Indonesia" salah** — Indonesia penerima GSP standar | V-Legal = Lisensi FLEGT (VPA), ISPM-15, GSP standar | Tinggi | EU FLEGT, Taxation & Customs Union |
| reg_012 | "Korea Food Safety Act 2025" — nama/tahun tidak jelas | Positive List System MFDS, default MRL 0,01 mg/kg | Tinggi | mfds.go.kr |
| reg_013–014 | Wajar | Penjelasan kecil ("estimasi pasar" untuk premi) | Tinggi | ICC UCP 600, ICC 2009 |
| reg_015 | **"Perpres 10/2024 tentang INSW" — diduga karangan** | Perpres 44/2018 tentang INSW; dikelola LNSW | Sedang–tinggi | insw.go.id, peraturan.go.id |

Teks lain yang ikut dikoreksi:
- `calendar_service.py`: aturan PEB dan SKA.
- `nego_service.py`: klaim "0% dengan GSP+".

## HS Code DB (`hs_code_db.json`)

- **Batik**: 5808.90 (ornamen/pita) diganti 5208.52 (kain kapas tenun polos, >100 g/m², dicetak). Subpos 8 digit khusus batik dan batas beratnya **wajib dicek di BTKI**.
- **Nama produk**:
  - 0901.21 sebelumnya "Kopi Arabika", sehingga biji hijau ikut tercocokkan ke kode ini. Kini bernama "Kopi Sangrai".
  - 0901.11 kini "Biji Kopi Hijau / Mentah".
- **Tarif**: angka penghematan yang tampak karangan dihapus (mis. "¥180.000/kontainer"). "GSP+" diganti "GSP (cek pos HS)".
- **Label**: setiap entri kini punya `verification_note`. Label sumber "Indonesia Customs Database" yang menyesatkan diganti "hs_code_db.json (kurasi internal …) — cek BTKI/INSW".
- **Belum dikerjakan**: tarif MFN/FTA di setiap entri masih perkiraan dan perlu dicek per negara tujuan.
