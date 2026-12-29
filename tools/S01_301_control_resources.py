"""Control hardware and power for a supplied installed inventory (study 39)."""
import argparse
import json
from math import ceil, isclose
if __package__:
    from .S02_301_equipment import EXAMPLE, ROUTES, inventory, kwh, load_profile
else:
    from S02_301_equipment import EXAMPLE, ROUTES, inventory, kwh, load_profile

YEAR = 8760
# Design inputs. Source notes, units and exclusions are in study 39.
SITE = 100
POWER = dict(S=(12, 12), M=(25, 5), H=(100, 10), F=(12, 12))
PRIMARY, BACKUP = 196, 87.6
AP_W, SMALL_W, LARGE_W = 13, 25, 100
REGIONS, RATE = 10000, 2500


def fleet(direct, route, mobile=100, ap=32, *, idle_factor=1, server_scale=1,
          lifetime=5, qualify=.6, extend=2, colocated=1, mobile_w=PRIMARY):
    if not (1 <= mobile <= 100 and ap >= 1 and 1 <= colocated and mobile*colocated <= 100 and idle_factor >= 0
            and mobile_w > 0 and server_scale > 0 and lifetime > 0 and 0 <= qualify <= 1 and extend >= 0):
        raise ValueError("Check the inputs for study 39")
    support = inventory(direct, route)
    population, new = support["installed"], support["new"]
    embedded, whole = {}, 0
    for key, count in population.items():
        h, active, rest = load_profile(key)
        run, idle = POWER[key]
        if key in ("M", "H"):
            idle *= idle_factor
        if not (0 <= h <= YEAR and run <= 1000*active and idle <= 1000*rest):
            raise ValueError("Controller exceeds device power budget")
        embedded[key] = count * (run*h + idle*(YEAR-h)) / 1e12
        whole += count * kwh(key) / 1e9
    fixed = population["S"]+population["F"]
    moving = population["M"]+population["H"]
    wired = ceil(fixed/SITE)
    wireless = ceil(moving/mobile)
    # Last partial group keeps the full network kit. Two independent networks.
    access_per_path = ceil(mobile/ap)
    aps = wireless*2*access_per_path
    small = wireless*2*ceil(access_per_path/10)
    large = wired*2*ceil(SITE/40)
    mobile_pairs = ceil(wireless/colocated)
    pair = wired+mobile_pairs
    stock = dict(server=2*pair, AP=aps, switch16=small, switch48=large)
    effective = lifetime + qualify*extend
    server = (wired*(PRIMARY+BACKUP)+mobile_pairs*(mobile_w+BACKUP))*YEAR*server_scale/1e12
    network = (aps*AP_W+small*SMALL_W+large*LARGE_W)*YEAR/1e12
    digital = sum(embedded.values())
    return dict(scenario=route, support=support, mobile=mobile, per_ap=ap,
                platform=population, installed=sum(population.values()), module_new=new,
                mobile_modules=moving, mobile_new=new["M"]+new["H"],
                embedded_TWh=embedded, onboard_TWh=digital, whole_TWh=whole,
                sites=dict(fixed=wired,mobile=wireless), mobile_pairs=mobile_pairs, stock=stock,
                nominal_memory_billion_GB=dict(M=population["M"]*16/1e9,H=population["H"]*128/1e9,
                                               server=stock["server"]*128/1e9),
                replace_year={k:v/lifetime for k,v in stock.items()},
                refurb_new_year={k:v/effective for k,v in stock.items()},
                refurb_pass_year={k:qualify*v/effective for k,v in stock.items()},
                server_TWh=server, network_TWh=network, offboard_TWh=server+network,
                control_TWh=digital+server+network, combined_TWh=whole+server+network,
                independent_mobile_new=moving/lifetime,
                independent_mobile_refurb_new=moving/effective)


def upper_layer(rate=RATE):
    """Illustrative summary relay only. The scheduler and WAN are excluded."""
    steady = REGIONS*1000/900
    peak = steady*(1+86400/1800)
    pairs = REGIONS + ceil(peak/rate)
    return dict(steady_per_s=steady, catchup_per_s=peak, rated_per_s=rate,
                regional_nodes=REGIONS*2, global_nodes=2*ceil(peak/rate),
                TWh=pairs*(PRIMARY+BACKUP)*YEAR/1e12)


def check():
    base = fleet(EXAMPLE, "refurb")
    sparse = fleet(EXAMPLE, "refurb", 43)
    if not (base["stock"]["server"] < sparse["stock"]["server"] and
            base["stock"]["switch48"] == sparse["stock"]["switch48"] and
            base["onboard_TWh"] == sparse["onboard_TWh"]):
        raise ValueError("Site comparison failed")
    pooled = fleet(EXAMPLE, "refurb", 43, colocated=2)
    if not (pooled["network_TWh"] == sparse["network_TWh"] and
            base["stock"]["server"] < pooled["stock"]["server"] < sparse["stock"]["server"]):
        raise ValueError("Invalid pooling comparison")
    if fleet(EXAMPLE, "refurb", ap=16)["stock"]["AP"]*4 != base["stock"]["AP"]*7:
        raise ValueError("AP capacity rounding failed")
    if fleet(EXAMPLE, "refurb", qualify=0)["refurb_new_year"] != base["replace_year"]:
        raise ValueError("Refurbishment boundary failed")
    if not isclose(base["combined_TWh"]-base["whole_TWh"],base["offboard_TWh"]):
        raise ValueError("Double-counted embedded power")
    if upper_layer()["global_nodes"] != 436:
        raise ValueError("Summary load check failed")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--mobile",type=int,default=100,help="mobile platforms per scheduling pair (1-100)")
    p.add_argument("--colocated",type=int,default=1,help="local mobile groups per pair, total <=100")
    p.add_argument("--mobile-w",type=float,default=PRIMARY,help="mobile scheduling primary W")
    p.add_argument("--ap",type=int,default=32,help="mobile devices per AP per network")
    p.add_argument("--idle-factor",type=float,default=1,help="multiplier for M/H idle W")
    p.add_argument("--server-scale",type=float,default=1,help="multiplier for site server W")
    p.add_argument("--lifetime",type=float,default=5)
    p.add_argument("--qualify",type=float,default=.6)
    p.add_argument("--extend",type=float,default=2)
    args = vars(p.parse_args())
    check()
    print(json.dumps(dict(example=EXAMPLE, cases=[fleet(EXAMPLE,r,**args) for r in ROUTES],
                          separate_relay_example=upper_layer()),ensure_ascii=False,indent=2))
