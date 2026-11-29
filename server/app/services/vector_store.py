"""
Vector Store — Supabase PostgreSQL Full-Text Search.
Gunakan pg tsvector untuk cari regulasi ekspor.
Tidak butuh model embedding, cocok untuk Vercel serverless.
"""
import logging
import math
import os
import re
import time
from typing import List, Optional

logger = logging.getLogger(__name__)

# Knowledge base regulasi. Direvisi Nov 2026: entri yang nomor/isinya tidak dapat dipertanggungjawabkan
# (mis. "Permendag 22/2024", "Perpres 10/2024", "GSP+ Indonesia", PEB "paling lambat 7 hari") dikoreksi.
# Status verifikasi tiap entri: docs/lomba/KB_REVIEW.md. Tim WAJIB mencocokkan ke dokumen resmi sebelum rilis.
BOOTSTRAP_REGULATIONS = [
    {
        "id": "reg_001",
        "text": "Untuk menikmati tarif preferensi perjanjian dagang, eksportir melampirkan Surat Keterangan Asal (SKA / Certificate of Origin) yang diajukan lewat sistem e-SKA Kementerian Perdagangan dan diterbitkan Instansi Penerbit SKA (IPSKA). Ke negara ASEAN dipakai SKA Form D (ATIGA); ke Tiongkok dipakai SKA Form E (ACFTA). Berlaku juga untuk kopi.",
        "source": "Kemendag — Surat Keterangan Asal (e-SKA)",
        "category": "Legal"
    },
    {
        "id": "reg_002",
        "text": "Pemberitahuan Ekspor Barang (PEB) disampaikan secara elektronik ke Bea Cukai melalui sistem kepabeanan (CEISA) yang terintegrasi dengan INSW. PEB diajukan paling cepat 7 hari sebelum tanggal perkiraan ekspor dan paling lambat sebelum barang ekspor masuk ke kawasan pabean pelabuhan muat. Dasar hukum kepabeanan: UU No. 10/1995 jo. UU No. 17/2006 tentang Kepabeanan.",
        "source": "PMK 145/PMK.04/2014 jo. PMK 21/PMK.04/2019 (Ekspor)",
        "category": "Customs"
    },
    {
        "id": "reg_003",
        "text": "FDA Amerika Serikat mengatur label makanan kemasan impor: wajib panel Nutrition Facts sesuai format FDA, deklarasi alergen utama (mis. susu, telur, kacang, gandum, kedelai, ikan, kerang, wijen), nama produk, berat bersih, daftar bahan, nama dan alamat produsen/distributor, serta negara asal (mis. 'Product of Indonesia'). Fasilitas produksi pangan juga wajib terdaftar di FDA (Food Facility Registration).",
        "source": "FDA Food Labeling Guide",
        "category": "Packaging"
    },
    {
        "id": "reg_004",
        "text": "Jepang (Plant Protection Station, MAFF) mewajibkan sertifikat fitosanitari (Phytosanitary Certificate) dari otoritas karantina negara asal untuk tumbuhan dan produk tumbuhan segar seperti sayuran, buah, dan kayu tertentu. Di Indonesia sertifikat ini diterbitkan oleh Badan Karantina Indonesia (Barantin). Beberapa produk segar dilarang masuk Jepang dari negara tertentu karena risiko hama.",
        "source": "MAFF Japan — Plant Protection Station",
        "category": "Region"
    },
    {
        "id": "reg_005",
        "text": "Permendag No. 23 Tahun 2023 tentang Kebijakan dan Pengaturan Ekspor (menggantikan Permendag No. 19/2021) mengatur bahwa eksportir wajib memiliki Nomor Induk Berusaha (NIB) dari sistem OSS. NIB berfungsi sebagai identitas pelaku usaha dan dokumen dasar untuk melakukan kegiatan ekspor.",
        "source": "Permendag No. 23/2023",
        "category": "Legal"
    },
    {
        "id": "reg_006",
        "text": "Produk makanan olahan untuk ekspor: Sertifikat Kesehatan (Health Certificate) diperlukan bila dipersyaratkan oleh negara tujuan, dan untuk pangan olahan dapat diajukan ke BPOM. Label minimal memuat nama produk, daftar bahan, berat bersih, nama dan alamat produsen, tanggal kedaluwarsa, serta negara asal, dengan bahasa yang diminta negara tujuan.",
        "source": "BPOM — Sertifikat Ekspor Pangan Olahan",
        "category": "Health"
    },
    {
        "id": "reg_007",
        "text": "Ekspor kopi ke Uni Eropa: residu pestisida tidak boleh melebihi batas maksimum (MRL) Regulasi (EC) No. 396/2005. EU Deforestation Regulation (EUDR, Regulasi (EU) 2023/1115) mewajibkan uji tuntas dan data geolokasi kebun untuk membuktikan kopi tidak berasal dari lahan deforestasi setelah 31 Desember 2020. Tanggal penerapan EUDR sudah ditunda beberapa kali; cek tanggal berlaku terbaru di situs Komisi Eropa.",
        "source": "EUDR (EU) 2023/1115 & MRL (EC) 396/2005",
        "category": "Region"
    },
    {
        "id": "reg_008",
        "text": "Perjanjian IJEPA (Indonesia–Jepang) memberi tarif preferensi untuk banyak produk pertanian, termasuk kopi. Untuk memperoleh tarif preferensi, eksportir melampirkan SKA Form IJEPA yang diterbitkan IPSKA. Besaran tarif berbeda per pos HS; cek jadwal tarif Japan Customs untuk pos HS produk Anda.",
        "source": "IJEPA — Ketentuan Asal Barang",
        "category": "FTA"
    },
    {
        "id": "reg_009",
        "text": "ACFTA (ASEAN–Tiongkok) membebaskan atau menurunkan bea masuk untuk sebagian besar pos tarif produk pangan olahan asal Indonesia, termasuk makanan ringan seperti keripik. Eksportir wajib melampirkan SKA Form E. Pastikan pos HS produk masuk daftar preferensi (normal track) Tiongkok.",
        "source": "ACFTA — Jadwal Tarif Tiongkok",
        "category": "FTA"
    },
    {
        "id": "reg_010",
        "text": "RCEP (Regional Comprehensive Economic Partnership) mulai berlaku 1 Januari 2022 dan berlaku untuk Indonesia sejak 2 Januari 2023. Anggotanya 15 negara Asia-Pasifik (10 ASEAN, Tiongkok, Jepang, Korea Selatan, Australia, Selandia Baru). Tarif preferensi tergantung komoditas dan negara tujuan; eksportir memakai SKA Form RCEP.",
        "source": "RCEP Agreement",
        "category": "FTA"
    },
    {
        "id": "reg_011",
        "text": "Ekspor kerajinan kayu ke Uni Eropa: dokumen V-Legal dari SVLK berlaku sebagai Lisensi FLEGT berdasarkan perjanjian VPA Indonesia–UE, sehingga dianggap memenuhi EU Timber Regulation (EUTR) dan ketentuan legalitas kayu. Kemasan kayu (palet, peti) wajib diberi perlakuan dan tanda ISPM-15. Indonesia adalah penerima GSP standar UE (bukan GSP+); tarif preferensi tergantung pos HS.",
        "source": "FLEGT VPA Indonesia–UE & ISPM-15",
        "category": "Region"
    },
    {
        "id": "reg_012",
        "text": "Korea Selatan (MFDS) menerapkan Positive List System (PLS) untuk residu pestisida pada semua produk pertanian impor: pestisida yang belum punya batas maksimum residu (MRL) di Korea dikenai batas default 0,01 mg/kg. Eksportir kopi, teh, rempah-rempah, dan sayuran sebaiknya melakukan uji lab residu sebelum pengiriman.",
        "source": "MFDS Korea — Pesticide Positive List System",
        "category": "Health"
    },
    {
        "id": "reg_013",
        "text": "Letter of Credit (L/C) adalah cara pembayaran ekspor yang paling aman bagi penjual. Bank penerbit menjamin pembayaran bila dokumen pengiriman sesuai syarat L/C. Dokumen yang biasa diminta: Bill of Lading, Commercial Invoice, Packing List, Certificate of Origin, dan Insurance Certificate.",
        "source": "UCP 600 - ICC Rules",
        "category": "Finance"
    },
    {
        "id": "reg_014",
        "text": "Asuransi Kargo Ekspor (Marine Cargo Insurance) melindungi barang dari risiko kerusakan selama transit. Polis All Risks (Clause A) mencakup semua risiko kecuali yang dikecualikan secara spesifik. Premi umumnya berkisar 0.3-0.5% dari nilai CIF barang (estimasi pasar, tergantung barang dan rute).",
        "source": "Institute Cargo Clauses 2009",
        "category": "Finance"
    },
    {
        "id": "reg_015",
        "text": "Indonesia National Single Window (INSW), dikelola Lembaga National Single Window (LNSW), mengintegrasikan layanan perizinan ekspor-impor dari berbagai kementerian/lembaga. Pengajuan PEB, SKA, dan sertifikat karantina terhubung lewat portal insw.go.id.",
        "source": "Perpres No. 44/2018 tentang INSW",
        "category": "Digital"
    },
]

