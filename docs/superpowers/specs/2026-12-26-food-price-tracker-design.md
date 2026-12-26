# Rancangan: Pelacak Harga Pangan Indonesia

Tanggal: 26 Desember 2026
Status: disetujui 26 Desember 2026; dua penyesuaian saat menyusun rencana ditandai **[penyesuaian]**

Tanda **[usulan]** berarti keputusan itu saya isi sendiri dan belum pernah kita bahas. Silakan ubah.

## 1. Tujuan

Membangun pipeline data yang menarik harga pangan harian per provinsi, menyimpannya di MySQL, menandai lonjakan harga, dan menampilkannya di Power BI.

Project ini untuk portofolio interview data analyst. Yang ingin ditunjukkan: analisis deret waktu, SQL, dan pipeline yang bisa dijalankan berulang pada data Indonesia yang nyata.

**Berhasil jika:**

- Data terbaru masuk ke MySQL dengan satu perintah: `python -m pangan daily`. Jadwal otomatis tersedia sebagai skrip opsional.
- Dashboard bisa menjawab: "Komoditas apa yang melonjak, di provinsi mana, dan sejak kapan?"
- Anda bisa menjelaskan setiap aturan dan angkanya saat interview.
- Perekrut memahami hasilnya dari README tanpa memasang apa pun.

**Di luar cakupan:** prediksi harga, notifikasi email/WhatsApp, data per kota atau per pasar, pasar modern/pedagang besar/produsen, dashboard online, dan hosting cloud.

**Gagal walaupun berjalan, jika:** dashboard menampilkan lonjakan yang ternyata hanya akibat data kosong.

## 2. Pendekatan yang dipertimbangkan

| Pendekatan | Kelebihan | Kekurangan |
|---|---|---|
| **Power BI + MySQL + Task Scheduler di laptop (dipilih)** | Gratis, sederhana, Power BI sering diminta di lowongan analyst | Tidak ada link interaktif; data hanya diperbarui saat laptop menyala |
| Streamlit online + database cloud gratis | Perekrut cukup membuka link | Database hanya kompatibel MySQL; aplikasi tidur saat sepi; akses ke situs BI dari server luar negeri belum teruji |
| Streamlit online + MySQL berbayar | MySQL asli dan ada link | Sekitar $5/bulan terus-menerus |

Awalnya Streamlit online yang dipilih, lalu diganti ke Power BI.

## 3. Sumber data

