import analytics


def order(order_id, sku, email, amount, status="PLACED"):
    return {
        "orderId": order_id,
        "sku": sku,
        "orderStatus": status,
        "totalAmount": amount,
        "account": {"email": email},
    }


def account(email, tier, churn, ltv, name="Customer"):
    return {
        "email": email,
        "name": name,
        "loyaltyTier": tier,
        "churnRiskScore": churn,
        "lifetimeValue": ltv,
    }


def patch_ledger(monkeypatch, orders, accounts):
    monkeypatch.setattr(analytics, "fetch_orders", lambda: orders)
    monkeypatch.setattr(analytics, "fetch_accounts", lambda: accounts)


def test_counts_only_placed_orders_for_the_affected_sku(monkeypatch):
    patch_ledger(
        monkeypatch,
        orders=[
            order(1, "SKU-A", "a@x.com", "100.00"),
            order(2, "SKU-A", "b@x.com", "50.50", status="CANCELLED"),
            order(3, "SKU-B", "a@x.com", "999.00"),
        ],
        accounts=[account("a@x.com", "STANDARD", 0.1, "10"), account("b@x.com", "STANDARD", 0.1, "10")],
    )

    result = analytics.calculate_blast_radius("SKU-A", delay_days=14)

    assert result["affectedOrdersCount"] == 1
    assert result["revenueAtRisk"] == 100.0
    assert result["delayDays"] == 14


def test_only_high_churn_vips_are_flagged(monkeypatch):
    patch_ledger(
        monkeypatch,
        orders=[
            order(1, "SKU-A", "vip-high@x.com", "10"),
            order(2, "SKU-A", "vip-low@x.com", "10"),
            order(3, "SKU-A", "std-high@x.com", "10"),
        ],
        accounts=[
            account("vip-high@x.com", "VIP", 0.70, "500", name="High"),
            account("vip-low@x.com", "VIP", 0.69, "500", name="Low"),
            account("std-high@x.com", "STANDARD", 0.95, "500", name="Std"),
        ],
    )

    result = analytics.calculate_blast_radius("SKU-A", delay_days=7)

    assert [v["email"] for v in result["highRiskVips"]] == ["vip-high@x.com"]
    assert result["highRiskVips"][0]["ltv"] == 500.0
    assert result["affectedOrdersCount"] == 3


def test_unknown_account_is_counted_but_not_flagged(monkeypatch):
    patch_ledger(monkeypatch, orders=[order(1, "SKU-A", "ghost@x.com", "20")], accounts=[])

    result = analytics.calculate_blast_radius("SKU-A", delay_days=3)

    assert result["affectedOrdersCount"] == 1
    assert result["highRiskVips"] == []


def test_no_data_returns_an_empty_result(monkeypatch):
    patch_ledger(monkeypatch, orders=[], accounts=[])

    result = analytics.calculate_blast_radius("SKU-A", delay_days=1)

    assert result["affectedOrdersCount"] == 0
    assert result["revenueAtRisk"] == 0.0


def test_ledger_outage_returns_empty_lists_instead_of_raising(monkeypatch):
    def boom(*args, **kwargs):
        raise ConnectionError("ledger down")

    monkeypatch.setattr(analytics.requests, "get", boom)

    assert analytics.fetch_orders() == []
    assert analytics.fetch_accounts() == []
    assert analytics.fetch_inventory() == []
