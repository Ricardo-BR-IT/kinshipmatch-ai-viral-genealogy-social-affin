import pytest
import json
from decimal import Decimal
from handler import execute_action, handle_webhook

@pytest.fixture
def tenant_ctx():
    return {"access_token": "TEST_TOKEN_123"}

def test_calculate_kinship_probability_invariants(tenant_ctx):
    """Verifies exact numeric and boolean invariants for kinship calculation."""
    payload = {
        "user_id": "fb_1029384756",
        "target_friend_id": "fb_9988776655",
        "affinity_threshold": 0.85,
        "enable_whatsapp_notification": True
    }
    result = execute_action("calculate_kinship_probability", payload, tenant_ctx)
    
    assert result["status"] == "success"
    assert isinstance(result["kinship_score"], float)
    assert 0.0 <= result["kinship_score"] <= 1.0
    assert isinstance(result["match_found"], bool)
    assert "timestamp" in result
    assert isinstance(result["whatsapp_alert_queued"], bool)

def test_action_edge_cases(tenant_ctx):
    """Tests B2B edge cases for VIP upgrades and CronoCoins checkout."""
    # Test VIP Upgrade tiers
    res_silver = execute_action("trigger_vip_badge_upgrade", {"badge_tier": "silver"}, tenant_ctx)
    assert res_silver["affinity_boost"] == 1.5
    
    res_gold = execute_action("trigger_vip_badge_upgrade", {"badge_tier": "gold"}, tenant_ctx)
    assert res_gold["affinity_boost"] == 2.5
    
    # Test CronoCoins checkout with high precision
    checkout_payload = {"user_id": "user_001", "cronocoins_amount": 1234.56}
    res_checkout = execute_action("process_cronocoins_checkout", checkout_payload, tenant_ctx)
    
    assert res_checkout["status"] == "pending_payment"
    assert res_checkout["platform_fee"] == Decimal("43.21")  # 3.5% of 1234.56
    assert res_checkout["net_amount"] == Decimal("1191.35")
    assert "pix_code" in res_checkout
    assert res_checkout["pix_code"].startswith("000201")

def test_handle_webhook_logic(tenant_ctx):
    """Verifies webhook classification and state handling."""
    # Test successful payment
    res_paid = handle_webhook("orders/paid", {}, tenant_ctx)
    assert res_paid["handled"] is True
    assert res_paid["data"]["badge"] == "gold"
    
    # Test failed payment
    res_fail = handle_webhook("payment.failed", {}, tenant_ctx)
    assert res_fail["handled"] is True
    assert res_fail["data"]["status"] == "action_required"
    
    # Test unknown event
    res_unknown = handle_webhook("unknown.event", {}, tenant_ctx)
    assert res_unknown["handled"] is False

def test_boundary_and_invalid_inputs(tenant_ctx):
    """Tests resilience against boundary values and invalid actions."""
    # Test zero amount checkout
    res_zero = execute_action("process_cronocoins_checkout", {"user_id": "u1", "cronocoins_amount": 0}, tenant_ctx)
    assert res_zero["net_amount"] == 0
    assert res_zero["platform_fee"] == 0
    
    # Test invalid action raises ValueError
    with pytest.raises(ValueError, match="Unknown action: invalid_action"):
        execute_action("invalid_action", {}, tenant_ctx)
        
    # Test missing keys in kinship calculation
    with pytest.raises(KeyError):
        execute_action("calculate_kinship_probability", {}, tenant_ctx)

def test_affinity_determinism(tenant_ctx):
    """Ensures affinity calculation is deterministic for same inputs."""
    payload = {"user_id": "A", "target_friend_id": "B"}
    res1 = execute_action("calculate_kinship_probability", payload, tenant_ctx)
    res2 = execute_action("calculate_kinship_probability", payload, tenant_ctx)
    assert res1["kinship_score"] == res2["kinship_score"]