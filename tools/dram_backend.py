"""Study 43. LPDDR5X back-end mass balance, site sizing and inventory recovery.

Run from the project root. Only cached inputs from study 22 are read.
"""
from argparse import ArgumentParser
from math import ceil, isclose
import json
from openpyxl import load_workbook

if __package__:
    from .dram_fab import ROOT, LOT, HOURS, WPM, DAYS, fleet, study, resilience, renewal
else:
    from dram_fab import ROOT, LOT, HOURS, WPM, DAYS, fleet, study, resilience, renewal

NET = HOURS * .80
STACK = 8


def cell(work, rate):
    """Work in stage-specific units. Rate per running hour, one spare."""
    h = work / rate
    n = ceil(h / NET)
    return dict(work=work, rate=rate, machine_h=h, active=n, installed=n+1,
                required_rate=work/(NET*n), loading=h/(NET*n))


def line(wafers, dies, stack=STACK, sites=128, test_s=120,
         burn_h=4, wires=80, retest=.05, wafer_yield=.92, assembly_yield=.99):
    """Annual flows are expectations, rounded only when buying whole machines."""
    if not (stack in (4,8) and 0 < sites <= 512 and test_s > 0 and burn_h > 0
            and 0 <= retest <= 1 and 0 < wafer_yield <= 1 and 0 < assembly_yield <= 1):
        raise ValueError("Invalid stack, test parameters or yields")
    final_yield = .90/(wafer_yield*assembly_yield)
    if final_yield > 1:
        raise ValueError("Stage yields insufficient for study 42 aggregate yield")
    raw = wafers*dies
    placed = raw*wafer_yield
    starts = placed/stack
    assembled = starts*assembly_yield
    good = assembled*final_yield
    # Two probe touchdowns for 1702 gross sites under the assumed contact map.
    probe_s = 60 + ceil(dies/1024)*180
    # Burn-in and core are one pass. Charge all units to high-speed test
    # as a capacity allowance even if some fail early.
    stage = dict(
        probe=cell(wafers,3600/probe_s),
        grind=cell(wafers,20),
        saw=cell(wafers,10),
        stack=cell(placed,4000),
        wire=cell(placed*wires,20*3600),
        mold=cell(starts,100*3600/120),
        ball=cell(starts,100*3600/60),
        singulate=cell(starts,100*3600/90),
        burn_core=cell(assembled,48*128/burn_h),
        interface=cell(assembled*(1+retest),min(46000,sites*3600/test_s)),
        inspect_pack=cell(assembled,6000))
    max_test_s = sites*3600/stage['interface']['required_rate']
    assert isclose(good*stack,raw*.90)
    assert all(v["loading"] <= 1 and v["machine_h"] > (v["active"]-1)*NET
               for v in stage.values())
    return dict(wafers=wafers, raw=raw, placed=placed, starts=starts,
                assembled=assembled, tests=assembled*(1+retest), final_yield=final_yield,
                good=good, good_hour=good/HOURS, equipment=stage,
                max_test_s=max_test_s, max_burn_h=48*128/stage["burn_core"]["required_rate"],
                total_cells=sum(v["installed"] for v in stage.values()))


def coverage(annual_lots, online_lots, lost_lots, days, parts_per_lot, restore=90):
    """Constant output, no rerouting during downtime. Stock must be accessible."""
    daily = annual_lots/DAYS
    shortage = max(0, (annual_lots-online_lots+lost_lots)/DAYS)
    minimum = ceil(shortage*days)
    surplus = (online_lots-annual_lots)/DAYS
    assert minimum-1 < shortage*days <= minimum
    return dict(days=days, lost_lots_per_year=lost_lots, lots=minimum,
                packages=ceil(minimum*parts_per_lot), annual_net_lots=online_lots-annual_lots,
                days_to_refill=minimum/surplus if surplus>0 else None,
                days_covered_by_343=343/shortage if shortage>0 else None,
                extra_lots_for_90d=ceil(max(0,minimum-surplus*restore)),
                daily_demand_packages=daily*parts_per_lot)


