# Pelacak Harga Pangan Indonesia

Pipeline yang mengumpulkan harga harian 21 komoditas pangan di 34 provinsi, menandai lonjakan yang tidak wajar, dan menampilkannya dalam peta dan grafik tren.

**Python · MySQL · Power BI** — 1,66 juta harga, Maret 2017 – Desember 2026, dari [PIHPS Nasional, Bank Indonesia](https://www.bi.go.id/hargapangan).

![Halaman Ringkasan: peta provinsi, tren harga, dan daftar lonjakan](docs/images/ringkasan.png)
![Halaman Pola Musiman: kejadian lonjakan per bulan dan tahun](docs/images/pola-musiman.png)

## Masalahnya

Harga pangan di Indonesia bergerak sangat berbeda antar komoditas. Cabai biasa naik-turun 10% dalam seminggu, sedangkan beras hampir tidak pernah. Batas tetap seperti "naik 10%" akan terlalu sering menandai cabai dan melewatkan beras.

Data hariannya juga tidak selalu lengkap. Saat banyak provinsi libur melapor, rata-rata nasional bisa terlihat anjlok padahal harganya naik.

## Temuan utama

1. **Bencana Sumatera, November 2025, melipatgandakan harga cabai.** Cabai rawit hijau di Sumatera Utara naik dari Rp30.850 ke Rp105.750 per kg dalam 11 hari. Enam dari sepuluh lonjakan terbesar sejak 2024 berasal dari peristiwa ini.
2. **Setelah Lebaran 2024, bawang merah melonjak hampir di seluruh Indonesia.** Pada 18 April 2024, 31 dari 34 provinsi melonjak bersamaan. Rata-rata nasionalnya naik 36% dari 5 ke 22 April.
3. **Desember paling rawan, Agustus paling tenang.** Sejak 2018, lonjakan di Desember 2,6 kali lebih sering daripada di Agustus. Namun, bulan puncaknya bergeser tiap tahun, jadi ini kecenderungan, bukan kepastian.
4. **Rata-rata biasa bisa menyesatkan.** Pada 24 Desember 2026, rata-rata nasional cabai rawit merah tampak turun 15% dalam sehari. Penyebabnya, provinsi yang melapor berkurang dari 32 menjadi 8. Di 8 provinsi itu, harganya justru naik 1,1%.

Query untuk setiap angka ada di [docs/validasi-lonjakan.md](docs/validasi-lonjakan.md).

## Cara kerjanya

```mermaid
flowchart LR
    A[Situs PIHPS<br>Bank Indonesia] -->|Python: ambil,<br>periksa, bersihkan| B[(MySQL)]
    B -->|SQL: hitung<br>lonjakan| B
    B -->|view| C[Power BI:<br>peta, tren, pola musiman]
```

- **Aman dijalankan ulang.** Harga yang sama diperbarui, bukan digandakan. Pengambilan data historis bisa dilanjutkan jika terputus.
- **Mengejar hari yang terlewat.** Setiap pembaruan menarik ulang minimal 14 hari terakhir.
- **Berhenti jika format sumber berubah.** Tidak ada harga yang ditulis dari jawaban yang tidak dikenali.

### Aturan lonjakan

Sebuah harga ditandai melonjak jika kenaikannya dibanding 5 laporan sebelumnya memenuhi **kedua** syarat:

- minimal 5%; dan
- minimal rata-rata + 2 simpangan baku dari 60 perubahan sebelumnya, untuk komoditas dan provinsi yang sama.

Dengan begitu, batasnya menyesuaikan gejolak normal tiap komoditas. Pada 2025, kenaikan 10% tidak pernah terjadi pada Beras Medium I, tetapi aturan ini menangkap 6 kejadian.

Harga yang melompat atau anjlok 2 kali lipat lalu kembali dalam satu atau dua laporan ditandai `perlu_dicek`, karena kemungkinan salah catat. Harga ini tidak dihitung sebagai lonjakan dan tidak ikut rata-rata nasional. Perhitungannya ada di [sql/spikes.sql](sql/spikes.sql).

### Seberapa tepat?

Sepuluh lonjakan terbesar sejak 2024 dicocokkan dengan berita: **6 cocok, 4 tidak ditemukan beritanya, 0 bertentangan**. Sampelnya kecil dan keenam yang cocok berasal dari satu bencana, jadi ini pemeriksaan awal, bukan ukuran ketepatan. Rinciannya ada di [docs/validasi-lonjakan.md](docs/validasi-lonjakan.md).

## Menjalankan sendiri

Perlu Windows, Python 3.10+, MySQL 8, serta Power BI Desktop dan [MySQL ODBC Driver 9.6](https://dev.mysql.com/downloads/connector/odbc/) (64-bit) untuk dashboard.

```powershell
git clone https://github.com/sabrianzuhair/Indonesian-Food-Price-Tracker.git
cd Indonesian-Food-Price-Tracker
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
Copy-Item .env.example .env   # lalu isi sesuai MySQL Anda
```

| Perintah | Fungsi |
|---|---|
| `.venv\Scripts\python -m pangan init` | Membuat database, daftar provinsi, dan komoditas |
| `.venv\Scripts\python -m pangan backfill` | Mengambil data sejak 2017, sekitar 15 menit |
| `.venv\Scripts\python -m pangan daily` | Memperbarui data terbaru, sekitar 1 menit |
| `.venv\Scripts\python -m pangan spikes` | Menghitung ulang semua lonjakan |
| `.venv\Scripts\python -m pytest` | Menjalankan tes; MySQL harus menyala |

**Dashboard:** setelah data terisi, buka `powerbi/pangan.pbit` di Power BI Desktop. Laporan dua halaman ini langsung memuat data dari MySQL Anda. Cara login, versi driver lain, dan kendala umum ada di [powerbi/panduan.md](powerbi/panduan.md).

Jadwal harian lewat Windows Task Scheduler tersedia sebagai opsi di `scripts/`, tetapi pemasangannya belum diuji.

## Isi repo

| Folder | Isi |
|---|---|
| `pangan/` | Kode Python: ambil, periksa, simpan |
| `sql/` | Struktur tabel, perhitungan lonjakan, dan view |
| `powerbi/` | Dashboard siap pakai (`pangan.pbit`), model data, peta, dan panduan |
| `data/sample/` | Contoh hasil: cabai rawit merah, November 2025 |
| `tests/` | Tes otomatis |
| `docs/` | Kualitas data, validasi, dan rancangan |

## Batasan

- **Sumbernya tidak punya API resmi.** Data diambil dari alamat yang dipakai situs PIHPS sendiri, yang bisa berubah sewaktu-waktu.
- **Data punya celah.** Hanya terbit hari kerja, dan sebagian provinsi tidak melapor selama berbulan-bulan. Celah tidak diisi dengan perkiraan.
- **Lonjakan bukan penjelasan.** Aturan ini menandai kenaikan yang tidak biasa, bukan penyebabnya.
- **Rata-rata nasional tidak dibobot** menurut jumlah penduduk atau konsumsi.

Selengkapnya: [docs/kualitas-data.md](docs/kualitas-data.md).

## Sumber dan lisensi

- **Harga:** PIHPS Nasional, Bank Indonesia, harga pasar tradisional. Ketentuan pemakaian ulangnya belum saya temukan, jadi repo ini hanya memuat contoh kecil, bukan data lengkap.
- **Peta provinsi:** geoBoundaries, dari data © kontributor OpenStreetMap, berlisensi ODbL. Lihat [powerbi/LISENSI-PETA.md](powerbi/LISENSI-PETA.md).