[PIHPS Nasional, Bank Indonesia](https://www.bi.go.id/hargapangan). Hasil pengecekan pada 26 Desember 2026:

- Data bisa diambil tanpa login dari jalur yang dipakai tabel di situsnya:
  `GET https://www.bi.go.id/hargapangan/WebSite/TabelHarga/GetGridDataKomoditas`
- Parameter: `price_type_id=1` (pasar tradisional), `comcat_id=com_1` s.d. `com_21`, `province_id` dan `regency_id` kosong, `showKota=false`, `showPasar=false`, `tipe_laporan=1`, `start_date` dan `end_date` (`YYYY-MM-DD`).
- Daftar referensi: `GetRefProvince` (34 provinsi) dan `GetRefCommodityAndCategory` (21 komoditas dalam 10 kategori).
- Jawabannya satu baris per provinsi dan satu kolom per tanggal. Harga berupa teks seperti `"106,650"`; data kosong ditulis `"-"`, dan sesekali `"0"` pada data 2017. Baris dengan `level` 0 adalah rata-rata nasional versi BI.
- Data dimulai 27 Maret 2017. Rinciannya di `docs/kualitas-data.md`.
- Menurut FAQ BI, survei dilakukan Senin–Jumat dan data diharapkan terbit sekitar pukul 13.00 WIB. Saat bencana, BI dapat memakai harga hari sebelumnya.

**Kekurangan yang sudah terlihat**

- Tidak semua provinsi melapor setiap hari. Pada 24 Desember 2026, hanya 8 dari 32 provinsi melapor untuk cabai rawit merah.
- Sebagian provinsi tidak punya data untuk komoditas tertentu.
- Ada celah panjang. Contoh: Beras Kualitas Bawah I di Bali kosong pada 173 dari 261 hari kerja di 2025.

**Risiko sumber**

- Jalur ini tidak terdokumentasi resmi dan bisa berubah.
- Aturan pemakaian data belum ditemukan. Karena itu, sumber selalu dicantumkan, data mentah lengkap tidak diunggah ke GitHub, dan permintaan ke situs dibuat pelan. **[usulan]**

## 4. Cakupan data

- Disimpan: 21 komoditas, 34 provinsi, pasar tradisional, sejak 2017. Paling banyak sekitar 1,8 juta baris.
- Ditonjolkan di dashboard: beras, cabai merah, cabai rawit, bawang merah, dan telur.

## 5. Alur data

```
Situs PIHPS
   │  Python: ambil → simpan jawaban mentah → bersihkan → periksa
   ▼
MySQL (Laragon) → SQL: hitung perubahan 7 hari dan lonjakan
   ▼
Power BI Desktop (klik Refresh)
```

**Data historis (sekali jalan)**

- Diambil per komoditas per triwulan, sekitar 800 permintaan.
- Maksimal 2 permintaan bersamaan, dengan jeda. **[usulan]**
- Jika terputus, proses dilanjutkan dari bagian yang belum selesai.

**Data harian**

- Dijalankan manual saat data terbaru diperlukan. `scripts/install_task.ps1` dapat memasang jadwal Senin–Jumat pukul 16.00 WIB, tetapi sengaja tidak dipasang di laptop ini.
- Setiap kali jalan, 14 hari terakhir ditarik ulang. Jika data terakhir lebih lama dari itu, penarikan dimulai dari tanggal terakhir yang tersimpan.
- Menjalankan proses dua kali tidak menggandakan data. Harga yang direvisi BI akan diperbarui; harga lama tidak dihapus bila jawaban barunya kosong.

**Saat ada masalah**

- Permintaan gagal dicoba ulang 3 kali dengan jeda makin panjang. **[usulan]**
- Jika format jawaban berubah, proses berhenti dengan pesan jelas dan tidak menulis apa pun ke tabel harga.
- Setiap proses dicatat: waktu, jumlah baris, status, dan pesan error.
- Jika MySQL belum menyala, proses gagal dengan pesan jelas dan terkejar pada proses berikutnya.

## 6. Struktur MySQL

| Tabel/view | Isi | Kunci |
|---|---|---|
| `dim_province` | ID dari BI, nama, wilayah (Sumatera, Jawa, dst.) | `province_id` |
| `dim_commodity` | ID dari BI, nama, kategori, satuan, tanda "ditonjolkan" | `commodity_id` |
| `dim_date` | Tanggal, bulan, tahun, hari | `date` |
| `fact_price` | Harga per tanggal, provinsi, komoditas; waktu pembaruan | tanggal + provinsi + komoditas |
| `fact_spike` | Tanggal, perubahan %, batas normal, nomor kejadian | tanggal + provinsi + komoditas |
| `etl_run` | Catatan setiap proses | `run_id` |
| `v_national_change` | Perubahan nasional dari provinsi yang sama | — |
| `v_data_quality` | Jumlah provinsi yang melapor per hari dan komoditas | — |

- Data kosong berarti tidak ada baris di `fact_price`. Kekosongan tidak diisi dengan perkiraan.
- Satuan minyak goreng perlu dikoreksi: referensi BI menulis kg, sedangkan FAQ-nya menulis liter. **[usulan: pakai liter]**
- Perhitungan lonjakan ditulis dalam SQL dengan window function, karena SQL adalah keahlian yang ingin ditunjukkan. **[usulan]**

## 7. Aturan lonjakan

Dihitung untuk setiap pasangan provinsi dan komoditas:

1. **Perubahan seminggu** = harga hari ini dibanding 5 laporan sebelumnya. Dihitung hanya jika jaraknya maksimal 10 hari kalender.
2. **Gejolak normal** = rata-rata + 2 × simpangan baku dari 60 perubahan mingguan sebelumnya. Lima laporan terakhir tidak ikut dihitung, supaya lonjakan tidak menaikkan batasnya sendiri. Minimal perlu 40 nilai.
3. **Lonjakan** = perubahan seminggu ≥ 5% **dan** ≥ gejolak normal.
4. **Satu kejadian** = tanda lonjakan yang berjarak maksimal 10 hari digabung.

Setiap kali harga masuk atau direvisi, lonjakan untuk tanggal yang terpengaruh dihitung ulang, supaya hasilnya selalu cocok dengan `fact_price`.

Harga yang minimal 2 kali lipat atau maksimal separuh dari laporan sebelum dan sesudahnya diberi status "perlu dicek", karena kemungkinan besar salah catat di sumber. Harga itu tidak ikut membentuk gejolak normal. **[penyesuaian: awalnya "naik ≥ 200% seminggu", diganti setelah aturan itu ikut menandai kenaikan nyata di Sumatera Utara, Desember 2025]**

Jika riwayatnya kurang, statusnya "belum bisa dinilai", bukan "normal".

**Hasil uji pada data 2025 (jumlah kejadian di semua provinsi)**

| Komoditas | Alternatif: naik ≥10% | Aturan ini |
|---|---|---|
| Beras Medium I | 0 | 6 |
| Telur ayam | 9 | 41 |
| Bawang merah | 152 | 134 |
| Cabai rawit merah | 231 | 132 |

Batas tetap 10% ditolak karena tidak pernah menangkap kenaikan beras dan terlalu sering menandai cabai. Angka ini menunjukkan seberapa sering aturan menyala, bukan seberapa tepat. Ketepatannya diperiksa dengan mencocokkan sekitar 10 kejadian terbesar dengan berita pada tanggal yang sama. **[usulan]**

**Perubahan nasional** hanya memakai provinsi yang melapor di kedua tanggal, dengan rata-rata sederhana. Di dashboard, perubahan 7 hari nasional membandingkan suatu tanggal dengan 5 hari kerja sebelumnya. Contoh harian untuk cabai rawit merah, 23 → 24 Desember 2026:

- Rata-rata BI: Rp106.650 → Rp90.200, tampak turun 15%.
- Delapan provinsi yang sama: Rp89.194 → Rp90.188, sebenarnya naik 1%.

Jika kurang dari separuh provinsi melapor, dashboard menampilkan peringatan. **[usulan]**

## 8. Dashboard Power BI

**Halaman 1: Ringkasan**

```
[Komoditas ▼] [Provinsi ▼] [Periode ▼]
Harga rata-rata | Perubahan 7 hari | Provinsi melonjak
┌ Peta provinsi ──────┐ ┌ Tren harga ────────────┐
│ warna = % perubahan │ │ titik merah = lonjakan │
└─────────────────────┘ └────────────────────────┘
Daftar lonjakan terbaru: tanggal, provinsi, komoditas, %
Kualitas data: provinsi yang melapor hari ini (mis. 8/34)
```

**Halaman 2: Pola musiman [usulan]** — jumlah lonjakan per bulan dan komoditas, untuk melihat pola seperti Ramadan atau akhir tahun.

- Peta memakai batas 34 provinsi, mengikuti PIHPS. Provinsi baru hasil pemekaran Papua tidak tampil terpisah.
- Provinsi tanpa data berwarna abu-abu, bukan dianggap 0%.
- Power BI terhubung ke MySQL lewat ODBC (Connector/ODBC 9.6 sudah terpasang).
- Teks dashboard dan README berbahasa Indonesia. **[usulan]**

## 9. Yang dilihat perekrut

Repo GitHub publik berisi:

- Kode Python dan SQL, template Power BI `.pbit`, serta contoh data kecil. **[penyesuaian: bukan `.pbix`, karena file itu menyimpan seluruh data di dalamnya]**
- README: masalah, diagram alur, screenshot, 3–4 temuan utama, cara menjalankan, dan batasan data.
- Video demo singkat.

Password MySQL disimpan di file `.env` yang tidak ikut diunggah.

## 10. Pengujian

- Pembaca jawaban BI diuji dengan contoh asli: harga normal, `"-"`, dan format yang berubah.
- Aturan lonjakan diuji dengan deret kecil yang hasilnya dihitung manual, termasuk riwayat kurang dan hari libur.
- Proses harian dijalankan dua kali: jumlah baris harus tetap sama.
- Kasus 24 Desember 2026 harus menghasilkan kenaikan sekitar 1%, bukan penurunan 15%.
- Sampel harga di MySQL dicocokkan dengan tabel di situs PIHPS.

## 11. Urutan kerja

1. Siapkan repo, Python, dan database.
2. Ambil dan bersihkan data satu komoditas sampai masuk MySQL.
3. Tarik seluruh data historis dan periksa kualitasnya.
4. Hitung lonjakan dan perubahan nasional.
5. Pasang jadwal harian.
6. Buat dashboard Power BI.
7. Tulis temuan, README, dan rekam video.

Langkah 6 sebagian besar dikerjakan Anda di Power BI Desktop, dengan panduan, query, dan rumus yang disiapkan. **[usulan]**

## 12. Diserahkan kepada pembuat

Pustaka Python, susunan folder, indeks tabel, sumber file peta, warna, dan detail tampilan.

## 13. Kondisi laptop

- Sudah ada: Python 3.10, MySQL 8.4.3 di Laragon, Power BI Desktop, Git.
- XAMPP juga membawa MySQL. Jangan menyalakan keduanya di port yang sama.
