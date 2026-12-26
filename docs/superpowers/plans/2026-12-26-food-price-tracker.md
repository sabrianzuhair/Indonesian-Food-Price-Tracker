# Rencana Kerja: Pelacak Harga Pangan Indonesia

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Pipeline harian yang menarik harga pangan PIHPS ke MySQL, menandai lonjakan per provinsi, dan menyajikannya di Power BI.

**Architecture:** Paket Python `pangan` mengambil dan memeriksa data, lalu menyimpannya ke MySQL. Lonjakan dan perubahan nasional dihitung dengan SQL. Power BI membaca tabel dan view lewat ODBC; Task Scheduler menjalankan proses harian.

**Tech Stack:** Python 3.10, requests, mysql-connector-python, python-dotenv, pytest, MySQL 8.4.3 (Laragon), Power BI Desktop, PowerShell.

**Spec:** `docs/superpowers/specs/2026-12-26-food-price-tracker-design.md`

Langkah bertanda **👤** harus dilakukan pemilik project, bukan agen.

## Global Constraints

- Sumber: `https://www.bi.go.id/hargapangan/WebSite/TabelHarga/`, pasar tradisional saja (`price_type_id=1`).
- 21 komoditas, 34 provinsi, mulai 2017-01-01.
- Maksimal 2 permintaan bersamaan, jeda 0,5 detik per pekerja, 3 kali coba ulang (jeda 2, 4, 8 detik).
- User-Agent generik `pangan-etl/1.0`, tanpa nama atau email.
- Data kosong tidak pernah diisi perkiraan dan tidak pernah menghapus harga lama.
- `.env`, `data/raw/`, dan `*.pbix` tidak masuk Git. Sumber "PIHPS Nasional, Bank Indonesia" selalu dicantumkan.
- Teks dashboard, README, dan pesan error berbahasa Indonesia. Nama kode dan tabel berbahasa Inggris.
- Tes hanya boleh berjalan di database yang namanya berakhiran `_test`.

## Review Focus

1. Situs BI mengembalikan halaman pemeliharaan (HTML, status 200) → proses berhenti, tidak ada harga yang ditulis. *(Task 2, 4)*
2. BI menambah provinsi baru, misalnya Papua Selatan → provinsi lain tetap tersimpan, nama baru tercatat sebagai peringatan. *(Task 3)*
3. Dua proses berjalan bersamaan (manual dan terjadwal) → proses kedua berhenti dengan pesan jelas. *(Task 4)*
4. Libur panjang sehingga jawaban kosong → proses sukses dengan 0 baris. *(Task 2, 4)*
5. BI salah ketik harga, misalnya kelebihan satu nol → ditandai `perlu_dicek`, bukan `lonjakan`. *(Task 5)*

## Struktur File

| File | Tanggung jawab |
|---|---|
| `pangan/config.py` | Membaca `.env` |
| `pangan/pihps.py` | Mengambil dan membaca jawaban BI |
| `pangan/db.py` | Koneksi, skema, simpan harga, catatan proses |
| `pangan/pipeline.py` | Proses historis dan harian |
| `pangan/analysis.py` | Menjalankan SQL lonjakan |
| `pangan/__main__.py` | Perintah `init`, `backfill`, `daily`, `spikes` |
| `sql/schema.sql`, `sql/spikes.sql`, `sql/views.sql` | Tabel, aturan lonjakan, view |
| `data/seed/provinces.csv`, `data/seed/commodities.csv` | Referensi, termasuk wilayah dan satuan yang dikoreksi |
| `scripts/run_daily.ps1`, `scripts/install_task.ps1` | Jadwal harian |
| `powerbi/panduan.md`, `powerbi/peta_provinsi.topojson` | Bahan dashboard |

---

### Task 1: Repo dan database

**Files:** Create `.gitignore`, `.env.example`, `requirements.txt`, `pangan/__init__.py`, `pangan/config.py`, `pangan/db.py`, `pangan/__main__.py`, `sql/schema.sql`, `data/seed/*.csv`, `tests/conftest.py`, `tests/test_db.py`

**Interfaces — Produces:**
- `config.Settings(host, port, user, password, database)`; `config.load_settings() -> Settings`
- `db.connect(settings) -> MySQLConnection`; gagal → `db.DatabaseUnavailable`
- `db.init_schema(conn) -> None` (aman diulang)
- Fixture pytest `conn`: `pangan_test` dengan skema dan referensi, tabel fakta kosong

