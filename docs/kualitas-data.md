# Catatan Kualitas Data

Diperiksa 26 Desember 2026. Sumber: [PIHPS Nasional, Bank Indonesia](https://www.bi.go.id/hargapangan), pasar tradisional.

## Ringkasan

| | |
|---|---|
| Jumlah harga | 1.662.027 |
| Rentang | 27 Maret 2017 – 25 Desember 2026, 2522 hari laporan |
| Cakupan | 21 komoditas, 34 provinsi |
| Cocok dengan situs BI | 20 dari 20 harga acak |
| Dijalankan ulang | Jumlah baris tetap sama |

## Tanggal awal

Semua komoditas mulai 27 Maret 2017, kecuali Cabai Rawit Merah (29 Maret 2017). Tahun 2017 belum lengkap: rata-rata 24 provinsi melapor per hari, dibanding 32–34 pada tahun berikutnya.

## Provinsi tanpa data sama sekali

| Komoditas | Provinsi |
|---|---|
| Beras Kualitas Bawah I, Bawah II, Medium II, Super II | Gorontalo |
| Daging Sapi Kualitas 2 | Jambi, Maluku Utara |
| Cabai Merah Besar | Kepulauan Riau, Sumatera Utara |
| Minyak Goreng Curah | Kepulauan Bangka Belitung |

## Celah terpanjang

| Komoditas | Provinsi | Dari | Sampai | Hari |
|---|---|---|---|---|
| Gula Pasir Kualitas Premium | Maluku Utara | 2022-02-16 | 2026-10-14 | 1.701 |
| Cabai Merah Besar | Sulawesi Utara | 2019-03-12 | 2023-05-02 | 1.512 |
| Gula Pasir Kualitas Premium | Kepulauan Riau | 2018-03-08 | 2021-01-05 | 1.034 |
| Minyak Goreng Curah | Maluku | 2020-04-20 | 2023-01-06 | 991 |
| Cabai Merah Besar | Aceh | 2023-01-06 | 2025-04-25 | 840 |

Celah tidak diisi dengan perkiraan.

## Hari dengan sedikit laporan

Pada 76 hari, kurang dari 10 provinsi melapor. Banyak di antaranya hari libur, seperti 17 Agustus dan 25 Desember. Rata-rata nasional pada hari seperti ini menyesatkan, jadi:

- perubahan nasional hanya membandingkan provinsi yang melapor di kedua tanggal;
- `is_low = 1` menandai tanggal yang datanya kurang dari separuh provinsi.

Efeknya terasa juga seminggu kemudian: 31 Desember bisa lengkap, tetapi pembandingnya, 24 Desember, hanya 8 provinsi.

## Harga yang kemungkinan salah catat

Ada 81 harga yang minimal 2 kali lipat atau maksimal separuh dari laporan di sekitarnya, lalu langsung kembali:

- 49 salah pada satu laporan saja;
- 4 salah pada dua laporan berturut-turut (dua kejadian);
- 28 ada di laporan pertama atau terakhir suatu provinsi, sehingga hanya bisa dibandingkan dengan satu tetangga. Hampir semuanya dari tahun 2017.

Contoh:

| Tanggal | Komoditas | Provinsi | Sebelum | Tercatat | Sesudah |
|---|---|---|---|---|---|
| 2020-06-26 | Bawang Putih | Papua Barat | 55.000 | 235.000 | 45.000 |
| 2022-04-04 | Cabai Merah Keriting | DI Yogyakarta | 36.250 | 143.750 | 43.750 |
| 2019-11-07 | Minyak Goreng Curah | Papua Barat | 11.500 | 65.500 | 11.500 |
| 2020-02-26 dan 2020-03-02 | Minyak Goreng Curah | Papua Barat | 13.000 | 71.500 | 13.000 |

Harga ini disimpan apa adanya, tetapi berstatus `perlu_dicek`: tidak dihitung sebagai lonjakan, tidak ikut membentuk gejolak normal, dan tidak ikut rata-rata nasional di dashboard.

Tanpa pengecualian ini, satu harga bisa menggeser angka nasional. Pada 26 Juni 2020, perubahan 7 hari bawang putih terbaca +13,9% karena satu harga di Papua Barat; tanpa harga itu, hasilnya −5,3%.

Kenaikan tajam yang bertahan tetap dihitung sebagai lonjakan. Contoh: Cabai Rawit Hijau di Sumatera Utara naik dari Rp30.850 (21 November 2025) ke Rp105.750 (2 Desember 2025).

## Keanehan lain dari sumber

- "Provinsi" bernama `Dum`, tampaknya data uji BI, muncul di 6 komoditas pada akhir 2021. Tidak disimpan.
- Lima harga tertulis `0` di Bengkulu, 8 Juni 2017. Dianggap kosong.

## Batasan

- Pemeriksaan salah catat hanya menangkap kesalahan 2 kali lipat atau lebih. Kesalahan yang lebih kecil bisa lolos.
- Kesalahan yang terulang pada tiga laporan atau lebih dianggap kenaikan nyata. Sebaliknya, kenaikan nyata yang hanya bertahan dua laporan bisa ikut tertandai. Contoh yang belum pasti: Cabai Rawit Merah di Maluku Utara, 28–29 Mei 2020 (45.000 → 100.000 → 50.000).
- Laporan terbaru hanya bisa dibandingkan dengan laporan sebelumnya, jadi statusnya bisa berubah sehari kemudian.
