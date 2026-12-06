from meaco_mcp.status import map_status


def test_status_mapping_fake_dps():
    payload = {
        "dps": {
            "1": True,
            "2": 50,
            "4": "manual",
            "14": False,
            "16": 55,
            "17": "cancel",
            "18": 0,
            "19": 1,
            "101": "Cancel",
        }
    }
    out = map_status(payload)
    assert out["power"] is True
    assert out["mode_key"] == "smart_humidity"
    assert out["mode"] == "Smart Humidity"
    assert out["target_humidity_percent"] == 50
    assert out["current_humidity_percent"] == 55
    assert out["off_timer"] == "cancel"
    assert out["on_timer"] == "cancel"
    assert out["tank_full"] is True
    assert "tank_full" in out["faults_active"]