# CLAUDE.md — NusantaraExport.AI

Instruksi utama proyek ini ada di `AGENTS.md` (konteks produk, arsitektur, konvensi kode, dan guardrail AI). File tersebut diimpor di bawah ini.

@AGENTS.md

---

## Catatan Khusus untuk Claude Code

- **Jika ragu, WAJIB bertanya dulu sebelum mengeksekusi/mengimplementasikan apa pun.** Gunakan tool `AskUserQuestion` bila tersedia, sertakan opsi dan rekomendasi. Ini berlaku terutama untuk perubahan skema DB, auth, subscription, CORS, deploy, dependency, perilaku AI, dan aksi yang tidak bisa dibatalkan.
- Jawab user dalam **Bahasa Indonesia**.
- **Kode adalah sumber kebenaran** bila bertentangan dengan README atau pitch deck.
- Setelah mengubah frontend, jalankan `npm run lint` (dan `npm run build` untuk perubahan besar) di folder `frontend/`.
- Jangan commit atau push tanpa diminta. Bila diminta commit, gunakan Conventional Commits berbahasa Inggris dan kerjakan di branch fitur, bukan `main`.
- Jangan membaca, menampilkan, atau menyalin isi file `.env` maupun kredensial yang ter-hardcode.
