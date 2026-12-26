CREATE TABLE IF NOT EXISTS dim_province (
  province_id INT NOT NULL PRIMARY KEY,
  name        VARCHAR(60) NOT NULL UNIQUE,
  region      VARCHAR(40) NOT NULL
);

CREATE TABLE IF NOT EXISTS dim_commodity (
  commodity_id INT NOT NULL PRIMARY KEY,
  name         VARCHAR(60) NOT NULL UNIQUE,
  category     VARCHAR(40) NOT NULL,
  unit         VARCHAR(10) NOT NULL,
  is_featured  TINYINT(1) NOT NULL
);

CREATE TABLE IF NOT EXISTS dim_date (
  date       DATE NOT NULL PRIMARY KEY,
  year       SMALLINT NOT NULL,
  month      TINYINT NOT NULL,
  month_name VARCHAR(10) NOT NULL,
  weekday    VARCHAR(10) NOT NULL
);

CREATE TABLE IF NOT EXISTS fact_price (
  commodity_id INT NOT NULL,
  province_id  INT NOT NULL,
  date         DATE NOT NULL,
  price        INT UNSIGNED NOT NULL,
  updated_at   TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (commodity_id, province_id, date),
  KEY idx_price_date (date),
  FOREIGN KEY (commodity_id) REFERENCES dim_commodity (commodity_id),
  FOREIGN KEY (province_id) REFERENCES dim_province (province_id)
);

CREATE TABLE IF NOT EXISTS fact_spike (
  commodity_id INT NOT NULL,
  province_id  INT NOT NULL,
  date         DATE NOT NULL,
  change_pct   DOUBLE NOT NULL,
  normal_limit DOUBLE NULL,
  status       VARCHAR(20) NOT NULL,
  event_no     INT NULL,
  PRIMARY KEY (commodity_id, province_id, date),
  KEY idx_spike_date (date),
  FOREIGN KEY (commodity_id) REFERENCES dim_commodity (commodity_id),
  FOREIGN KEY (province_id) REFERENCES dim_province (province_id)
);

-- Harga yang kemungkinan salah catat. Harga aslinya tetap ada di fact_price.
CREATE TABLE IF NOT EXISTS suspect_price (
  commodity_id INT NOT NULL,
  province_id  INT NOT NULL,
  date         DATE NOT NULL,
  PRIMARY KEY (commodity_id, province_id, date),
  FOREIGN KEY (commodity_id) REFERENCES dim_commodity (commodity_id),
  FOREIGN KEY (province_id) REFERENCES dim_province (province_id)
);

CREATE TABLE IF NOT EXISTS etl_run (
  run_id      INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  mode        VARCHAR(10) NOT NULL,
  started_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  finished_at DATETIME NULL,
  status      VARCHAR(12) NOT NULL DEFAULT 'berjalan',
  rows_saved  INT NOT NULL DEFAULT 0,
  message     TEXT NULL
);

SET SESSION cte_max_recursion_depth = 10000;

INSERT IGNORE INTO dim_date (date, year, month, month_name, weekday)
WITH RECURSIVE days AS (
  SELECT DATE('2017-01-01') AS d
  UNION ALL
  SELECT d + INTERVAL 1 DAY FROM days WHERE d < '2030-12-31'
)
SELECT d, YEAR(d), MONTH(d),
       ELT(MONTH(d), 'Januari', 'Februari', 'Maret', 'April', 'Mei', 'Juni', 'Juli',
           'Agustus', 'September', 'Oktober', 'November', 'Desember'),
       ELT(WEEKDAY(d) + 1, 'Senin', 'Selasa', 'Rabu', 'Kamis', 'Jumat', 'Sabtu', 'Minggu')
FROM days;
