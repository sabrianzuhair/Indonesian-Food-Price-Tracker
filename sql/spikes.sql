-- Menandai lonjakan harga untuk satu komoditas, dihitung per provinsi.
--
-- Perubahan seminggu : harga dibanding 5 laporan sebelumnya, jarak maksimal 10 hari.
-- Gejolak normal     : rata-rata + 2 simpangan baku dari 60 perubahan sebelumnya.
--                      Lima perubahan terakhir dilewati agar lonjakan tidak
--                      menaikkan batasnya sendiri.
-- Lonjakan           : naik minimal 5% DAN melewati gejolak normal.
-- Satu kejadian      : lonjakan yang berjarak maksimal 10 hari.
-- Perlu dicek        : harga minimal 2 kali atau maksimal separuh dari laporan sebelum DAN
--                      sesudahnya, ciri salah catat. Untuk laporan terbaru, yang belum
--                      punya laporan sesudahnya, cukup dibanding laporan sebelumnya.
--                      Harga seperti ini tidak ikut membentuk gejolak normal.

DELETE FROM fact_spike WHERE commodity_id = %(commodity_id)s;

INSERT INTO fact_spike (date, province_id, commodity_id, change_pct, normal_limit, status, event_no)
WITH neighbours AS (
  SELECT date, province_id, commodity_id, price,
         price / CAST(LAG(price) OVER w AS DOUBLE) AS vs_previous,
         price / CAST(LEAD(price) OVER w AS DOUBLE) AS vs_next
  FROM fact_price
  WHERE commodity_id = %(commodity_id)s
  WINDOW w AS (PARTITION BY province_id ORDER BY date)
), checked AS (
  SELECT n.*,
         COALESCE(
           LEAST(COALESCE(vs_previous, vs_next), COALESCE(vs_next, vs_previous)) >= 2
           OR GREATEST(COALESCE(vs_previous, vs_next), COALESCE(vs_next, vs_previous)) <= 0.5,
           0
         ) AS is_suspect
  FROM neighbours n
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