- [ ] **Step 1:** 👤 Nyalakan MySQL di Laragon. Pastikan MySQL XAMPP mati.
- [ ] **Step 2:** `git init -b main`, buat `.venv`, pasang `requirements.txt` dengan versi terkunci.
- [ ] **Step 3:** 👤 Salin `.env.example` ke `.env` dan isi `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME=pangan`.
- [ ] **Step 4:** Buat CSV referensi dari `GetRefProvince` dan `GetRefCommodityAndCategory`. ID komoditas adalah angka setelah `com_`; nama dipangkas spasinya.
  - Kolom provinsi: `province_id,name,region`. Wilayah: Sumatera (10), Jawa (6), Bali & Nusa Tenggara (3), Kalimantan (5), Sulawesi (6), Maluku & Papua (4).
  - Kolom komoditas: `commodity_id,name,category,unit,is_featured`. ID 17–19 (minyak goreng) memakai `liter`, lainnya `kg`. `is_featured=1` untuk ID 1–6, 10, 11, 13–16.
- [ ] **Step 5: Tulis tes yang gagal**

```python
def test_init_is_repeatable(conn):
    db.init_schema(conn)
    assert count(conn, "dim_province") == 34
    assert count(conn, "dim_commodity") == 21

def test_cooking_oil_is_in_litres(conn):
    assert scalar(conn, "SELECT COUNT(*) FROM dim_commodity WHERE unit='liter'") == 3

def test_connect_explains_when_mysql_is_off(settings):
    with pytest.raises(db.DatabaseUnavailable, match="Laragon"):
        db.connect(replace(settings, port=1))
```

- [ ] **Step 6:** `pytest tests/test_db.py -v` → FAIL.
- [ ] **Step 7:** Tulis `sql/schema.sql` dan fungsinya.

| Tabel | Kolom |
|---|---|
| `dim_province` | sesuai CSV; PK `province_id`, `name` unik |
| `dim_commodity` | sesuai CSV; PK `commodity_id` |
| `dim_date` | `date` PK, `year`, `month`, `month_name` (Indonesia), `weekday`; 2017-01-01 s.d. 2030-12-31 |
| `fact_price` | `commodity_id`, `province_id`, `date`, `price INT UNSIGNED`, `updated_at`; PK (`commodity_id`,`province_id`,`date`), indeks `date` |
| `fact_spike` | `commodity_id`, `province_id`, `date`, `change_pct DOUBLE`, `normal_limit DOUBLE NULL`, `status VARCHAR(20)`, `event_no INT NULL`; PK sama |
| `etl_run` | `run_id` AUTO_INCREMENT, `mode`, `started_at`, `finished_at`, `status`, `rows_saved`, `message TEXT` |

- [ ] **Step 8:** Tes → PASS. `python -m pangan init` → `34 provinsi, 21 komoditas siap`.
- [ ] **Step 9:** Commit `feat: siapkan database dan data referensi`.

### Task 2: Mengambil dan membaca data BI

**Files:** Create `pangan/pihps.py`, `tests/test_pihps.py`, `tests/fixtures/rawit_2026-12-14_2026-12-25.json`

**Interfaces — Produces:**
- `PriceRow(date: date, province: str, price: int)`, dataclass beku
- `FormatError`, `FetchError`
- `parse_grid(text: str) -> list[PriceRow]`
- `fetch_grid(commodity_id: int, start: date, end: date) -> str`

- [ ] **Step 1:** Simpan satu jawaban asli `com_16`, 2026-12-14 s.d. 2026-12-25, sebagai fixture.
- [ ] **Step 2: Tulis tes yang gagal**

```python
def test_reads_real_prices(sample):
    assert PriceRow(date(2026, 12, 14), "Sumatera Utara", 60650) in parse_grid(sample)

def test_skips_empty_cells_and_national_row(sample):
    rows = parse_grid(sample)
    assert len([r for r in rows if r.date == date(2026, 12, 24)]) == 8
    assert "Semua Provinsi" not in {r.province for r in rows}

def test_holiday_with_no_data():
    assert parse_grid('{"data":[]}') == []

@pytest.mark.parametrize("bad", [
    "<html>Pemeliharaan</html>", '{"rows":[]}',
    '{"data":[{"name":"Bali","level":1,"14/12/2026":"abc"}]}',
    '{"data":[{"name":"Bali","level":1,"14/12/2026":"0"}]}',
    '{"data":[{"name":"Bali","level":1,"2026-12-14":"10,000"}]}'])
def test_changed_format_stops(bad):
    with pytest.raises(FormatError):
        parse_grid(bad)
```

  Tambah `test_retries_then_fails`: `requests` dan `sleep` dipalsukan; empat kali HTTP 500 → `FetchError`, jeda tercatat `[2, 4, 8]`.