def evaluate(test_s=120, sites=128, burn_h=4):
    path, = (ROOT/'research').glob('22_*.xlsx')
    wb=load_workbook(path,data_only=True)
    base=fleet(wb,6)
    wb.close()
    order=study(base,'refurb',low_share=.67,spare=.05)
    design=resilience(base,120,.01)['alternative_67']
    dies=order['die_per_wafer']['H_ram']
    requirement=ceil(order['annual_wafers']['H_ram']/LOT)
    per_lot=LOT*dies*.90/STACK
    quota=design['slots'][1]
    assert quota == 128000 and dies == 1702
    split=[WPM,WPM,quota-2*WPM]
    def build(w,**overrides):
        params=dict(test_s=test_s,sites=sites,burn_h=burn_h)
        params.update(overrides)
        return line(w,dies,**params)

    planned=build(WPM*12*85//100)
    rated=build(WPM*12)
    matched=[build(q*12) for q in split]
    pooled=build(quota*12)
    dual=build(quota*6)
    topology={}
    for name, group in (("distributed",matched),("dual",[dual,dual]),("pooled",[pooled])):
        counts={k:sum(g['equipment'][k]['installed'] for g in group)
                for k in rated['equipment']}
        topology[name]=dict(counts=counts,total=sum(counts.values()))
    for row in topology.values():
        row["excluding_probe"]=row["total"]-row["counts"]["probe"]
    annual=quota*12*85//100//LOT
    single=WPM*12*85//100//LOT
    scenarios={name:coverage(requirement,annual,lost,d,per_lot)
               for name,lost,d in (("single",single,7),("restart_delay",single,9),
                                   ("dual",annual//2,7),("two_shared",2*single,7),("central",annual,7))}
    assert scenarios['single']['lots']==design['buffer_lots'][1]
    assert ceil(design['buffer_finished_dies'][1]/STACK)==scenarios['single']['packages']
    # Cross-service capacity after losing one local maintenance centre. A
    # dispatched team is a unit of concurrent capability, not a robot count.
    service=[]
    for duration in (4,8,12):
        # Each surviving centre receives two local jobs and one remote job.
        # A remote team is busy for one outbound trip plus its service time.
        slots=12//duration
        remote_ok=(2+duration<=12)
        service.append(dict(hours_per_job=duration,
                            teams_per_surviving_centre=(
                                1+ceil(max(0,2-(10-duration)//duration)/slots)
                                if remote_ok else None),
                            remote_finish_h=duration+2,
                            meets_deadline=duration+2<=12))
    # With all wafers preserved, running at nameplate consumes excess WIP.
    backlog=7*single/DAYS
    local_extra=(WPM*12/LOT-single)/DAYS
    distributed_extra=(quota*12/LOT-annual)/DAYS
    sensitivity={}
    for name,kw in [('four_die',dict(stack=4)),('64_sites',dict(sites=64)),
                    ('240s',dict(test_s=240)),('8h',dict(burn_h=8)),
                    ('60_wires',dict(wires=60)),('100_wires',dict(wires=100)),
                    ('no_retest',dict(retest=0))]:
        case=build(WPM*12,**kw)
        sensitivity[name]={k:v['installed'] for k,v in case['equipment'].items()}
    surplus=(annual-requirement)/DAYS
    stock=scenarios['single']['lots']
    # If the delivery gap extends to nine days, stock must already exist offsite.
    # Test the loss of the largest stock location as well as its production line.
    outside=scenarios['restart_delay']['lots']
    replicated=ceil(outside/2)
    return dict(maintenance_cover=service, inputs=dict(test_s=test_s,sites=sites,burn_h=burn_h,net_h=NET),
                single_plan=planned,single_rated=rated,
                annual_network=dict(demand_lots=requirement,capacity_lots=annual,
                                    good_packages_required=ceil(requirement*per_lot),
                                    good_packages_capacity=annual*per_lot),
                topology=topology,coverage=scenarios,
                backlog=dict(lots=backlog,local_days=backlog/local_extra,
                             shared_days=backlog/distributed_extra,
                             local_stock_days=stock/(local_extra+surplus),
                             shared_stock_days=stock/(distributed_extra+surplus),
                             local_extra_lots_day=local_extra,
                             shared_extra_lots_day=distributed_extra),
                protected_stock=dict(lots_per_site=replicated,
                                     packages_per_site=ceil(replicated*per_lot),
                                     remaining_lots=2*replicated, total=3*replicated),
                sensitivity=sensitivity,
                renewal={k:renewal(v["installed"],10,.60,4)
                         for k,v in rated['equipment'].items()})


def check(data):
    assert isclose(data["single_plan"]["good"],87887025)
    for k in data["topology"]["pooled"]["counts"]:
        assert data["topology"]["distributed"]["counts"][k]>=data["topology"]["pooled"]["counts"][k]
    s=data["coverage"]
    assert s["single"]["lots"] < s["dual"]["lots"] < s["two_shared"]["lots"] < s["central"]["lots"]
    assert [r["teams_per_surviving_centre"] for r in data["maintenance_cover"]]==[2,3,None]
    assert data["protected_stock"]["remaining_lots"]>=s["restart_delay"]["lots"]
    assert data["backlog"]["shared_stock_days"] < data["backlog"]["shared_days"]
    assert data["backlog"]["local_stock_days"] < data["backlog"]["local_days"]
    assert isclose(data["backlog"]["local_days"],7*.85/.15)
    assert data["sensitivity"]["four_die"]["stack"]==data["single_rated"]["equipment"]["stack"]["installed"]
    assert data["sensitivity"]["four_die"]["burn_core"]>=data["single_rated"]["equipment"]["burn_core"]["installed"]


if __name__=="__main__":
    p=ArgumentParser(description=__doc__)
    p.add_argument("--test-s",type=float,default=120)
    p.add_argument("--sites",type=int,default=128)
    p.add_argument("--burn-h",type=float,default=4)
    data=evaluate(**vars(p.parse_args()))
    check(data)
    print(json.dumps(data,ensure_ascii=False,indent=2))
