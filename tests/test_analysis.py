from datetime import date, timedelta
from pathlib import Path

import pytest

from helpers import count, scalar
from pangan import analysis, db
from pangan.pihps import PriceRow, parse_grid

FIXTURE = Path(__file__).parent / "fixtures" / "rawit_2026-12-14_2026-12-25.json"
CHILI = 16
FLAT = [10_000] * 80


def weekdays(n, start=date(2026, 1, 5)):  # 5 Januari 2026 adalah Senin
    days, day = [], start
    while len(days) < n:
        if day.weekday() < 5:
            days.append(day)
        day += timedelta(days=1)
    return days


def load(conn, prices, days=None):
    days = days or weekdays(len(prices))
    db.save_prices(conn, CHILI, [PriceRow(d, "Bali", p) for d, p in zip(days, prices)])
    analysis.refresh_spikes(conn, [CHILI])
    return days


def on(conn, day):
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM fact_spike WHERE date = %s", (day,))
    return cursor.fetchone()


def spikes(conn):
    cursor = conn.cursor()
    cursor.execute("SELECT date, event_no FROM fact_spike WHERE status = 'lonjakan' ORDER BY date")
    return cursor.fetchall()


def test_four_percent_is_normal(conn):
    days = load(conn, FLAT + [10_400])
    assert on(conn, days[-1])["status"] == "normal"


def test_five_percent_above_calm_history_is_spike(conn):
    days = load(conn, FLAT + [10_500])
    row = on(conn, days[-1])
    assert row["status"] == "lonjakan"
    assert row["change_pct"] == pytest.approx(0.05)
    assert row["event_no"] == 1


def test_usual_swings_are_not_spikes(conn):
    swings = ([10_000] * 5 + [12_000] * 5) * 8
    days = load(conn, swings)
    assert [d for d, _ in spikes(conn) if d in days[-10:]] == []


def test_short_history_cannot_be_judged(conn):
    days = load(conn, [10_000] * 30 + [12_000])
    assert on(conn, days[-1])["status"] == "belum_bisa_dinilai"


def test_extra_zero_is_flagged_for_checking(conn):
    days = load(conn, FLAT + [100_000])
    row = on(conn, days[-1])
    assert (row["status"], row["event_no"]) == ("perlu_dicek", None)


def test_doubling_that_lasts_is_a_real_spike(conn):
    days = load(conn, FLAT + [20_000, 20_000])
    assert on(conn, days[-2])["status"] == "lonjakan"


@pytest.mark.parametrize("wrong", [71_500, 2_000])
def test_typo_repeated_in_the_next_report_is_flagged(conn, wrong):
    """Minyak goreng curah Papua Barat, Februari 2020: 13.000, lalu 71.500 dua kali, lalu 13.000."""
    days = load(conn, FLAT + [wrong, wrong] + [10_000] * 6)
    assert [on(conn, day)["status"] for day in days[80:82]] == ["perlu_dicek"] * 2
    assert spikes(conn) == []


def test_doubling_for_three_reports_is_a_real_spike(conn):
    days = load(conn, FLAT + [20_000] * 3 + [10_000] * 6)
    assert [on(conn, day)["status"] for day in days[80:83]] == ["lonjakan"] * 3


def test_steep_climb_over_several_days_is_a_real_spike(conn):
    """Cabai rawit hijau Sumatera Utara, akhir November 2025: tiga kali lipat dalam seminggu."""
    days = load(conn, FLAT + [13_000, 17_000, 23_000, 31_000, 33_000])
    row = on(conn, days[-1])
    assert row["change_pct"] == pytest.approx(2.3)
    assert row["status"] == "lonjakan"


def test_recovery_from_a_low_typo_is_not_a_spike(conn):
    days = load(conn, FLAT + [1_000] + [10_000] * 6)
    assert on(conn, days[80])["status"] == "perlu_dicek"
    assert on(conn, days[85])["status"] == "perlu_dicek"  # dibandingkan dengan harga yang salah
    assert spikes(conn) == []


def test_typo_does_not_hide_later_spikes(conn):
    days = load(conn, FLAT + [100_000] + [10_000] * 20 + [10_500])
    assert on(conn, days[-1])["status"] == "lonjakan"


def test_price_after_long_gap_is_not_compared(conn):
    before = weekdays(80)
    after = before[-1] + timedelta(days=21)
    load(conn, FLAT + [12_000], before + [after])
    assert on(conn, after) is None


@pytest.mark.parametrize("second_rise, events", [(90, {1}), (91, {1, 2})])
def test_spikes_within_ten_days_are_one_event(conn, second_rise, events):
    prices = FLAT + [10_500] * (second_rise - 80) + [13_650]
    days = load(conn, prices)
    assert (days[second_rise] - days[84]).days == second_rise - 80  # hari ke-84 lonjakan terakhir
    assert {event for _, event in spikes(conn)} == events


