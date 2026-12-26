# Validasi Lonjakan dan Sumber Angka

Diperiksa 26 Desember 2026. Dokumen ini menjawab dua pertanyaan: apakah lonjakan yang ditandai benar-benar terjadi, dan dari query mana angka di README berasal.

"Komoditas utama" berarti 12 komoditas dengan `is_featured = 1`: beras, cabai merah, cabai rawit, bawang merah, dan telur.

## 1. Sepuluh lonjakan terbesar sejak 2024 dibanding berita

**Hasil: 6 cocok, 4 tidak ditemukan beritanya, 0 bertentangan.**

Berita dicari dalam rentang 7 hari sebelum atau sesudah kejadian, di provinsi yang sama. Kenaikan dihitung terhadap 5 laporan sebelumnya.

| # | Komoditas | Provinsi | Mulai | Puncak | Naik | Harga | Hasil |
|---|---|---|---|---|---|---|---|
| 1 | Cabai Rawit Hijau | Sumatera Utara | 26 Nov 2025 | 2 Des 2025 | +217% | Rp105.750 | Cocok |
| 2 | Cabai Rawit Hijau | Aceh | 27 Nov 2025 | 28 Nov 2025 | +194% | Rp110.850 | Cocok |
| 3 | Cabai Merah Keriting | Sumatera Utara | 27 Nov 2025 | 1 Des 2025 | +150% | Rp135.600 | Cocok |
| 4 | Cabai Merah Keriting | Aceh | 28 Nov 2025 | 28 Nov 2025 | +145% | Rp135.350 | Cocok |
| 5 | Cabai Rawit Merah | Sumatera Utara | 24 Nov 2025 | 2 Des 2025 | +138% | Rp88.150 | Cocok |
| 6 | Cabai Rawit Merah | Gorontalo | 15 Feb 2024 | 16 Feb 2024 | +138% | Rp62.500 | Tidak ditemukan |
| 7 | Cabai Rawit Merah | Sulawesi Utara | 15 Feb 2024 | 15 Feb 2024 | +118% | Rp48.500 | Tidak ditemukan |
| 8 | Cabai Rawit Merah | Riau | 27 Nov 2025 | 1 Des 2025 | +117% | Rp100.850 | Cocok |
| 9 | Cabai Rawit Merah | Banten | 19 Jun 2025 | 20 Jun 2025 | +113% | Rp93.400 | Tidak ditemukan |
| 10 | Cabai Rawit Merah | Kalimantan Utara | 19 Feb 2024 | 19 Feb 2024 | +106% | Rp136.250 | Tidak ditemukan |

### Yang cocok

Keenamnya berasal dari satu peristiwa: banjir dan longsor di Aceh, Sumatera Utara, dan Sumatera Barat pada akhir November 2025.

