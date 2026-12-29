"""Study 42. Annual 300 mm starts, gross service capacity and interruptions.
"""
from argparse import ArgumentParser
from math import ceil, isclose
import json

if __package__:
    from .G10_301_semiconductor_capacity import DIMS, layout
else:
    from G10_301_semiconductor_capacity import DIMS, layout

LOT, DAYS, HOURS = 25, 365, 8760
WPM = 45000
SITES = (45000, 45000, 38000)
# Independent test order in full lots, held constant for the site comparison.
ORDER_LOTS = 51710
# Hassoun et al. WSC 2019, Table 2, dataset 1 (early version).
# Area: positions, availability %, scheduled fraction of downtime %.
AREAS = {
    "dielectric": (61, 80.4, 71.2), "diffusion": (73, 92.5, 80.3),
    "dry_etch": (366, 88.5, 80.2), "implant": (36, 79.6, 72.1),
    "lithography": (207, 86.2, 50.9), "planar": (33, 80., 89.9),
    "thin_films": (89, 85.3, 70.7), "wet_etch": (113, 89., 80.2),
    "defectivity": (17, 96.5, 90.2), "litho_metrology": (55, 96.5, 90.1),
    "film_metrology": (4, 96.5, 90.1),
}


def service(planned, unplanned):
    rows = {}
    for name, (n, availability, share) in AREAS.items():
        down = n * HOURS * (1 - availability / 100)
        pm = down * share / 100
        work = planned * pm + unplanned * (down - pm)
        rows[name] = dict(positions=n, scheduled_h=pm, unscheduled_h=down-pm,
                          robot_h=work, active=ceil(work/4000), installed=ceil(work/4000)+1)
    total = {k: sum(r[k] for r in rows.values()) for k in rows["dielectric"]}
    return dict(factors=[planned, unplanned], areas=rows, totals=total,
                pooled_lower_bound=ceil(total["robot_h"]/4000)+1)


def renewal(count, life, fraction, extension):
    # One refurbishment at most per cohort. Annual long-run throughputs.
    new = count / (life + fraction * extension)
    return dict(installed=count, replacement_new=count/life,
                refurbished_route_new=new, annual_refurbishments=new*fraction)


def transport(lots, steps, seconds, via_stock=.3, peak=1.5, dispatch=.70):
    moves = lots * (steps+1) * (1+via_stock)
    hours = moves * seconds / 3600
    n = ceil(hours * peak / HOURS / dispatch)
    return dict(steps=steps, seconds=seconds, annual_trips=moves, vehicle_h=hours,
                peak_per_hour=moves*peak/HOURS, installed=n+1,
                max_cycle_s=n*dispatch*HOURS*3600/(moves*peak))


def litho(wpm, passes, speed, kwh):
    hours = HOURS / 12 * AREAS["lithography"][1] / 100 * .80
    load = wpm * passes
    n = ceil(load / (hours * speed))
    return dict(wpm=wpm, passes=passes, speed=speed, pass_per_month=load,
                effective_passes_per_tool_month=hours*speed, active=n, installed=n+1,
                annual_beam_equivalent_h=12*load/speed,
                annual_pass_GWh=12*load*kwh/1e6, two_tool_margin=2*hours*speed-load,
                two_tool_min_rate=load/(2*hours))


def line(wpm, dies):
    wafers = wpm*12
    lots = wafers//LOT
    assert lots*LOT == wafers
    oht = [transport(lots, steps, s) for steps in (343,463,583) for s in (120,180)]
    energy = {k: wafers*i/1e6 for k, i in [('1a',1439), ('1b',1559), ('1c',1679)]}
    return dict(wpm=wpm, annual_wafers=wafers, lots=lots, lots_day=lots/DAYS,
                minutes_between_lots=HOURS*60/lots, weekly_starts=wafers*7/DAYS,
                exceptions=lots*.01, exception_h=lots*.01/3,
                potential_dies=wafers*dies, good_die_equivalents=wafers*dies*.9,
                final_good_per_hour=wafers*dies*.9/HOURS,
                wip=[dict(days=d, mean_lots=lots*d/DAYS, carriers=ceil(lots*d/DAYS*1.10))
                     for d in (60,90,120)],
                exposure=[litho(wpm,p,s,e) for p in (3,5,7) for s,e in [(160,7.7),(220,5.9)]],
                transport=oht, electricity_GWh=energy, mean_MW=energy["1b"]*1000/HOURS,
                water_high_case_m3_day=18200*wpm/40000)


def disruption(required, quota, lost_per_year, days, scrap, cycle_days):
    # Lost starts and incremental lost work in process in full lots.
    missed = ceil(lost_per_year*days/DAYS/LOT)
    damaged = ceil(lost_per_year*cycle_days/DAYS/LOT*scrap)
    deficit = max(0, required/DAYS - (quota-lost_per_year)/DAYS)
    return dict(days=days, missed_lots=missed, damaged_lots=damaged,
                remaining_lots=(quota-required)//LOT-missed-damaged,
                # Separate calendar scenario: interruption of deliveries at the same rate.
                buffer_for_delivery_gap_lots=ceil(deficit*days/LOT))


def evaluate(cycle_days=60, scrap=.01):
    if not 0 <= scrap <= 1 or cycle_days <= 0:
        raise ValueError("Invalid extra WIP loss share or cycle time")
    dies = layout(*DIMS["H_ram"])
    planned, rated = [line(w,dies) for w in (WPM*85//100,WPM)]
    maint = [service(*f) for f in [(.10,.25),(.25,.50),(.40,.75)]]
    base = maint[1]["totals"]
    annual = sum(SITES)*12*85//100
    loss = max(SITES)*12*85//100
    return dict(planned=planned, rated=rated, maintenance=maint,
                renewal=[renewal(n,10,.6,4) for n in
                         (rated["transport"][2]["installed"], base["installed"])],
                sites=SITES, order_lots=ORDER_LOTS, cycle_days=cycle_days,
                extra_wip_loss=scrap,
                shocks=[disruption(ORDER_LOTS*LOT,annual,loss,d,scrap,cycle_days)
                        for d in (3,7,14,30)])


def check(result):
    p, r = result["planned"], result["rated"]
    assert p['lots']==18360 and r['lots']==21600
    assert sum(t[0] for t in AREAS.values())==1054
    assert [x['installed'] for x in p['exposure'][2:4]]==[4,3]
    assert [x['installed'] for x in r['exposure'][2:4]]==[4,4]
    for x in (p,r):
        for t in x["transport"]:
            assert t["seconds"] <= t["max_cycle_s"]
            assert (t['installed']-2)*.70*3600 < t['seconds']*t['peak_per_hour']
    for case in result['maintenance']:
        z=case['totals']
        assert z['installed']==z['active']+len(AREAS)
        assert isclose(z['robot_h'],sum(a*b for a,b in zip(
            case['factors'], [z['scheduled_h'],z['unscheduled_h']])))
    for u in result['renewal']:
        assert isclose(u['refurbished_route_new']*10+u['annual_refurbishments']*4,u['installed'])
    assert result["shocks"][1]["buffer_for_delivery_gap_lots"] == 343


if __name__ == "__main__":
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("--cycle-days",type=int,default=60)
    parser.add_argument("--scrap",type=float,default=.01,help="Extra WIP loss on interrupted line")
    data=evaluate(**vars(parser.parse_args()))
    check(data)
    print(json.dumps(data, ensure_ascii=False, indent=2))
