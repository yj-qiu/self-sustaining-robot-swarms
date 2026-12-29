"""Study 44. Steady-state orders and service volumes for the LPDDR5X case.

Pure Python arithmetic on study 42/43 parameters. No global workbook updates.
"""
from argparse import ArgumentParser
from math import ceil, isclose, pi
import json
if __package__:
    from . import G10_303_dram_fab as fab, G10_304_dram_backend as back
    from .G10_301_semiconductor_capacity import DIMS, layout
else:
    import G10_303_dram_fab as fab, G10_304_dram_backend as back
    from G10_301_semiconductor_capacity import DIMS, layout

SITES = fab.SITES
DIES = layout(*DIMS['H_ram'])


def pumps(wpm, harsh=.10, ordinary_months=24, recovery=.85, days=30):
    """A removal ends a service interval, not necessarily the unit's life."""
    if not (0 <= harsh <= 1 and ordinary_months > 0 and 0 <= recovery < 1 and days >= 0):
        raise ValueError("Invalid exchange assumptions")
    n = wpm * 2000 / 40000
    early = n*harsh*12/2.5
    rest = n*(1-harsh)*12/ordinary_months
    total = early+rest
    return dict(positions=n, abatement=wpm*1000/40000, frequent=early, normal=rest,
                exchanges=total, all_new=total, returned=total*recovery,
                replacement_new=total*(1-recovery), mean_in_pipeline=total*days/365,
                per_day=total/365, interval_years=n/total)


def wear(count, cycles, limit, years=5):
    """Uniform rotation including spares. Calendar and wear limits compete."""
    return dict(stock=count, cycles=cycles, cycles_per_position=cycles/count,
                life_cycles=limit, wear_per_year=cycles/limit, calendar_per_year=count/years,
                combined_per_year=max(cycles/limit, count/years),
                crossover_years=count*limit/cycles)


def upkeep(sites, wires=80, length_mm=2, cap_wires=1000000, change_min=5):
    if min(wires,length_mm,cap_wires,change_min) <= 0:
        raise ValueError("Expected positive process parameters")
    wpm=sum(sites)
    scheduled=wpm*12*85//100
    flow=back.line(scheduled,DIES,wires=wires)
    rated=[back.line(s*12,DIES,wires=wires) for s in sites]
    installed={k:sum(r['equipment'][k]['installed'] for r in rated)
               for k in flow['equipment']}
    active={k:v-len(sites) for k,v in installed.items()}
    gross=sum(installed.values())
    productive=sum(active.values())
    # Exposure and transport are illustrative subsets of the front end.
    front=[fab.line(s,DIES) for s in sites]
    euv=sum(next(x["installed"] for x in a["exposure"] if x["passes"]==5
                 and x["speed"]==220) for a in front)
    oht=sum(next(x["installed"] for x in a["transport"] if x["steps"]==463
                 and x["seconds"]==120) for a in front)
    # First placement and final test have different denominators.
    nwire=flow['equipment']['wire']['work']
    total_km=nwire*length_mm*1e-6*1.05
    volume_m3=pi*(17.78e-6/2)**2*total_km*1000
    changes=nwire/cap_wires
    downtime=changes*change_min/60
    # Stress only: the 20% allowance does not already include tool changes.
    wire_load=[]
    for r in rated:
        b=r['equipment']['wire']
        extra=b['work']/cap_wires*change_min/60
        margin=back.NET*b['active']-b['machine_h']
        wire_load.append(dict(annual_changes_rated=b['work']/cap_wires,extra_h=extra,
                              margin_h=margin, max_change_min=60*margin*cap_wires/b['work'],
                              extra_active=ceil((b['machine_h']+extra)/back.NET)-b['active']))
    boards=installed['burn_core']*48
    fast=installed['interface']*128
    annual=dict(front_EUV=fab.renewal(euv,20,.6,5),oht=fab.renewal(oht,10,.6,4),
                backend_active=fab.renewal(productive,10,.6,4),
                backend_including_spares=fab.renewal(gross,10,.6,4))
    # Interfaces are modular in this design. Keep their renewal independent
    # of body replacement. Do not imply a new socket ships with each board.
    return dict(wpm=wpm,wafer_starts=scheduled,good_packages=flow['good'],
                active=active,installed=installed,renewal=annual,
                by_group={k:fab.renewal(n,10,.60,4) for k,n in installed.items()},
                substrate_positions=flow['starts'],die_placements=flow['placed'],
                wire=dict(wires=nwire,gross_km=total_km,Cu_kg=volume_m3*8960,
                          Au_kg=volume_m3*19300,tip_changes=changes,change_h=downtime,
                          extra_active_if_unbudgeted=sum(a['extra_active'] for a in wire_load),
                          by_site=wire_load),
                test=dict(probe_cards=installed['probe'],probe_touches=scheduled*2,
                          card_services={n:scheduled*2/n for n in (300000,500000,1000000)},
                          burn_boards=boards,bare_board_new_5y=boards/5,
                          burn_socket=wear(boards*128,flow['assembled'],10000),
                          fast_socket={n:wear(fast,flow['tests'],n) for n in (300000,500000)}))