- [ ] **Step 3:** `pytest tests/test_pihps.py -v` → FAIL.
- [ ] **Step 4:** Implementasi. Kolom selain `no`, `name`, `level` harus bertanggal `DD/MM/YYYY`. Hanya `"-"`, `""`, dan `null` yang berarti kosong. Parameter mengikuti Spec bagian 3; batas waktu 60 detik.
- [ ] **Step 5:** Tes → PASS. Commit `feat: ambil dan baca data PIHPS`.

### Task 3: Menyimpan harga dan mencatat proses

**Files:** Modify `pangan/db.py`, `tests/test_db.py`

**Interfaces — Produces:**
- `SaveResult(saved: int, unknown_provinces: set[str])`
- `save_prices(conn, commodity_id: int, rows: list[PriceRow]) -> SaveResult`, tanpa commit sendiri
- `latest_dates(conn) -> dict[int, date]`
- `start_run(conn, mode: str) -> int`; `finish_run(conn, run_id, status, rows_saved, message="")`; status `sukses`, `peringatan`, atau `gagal`

- [ ] **Step 1: Tulis tes yang gagal**

```python
D = date(2026, 12, 23)

def test_saving_twice_keeps_one_row(conn):
    for _ in range(2):
        db.save_prices(conn, 16, [PriceRow(D, "Bali", 60000)])
    assert count(conn, "fact_price") == 1

def test_revised_price_replaces_old(conn):
    db.save_prices(conn, 16, [PriceRow(D, "Bali", 60000)])
    db.save_prices(conn, 16, [PriceRow(D, "Bali", 61000)])
    assert scalar(conn, "SELECT price FROM fact_price") == 61000

def test_empty_response_keeps_old_price(conn):
    db.save_prices(conn, 16, [PriceRow(D, "Bali", 60000)])
    db.save_prices(conn, 16, [])
    assert count(conn, "fact_price") == 1

def test_new_province_does_not_block_others(conn):
    r = db.save_prices(conn, 16, [PriceRow(D, "Papua Selatan", 1000), PriceRow(D, "Bali", 60000)])
    assert (r.saved, r.unknown_provinces) == (1, {"Papua Selatan"})
```

- [ ] **Step 2:** Tes → FAIL. **Step 3:** Implementasi dengan `INSERT ... ON DUPLICATE KEY UPDATE`; `saved` adalah jumlah baris yang dikirim. **Step 4:** Tes → PASS.
- [ ] **Step 5:** Commit `feat: simpan harga tanpa duplikasi`.

### Task 4: Proses historis dan harian

**Files:** Create `pangan/pipeline.py`, `tests/test_pipeline.py`; Modify `pangan/__main__.py`

**Interfaces**
- Consumes: Task 2 dan 3.
- Produces: `quarters(start, end) -> list[tuple[date, date]]`; `daily_start(latest: date, today: date) -> date`; `run_backfill(conn, start, end, fetch=fetch_grid) -> int`; `run_daily(conn, today, fetch=fetch_grid) -> int`; `AlreadyRunning`; `NeedsBackfill`

- [ ] **Step 1: Tulis tes yang gagal** (`fetch` diganti fungsi palsu)

```python
def test_daily_start():
    assert daily_start(date(2026, 12, 25), date(2026, 12, 26)) == date(2026, 12, 12)
    assert daily_start(date(2026, 11, 2), date(2026, 12, 26)) == date(2026, 11, 2)

def test_quarters_cover_range_without_overlap():
    assert quarters(date(2026, 11, 15), date(2027, 1, 5)) == [
        (date(2026, 11, 15), date(2026, 12, 31)), (date(2027, 1, 1), date(2027, 1, 5))]
```

  Tes berikutnya, masing-masing dengan pernyataan yang harus benar:
  - `test_daily_twice_same_row_count`: jumlah `fact_price` sama setelah proses kedua.
  - `test_one_bad_response_writes_nothing`: komoditas ke-21 menjawab HTML → `fact_price` tidak berubah, `etl_run.status == 'gagal'`.
  - `test_all_empty_is_success`: semua menjawab `{"data":[]}` → `sukses`, `rows_saved == 0`.
  - `test_second_run_is_refused`: kunci dipegang koneksi lain → `AlreadyRunning`.
  - `test_daily_without_history`: database kosong → `NeedsBackfill`.
  - `test_backfill_resumes`: `fetch` gagal di tengah, lalu dijalankan lagi → bagian yang sudah tersimpan tidak diminta ulang.
