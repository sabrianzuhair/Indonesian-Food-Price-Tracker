# Panduan Dashboard Power BI

Nama menu bisa sedikit berbeda tergantung versi dan bahasa Power BI.

**Sebelum mulai**
- Nyalakan MySQL, misalnya lewat Laragon, dan pastikan datanya sudah terisi (`python -m pangan backfill`).
- Pasang **MySQL ODBC 9.6 Unicode Driver** 64-bit.

## Cara cepat: membuka dashboard yang sudah jadi

1. Buka `pangan.pbit` di Power BI Desktop. Pemuatan data langsung dimulai.
2. Jika diminta login ODBC, pilih **Default or Custom**, isi kotak *connection string properties* dengan `Uid=root`, lalu **Connect**. Jika MySQL Anda memakai password, pilih tab **Database** dan isi di sana.
3. Jika muncul persetujuan *Native Database Query*, klik **Run**. Isinya hanya perintah `SELECT`.
4. Tunggu beberapa menit, karena ada 1,66 juta baris, lalu simpan sebagai `pangan.pbix`. File ini tidak ikut terunggah ke GitHub.

**Jika driver, port, atau nama database Anda berbeda:** batalkan pemuatan, buka **Transform data → Advanced Editor**, lalu ubah bagian ini di keenam tabel:

```
Driver={MySQL ODBC 9.6 Unicode Driver};Server=127.0.0.1;Port=3306;Database=pangan;
```

Nama driver yang terpasang bisa dilihat di **ODBC Data Sources (64-bit) → Drivers**.

**Jika muncul error**
- **Can't connect to MySQL server (10061):** MySQL mati. Nyalakan, lalu Refresh lagi.
- **Data source name not found:** nama driver di atas tidak sama dengan yang terpasang.
- **A cyclic reference was encountered:** di **Options → Current file → Data Load**, pilih **One (disable parallel loading)**, lalu Refresh lagi. Jika belum berhasil, buka **Transform data**, klik tiap tabel, setujui query-nya, lalu **Close & Apply**.

Bagian 1–3 di bawah hanya diperlukan jika Anda ingin menyusun dashboard dari awal.

## 1. Memuat data dari awal

1. Buka Power BI Desktop dan buat laporan kosong (*Blank report*).
2. Buka **File → Options and settings → Options → Current file → Data Load**, lalu matikan **Auto date/time**.
3. Klik ikon **TMDL view** di sisi kiri.
4. Buka `model.tmdl` dengan Notepad, salin **seluruh** isinya, tempel ke editor, lalu klik **Apply**.
5. Klik **Refresh** di tab Home, lalu ikuti langkah login di atas.

## 2. Halaman "Ringkasan"

Pakai **Slicer** biasa, yaitu ikon corong tanpa petir.

```
[Komoditas ▼]        [Provinsi ▼]        [Tanggal ├────┤]
 Peringatan Data (hanya muncul bila data kurang)
 Harga Rata-rata │ Perubahan 7 Hari │ Provinsi Melonjak │ Provinsi Melapor
┌ Peta provinsi ─────────────┐ ┌ Tren harga ──────────────┐
└────────────────────────────┘ └──────────────────────────┘
 Lonjakan terbaru: tanggal, provinsi, komoditas, perubahan
```

| Visual | Isi | Pengaturan |
|---|---|---|
| Slicer | `Komoditas[Komoditas]` | Dropdown, **Single select** aktif, pilih Cabai Rawit Merah |
| Slicer | `Provinsi[Provinsi]` | Dropdown |
| Slicer | `Kalender[Tanggal]` | **Between** |
| Card (5 buah) | `Peringatan Data`, `Harga Rata-rata`, `Perubahan 7 Hari`, `Provinsi Melonjak`, `Provinsi Melapor` | Peringatan tanpa label, teks merah |
| Shape map | Location: `Provinsi[Provinsi]`; Color saturation: `Perubahan 7 Hari` | Lihat di bawah |
| Line chart | X: `Kalender[Tanggal]`; Y: `Harga Tren` dan `Harga Lonjakan` | Lihat di bawah |
| Table | `Harga[Tanggal]`, `Provinsi[Provinsi]`, `Komoditas[Komoditas]`, `Harga[Perubahan]` | Filter visual `Awal Kejadian` = 1, urutkan tanggal terbaru |

**Peta**
- **Map settings → Map type: Custom map**, lalu **Browse** dan pilih `peta_provinsi.json`.
- Ubah **Projection** dari Albers USA ke **Mercator**.
- Warna: turun `#2C7FB8`, tengah `#F2F2F2` pada nilai 0, naik `#D7301F`. Provinsi tanpa data biarkan abu-abu, misalnya `#BDBDBD`.
- Jika Shape map tidak ada di daftar visual, aktifkan di **Options → Preview features**, simpan laporan, lalu buka ulang Power BI.

**Grafik tren**
- Pastikan sumbu X bertipe **Continuous**.
- Taruh kedua rumus di **Y-axis**, jangan di *Secondary y-axis*, supaya skalanya sama.
- `Harga Lonjakan`: hilangkan garisnya, tampilkan **Markers** merah `#D7301F`. Titiknya baru muncul setelah satu provinsi dipilih, misalnya dengan mengklik peta.
- Garis sengaja melewati hari saat kurang dari separuh provinsi melapor.

**Tabel lonjakan:** agar menampilkan semua komoditas, pilih slicer Komoditas → **Format → Edit interactions**, lalu matikan pengaruhnya ke tabel ini.

## 3. Halaman "Pola Musiman"

| Visual | Isi | Pengaturan |
|---|---|---|
| Stacked column chart | X: `Kalender[Nama Bulan]`; Y: `Jumlah Kejadian`; Legend: `Komoditas[Kategori]` | Urutkan menurut `Nama Bulan`, naik |
| Matrix | Baris: `Kalender[Tahun]`; Kolom: `Kalender[Nama Bulan]`; Nilai: `Jumlah Kejadian` | Beri warna latar bertingkat |

Filter halaman: `Ditonjolkan` = 1 dan `Tahun` = 2018–2026. Tahun 2017 dilewati karena datanya belum lengkap.

## 4. Mencocokkan angka

Pilih Cabai Rawit Merah dan semua provinsi, lalu ubah tanggal akhirnya:

| Tanggal akhir | Harga Rata-rata | Perubahan 7 Hari | Melonjak | Melapor | Peringatan |
|---|---|---|---|---|---|
| 23 Des 2026 | Rp106.642 | −0,8% | 0 | 32/34 | – |
| 24 Des 2026 | Rp90.188 | −2,6% | 0 | 8/34 | muncul |
| 3 Des 2025 | Rp69.876 | +34,5% | 24 | 31/34 | – |

Di halaman Pola Musiman dengan `Tahun` = 2025, totalnya **665** kejadian; terbanyak November (113) dan Juni (109).

## 5. Menyimpan untuk GitHub

1. **File → Export → Power BI template**, simpan sebagai `powerbi/pangan.pbit`. Template menyimpan tampilan dan rumus tanpa data.
2. Simpan screenshot kedua halaman ke `docs/images/ringkasan.png` dan `docs/images/pola-musiman.png`.
   Tanggal akhir **3 Desember 2025** bagus untuk screenshot: 24 dari 31 provinsi melonjak bersamaan.
3. Pastikan sumber data tertulis di bagian bawah kedua halaman, dan sumber peta di halaman Ringkasan: *Sumber: PIHPS Nasional, Bank Indonesia. Peta © kontributor OpenStreetMap (ODbL), melalui geoBoundaries.*
