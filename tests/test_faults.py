from meaco_mcp.dps import decode_faults


def test_fault_bitmap():
    faults = decode_faults(1)
    assert faults["tank_full"] is True
    assert faults["defrost"] is False

    faults = decode_faults(3)
    assert faults["tank_full"] and faults["defrost"]

    faults = decode_faults(0)
    assert not any(faults.values())