def evaluate(wires=80, length_mm=2, cap_wires=1000000, change_min=5,
             harsh=.1, recovery=.85, days=30):
    def site(group):
        return upkeep(group,wires,length_mm,cap_wires,change_min)
    return dict(single=site(SITES[:1]),network=site(SITES),
                assumptions=dict(wires=wires,length_mm=length_mm,cap_wires=cap_wires,
                                 change_min=change_min,harsh=harsh,recovery=recovery,days=days),
                pump_single=pumps(SITES[0],harsh,24,recovery,days),
                pump_network=pumps(sum(SITES),harsh,24,recovery,days),
                pump_reuse_grid={r:pumps(sum(SITES),harsh,24,r,days)
                                 for r in (.70,.85,.95)},
                pump_grid={m:pumps(sum(SITES),harsh,m,recovery,days)
                           for m in (12,24,36)},
                change_grid={m:upkeep(SITES,wires,length_mm,cap_wires,m)['wire']
                             for m in (5,10,15)},
                wire_grid={w:upkeep(SITES,w,length_mm,cap_wires,change_min)['wire']
                           for w in (60,80,100)},
                front_work_h=[fab.service(p,u)['totals']['robot_h']
                              for p,u in ((.10,.25),(.25,.50),(.40,.75))])


def check(d):
    assert DIES==1702 and sum(SITES)==128000
    a=d['network']
    assert isclose(a['good_packages'],249989760)
    assert isclose(d['single']['good_packages'],87887025)
    assert sum(a['installed'].values())-sum(a['active'].values())==33
    for k,v in a['renewal'].items():
        life,extension=(20,5) if k=='front_EUV' else (10,4)
        assert isclose(v['installed'],v['refurbished_route_new']*life+
                       v['annual_refurbishments']*extension)
    for row in [d['pump_single'],d['pump_network'],*d['pump_grid'].values(),
                *d['pump_reuse_grid'].values()]:
        assert isclose(row['returned']+row['replacement_new'],row['exchanges'])
    if d['assumptions']['wires']==80:
        assert sum(a["installed"].values())==656 and sum(d['single']['installed'].values())==229
    for x in a['test']['fast_socket'].values():
        assert x['combined_per_year']>=x['wear_per_year']
    assert isclose(a['wire']['wires']/d['assumptions']['cap_wires'],a['wire']['tip_changes'])


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('--wires',type=int,default=80)
    p.add_argument('--length-mm',type=float,default=2)
    p.add_argument('--cap-wires',type=int,default=1000000)
    p.add_argument('--change-min',type=float,default=5)
    p.add_argument('--harsh',type=float,default=.1)
    p.add_argument('--recovery',type=float,default=.85)
    p.add_argument('--days',type=float,default=30)
    result=evaluate(**vars(p.parse_args()))
    check(result)
    print(json.dumps(result,ensure_ascii=False,indent=2))
