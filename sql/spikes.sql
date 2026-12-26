-- Menandai lonjakan harga untuk satu komoditas, dihitung per provinsi.
--
-- Perubahan seminggu : harga dibanding 5 laporan sebelumnya, jarak maksimal 10 hari.
-- Gejolak normal     : rata-rata + 2 simpangan baku dari 60 perubahan sebelumnya.
--                      Lima perubahan terakhir dilewati agar lonjakan tidak
--                      menaikkan batasnya sendiri.
-- Lonjakan           : naik minimal 5% DAN melewati gejolak normal.
-- Satu kejadian      : lonjakan yang berjarak maksimal 10 hari.
-- Perlu dicek        : harga yang kemungkinan salah catat, yaitu minimal 2 kali atau maksimal
--                      separuh dari laporan sebelum DAN sesudahnya, selama satu atau dua laporan.
--                      Lonjakan yang bertahan tiga laporan dianggap nyata. Laporan pertama dan
--                      terakhir tiap provinsi hanya punya satu tetangga, jadi cukup dibanding itu.
--                      Harga seperti ini tidak ikut membentuk gejolak normal.

DELETE FROM suspect_price WHERE commodity_id = %(commodity_id)s;

INSERT INTO suspect_price (commodity_id, province_id, date)
WITH neighbours AS (
  SELECT commodity_id, province_id, date,
         CAST(price AS DOUBLE) AS price,
         LAG(price, 2) OVER w AS before_2,
         LAG(price) OVER w AS before_1,
         LEAD(price) OVER w AS after_1,
         LEAD(price, 2) OVER w AS after_2
  FROM fact_price
  WHERE commodity_id = %(commodity_id)s
  WINDOW w AS (PARTITION BY province_id ORDER BY date)
)
SELECT commodity_id, province_id, date
FROM neighbours
WHERE -- salah pada satu laporan
      price >= 2 * GREATEST(COALESCE(before_1, after_1), COALESCE(after_1, before_1))
   OR price <= 0.5 * LEAST(COALESCE(before_1, after_1), COALESCE(after_1, before_1))
      -- salah pada laporan ini dan laporan berikutnya
   OR LEAST(price, after_1) >= 2 * GREATEST(before_1, after_2)
   OR GREATEST(price, after_1) <= 0.5 * LEAST(before_1, after_2)
      -- salah pada laporan ini dan laporan sebelumnya
   OR LEAST(before_1, price) >= 2 * GREATEST(before_2, after_1)
   OR GREATEST(before_1, price) <= 0.5 * LEAST(before_2, after_1);

DELETE FROM fact_spike WHERE commodity_id = %(commodity_id)s;

INSERT INTO fact_spike (date, province_id, commodity_id, change_pct, normal_limit, status, event_no)
WITH checked AS (
  SELECT p.date, p.province_id, p.commodity_id, p.price, x.date IS NOT NULL AS is_suspect
  FROM fact_price p
  LEFT JOIN suspect_price x USING (commodity_id, province_id, date)
  WHERE p.commodity_id = %(commodity_id)s
), lagged AS (
  SELECT date, province_id, commodity_id, price, is_suspect,
         LAG(is_suspect, 5) OVER w AS suspect_before,
         LAG(price, 5) OVER w AS price_before,
         LAG(date, 5) OVER w AS date_before
  FROM checked
  WINDOW w AS (PARTITION BY province_id ORDER BY date)
), changes AS (
  SELECT date, province_id, commodity_id,
         is_suspect OR suspect_before AS is_suspect,
         price / CAST(price_before AS DOUBLE) - 1 AS chg
  FROM lagged
  WHERE price_before IS NOT NULL AND DATEDIFF(date, date_before) <= 10
), scored AS (
  SELECT c.*,
         COUNT(IF(is_suspect, NULL, chg)) OVER b AS n,
         AVG(IF(is_suspect, NULL, chg)) OVER b
           + 2 * STDDEV_POP(IF(is_suspect, NULL, chg)) OVER b AS normal_limit
  FROM changes c
  WINDOW b AS (PARTITION BY province_id ORDER BY date ROWS BETWEEN 65 PRECEDING AND 6 PRECEDING)
), flagged AS (
  SELECT s.*,
         CASE
           WHEN is_suspect THEN 'perlu_dicek'
           WHEN n < 40 THEN 'belum_bisa_dinilai'
           WHEN chg >= 0.05 AND chg >= normal_limit THEN 'lonjakan'
           ELSE 'normal'
         END AS status
  FROM scored s
), gaps AS (
  SELECT date, province_id,
         LAG(date) OVER (PARTITION BY province_id ORDER BY date) AS prev
  FROM flagged
  WHERE status = 'lonjakan'
), events AS (
  SELECT date, province_id,
         SUM(IF(DATEDIFF(date, prev) <= 10, 0, 1)) OVER (PARTITION BY province_id ORDER BY date) AS event_no
  FROM gaps
)
SELECT f.date, f.province_id, f.commodity_id, f.chg, f.normal_limit, f.status, e.event_no
FROM flagged f
LEFT JOIN events e USING (date, province_id);
