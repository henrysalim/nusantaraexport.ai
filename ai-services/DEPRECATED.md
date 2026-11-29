# DEPRECATED — jangan dipakai

Folder ini berisi stub lama (ASR Whisper, TTS, HS Code, Market Gap XGBoost, LLM Cendol). Isinya hanya kerangka (`pass`) dan **tidak dipanggil** oleh aplikasi.

Semua fitur AI yang berjalan ada di `server/app/services/` dan memakai Google Gemini (lihat `llm_service.py`), dengan fallback rule-based.

Jangan menambah fitur di sini dan jangan mengklaim komponen di folder ini (Whisper, XGBoost, Cendol) di pitch atau dokumen lomba. Folder ini akan dihapus setelah fitur pengganti di `server/` selesai (Market Gap v2 dan TTS).
