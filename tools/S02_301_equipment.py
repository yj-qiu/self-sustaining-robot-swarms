"""Physical equipment inventory and steady-state support demand.

Counts are an explicit test load, not an estimate of the world fleet.
Call inventory() with actual installed units including spares for one service area.
"""
from math import ceil, isfinite

# Fixed production station, wheeled platform, humanoid, assembly station.
# Active hours per operating unit; working and standby kW; life (years);
# assembly, refurbishment and annual service hours per unit.
SPEC = {
    "S": (4000, 1.50, .04, 10, 24, 6, 24),
    "M": (3000, .50, .03, 8, 40, 10, 24),
    "H": (2000, .75, .04, 8, 80, 20, 48),
    "F": (4000, 1.00, .03, 10, 24, 6, 24),
}
EXAMPLE = {"S": 10000, "M": 10000, "H": 1000}
YEAR = 8760
ROUTES = ("refurb", "replace")


def load_profile(key):
    hours, active, standby = SPEC[key][:3]
    return hours / 1.10, active, standby


def kwh(key):
    h, active, rest = load_profile(key)
    return h * active + (YEAR - h) * rest


def inventory(direct, route):
    if route not in ROUTES or set(direct) != set(EXAMPLE):
        raise ValueError("Use S, M, H stocks and a valid renewal route")
    if any(type(n) is not int or n < 0 for n in direct.values()):
        raise ValueError("Installed stocks must be nonnegative integers")
    checked = .8 if route == "refurb" else 0.
    passed = .75 * checked
    years = {k: v[3] + 4 * passed for k, v in SPEC.items()}
    assembly = {k: (v[4] + .5 * checked + v[5] * passed) / years[k]
                for k, v in SPEC.items()}
    def requirements(fixed, mobile):
        count = dict(direct, F=fixed)
        count["M"] += mobile
        fab = sum(n * assembly[k] for k, n in count.items())
        service = sum(n * SPEC[k][6] for k, n in count.items())
        if not all(map(isfinite, (fab, service))):
            raise ValueError("Invalid support load")
        return count, fab, service
    # Include the maintenance fleet and assembly stations in their own orders.
    fixed = mobile = 0
    for _ in range(100):
        count, fab, service = requirements(fixed, mobile)
        need = ceil(fab / load_profile("F")[0]), ceil(service / load_profile("M")[0])
        if need == (fixed, mobile):
            new = {k: n / years[k] for k, n in count.items()}
            return dict(installed=count, new=new, maintenance=mobile,
                        checked={k: n * checked for k, n in new.items()},
                        refurbished={k: n * passed for k, n in new.items()},
                        assembly_hours=fab, service_hours=service)
        fixed, mobile = need
    raise ArithmeticError("Support fleet did not converge")