- **Sumatera Utara (1, 3, 5).** [Waspada, 2 Desember 2025](https://www.waspada.id/medan/harga-cabai-kian-melonjak-pedagang-dan-warga-mulai-tertekan/): di Pasar Petisah, Medan, cabai rawit merah sekitar Rp90.000 dan cabai merah Rp100.000 per kg. PIHPS mencatat cabai rawit merah Rp88.150 pada hari yang sama. Penyebab yang disebut adalah cuaca dan kelangkaan BBM yang menghambat pasokan dari Karo.
- **Aceh (2, 4).** [Koran Jakarta, 28 November 2025](https://koran-jakarta.com/2025-11-28/parah-cabai-merah-tembus-rp200-ribu-per-kg-di-aceh): di Pasar Induk Lambaro, cabai merah naik dari Rp100.000 ke Rp200.000 dan cabai rawit dari Rp30.000 ke Rp80.000 karena jalur distribusi terputus. [JawaPos, 29 November 2025](https://www.jawapos.com/ekonomi/2511290007/terdampak-banjir-sumatera-utara-dan-aceh-harga-cabai-rawit-meroket-dari-rp-40-ribuan-jadi-rp-250-ribu-per-kilogram) melaporkan kenaikan yang lebih tajam di Meulaboh.
- **Riau (8).** [Riauin, 29 November 2025](https://www.riauin.com/read-48383-2025-11-29-harga-cabai-di-pekanbaru-melonjak-imbas-banjir-sumbarsumut.html): harga cabai di Pekanbaru naik karena pasokan dari Sumatera Barat dan Sumatera Utara terganggu. Cabai rawit disebut ikut naik, tetapi tanpa angka.

"Cocok" berarti arah, tempat, dan waktunya sama. Tingkat harganya bisa berbeda, karena berita mengutip satu pasar sedangkan PIHPS merata-ratakan beberapa pasar. Berita juga sering hanya menulis "cabai merah" atau "cabai rawit" tanpa jenis persisnya.

### Yang tidak ditemukan beritanya

- **Datanya konsisten.** Harga per kota di situs PIHPS menunjukkan kenaikan terjadi di semua kota yang melapor: Kota dan Kabupaten Gorontalo; Manado dan Kotamobagu; Tarakan dan Bulungan; Serang, Cilegon, dan Tangerang. Jadi, ini bukan akibat kota yang melapor berganti.
- **Tiga kejadian Februari 2024** (6, 7, 10) terjadi tepat setelah libur Pemilu 14 Februari. Kaitannya belum terbukti.
- **Tetap belum terkonfirmasi.** Tidak adanya berita bukan bukti bahwa lonjakannya salah, tetapi juga bukan bukti bahwa lonjakannya benar.

### Batasan validasi ini

Hanya 10 kejadian terbesar yang diperiksa, dan 6 di antaranya berasal dari satu bencana. Hasil ini tidak mengukur ketepatan aturan pada lonjakan kecil, dan tidak menghitung lonjakan nyata yang terlewat.

<details>
<summary>Query: sepuluh lonjakan terbesar</summary>

```sql
WITH hari AS (
  SELECT s.commodity_id, s.province_id, s.date, s.change_pct,
         MIN(s.date) OVER kejadian AS mulai,
         ROW_NUMBER() OVER (kejadian ORDER BY s.change_pct DESC, s.date) AS urutan
  FROM fact_spike AS s
  JOIN dim_commodity AS c USING (commodity_id)
  WHERE s.event_no IS NOT NULL AND c.is_featured = 1 AND s.date >= '2024-01-01'
  WINDOW kejadian AS (PARTITION BY s.commodity_id, s.province_id, s.event_no)
)
SELECT c.name AS komoditas, p.name AS provinsi, h.mulai, h.date AS puncak,
       ROUND(100 * h.change_pct) AS naik_persen, f.price AS harga
FROM hari AS h
JOIN fact_price AS f USING (commodity_id, province_id, date)
JOIN dim_commodity AS c USING (commodity_id)
JOIN dim_province AS p USING (province_id)
WHERE h.urutan = 1
ORDER BY h.change_pct DESC
LIMIT 10;
```

</details>

## 2. Temuan utama dan query-nya

### A. Bencana Sumatera, November 2025

Dari 21 November ke 2 Desember 2025, cabai rawit hijau di Sumatera Utara naik dari Rp30.850 ke Rp105.750, atau 3,4 kali lipat.

```sql
SELECT p.name AS provinsi, c.name AS komoditas, a.price AS harga_21_nov, b.price AS harga_2_des,
       ROUND(b.price / a.price, 1) AS kali_lipat
FROM fact_price AS a
JOIN fact_price AS b USING (commodity_id, province_id)
JOIN dim_commodity AS c USING (commodity_id)
JOIN dim_province AS p USING (province_id)
WHERE a.date = '2025-11-21' AND b.date = '2025-12-02'
  AND c.name IN ('Cabai Rawit Hijau', 'Cabai Merah Keriting')
  AND p.name IN ('Aceh', 'Sumatera Utara')
ORDER BY kali_lipat DESC;
```

### B. Bawang merah setelah Lebaran 2024

Pada 18 April 2024, bawang merah melonjak di 31 dari 34 provinsi pada hari yang sama. Ini yang paling serempak di antara komoditas utama sejak 2018. Rata-rata nasional naik 36% dari 5 ke 22 April, dari Rp41.866 ke Rp56.931, dengan 34 provinsi melapor di kedua tanggal.

[CNN Indonesia, 22 April 2024](https://www.cnnindonesia.com/ekonomi/20240422065337-92-1088801/penyebab-harga-bawang-merah-naik) melaporkan kenaikan yang searah, dari Rp35.100 ke Rp51.680, dan mengaitkannya dengan pedagang yang belum kembali dari mudik.

```sql
SELECT s.date AS tanggal, c.name AS komoditas, COUNT(*) AS melapor,
       SUM(s.status = 'lonjakan') AS melonjak
FROM fact_spike AS s
JOIN dim_commodity AS c USING (commodity_id)
WHERE c.is_featured = 1 AND s.date >= '2018-01-01'
GROUP BY s.date, c.name
ORDER BY melonjak DESC, tanggal
LIMIT 1;
```

```sql
SELECT COUNT(*) AS provinsi, ROUND(AVG(a.price)) AS harga_5_apr, ROUND(AVG(b.price)) AS harga_22_apr,
       ROUND(100 * (AVG(b.price) / AVG(a.price) - 1)) AS naik_persen
FROM fact_price AS a
JOIN fact_price AS b USING (commodity_id, province_id)
JOIN dim_commodity AS c USING (commodity_id)
WHERE c.name = 'Bawang Merah Ukuran Sedang' AND a.date = '2024-04-05' AND b.date = '2024-04-22';
```

### C. Pola musiman

Sejak 2018, Desember mencatat kejadian lonjakan terbanyak (921) dan Agustus paling sedikit (363). Dihitung per 1.000 laporan, Desember 12,7 dan Agustus 4,9, atau 2,6 kali lipat.

```sql
SELECT MONTH(v.date) AS bulan, SUM(v.is_event_start) AS kejadian,
       ROUND(1000 * SUM(v.is_event_start) / COUNT(*), 1) AS per_1000_laporan
FROM v_price_detail AS v
JOIN dim_commodity AS c USING (commodity_id)
WHERE c.is_featured = 1 AND v.date >= '2018-01-01'
GROUP BY bulan
ORDER BY kejadian DESC;
```

**Catatan:** pola ini tidak seragam tiap tahun. Desember hanya menjadi bulan puncak pada 2022; pada tahun lain puncaknya bergeser antara Februari, Maret, April, Mei, Juni, Oktober, dan November.

```sql
SELECT tahun, bulan, kejadian
FROM (
  SELECT YEAR(v.date) AS tahun, MONTH(v.date) AS bulan, SUM(v.is_event_start) AS kejadian,
         ROW_NUMBER() OVER (PARTITION BY YEAR(v.date) ORDER BY SUM(v.is_event_start) DESC) AS urutan
  FROM v_price_detail AS v
  JOIN dim_commodity AS c USING (commodity_id)
  WHERE c.is_featured = 1 AND v.date >= '2018-01-01'
  GROUP BY tahun, bulan
) AS per_bulan
WHERE urutan = 1
ORDER BY tahun;
```

### D. Penurunan palsu, 24 Desember 2026

Rata-rata biasa cabai rawit merah turun 15% dalam sehari, dari Rp106.642 ke Rp90.188. Padahal provinsi yang melapor berkurang dari 32 menjadi 8. Di 8 provinsi itu, harganya justru naik 1,1%.

```sql
SELECT ROUND(h23.rata) AS rata_23_des, h23.provinsi AS melapor_23,
       ROUND(h24.rata) AS rata_24_des, h24.provinsi AS melapor_24,
       ROUND(100 * (h24.rata / h23.rata - 1), 1) AS perubahan_biasa,
       ROUND(100 * n.change_pct, 1) AS perubahan_provinsi_sama
FROM dim_commodity AS c
JOIN (SELECT commodity_id, AVG(price) AS rata, COUNT(*) AS provinsi FROM fact_price
      WHERE date = '2026-12-23' GROUP BY commodity_id) AS h23 USING (commodity_id)
JOIN (SELECT commodity_id, AVG(price) AS rata, COUNT(*) AS provinsi FROM fact_price
      WHERE date = '2026-12-24' GROUP BY commodity_id) AS h24 USING (commodity_id)
JOIN v_national_change AS n
  ON n.commodity_id = c.commodity_id AND n.date = '2026-12-24' AND n.period = '1 hari'
WHERE c.name = 'Cabai Rawit Merah';
```

### Mengapa bukan batas tetap 10%

Pada 2025, aturan adaptif menangkap 6 kejadian lonjakan Beras Medium I. Satu kejadian bisa berlangsung beberapa hari, jadi jumlah harinya di tabel lebih banyak (14).

```sql
SELECT SUM(v.is_event_start) AS kejadian
FROM v_price_detail AS v
JOIN dim_commodity AS c USING (commodity_id)
WHERE c.name = 'Beras Kualitas Medium I' AND v.date BETWEEN '2025-01-01' AND '2025-12-31';
```

Jumlah hari-provinsi pada 2025 yang naik minimal 10%, dibanding yang ditandai aturan adaptif:

| Komoditas | Naik ≥10% | Aturan adaptif |
|---|---|---|
| Beras Medium I | 0 | 14 |
| Telur ayam | 28 | 131 |
| Bawang merah | 776 | 803 |
| Cabai rawit merah | 1.705 | 615 |

```sql
SELECT c.name AS komoditas, SUM(s.change_pct >= 0.10) AS naik_10_persen,
       SUM(s.status = 'lonjakan') AS aturan_adaptif
FROM fact_spike AS s
JOIN dim_commodity AS c USING (commodity_id)
WHERE s.date BETWEEN '2025-01-01' AND '2025-12-31'
  AND c.name IN ('Beras Kualitas Medium I', 'Telur Ayam Ras Segar', 'Bawang Merah Ukuran Sedang', 'Cabai Rawit Merah')
GROUP BY c.name
ORDER BY naik_10_persen;
```
