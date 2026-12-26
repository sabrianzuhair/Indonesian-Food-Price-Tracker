"""Proses historis (sekali jalan) dan harian: ambil, periksa, simpan."""
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from datetime import date, timedelta
from pathlib import Path
from typing import Callable, Iterator

from pangan import analysis, db
from pangan.config import ROOT
from pangan.pihps import FormatError, PriceRow, fetch_grid, parse_grid

RAW_DIR = ROOT / "data" / "raw"
MAX_WORKERS = 2
PAUSE_SECONDS = 0.5
REVISION_WINDOW = timedelta(days=14)  # harga selama ini masih mungkin direvisi BI

Fetch = Callable[[int, date, date], str]
Job = tuple[int, date, date]


class AlreadyRunning(Exception):
    pass


class NeedsBackfill(Exception):
    pass


def quarters(start: date, end: date) -> list[tuple[date, date]]:
    """Memecah rentang tanggal per triwulan kalender."""
    spans = []
    while start <= end:
        first_month_after = (start.month - 1) // 3 * 3 + 4
        if first_month_after > 12:
            next_quarter = date(start.year + 1, 1, 1)
        else:
            next_quarter = date(start.year, first_month_after, 1)
        spans.append((start, min(end, next_quarter - timedelta(days=1))))
        start = next_quarter
    return spans


def daily_start(latest: date, today: date) -> date:
    return min(latest, today - REVISION_WINDOW)


def lock_name(conn) -> str:
    return f"pangan_etl_{conn.database}"


def run_daily(conn, today: date, fetch: Fetch = fetch_grid) -> int:
    """Menarik ulang harga terbaru. Semua komoditas tersimpan, atau tidak sama sekali."""
    with _recorded_run(conn, "daily") as run:
        latest = db.latest_dates(conn)
        if not latest:
            raise NeedsBackfill("Belum ada data. Jalankan dulu: python -m pangan backfill")
        jobs = [
            (commodity_id, *span)
            for commodity_id in db.commodity_ids(conn)
            for span in quarters(daily_start(latest.get(commodity_id, today), today), today)
        ]
        conn.rollback()  # lepaskan snapshot baca sebelum menunggu jaringan
        with closing(_load_in_order(jobs, lambda *job: _download(fetch, job)[1])) as results:
            answers = list(results)  # seluruh jawaban harus terbaca sebelum ada yang disimpan
        for (commodity_id, _, _), rows in answers:
            run.save(commodity_id, rows)
        analysis.refresh_spikes(conn, sorted(run.changed))
    return run.saved


def run_backfill(
    conn,
    start: date,
    end: date,
    fetch: Fetch = fetch_grid,
    raw_dir: Path = RAW_DIR,
    today: date | None = None,
) -> int:
    """Menarik data historis per triwulan. Jika terputus, jalankan lagi untuk melanjutkan."""
    final_before = (today or date.today()) - REVISION_WINDOW

    def load(*job: Job) -> list[PriceRow]:
        return _load_with_cache(fetch, job, raw_dir, is_final=job[2] < final_before)

    with _recorded_run(conn, "backfill") as run:
        jobs = [(c, *span) for c in db.commodity_ids(conn) for span in quarters(start, end)]
        with closing(_load_in_order(jobs, load)) as results:
            for done, ((commodity_id, _, _), rows) in enumerate(results, start=1):
                run.save(commodity_id, rows)
                run.commit()
                if done % 40 == 0 or done == len(jobs):
                    print(f"{done}/{len(jobs)} bagian", flush=True)
        print("Menghitung lonjakan...", flush=True)
        analysis.refresh_spikes(conn, sorted(run.changed))
    return run.saved


class _Run:
    def __init__(self, conn):
        self._conn = conn
        self.saved = 0
        self.committed = 0
        self.changed: set[int] = set()  # komoditas yang menerima harga
        self.unknown_provinces: set[str] = set()

    def save(self, commodity_id: int, rows: list[PriceRow]) -> None:
        result = db.save_prices(self._conn, commodity_id, rows)
        self.saved += result.saved
        if result.saved:
            self.changed.add(commodity_id)
        self.unknown_provinces |= result.unknown_provinces

    def commit(self) -> None:
        self._conn.commit()
        self.committed = self.saved


@contextmanager
def _recorded_run(conn, mode: str) -> Iterator[_Run]:
    """Mengunci proses, lalu mencatat hasilnya di etl_run, termasuk saat gagal."""
    cursor = conn.cursor()
    cursor.execute("SELECT GET_LOCK(%s, 0)", (lock_name(conn),))
    if cursor.fetchone()[0] != 1:
        raise AlreadyRunning("Proses lain sedang berjalan. Tunggu sampai selesai, lalu coba lagi.")
    try:
        run_id = db.start_run(conn, mode)
        run = _Run(conn)
        try:
            yield run
            run.commit()
        except BaseException as error:
            conn.rollback()
            db.finish_run(conn, run_id, "gagal", run.committed, f"{type(error).__name__}: {error}")
            raise
        if run.unknown_provinces:
            names = ", ".join(sorted(run.unknown_provinces))
            db.finish_run(conn, run_id, "peringatan", run.saved, f"Provinsi tidak dikenal: {names}")
        else:
            db.finish_run(conn, run_id, "sukses", run.saved)
    finally:
        cursor.execute("SELECT RELEASE_LOCK(%s)", (lock_name(conn),))
        cursor.fetchall()
        cursor.close()


def _load_in_order(jobs: list[Job], load: Callable) -> Iterator[tuple[Job, list[PriceRow]]]:
    """Mengerjakan maksimal dua permintaan sekaligus; hasilnya tetap berurutan."""
    pool = ThreadPoolExecutor(MAX_WORKERS)
    try:
        pending = deque((job, pool.submit(load, *job)) for job in jobs)
        while pending:
            job, future = pending.popleft()
            yield job, future.result()
    finally:
        pool.shutdown(cancel_futures=True)


def _download(fetch: Fetch, job: Job) -> tuple[str, list[PriceRow]]:
    text = fetch(*job)
    time.sleep(PAUSE_SECONDS)
    return text, parse_grid(text)


def _load_with_cache(fetch: Fetch, job: Job, raw_dir: Path, is_final: bool) -> list[PriceRow]:
    commodity_id, start, end = job
    path = raw_dir / str(commodity_id) / f"{start}_{end}.json"
    if is_final and path.exists():
        try:
            return parse_grid(path.read_text(encoding="utf-8"))
        except FormatError:
            pass  # file rusak, ambil ulang
    text, rows = _download(fetch, job)
    if not is_final:
        return rows  # masih bisa direvisi BI, jadi jangan disimpan sebagai jawaban final
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(text, encoding="utf-8")
    temporary.replace(path)
    return rows
