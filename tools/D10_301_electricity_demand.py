"""Study 47. Annual end-use electricity and one periodic mobile charging schedule.
Input stocks are a test case. Dedicated and shared chip capacity are distinct.
"""
import argparse
import json
from math import ceil, isclose

if __package__:
    from .S01_301_control_resources import EXAMPLE, ROUTES, YEAR, fleet, load_profile, kwh
    from .G10_307_semiconductor_plan import scenario
else:
    from S01_301_control_resources import EXAMPLE, ROUTES, YEAR, fleet, load_profile, kwh
    from G10_307_semiconductor_plan import scenario

# Schneider Electric Research Institute, Powering Silicon, App. B1 (kWh
# per 300 mm-equivalent wafer of installed annual capacity), B6 (throughput).
CAPACITY_KWH = dict(M=1455, H=2687, C=1286, M_ram=1411, H_ram=1411,
                    C_ram=1411, NAND=757, MOS=493)
WORLD_TWH = 28600  # IEA, Electricity Mid-Year Update 2026, 2025 demand
BACKEND_KWH = 100
B2_DRAM_KWH = 1559


def chips(plan):
    """Keep the two different denominators of B1 and B6 separate."""
    wpm = {k: plan['dram'][k]['protected_wpm'] if k in plan['dram'] else v['blocks']
           for k, v in plan['products'].items()}
    assert sum(wpm.values()) == plan['mixed_wpm_blocks']
    dedicated = {k: v*12*CAPACITY_KWH[k]/1e9 for k, v in wpm.items()}
    fab = {k: v['wpm']*12*CAPACITY_KWH[k]/1e9 for k, v in plan['products'].items()}
    backend = plan['annual']*BACKEND_KWH/1e9
    return dict(dedicated_wpm=wpm, dedicated_front_TWh=dedicated, front_TWh=fab, back_TWh=backend,
                total_TWh=sum(fab.values())+backend,
                # Alternative node/capacity mappings, not extra orders.
                server_7nm_delta_TWh=plan['products']['C']['wpm']*12*(1842-CAPACITY_KWH['C'])/1e9,
                specialty_delta_TWh=plan['products']['MOS']['wpm']*12*(658-CAPACITY_KWH['MOS'])/1e9,
                H_dram_order_B2_TWh=plan['products']['H_ram']['planned']*B2_DRAM_KWH/1e9)


def charging(hours, work_kw, idle_kw, efficiency, cycles=2, health=1., nominal=2.88):
    """Divide two dock hours equally across cycles. Work starts after charging.
    Smooth arrivals vs six sequential batches per period.
    Exact event sweep, with the state at the end of one cycle carried forward.
    """
    if cycles not in (2,3) or not (0 < health <= 1 and 0 < efficiency <= 1 and nominal>0):
        raise ValueError('Invalid charging cycle')
    count, period, dock = 100, 24/cycles, 2/cycles
    usable = nominal*.8*health
    duty = hours*period/YEAR
    assert duty+dock <= period
    energy = work_kw*duty + idle_kw*(period-duty)
    # Idle on the dock is supplied directly inside the same energy budget.
    draw = energy-dock*idle_kw
    grid_kw = energy/(dock*efficiency)

    def sweep(starts):
        events = {0, period}
        for start in starts:
            events.update((start, (start+dock) % period, (start+dock+duty) % period))
        ordered = sorted(events)
        modes = []
        for lo, hi in zip(ordered, ordered[1:]):
            if hi-lo < 1e-9:
                continue
            ages = [((lo+hi)/2-start) % period for start in starts]
            modes.append((hi-lo, sum(a<dock for a in ages),
                          sum(dock<=a<dock+duty for a in ages)))
        assert isclose(sum(t*c for t,c,_ in modes), count*dock)
        assert isclose(sum(t*w for t,_,w in modes), count*duty)
        peak = max(c for _,c,_ in modes)
        return dict(ports=peak, peak_kW=peak*grid_kw, min_work=min(w for _,_,w in modes),
                    max_work=max(w for _,_,w in modes))
    return dict(task_h_cycle=duty, grid_kWh_day=count*energy*cycles/efficiency,
                grid_kW_port=grid_kw, net_kWh_cycle=draw, usable_margin_kWh=usable-draw,
                minimum_nominal_kWh=draw/(.8*health), energy_feasible=draw<=usable,
                min_health=draw/(nominal*.8),cycles=cycles, health=health,
                smooth_ports_with_5min=ceil(count*(dock+5/60)/period),
                smooth=sweep([i*period/count for i in range(count)]),
                six_batches=sweep([(i%6)*dock for i in range(count)]))