def test_revised_price_removes_spike(conn):
    days = load(conn, FLAT + [12_000])
    assert len(spikes(conn)) == 1
    db.save_prices(conn, CHILI, [PriceRow(days[-1], "Bali", 10_000)])
    analysis.refresh_spikes(conn, [CHILI])
    assert spikes(conn) == []


def test_refresh_leaves_other_commodities_alone(conn):
    load(conn, FLAT)
    before = count(conn, "fact_spike")
    analysis.refresh_spikes(conn, [3])
    assert count(conn, "fact_spike") == before > 0


@pytest.fixture
def december(conn):
    db.save_prices(conn, CHILI, parse_grid(FIXTURE.read_text(encoding="utf-8")))
    return conn


def national(conn, day, period):
    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        "SELECT * FROM v_national_change WHERE commodity_id = 16 AND date = %s AND period = %s",
        (day, period),
    )
    return cursor.fetchone()


def test_christmas_eve_is_a_small_rise_not_a_crash(december):
    row = national(december, date(2026, 12, 24), "1 hari")
    assert row["provinces"] == 8
    assert row["change_pct"] == pytest.approx(0.011, abs=0.0005)


def test_weekly_national_change(december):
    row = national(december, date(2026, 12, 24), "7 hari")
    assert row["change_pct"] == pytest.approx(-0.026, abs=0.0005)


def test_monday_is_compared_with_friday(december):
    row = national(december, date(2026, 12, 21), "1 hari")
    assert row["provinces"] == 32
    assert row["change_pct"] == pytest.approx(-0.021, abs=0.0005)


def test_national_change_warns_when_few_provinces_can_be_compared(december):
    """31 Desember lengkap, tetapi 24 Desember hanya 8 provinsi, jadi pembandingnya sedikit."""
    full_day = parse_grid(FIXTURE.read_text(encoding="utf-8"))
    rows = [PriceRow(date(2026, 12, 31), r.province, r.price) for r in full_day if r.date == date(2026, 12, 23)]
    db.save_prices(december, CHILI, rows)
    late = national(december, date(2026, 12, 31), "7 hari")
    assert (late["provinces"], late["is_low"]) == (8, 1)
    assert national(december, date(2026, 12, 21), "7 hari")["is_low"] == 0


def load_two_provinces(conn, papua):
    """Bali tetap 10.000; Papua Barat mengikuti harga yang diberikan."""
    days = weekdays(len(papua))
    rows = [PriceRow(d, "Bali", 10_000) for d in days]
    rows += [PriceRow(d, "Papua Barat", p) for d, p in zip(days, papua)]
    db.save_prices(conn, CHILI, rows)
    analysis.refresh_spikes(conn, [CHILI])
    return days


def test_typo_does_not_move_the_national_change(conn):
    days = load_two_provinces(conn, FLAT + [100_000] + [10_000] * 6)
    typo_day = national(conn, days[80], "7 hari")
    assert (typo_day["provinces"], typo_day["change_pct"]) == (1, pytest.approx(0))
    week_later = national(conn, days[85], "7 hari")  # pembandingnya harga yang salah
    assert (week_later["provinces"], week_later["change_pct"]) == (1, pytest.approx(0))
    assert national(conn, days[86], "7 hari")["provinces"] == 2


def test_real_spike_still_moves_the_national_change(conn):
    days = load_two_provinces(conn, FLAT + [12_000])
    assert national(conn, days[80], "7 hari")["change_pct"] == pytest.approx(0.1)


@pytest.mark.parametrize("day, expected", [(23, (32, 32, 0)), (24, (8, 32, 1))])
def test_data_quality_warns_when_few_provinces_report(december, day, expected):
    cursor = december.cursor()
    cursor.execute(
        "SELECT reporting, expected, is_low FROM v_data_quality WHERE commodity_id = 16 AND date = %s",
        (date(2026, 12, day),),
    )
    assert cursor.fetchone() == expected


def details(conn):
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM v_price_detail ORDER BY date")
    return cursor.fetchall()


def test_price_detail_keeps_every_price(conn):
    load(conn, FLAT)
    rows = details(conn)
    assert len(rows) == 80
    assert (rows[0]["price"], rows[0]["change_pct"], rows[0]["status"]) == (10_000, None, "belum_bisa_dinilai")


def test_price_detail_counts_each_event_once(conn):
    days = load(conn, FLAT + [10_500] * 11 + [13_650])
    starts = [row["date"] for row in details(conn) if row["is_event_start"]]
    assert starts == [days[80], days[91]]


def test_price_detail_marks_only_the_wrong_price(conn):
    days = load(conn, FLAT + [100_000] + [10_000] * 6)
    assert [row["date"] for row in details(conn) if row["is_suspect"]] == [days[80]]


def test_corrected_typo_is_no_longer_suspect(conn):
    days = load(conn, FLAT + [100_000] + [10_000] * 6)
    db.save_prices(conn, CHILI, [PriceRow(days[80], "Bali", 10_000)])
    analysis.refresh_spikes(conn, [CHILI])
    assert [row for row in details(conn) if row["is_suspect"]] == []
