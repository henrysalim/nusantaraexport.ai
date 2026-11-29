# DEPRECATED — jangan dipakai

Folder ini berisi stub lama (ASR Whisper, TTS, HS Code, Market Gap XGBoost, LLM Cendol). Isinya hanya kerangka (`pass`) dan **tidak dipanggil** oleh aplikasi.

Semua fitur AI yang berjalan ada di `server/app/services/` dan memakai Google Gemini (lihat `llm_service.py`), dengan fallback rule-based.

Jangan menambah fitur di sini dan jangan mengklaim komponen di folder ini (Whisper, XGBoost, Cendol) di pitch atau dokumen lomba.

Sudah dihapus karena ada penggantinya:
- `market_gap/` → `server/app/services/market_v2_service.py` (rumus tertimbang transparan, data Comtrade per negara)
- `tts/` → tombol "Dengarkan" memakai speechSynthesis browser (frontend)
