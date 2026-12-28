"""Study 42. Annual 300 mm starts, gross service capacity and interruptions.
Run from the repository root. Reads the cached study 22, never writes it.
"""
from argparse import ArgumentParser
from math import ceil, isclose
import json
from openpyxl import load_workbook

if __package__:
    from .semiconductor_balance import ROOT, MEM, fleet, study, allocate
else:
    from semiconductor_balance import ROOT, MEM, fleet, study, allocate

LOT, DAYS, HOURS = 25, 365, 8760
WPM = 45000
SLOTS = (55000, 130000, 22000)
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


def network(order, cycle_days, scrap, slots_by_product=SLOTS):
    balance = allocate(order, slots_by_product)
    out = {}
    for k, slots in zip(MEM, slots_by_product):
        qty = order["annual_wafers"][k]
        required = ceil(qty/LOT)*LOT
        quota = slots*12*85//100
        assert quota-qty == balance["available"][k]-balance["needed"][k] and quota%LOT == 0
        lost = min(WPM, slots)*12*85//100
        out[k] = dict(required=qty, quota=quota, full_lots=required//LOT,
                      margin_lots=(quota-required)//LOT,
                      max_extra_loss_share=(quota-required)/quota,
                      outage_days=(quota-required)*DAYS/lost,
                      shocks=[disruption(required,quota,lost,d,scrap,cycle_days)
                              for d in (3,7,14,30)])
    return out


def resilience(base, cycle_days, scrap):
    """Dedicated slots in 1000 wafers/month blocks. One lost site per product."""
    def estimate(bp):
        return study(base, 'refurb', low_share=bp/10000, spare=.05)

    def test(bp, slots):
        data = network(estimate(bp), cycle_days, scrap, slots)
        return dict(share_bp=bp, slots=slots,
                    remaining_lots=[data[k]["shocks"][1]["remaining_lots"] for k in MEM],
                    buffer_lots=[data[k]["shocks"][1]["buffer_for_delivery_gap_lots"] for k in MEM])

    original = estimate(6400)
    minimum = []
    for k in MEM:
        need = ceil(original["annual_wafers"][k]/LOT)*LOT
        for wpm in range(1000,301000,1000):
            q = wpm*12*85//100
            shock = disruption(need,q,min(WPM*12*85//100,q),7,scrap,cycle_days)
            if shock["remaining_lots"] >= 0:
                minimum.append(wpm)
                break
        else:
            raise ValueError("Shock exceeds the 300k WPM search domain")
    result = dict(fixed_mix=test(6400,minimum))
    slots = (minimum[0],sum(SLOTS)-minimum[0]-minimum[2],minimum[2])
    if slots[1] <= 0 or min(test(10000,slots)["remaining_lots"]) < 0:
        return result
    lo, hi = -1, 10000
    while hi-lo>1:
        mid = (lo+hi)//2
        if min(test(mid,slots)["remaining_lots"]) >= 0:
            hi=mid
        else:
            lo=mid
    result["minimum_mix"]=test(hi,slots)
    if hi:
        result["previous"]=test(hi-1,slots)
        assert result["previous"]["remaining_lots"][1] < 0
    result["mix_67"]=test(6700,slots)
    selected = (56000,128000,23000)
    result["alternative_67"]=test(6700,selected)
    order = estimate(6700)
    result["alternative_67"]["buffer_finished_dies"] = [
        ceil(lots*LOT*order["die_per_wafer"][k]*9/10)
        for k,lots in zip(MEM,result["alternative_67"]["buffer_lots"])]
    # Lower underlying utilization is separate from the exceptional 7-day outage.
    result["alternative_67"]["margin_at_84_pct_lots"] = [
        disruption(ceil(order["annual_wafers"][k]/LOT)*LOT, w*12*84//100,
                   min(WPM,w)*12*84//100,7,scrap,cycle_days)["remaining_lots"]
        for k,w in zip(MEM,selected)]
    return result


def evaluate(cycle_days=60, scrap=.01):
    if not 0 <= scrap <= 1 or cycle_days <= 0:
        raise ValueError("Invalid extra WIP loss share or cycle time")
    path, = (ROOT/'research').glob('22_*.xlsx')
    book = load_workbook(path, data_only=True)
    base_order = fleet(book,6)
    order = study(base_order,'refurb',low_share=.64,spare=.05)
    book.close()
    dies = order["die_per_wafer"]["H_ram"]
    planned, rated = [line(w,dies) for w in (WPM*85//100,WPM)]
    maint = [service(*f) for f in [(.10,.25),(.25,.50),(.40,.75)]]
    base = maint[1]["totals"]
    net = network(order, cycle_days, scrap)
    h = net["H_ram"]
    three = 3 * planned["annual_wafers"]
    need = h["full_lots"]*LOT
    # 7 days without one line, no additional WIP loss in this comparison.
    extra = max(0,-disruption(need,h['quota'],planned["annual_wafers"],7,0,cycle_days)['remaining_lots'])
    return dict(planned=planned, rated=rated, maintenance=maint,
                renewal=[renewal(n,10,.6,4) for n in
                         (rated["transport"][2]["installed"], base["installed"])],
                network=net, seven_day_design=resilience(base_order,cycle_days,scrap), cycle_days=cycle_days, extra_wip_loss= scrap,
                three_full_lines=dict(extra_slots_month=3*WPM-SLOTS[1],
                                      margin_lots=(three-need)//LOT,
                                      outage_days=(three-need)*DAYS/planned["annual_wafers"]),
                seven_day_no_scrap_extra_lots=extra,
                seven_day_no_scrap_extra_wpm=ceil(extra*LOT/(12*.85)))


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
    assert [result['network'][k]['margin_lots'] for k in MEM]==[30,163,195]
    assert result["seven_day_no_scrap_extra_lots"]==190
    if result["cycle_days"]==60 and result["extra_wip_loss"]==.01:
        design=result["seven_day_design"]
        assert design["minimum_mix"]["share_bp"]==6562
        assert sum(design["fixed_mix"]["slots"])==209000
        assert min(design["alternative_67"]["remaining_lots"])>=0


if __name__ == "__main__":
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("--cycle-days",type=int,default=60)
    parser.add_argument("--scrap",type=float,default=.01,help="Extra WIP loss on interrupted line")
    data=evaluate(**vars(parser.parse_args()))
    check(data)
    print(json.dumps(data, ensure_ascii=False, indent=2))