def estimate(direct, route, efficiency=.90, pue=1.54, group=100, fixed_kw=1.5):
    if not (0 < efficiency <= 1 and 1 <= pue <= 4 and 1 <= group <= 100 and fixed_kw >= .012):
        raise ValueError('Invalid efficiency, PUE, site group or equipment power')
    base = fleet(direct, route, mobile=group)
    silicon = chips(scenario(direct, route, moving_group=group))
    run, idle, work = {}, {}, {}
    for k in 'SMHF':
        n = base['platform'][k]
        hours, power, rest = load_profile(k)
        work[k] = n*hours/1e9  # billion working hours/year
        run[k] = work[k]*power
        idle[k] = n*(YEAR-hours)*rest/1e9
        assert isclose(run[k]+idle[k], n*kwh(k)/1e9)
    assert isclose(sum(run.values())+sum(idle.values()),base['whole_TWh'])
    run['S'] = work['S']*fixed_kw
    device = {k: run[k]+idle[k] for k in run}
    mobile = sum(device[k] for k in 'MH')
    losses = mobile*(1/efficiency-1)
    relay = 0  # Separate coordination example in study 39.
    server = base['server_TWh']+relay
    overhead = server*(pue-1)
    network = base['network_TWh']
    support = server+network+overhead
    gross = sum(device.values())+losses+support+silicon['total_TWh']
    assert isclose(gross,base['combined_TWh']+work['S']*(fixed_kw-load_profile('S')[1])
                   +losses+relay+overhead+silicon['total_TWh'])
    manufacturing = device['F']
    maintenance = kwh('M')*base['support']['maintenance']/efficiency/1e9
    direct = sum(device.values())+losses-manufacturing-maintenance
    assert isclose(direct+manufacturing+maintenance+support+silicon['total_TWh'],gross)
    return dict(case=base['scenario'], active_TWh=run, idle_TWh=idle,
                device_TWh=device, device_total_TWh=sum(device.values()),
                embedded_already_included_TWh=base['onboard_TWh'],
                charging_loss_TWh=losses, site_server_TWh=base['server_TWh'],
                relay_TWh=relay, server_overhead_TWh=overhead, access_TWh=network,
                external_control_TWh=support, chips=silicon, gross_TWh=gross,
                average_GW=gross*1000/YEAR, share_pct=100*gross/WORLD_TWH,
                if_mobile_already_at_meter_TWh=gross-losses,
                fixed_100W_change_TWh=work['S']*.1,
                mobile_100W_change_TWh=(work['M']+work['H'])*.1/efficiency,
                manufacturing_TWh=manufacturing, maintenance_TWh=maintenance,
                direct_meter_TWh=direct)


def evaluate(direct=EXAMPLE, **inputs):
    cases = {route:estimate(direct,route,**inputs) for route in ROUTES}
    variants = {}
    for key, values in dict(efficiency=(.85,.9,.93,1), pue=(1,1.2,1.54),
                            fixed_kw=(1,1.5,2), group=(43,100)).items():
        variants[key] = {v:estimate(direct,"refurb",**{**inputs,key:v})['gross_TWh'] for v in values}
    eta=inputs.get('efficiency',.9)
    ports = {k:charging(*load_profile("M"),eta,n,h)
             for k,n,h in [('fresh',2,1.),('aged',2,.8),('aged_three',3,.8)]}
    for port in ports.values():
        assert isclose(port['grid_kWh_day']*365,100*kwh("M")/eta)
    return dict(direct=direct,inputs=inputs,cases=cases,refurb_variants_TWh=variants,
                wheel_100=ports, dairy_MWh_per_million_L=dict(
                    conventional=50.4,automatic=62.6,difference=round(62.6-50.4,1)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--efficiency',type=float,default=.9)
    parser.add_argument('--pue',type=float,default=1.54)
    parser.add_argument('--fixed-kw',type=float,default=1.5)
    parser.add_argument('--group',type=int,default=100)
    print(json.dumps(evaluate(**vars(parser.parse_args())),indent=2,ensure_ascii=False))
