"""Validate the equipment-to-supply chain without any occupational inputs."""
from math import ceil, isclose
from S02_301_equipment import EXAMPLE, ROUTES, inventory, load_profile
from S01_301_control_resources import fleet
from G10_307_semiconductor_plan import scenario
from D10_301_electricity_demand import estimate
from D10_305_electricity_supply import supply
import G10_303_dram_fab
import G10_304_dram_backend


def verify(order, route):
    data = inventory(order, route)
    n = data["installed"]
    assert n["S"] == order["S"] and n["H"] == order["H"]
    assert n["M"] == order["M"] + data["maintenance"]
    assert n["F"] == ceil(data["assembly_hours"] / load_profile("F")[0])
    assert data["maintenance"] == ceil(data["service_hours"] / load_profile("M")[0])
    hw = fleet(order, route)
    chips = scenario(order, route)
    power = estimate(order, route)
    assert hw["platform"] == chips["fleet"] == n
    assert hw["module_new"] == chips["new"] == data["new"]
    assert isclose(power["device_total_TWh"], hw["whole_TWh"])
    assert isclose(power["gross_TWh"], sum(power[k] for k in (
        "direct_meter_TWh", "manufacturing_TWh", "maintenance_TWh",
        "external_control_TWh")) + power["chips"]["total_TWh"])
    g = supply(power["gross_TWh"])
    assert isclose(g["gross_TWh"]-g["station_TWh"]-g["losses_TWh"], power["gross_TWh"])
    if not any(order.values()):
        assert g["gross_TWh"] == chips["annual"] == sum(n.values()) == 0


if __name__ == "__main__":
    examples = [EXAMPLE, dict(S=0,M=0,H=0), dict(S=100,M=0,H=0),
                dict(S=0,M=100,H=0), dict(S=0,M=0,H=20)]
    for example in examples:
        for route in ROUTES:
            verify(example, route)
    assert inventory(EXAMPLE, "refurb")["installed"] == dict(S=10000, M=10196, H=1000, F=22)
    fab = G10_303_dram_fab.evaluate(cycle_days=120)
    backend = G10_304_dram_backend.evaluate()
    assert fab["shocks"][1]["remaining_lots"] == 100
    assert fab["shocks"][1]["buffer_for_delivery_gap_lots"] == backend["coverage"]["single"]["lots"]
    print("OK: 5 inventories, 2 renewal policies, 3-site DRAM balance")
