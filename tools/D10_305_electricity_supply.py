"""Study 51. Supply-side energy balance and independent stationary renewal orders."""
import argparse
import csv
import json
from math import isclose, isfinite
from pathlib import Path

if __package__:
    from .D10_301_electricity_demand import evaluate as demand
else:
    from D10_301_electricity_demand import evaluate as demand

# UNSD Energy Statistics Pocketbook 2026, 2023 world balance and table 49.
GROSS = 29921.2
NET_GW = 9194.8
FINAL = 91.9 / .0036
LOSSES = 7.5 / .0036
LOSS_RATE = LOSSES / GROSS
AUX = .0465  # China Electricity Statistical Yearbook 2024, table 2-40. Proxy.
# name, unit, year, stock, replacement life, optional single extension
ASSETS = [
    ('非可再生火电', 'GW', 2023, 4748.5, 35, 0),
    ('核电', 'GW', 2023, 411.1, 60, 0),
    ('可再生热力发电', 'GW', 2023, 148., 30, 0),
    ('水电机电设备', 'GW', 2023, 1445.4, 55, 10),
    ('风电', 'GW', 2023, 991.4, 25, 5),
    ('太阳能发电', 'GW', 2023, 1376.7, 25, 0),
    ('输配电线路', 'km', 2025, 86000000, 40, 0),
]


def supply(meter, auxiliary=AUX, losses=LOSS_RATE):
    if not (isfinite(meter) and meter >= 0 and auxiliary >= 0 and losses >= 0
            and auxiliary + losses < 1):
        raise ValueError('Invalid meter load or gross-based rates')
    gross = meter / (1 - auxiliary - losses)
    assert isclose(meter + gross*auxiliary + gross*losses, gross)
    return dict(meter_TWh=meter, station_TWh=gross*auxiliary, losses_TWh=gross*losses,
                gross_TWh=gross, historical_equivalent_GW=gross*NET_GW/GROSS,
                world_gross_pct=100*gross/GROSS)


def renewal(stock, life, extra, share):
    if not (0 <= share <= 1 and life > 0 and stock >= 0 and extra >= 0):
        raise ValueError('Invalid renewal inputs')
    new = stock/(life + share*extra)
    checks = new if extra else 0
    passed = checks*share
    assert isclose(stock, new*life + passed*extra)
    return dict(standard=stock/life, new=new, checked=checks, extended=passed)


def orders(share):
    return [dict(asset=name, unit=u, year=y, stock=s, life=L, extra=d,
                 share=share if d else 0, **renewal(s, L, d, share))
            for name, u, y, s, L, d in ASSETS]


def evaluate(auxiliary=AUX, share=.6):
    inputs = demand()
    cases = inputs['cases']
    base = cases['refurb']
    meter = base['gross_TWh']
    rows = orders(share)
    gen = [r for r in rows if r['unit'] == 'GW']
    totals = {k: sum(r[k] for r in gen)
              for k in ('stock', 'standard', 'new', 'checked', 'extended')}
    wind = next(r for r in gen if r['asset'] == '风电')
    thermal = gen[0]
    # A counterfactual that holds generation mix and annual use per GW fixed.
    expansion = {}
    for credit in (0, .25, .5):
        balance = supply(meter*(1-credit), auxiliary)
        ratio = balance['gross_TWh']/GROSS
        expansion[credit] = dict(**balance, extra_new_GW_year=totals['standard']*ratio,
                                 extra_with_extension_GW_year=totals['new']*ratio,
                                 total_wind_GW_year=wind['standard']*(1+ratio))
    wind_scale = {}
    for label, amount in [('standard', wind['standard']), ('new', wind['new']),
                          ('zero_credit_standard', expansion[0]['total_wind_GW_year'])]:
        wind_scale[label] = dict(capacity_pct=amount/180*100, output_pct=amount/125*100)
    return dict(
        dairy_supply_MWh_per_million_L={k: v*supply(1, auxiliary)['gross_TWh']
                                      for k, v in inputs['dairy_MWh_per_million_L'].items()},
        cases={k: supply(v['gross_TWh'], auxiliary) for k, v in cases.items()},
        auxiliary=auxiliary, losses=LOSS_RATE, conversion=supply(1, auxiliary)['gross_TWh'],
        confirmed_meter_credit_TWh=0, actual_net_increment_TWh=None,
        illustrative_meter_credit_share=expansion,
        auxiliary_test_TWh={a: supply(meter, a)['gross_TWh'] for a in (.02, AUX, .06)},
        meter_test_TWh=supply(base['if_mobile_already_at_meter_TWh'], auxiliary)['gross_TWh'],
        broad_allocation_TWh=meter*GROSS/FINAL,
        stationary_orders=rows, classified_GW=totals, unassigned_GW=NET_GW-totals['stock'],
        thermal_test_GW_per_year={L: totals['standard'] - thermal['standard'] + thermal['stock']/L
                                  for L in (30, 35, 40)},
        lines_km_per_year={L: rows[-1]['stock']/L for L in (40, 50, 60)},
        wind_scale=wind_scale, v150_20y_units_per_year=24/20,
        v150_site_MW=24*4.2, v150_units_per_year=renewal(24, 25, 5, share),
        v150_batch_first_check=dict(units=24, extended=14, replaced=10,
                                    extended_MW=14*4.2, replaced_MW=10*4.2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--auxiliary', type=float, default=AUX)
    parser.add_argument('--share', type=float, default=.6)
    parser.add_argument('--csv', type=Path)
    args = parser.parse_args()
    result = evaluate(args.auxiliary, args.share)
    if args.csv:
        with args.csv.open('w', encoding='utf-8-sig', newline='') as f:
            writer = csv.writer(f, lineterminator='\n')
            writer.writerow(['资产', '存量单位', '统计年', '存量', '更新期_年', '延寿_年',
                             '合格比例', '直接更新_单位每年', '延寿方案新造_单位每年',
                             '延寿专项评估_单位每年', '合格延寿_单位每年'])
            for row in result['stationary_orders']:
                writer.writerow([round(v, 6) if isinstance(v, float) else v
                                 for v in row.values()])
    print(json.dumps(result, indent=2, ensure_ascii=False))