def bootstrap_regulations():
    """
    Ingest dokumen regulasi ke Supabase dengan full-text search index.
    Hanya jalan jika tabel masih kosong.
    """
    from app.config.db_config import get_db_connection
    conn = get_db_connection()
    if not conn:
        logger.warning("⚠️ DB tidak tersedia, skip bootstrap regulations.")
        return

    cur = None
    try:
        from psycopg2.extras import RealDictCursor
        cur = conn.cursor(cursor_factory=RealDictCursor)

        # Buat tabel dengan full-text search (tidak perlu pgvector)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS regulations (
                id VARCHAR(50) PRIMARY KEY,
                text TEXT NOT NULL,
                source VARCHAR(255),
                category VARCHAR(100),
                search_vector tsvector GENERATED ALWAYS AS
                    (to_tsvector('indonesian', coalesce(text,'') || ' ' || coalesce(source,''))) STORED,
                created_at TIMESTAMP DEFAULT NOW()
            )
        """)

        # Index untuk full-text search
        cur.execute("""
            CREATE INDEX IF NOT EXISTS regulations_search_idx
            ON regulations USING GIN(search_vector)
        """)
        conn.commit()

        # Upsert (bukan "skip bila terisi") agar koreksi isi knowledge base ikut masuk ke DB lama.
        for reg in BOOTSTRAP_REGULATIONS:
            cur.execute(
                """
                INSERT INTO regulations (id, text, source, category)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (id) DO UPDATE SET text = EXCLUDED.text, source = EXCLUDED.source,
                                               category = EXCLUDED.category
                WHERE regulations.text IS DISTINCT FROM EXCLUDED.text
                   OR regulations.source IS DISTINCT FROM EXCLUDED.source
                """,
                (reg["id"], reg["text"], reg["source"], reg["category"])
            )

        conn.commit()
        _DF_CACHE["at"] = 0.0
        logger.info(f"✅ Bootstrap regulasi: {len(BOOTSTRAP_REGULATIONS)} dokumen tersinkron.")

    except Exception as e:
        logger.error(f"Bootstrap error: {e}")
        if conn:
            conn.rollback()
    finally:
        if cur:
            cur.close()
        if conn:
            conn.close()


# ── Relevansi ────────────────────────────────────────────────────────────────
# Pencarian memakai OR antar kata (recall tinggi), lalu tiap hasil diberi skor `relevance` 0..1:
# bobot IDF kata kueri yang cocok ÷ bobot IDF semua kata kueri. Kata langka yang TIDAK ada di dokumen
# (mis. "uranium", "Mars") menurunkan skor, kata umum ("ekspor", "syarat") hampir tidak berpengaruh.
# Ambang disetel HANYA di set dev eval (Nov 2026): sumber acuan terendah 0.37, jebakan tertinggi 0.43 →
# ambang leksikal sengaja longgar (0.30, jaga recall); penolakan jebakan ditangani rag_guard (LLM).
RAG_MIN_RELEVANCE = float(os.getenv("RAG_MIN_RELEVANCE", "0.30"))
_DF_CACHE = {"at": 0.0, "df": {}, "n": 0}
_DF_TTL = 600

# Negara anggota UE → tambahkan "uni eropa" agar aturan tingkat UE ikut cocok.
_QUERY_EXPANSION = {
    "jerman": "uni eropa", "belanda": "uni eropa", "prancis": "uni eropa", "perancis": "uni eropa",
    "italia": "uni eropa", "spanyol": "uni eropa", "belgia": "uni eropa", "eropa": "uni eropa",
    "germany": "uni eropa", "netherlands": "uni eropa", "france": "uni eropa", "italy": "uni eropa",
    "china": "tiongkok", "cina": "tiongkok", "as": "amerika serikat", "usa": "amerika serikat",
    "amerika": "amerika serikat", "japan": "jepang",
}

# Kata fungsi & kata tanya (config 'indonesian' Postgres tidak punya daftar stopword).
_STOPWORDS = set("""
apa apakah siapa kapan mana dimana bagaimana berapa mengapa kenapa yang dan atau di ke dari untuk dengan pada
dalam oleh agar bisa dapat harus wajib saja saya kami kita anda ini itu ada adalah akan sudah belum juga lewat
melalui tentang sebutkan jelaskan tolong mohon secara para the of to for and in is are what which how
""".split())


def _expand_query(q: str) -> str:
    words = re.findall(r"[a-zA-Z]+", q.lower())
    extra = [_QUERY_EXPANSION[w] for w in words if w in _QUERY_EXPANSION]
    return " ".join([q, *extra])


def _doc_freqs(cur) -> tuple:
    now = time.time()
    if now - _DF_CACHE["at"] > _DF_TTL or not _DF_CACHE["df"]:
        cur.execute("SELECT word, ndoc FROM ts_stat('SELECT search_vector FROM regulations')")
        _DF_CACHE["df"] = {r["word"]: int(r["ndoc"]) for r in cur.fetchall()}
        cur.execute("SELECT COUNT(*) AS n FROM regulations")
        _DF_CACHE["n"] = int(cur.fetchone()["n"])
        _DF_CACHE["at"] = now
    return _DF_CACHE["df"], _DF_CACHE["n"]


def relevance_score(query_lex: List[str], doc_lex: set, df: dict, n_docs: int) -> float:
    """Skor 0..1 = Σ idf(kata cocok) / Σ idf(semua kata kueri). Fungsi murni (dites di tests/)."""
    if not query_lex:
        return 0.0
    idf = lambda w: math.log((n_docs + 1) / (df.get(w, 0) + 1)) + 1.0  # noqa: E731
    total = sum(idf(w) for w in query_lex)
    hit = sum(idf(w) for w in query_lex if w in doc_lex)
    return round(hit / total, 4) if total else 0.0


def search_regulations(query_text: str, n_results: int = 3, min_relevance: Optional[float] = None) -> List[dict]:
    """
    Cari regulasi relevan via PostgreSQL full-text search + skor relevansi.
    Return: list of {"text", "source", "category", "rank", "relevance"} yang relevance-nya ≥ ambang;
    [] bila DB offline / tidak ada yang cukup relevan (pemanggil wajib menganggapnya "tidak ditemukan").
    """
    from app.config.db_config import get_db_connection
    threshold = RAG_MIN_RELEVANCE if min_relevance is None else min_relevance
    conn = get_db_connection()
    if not conn:
        return []

    cur = None
    try:
        from psycopg2.extras import RealDictCursor
        cur = conn.cursor(cursor_factory=RealDictCursor)
        q = _expand_query(query_text or "")
        cur.execute("SELECT tsvector_to_array(to_tsvector('indonesian', %s)) AS lex", (q,))
        query_lex = sorted({w for w in (cur.fetchone()["lex"] or []) if w not in _STOPWORDS and len(w) > 1})
        if not query_lex:
            return []
        tsq = " | ".join("'" + w.replace("'", "''").replace("\\", "") + "'" for w in query_lex)
        cur.execute(
            """
            SELECT text, source, category, tsvector_to_array(search_vector) AS lex,
                   ts_rank(search_vector, to_tsquery('simple', %s)) AS rank
            FROM regulations
            WHERE search_vector @@ to_tsquery('simple', %s)
            ORDER BY rank DESC
            LIMIT 25
            """,
            (tsq, tsq),
        )
        rows = cur.fetchall()
        df, n_docs = _doc_freqs(cur)
        scored = []
        for r in rows:
            rel = relevance_score(query_lex, set(r["lex"] or []), df, n_docs)
            if rel >= threshold:
                scored.append({"text": r["text"], "source": r["source"], "category": r["category"],
                               "rank": round(float(r["rank"] or 0), 4), "relevance": rel})
        scored.sort(key=lambda x: (x["relevance"], x["rank"]), reverse=True)
        return scored[:n_results]

    except Exception as e:
        logger.error(f"search_regulations error: {e}")
        return []
    finally:
        if cur:
            cur.close()
        if conn:
            conn.close()


def query_regulations(query_text: str, n_results: int = 3) -> str:
    """
    Cari regulasi relevan via PostgreSQL full-text search.
    Return: string konteks untuk system prompt Gemini.
    """
    results = search_regulations(query_text, n_results)
    return "\n\n".join(f"[{r['source']}] {r['text']}" for r in results)
