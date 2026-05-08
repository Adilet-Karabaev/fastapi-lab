from datetime import datetime, timedelta

from background_jobs import calculate_days_in_inventory


def test_calculate_days_in_inventory_returns_zero_for_missing_date():
    assert calculate_days_in_inventory(None) == 0


def test_calculate_days_in_inventory_counts_elapsed_days():
    received_at = datetime.utcnow() - timedelta(days=35, hours=1)
    assert calculate_days_in_inventory(received_at) >= 35
