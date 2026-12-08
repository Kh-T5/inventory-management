"""Tests for restocking order endpoints."""


class TestRestockOrders:
    def test_demand_forecasts_include_cost_and_lead_time(self, client):
        forecasts = client.get("/api/demand").json()
        for f in forecasts:
            assert f["unit_cost"] > 0
            assert f["lead_time_days"] > 0

    def test_create_restock_order(self, client):
        payload = {"budget": 5000, "items": [{"item_sku": "WDG-001", "quantity": 100}]}
        response = client.post("/api/restock-orders", json=payload)
        assert response.status_code == 201
        order = response.json()
        assert order["order_number"].startswith("RST-")
        assert order["status"] == "Submitted"
        line = order["items"][0]
        assert line["item_name"] == "Industrial Widget Type A"
        assert line["unit_cost"] == 18.5
        assert line["line_total"] == 1850.0
        assert order["total_cost"] == 1850.0
        assert order["lead_time_days"] == 7
        assert order["expected_delivery"] > order["created_at"]

        listed = client.get("/api/restock-orders").json()
        assert any(o["id"] == order["id"] for o in listed)

    def test_lead_time_is_longest_item(self, client):
        payload = {"budget": 10000, "items": [
            {"item_sku": "WDG-001", "quantity": 1},
            {"item_sku": "MTR-304", "quantity": 1},
        ]}
        order = client.post("/api/restock-orders", json=payload).json()
        assert order["lead_time_days"] == 21

    def test_rejects_unknown_sku(self, client):
        payload = {"budget": 1000, "items": [{"item_sku": "NOPE-1", "quantity": 1}]}
        assert client.post("/api/restock-orders", json=payload).status_code == 404

    def test_rejects_over_budget(self, client):
        payload = {"budget": 100, "items": [{"item_sku": "MTR-304", "quantity": 1}]}
        assert client.post("/api/restock-orders", json=payload).status_code == 400

    def test_rejects_empty_or_nonpositive(self, client):
        assert client.post("/api/restock-orders", json={"budget": 100, "items": []}).status_code == 400
        bad = {"budget": 100, "items": [{"item_sku": "WDG-001", "quantity": 0}]}
        assert client.post("/api/restock-orders", json=bad).status_code == 422
