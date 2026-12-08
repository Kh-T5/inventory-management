"""
Tests for the filtered report endpoints (quarterly and monthly trends).

Expected values are computed directly from the mock order data so the tests
check the aggregation against the source, not against hardcoded numbers.
"""
import sys
from pathlib import Path

import pytest

server_path = Path(__file__).parent.parent.parent / "server"
sys.path.insert(0, str(server_path))

from main import orders  # noqa: E402


def orders_in_2025(predicate=lambda o: True):
    """Orders dated in 2025 that also match the given predicate."""
    return [
        o for o in orders
        if "2025-" in o.get("order_date", "") and predicate(o)
    ]


class TestQuarterlyReportFilters:
    """Filter support for GET /api/reports/quarterly."""

    def test_unfiltered_total_orders_match_data(self, client):
        response = client.get("/api/reports/quarterly")
        assert response.status_code == 200

        total = sum(row["total_orders"] for row in response.json())
        assert total == len(orders_in_2025())

    def test_warehouse_filter(self, client):
        response = client.get("/api/reports/quarterly", params={"warehouse": "Tokyo"})
        assert response.status_code == 200

        total = sum(row["total_orders"] for row in response.json())
        expected = len(orders_in_2025(lambda o: o.get("warehouse") == "Tokyo"))
        assert expected > 0
        assert total == expected

    def test_status_filter_is_case_insensitive(self, client):
        response = client.get("/api/reports/quarterly", params={"status": "delivered"})
        assert response.status_code == 200

        total = sum(row["total_orders"] for row in response.json())
        expected = len(orders_in_2025(lambda o: o.get("status", "").lower() == "delivered"))
        assert total == expected

    def test_category_filter_is_case_insensitive(self, client):
        response = client.get("/api/reports/quarterly", params={"category": "sensors"})
        assert response.status_code == 200

        total = sum(row["total_orders"] for row in response.json())
        expected = len(orders_in_2025(lambda o: o.get("category", "").lower() == "sensors"))
        assert total == expected

    def test_month_filter_returns_only_its_quarter(self, client):
        response = client.get("/api/reports/quarterly", params={"month": "2025-02"})
        assert response.status_code == 200

        rows = response.json()
        assert [row["quarter"] for row in rows] == ["Q1-2025"]
        assert rows[0]["total_orders"] == len(orders_in_2025(lambda o: "2025-02" in o["order_date"]))

    def test_quarter_filter_returns_only_that_quarter(self, client):
        response = client.get("/api/reports/quarterly", params={"month": "Q3-2025"})
        assert response.status_code == 200

        rows = response.json()
        assert all(row["quarter"] == "Q3-2025" for row in rows)

    def test_combined_filters(self, client):
        response = client.get(
            "/api/reports/quarterly",
            params={"warehouse": "Tokyo", "status": "Delivered", "month": "Q1-2025"},
        )
        assert response.status_code == 200

        total = sum(row["total_orders"] for row in response.json())
        expected = len(orders_in_2025(
            lambda o: o.get("warehouse") == "Tokyo"
            and o.get("status", "").lower() == "delivered"
            and any(m in o["order_date"] for m in ("2025-01", "2025-02", "2025-03"))
        ))
        assert total == expected

    def test_all_values_are_treated_as_no_filter(self, client):
        unfiltered = client.get("/api/reports/quarterly").json()
        filtered = client.get(
            "/api/reports/quarterly",
            params={"warehouse": "all", "category": "all", "status": "all", "month": "all"},
        ).json()
        assert filtered == unfiltered

    def test_unknown_warehouse_returns_empty_list(self, client):
        response = client.get("/api/reports/quarterly", params={"warehouse": "Nowhere"})
        assert response.status_code == 200
        assert response.json() == []

    def test_rates_stay_within_bounds_when_filtered(self, client):
        response = client.get("/api/reports/quarterly", params={"warehouse": "Tokyo"})
        for row in response.json():
            assert 0 <= row["fulfillment_rate"] <= 100
            assert row["avg_order_value"] >= 0


class TestMonthlyTrendFilters:
    """Filter support for GET /api/reports/monthly-trends."""

    def test_unfiltered_order_count_matches_data(self, client):
        response = client.get("/api/reports/monthly-trends")
        assert response.status_code == 200

        total = sum(row["order_count"] for row in response.json())
        assert total == len([o for o in orders if o.get("order_date")])

    def test_months_are_sorted(self, client):
        response = client.get("/api/reports/monthly-trends", params={"warehouse": "London"})
        months = [row["month"] for row in response.json()]
        assert months == sorted(months)

    def test_warehouse_filter(self, client):
        response = client.get("/api/reports/monthly-trends", params={"warehouse": "London"})
        assert response.status_code == 200

        total = sum(row["order_count"] for row in response.json())
        expected = len([o for o in orders if o.get("warehouse") == "London" and o.get("order_date")])
        assert total == expected

    def test_month_filter_returns_single_month(self, client):
        response = client.get("/api/reports/monthly-trends", params={"month": "2025-03"})
        assert response.status_code == 200

        rows = response.json()
        assert all(row["month"] == "2025-03" for row in rows)

    def test_quarter_filter_limits_months(self, client):
        response = client.get("/api/reports/monthly-trends", params={"month": "Q2-2025"})
        assert response.status_code == 200

        months = {row["month"] for row in response.json()}
        assert months <= {"2025-04", "2025-05", "2025-06"}

    def test_status_and_category_filters(self, client):
        response = client.get(
            "/api/reports/monthly-trends",
            params={"category": "Sensors", "status": "Delivered"},
        )
        assert response.status_code == 200

        total = sum(row["order_count"] for row in response.json())
        expected = len([
            o for o in orders
            if o.get("order_date")
            and o.get("category", "").lower() == "sensors"
            and o.get("status", "").lower() == "delivered"
        ])
        assert total == expected

    def test_unknown_status_returns_empty_list(self, client):
        response = client.get("/api/reports/monthly-trends", params={"status": "Lost"})
        assert response.status_code == 200
        assert response.json() == []