- [ ] **Step 2:** Tes → FAIL.
- [ ] **Step 3:** Implementasi.
  - Harian: ambil dan baca semua komoditas dulu, baru simpan dalam satu transaksi. Rentang panjang dipecah dengan `quarters`.
  - Historis: transaksi per bagian. Jawaban mentah disimpan di `data/raw/{commodity_id}/{start}_{end}.json` lewat file sementara lalu diganti namanya. File dipakai ulang hanya jika triwulannya sudah lewat dan isinya terbaca.
  - Kunci: `GET_LOCK('pangan_etl', 0)`.
  - Provinsi tak dikenal → status `peringatan` dengan nama provinsinya.
- [ ] **Step 4:** Seluruh tes → PASS. Commit `feat: proses historis dan harian`.

### Task 5: Lonjakan dan perubahan nasional

**Files:** Create `pangan/analysis.py`, `sql/spikes.sql`, `sql/views.sql`, `tests/test_analysis.py`; Modify `pangan/pipeline.py`, `pangan/db.py` (memuat view saat `init`)

**Interfaces — Produces:**
- `analysis.refresh_spikes(conn, commodity_ids: Iterable[int]) -> None`
- `fact_spike.status`: `lonjakan`, `normal`, `belum_bisa_dinilai`, `perlu_dicek`
- `v_national_change(date, commodity_id, period, provinces, price_before, price_after, change_pct)`; `period` berisi `1 hari` atau `7 hari`
- `v_data_quality(date, commodity_id, reporting, expected, is_low)`

- [ ] **Step 1: Tulis tes yang gagal.** Deret memakai hari kerja berurutan di satu provinsi. "Datar" berarti harga 10.000.
  - 80 hari datar lalu 10.400 → `normal` (naik 4%).
  - 80 hari datar lalu 10.500 → `lonjakan`, `change_pct ≈ 0.05`.
  - 80 hari bergantian tiap 5 laporan antara 10.000 dan 12.000 → tidak ada `lonjakan` pada 10 hari terakhir.
  - 30 hari datar lalu 12.000 → `belum_bisa_dinilai`.
  - 80 hari datar lalu 100.000 → `perlu_dicek`, `event_no` kosong.
  - Celah 3 minggu lalu 12.000 → tidak ada baris untuk tanggal itu.
  - 80 hari datar, naik 5%, lalu naik lagi 30%. Jika tanggal `lonjakan` terakhir dari kenaikan pertama dan tanggal pertama dari kenaikan kedua berjarak ≤ 10 hari → `event_no` sama; > 10 hari → berbeda.
  - Harga direvisi dari 12.000 menjadi 10.000 lalu dihitung ulang → lonjakannya hilang.
  - Fixture 14–25 Desember, 24 Desember, periode `1 hari` → `provinces == 8`, `change_pct ≈ 0.011`.
  - Tanggal yang sama di `v_data_quality` → `reporting == 8`, `expected == 32`, `is_low == 1`.
- [ ] **Step 2:** Tes → FAIL.
- [ ] **Step 3:** Tulis `sql/spikes.sql`. Aturan ini sudah diuji di MySQL 8.4.3 pada data asli. *(Status `perlu_dicek` diperbaiki di Task 6; versi yang berlaku ada di `sql/spikes.sql`.)* Untuk tiap komoditas, hapus baris lamanya lalu isi ulang dalam transaksi yang sama.

