-- Perubahan nasional hanya membandingkan provinsi yang melapor di kedua tanggal.
-- Tanpa ini, rata-rata nasional tampak anjlok saat banyak provinsi libur melapor.
-- Harga yang kemungkinan salah catat (suspect_price) tidak ikut dihitung.
-- is_low = 1 bila yang bisa dibandingkan kurang dari separuh provinsi.
CREATE OR REPLACE VIEW v_national_change AS
SELECT now_price.date,
       now_price.commodity_id,
       span.period,
       COUNT(*) AS provinces,
       AVG(old_price.price) AS price_before,
       AVG(now_price.price) AS price_after,
       AVG(now_price.price) / CAST(AVG(old_price.price) AS DOUBLE) - 1 AS change_pct,
       COUNT(*) < MAX(known.expected) / 2 AS is_low
FROM fact_price AS now_price
JOIN (
  SELECT commodity_id, COUNT(DISTINCT province_id) AS expected
  FROM fact_price
  GROUP BY commodity_id
) AS known ON known.commodity_id = now_price.commodity_id
JOIN (SELECT '1 hari' AS period UNION ALL SELECT '7 hari') AS span
JOIN fact_price AS old_price
  ON old_price.commodity_id = now_price.commodity_id
 AND old_price.province_id = now_price.province_id
 AND old_price.date = now_price.date - INTERVAL
       (CASE WHEN span.period = '7 hari' THEN 7 WHEN WEEKDAY(now_price.date) = 0 THEN 3 ELSE 1 END) DAY
LEFT JOIN suspect_price AS now_wrong
  ON now_wrong.commodity_id = now_price.commodity_id
 AND now_wrong.province_id = now_price.province_id
 AND now_wrong.date = now_price.date
LEFT JOIN suspect_price AS old_wrong
  ON old_wrong.commodity_id = old_price.commodity_id
 AND old_wrong.province_id = old_price.province_id
 AND old_wrong.date = old_price.date
WHERE now_wrong.date IS NULL AND old_wrong.date IS NULL
GROUP BY now_price.date, now_price.commodity_id, span.period;

-- Berapa provinsi yang melapor, dibanding yang pernah melapor untuk komoditas itu.
CREATE OR REPLACE VIEW v_data_quality AS
SELECT daily.date,
       daily.commodity_id,
       daily.reporting,
       known.expected,
       daily.reporting < known.expected / 2 AS is_low
FROM (
  SELECT date, commodity_id, COUNT(*) AS reporting
  FROM fact_price
  GROUP BY date, commodity_id
) AS daily
JOIN (
  SELECT commodity_id, COUNT(DISTINCT province_id) AS expected
  FROM fact_price
  GROUP BY commodity_id
) AS known USING (commodity_id);

-- Satu baris per harga, lengkap dengan status lonjakannya. Dipakai oleh Power BI.
-- is_event_start = 1 hanya pada hari pertama tiap kejadian, agar kejadian terhitung sekali.
-- is_suspect = 1 bila harganya sendiri kemungkinan salah catat, agar bisa dikeluarkan dari rata-rata.
CREATE OR REPLACE VIEW v_price_detail AS
SELECT p.date,
       p.commodity_id,
       p.province_id,
       p.price,
       s.change_pct,
       COALESCE(s.status, 'belum_bisa_dinilai') AS status,
       first_day.date IS NOT NULL AS is_event_start,
       wrong.date IS NOT NULL AS is_suspect
FROM fact_price AS p
LEFT JOIN suspect_price AS wrong USING (commodity_id, province_id, date)
LEFT JOIN fact_spike AS s USING (commodity_id, province_id, date)
LEFT JOIN (
  SELECT commodity_id, province_id, MIN(date) AS date
  FROM fact_spike
  WHERE event_no IS NOT NULL
  GROUP BY commodity_id, province_id, event_no
) AS first_day USING (commodity_id, province_id, date);
