from orchestrator import Orchestrator


def blast(revenue, vips, sku="SKU-A"):
    return {"affectedSku": sku, "revenueAtRisk": revenue, "highRiskVips": vips}


def vip(ltv, email="v@x.com"):
    return {"name": "V", "email": email, "ltv": ltv, "churnRisk": 0.9, "orderId": 1}


def test_each_high_risk_vip_gets_a_voucher():
    plan = Orchestrator.generate_remediation_plan(blast(100.0, [vip(400.0, "a@x.com"), vip(300.0, "b@x.com")]))

    customer = plan["agentResponses"]["CustomerAgent"]
    assert customer["vouchersIssuedCount"] == 2
    assert customer["totalVoucherValue"] == 100.0


def test_operations_estimates_a_twenty_percent_premium():
    plan = Orchestrator.generate_remediation_plan(blast(1000.0, []))

    assert plan["agentResponses"]["OperationsAgent"]["estimatedCost"] == 200.0


def test_small_mitigation_is_auto_approved():
    plan = Orchestrator.generate_remediation_plan(blast(100.0, []))

    assert plan["finalPlan"]["netCost"] == 20.0
    assert plan["finalPlan"]["status"] == "AUTO_APPROVED"


def test_mitigation_at_or_above_200_waits_for_a_human():
    plan = Orchestrator.generate_remediation_plan(blast(1000.0, []))

    assert plan["finalPlan"]["netCost"] == 200.0
    assert plan["finalPlan"]["status"] == "PENDING_HUMAN_APPROVAL"


def test_finance_roi_reflects_preserved_ltv_against_cost():
    positive = Orchestrator.generate_remediation_plan(blast(100.0, [vip(1000.0)]))
    negative = Orchestrator.generate_remediation_plan(blast(100.0, [vip(10.0)]))

    assert positive["agentResponses"]["FinanceAgent"]["decisionRoi"] == "POSITIVE"
    assert negative["agentResponses"]["FinanceAgent"]["decisionRoi"] == "NEGATIVE"


def test_incident_id_is_derived_from_revenue_at_risk():
    plan = Orchestrator.generate_remediation_plan(blast(123.99, []))

    assert plan["incidentId"] == "inc_123_remedy"