```sql
INSERT INTO fact_spike (date, province_id, commodity_id, change_pct, normal_limit, status, event_no)
WITH lagged AS (
  SELECT date, province_id, commodity_id, price,
         LAG(price, 5) OVER w AS price_before, LAG(date, 5) OVER w AS date_before
  FROM fact_price WHERE commodity_id = %(commodity_id)s
  WINDOW w AS (PARTITION BY province_id ORDER BY date)
), changes AS (
  SELECT date, province_id, commodity_id, price / CAST(price_before AS DOUBLE) - 1 AS chg
  FROM lagged WHERE price_before IS NOT NULL AND DATEDIFF(date, date_before) <= 10
), scored AS (
  SELECT c.*, COUNT(*) OVER b AS n, AVG(chg) OVER b + 2 * STDDEV_POP(chg) OVER b AS normal_limit
  FROM changes c
  WINDOW b AS (PARTITION BY province_id ORDER BY date ROWS BETWEEN 65 PRECEDING AND 6 PRECEDING)
), flagged AS (
  SELECT s.*, CASE WHEN chg >= 2 THEN 'perlu_dicek'
                   WHEN n < 40 THEN 'belum_bisa_dinilai'
                   WHEN chg >= 0.05 AND chg >= normal_limit THEN 'lonjakan'
                   ELSE 'normal' END AS status
  FROM scored s
), gaps AS (
  SELECT date, province_id, LAG(date) OVER (PARTITION BY province_id ORDER BY date) AS prev
  FROM flagged WHERE status = 'lonjakan'
), events AS (
  SELECT date, province_id,
         SUM(IF(DATEDIFF(date, prev) <= 10, 0, 1)) OVER (PARTITION BY province_id ORDER BY date) AS event_no
  FROM gaps
)
SELECT f.date, f.province_id, f.commodity_id, f.chg, f.normal_limit, f.status, e.event_no
FROM flagged f LEFT JOIN events e USING (date, province_id);
```

- [ ] **Step 4:** Tulis `sql/views.sql`.
  - `v_national_change` memasangkan provinsi yang sama di dua tanggal. `7 hari` = tanggal − 7. `1 hari` = tanggal − 1, atau − 3 untuk Senin. Perubahan = rata-rata sesudah ÷ rata-rata sebelum − 1.
  - `v_data_quality`: `expected` = jumlah provinsi yang pernah melapor untuk komoditas itu; `is_low` = `reporting < expected / 2`.
- [ ] **Step 5:** Panggil `refresh_spikes` di akhir `run_daily` (dalam transaksinya) dan `run_backfill`.
- [ ] **Step 6:** Seluruh tes → PASS. Commit `feat: tandai lonjakan dan hitung perubahan nasional`.

### Task 6: Menarik dan memeriksa seluruh data

**Files:** Create `docs/kualitas-data.md`

- [ ] **Step 1:** `python -m pangan backfill --start 2017-01-01` di latar belakang. Sekitar 840 permintaan, perkiraan 15–20 menit.
- [ ] **Step 2:** Hitung kejadian lonjakan 2025. Harapan: beras medium I **6**, telur **41**, bawang merah **134**, cabai rawit merah **132**, selisih maksimal 5%. Selisih kecil wajar karena riwayat sebelum Oktober 2024 kini ikut dihitung. Jika lebih besar, berhenti dan cari sebabnya.
- [ ] **Step 3:** Cocokkan 20 harga acak dengan tabel di situs PIHPS. Harapan: 20/20 sama.
- [ ] **Step 4:** Jalankan `python -m pangan daily` dua kali → jumlah baris `fact_price` sama.
- [ ] **Step 5:** Tulis `docs/kualitas-data.md`: tanggal awal per komoditas, celah terbesar, provinsi tanpa data, dan daftar `perlu_dicek`.
- [ ] **Step 6:** Commit `docs: catat kualitas data`.

### Task 7: Jadwal harian (opsional)

> Keputusan 26 Desember 2026: skrip disediakan, tetapi jadwal tidak dipasang. Langkah 3–5 dilewati.

**Files:** Create `scripts/run_daily.ps1`, `scripts/install_task.ps1`

- [ ] **Step 1:** `run_daily.ps1` menjalankan `.venv\Scripts\python.exe -m pangan daily` dari folder project, menambah log ke `logs/daily.log` (tidak masuk Git), dan meneruskan kode keluar.
- [ ] **Step 2:** `install_task.ps1` mendaftarkan tugas `PanganHarian`: Senin–Jumat 16.00, `StartWhenAvailable`, batas waktu 30 menit, atas nama pengguna saat ini. Aman diulang.
- [ ] **Step 3:** Minta izin pemilik, lalu pasang. `Start-ScheduledTask PanganHarian` → `LastTaskResult` 0 dan ada baris `sukses` baru di `etl_run`.
- [ ] **Step 4:** 👤 Matikan MySQL sebentar, jalankan tugasnya → kode keluar bukan 0, log menyebut Laragon. Nyalakan lagi.
- [ ] **Step 5:** 👤 Atur Laragon agar menyala bersama Windows dan otomatis menjalankan MySQL.
- [ ] **Step 6:** Commit `feat: jadwal harian`.

### Task 8: Dashboard Power BI

**Files:** Create `powerbi/panduan.md`, `powerbi/peta_provinsi.topojson`, `powerbi/pangan.pbit`, `docs/images/*.png`

- [ ] **Step 1:** Siapkan peta 34 provinsi. Syarat: ada Kalimantan Utara, lisensinya mengizinkan penyebaran ulang, dan nama provinsinya disamakan dengan `dim_province.name`. Periksa dengan skrip: 34 nama, 0 selisih. Jika tidak ada yang berlisensi jelas, ganti peta dengan diagram batang per provinsi dan catat alasannya.
- [ ] **Step 2:** Tulis `powerbi/panduan.md`, langkah demi langkah:
  - Koneksi ODBC dengan `MySQL ODBC 9.6 Unicode Driver`, mode Import.
  - Relasi: kedua tabel fakta dan kedua view ke `dim_date` dan `dim_commodity`; kedua tabel fakta ke `dim_province`.
  - Filter komoditas pilih satu, awalnya Cabai Rawit Merah.
  - Rumus DAX di bawah.

| Measure | Definisi |
|---|---|
| `Tanggal Terakhir` | Tanggal terakhir di `fact_price` dalam filter |
| `Harga Rata-rata` | Rata-rata `price` pada `Tanggal Terakhir` |
| `Perubahan 7 Hari` | Satu provinsi dipilih: `fact_spike[change_pct]`; selain itu `v_national_change` periode `7 hari`. Pada `Tanggal Terakhir` |
| `Provinsi Melonjak` | Jumlah provinsi berstatus `lonjakan` pada `Tanggal Terakhir` |
| `Harga Lonjakan` | Harga pada tanggal berstatus `lonjakan`, selain itu kosong (titik merah) |
| `Provinsi Melapor` | Teks `reporting/expected`, misalnya `8/32` |
| `Peringatan Data` | Jika `is_low = 1` di `v_data_quality` atau `v_national_change` (periode `7 hari`): "Kurang dari separuh provinsi melapor. Baca angkanya dengan hati-hati." |
| `Jumlah Kejadian` | Jumlah unik provinsi + komoditas + `event_no` |

- [ ] **Step 3:** 👤 Buat halaman 1 sesuai sketsa Spec bagian 8. Provinsi tanpa data harus abu-abu.
- [ ] **Step 4:** 👤 Buat halaman 2: `Jumlah Kejadian` per bulan dan kategori.
- [ ] **Step 5:** Cocokkan angka dashboard dengan SQL untuk 24 Desember 2026, cabai rawit merah: `Provinsi Melapor` 8/32, peringatan muncul, `Perubahan 7 Hari` −2,6%.
- [ ] **Step 6:** 👤 Ekspor sebagai template `pangan.pbit` dan simpan screenshot kedua halaman.
- [ ] **Step 7:** Commit `feat: dashboard Power BI`.

### Task 9: Temuan, README, dan publikasi

**Files:** Create `README.md`, `docs/validasi-lonjakan.md`, `data/sample/harga_contoh.csv`

- [ ] **Step 1:** Ambil 10 kejadian lonjakan terbesar sejak 2024 dari komoditas yang ditonjolkan. Cari berita dalam rentang ±7 hari. Catat tiap kejadian sebagai `cocok`, `tidak ditemukan`, atau `bertentangan`, lengkap dengan tautan. Laporkan hasilnya apa adanya.
- [ ] **Step 2:** Hitung 3–4 temuan utama. Setiap angka disertai query di `docs/validasi-lonjakan.md`. Kandidat: bulan paling rawan, provinsi paling sering melonjak, komoditas paling bergejolak, dan kasus lonjakan palsu 24 Desember.
- [ ] **Step 3:** Buat `harga_contoh.csv`: satu komoditas, satu bulan.
- [ ] **Step 4:** Tulis README: masalah, screenshot, temuan, diagram alur, aturan lonjakan, cara menjalankan, batasan data, sumber, dan lisensi peta.
- [ ] **Step 5:** Periksa isi repo: `git ls-files` tidak memuat `.env`, `data/raw/`, atau `.pbix`; riwayat commit tidak memuat password.
- [ ] **Step 6:** 👤 Rekam video demo singkat, lalu tambahkan tautannya ke README.
- [ ] **Step 7:** Minta izin pemilik (nama repo dan status publik), baru unggah ke GitHub.
