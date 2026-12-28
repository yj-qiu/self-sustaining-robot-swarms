"""Study 40. Read studies 22 and 39 without modification. Output JSON on stdout."""
from argparse import ArgumentParser
from functools import lru_cache
import json
from math import ceil, floor, isclose, sqrt, pi
from openpyxl import load_workbook
if __package__:
    from .control_resources import ROOT, fleet
else:
    from control_resources import ROOT, fleet

# Proxy dimensions in mm. C uses an equal-area rectangle, not a measured shape.
DIMS = {"M": (20.16, 22.21), "H": (15.71, 25.60), "C": (25, 30.8),
        "M_ram": (7.02, 5.24), "H_ram": (6.55, 5.60), "C_ram": (6.47, 5.87)}
LOGIC = ("M","H","C")
MEM = ("M_ram","H_ram","C_ram")


@lru_cache(None)
def layout(width, height, edge=3., street=.1):
    """Count full pitch rectangles on a grid. Ten offsets per axis, no reticle rules."""
    x, y = width + street, height + street
    radius = 150 - edge
    if min(width,height,radius) <= 0 or street < 0 or edge < 0:
        raise ValueError("Invalid dimensions")
    rows = ceil(radius/y)
    best = 0
    for j in range(10):
        spans = []
        for r in range(-rows, rows+1):
            top = (abs(r+j/10)+.5)*y
            if top <= radius:
                half = sqrt(radius**2-top**2)/x - .5
                if half >= 0:
                    spans.append(half)
        for k in range(10):
            best = max(best,sum(floor(w-k/10)+floor(w+k/10)+1 for w in spans))
    if not best:
        raise ValueError("Die does not fit")
    return best


def study(base, route='five', logic=.8, memory=.9, utilization=.85, hgb=128,
          h_ratio=1., spare=0., low_share=0., server='refurb', edge=3., street=.1):
    if not all(0 < v <= 1 for v in (logic, memory, utilization)) or hgb<=0 or hgb%2 or h_ratio<=0 or spare<0:
        raise ValueError("Invalid model input")
    if not 0 <= low_share <= 1 or (low_share and hgb!=128):
        raise ValueError("Use --low-share with the default 128 GB high configuration")
    hgb -= low_share*64  # Weighted per order, identical LPDDR5X dies for the two tiers
    orders = {}
    for k in ('M','H'):
        orders[k] = {'linked':base['module_new'][k], 'five':base['platform'][k]/5,
                     'refurb':base['platform'][k]/6.2}[route]
    orders["C"] = base[{"refurb": "refurb_new_year", "replace": "replace_year"}[server]]["server"]
    orders.update(M_ram=orders['M']*8,H_ram=orders['H']*hgb/2,C_ram=orders['C']*80)
    quantities = {k:n*(1+spare) for k,n in orders.items()}
    dims = dict(DIMS)
    dims['H'] = tuple(v*sqrt(h_ratio) for v in dims['H'])
    counts = {k:layout(*v,edge,street) for k,v in dims.items()}
    starts = {k:ceil(n/counts[k]/(logic if k in LOGIC else memory)) for k,n in quantities.items()}
    nominal = {k:w/12/utilization for k,w in starts.items()}
    equivalents = {k:v/(20000 if k in LOGIC else 45000) for k,v in nominal.items()}
    front, dram = (sum(starts[k] for k in group) for group in (LOGIC,MEM))
    boxes = sum(ceil(w/25) for w in starts.values())
    ideal=sum(quantities[k]*dims[k][0]*dims[k][1] for k in MEM)/(pi*150**2)
    return dict(module_policy=route,finished_units=quantities,dram_area_bound=ideal,
                usable_memory_GB=(orders['M']*16+orders['H']*hgb+orders['C']*128)*(1+spare),
                die_per_wafer=counts, annual_wafers=starts, nominal_wpm=nominal,
                fab_equivalents=equivalents,logic_total=front,dram_total=dram,
                combined=front+dram, dram_capacity_fraction=dram/(12*utilization*2070000),
                H_capacity_fraction=nominal["H"]/850000, boxes=boxes,
                unpack_exceptions=boxes*.01,unpack_recovery_hours=boxes*.01*20/60)


def screening(base):
    # Illustrative 10% capacity allocation. Keep server refresh unchanged.
    full, low = study(base), study(base,hgb=64)
    limit = .10*2070000*12*.85
    fixed = full["annual_wafers"]["C_ram"]
    mobile = full["dram_total"]-fixed
    delta = full["dram_total"]-low["dram_total"]
    fraction = (full["dram_total"]-limit)/delta
    ratio = full["finished_units"]["H"]/(full["finished_units"]["H"]+full["finished_units"]["M"])
    renewed=study(base,"refurb")
    renewed_low=study(base,"refurb",hgb=64)
    minimum_refurb=(renewed["dram_total"]-limit)/(renewed["dram_total"]-renewed_low["dram_total"])
    return dict(minimum_refurb_low_share=minimum_refurb, H_mobile_share=ratio, H_dram_share=full["annual_wafers"]["H_ram"]/full["dram_total"],
                budget_starts=limit, min_mobile_years=5*mobile/(limit-fixed),
                low_memory_fraction=fraction, max_average_H_GB=128-64*fraction,
                annual_gap_128=full["dram_total"]-limit,annual_headroom_64=limit-low["dram_total"],
                dram_share_64=low["dram_capacity_fraction"],
                dram_saving_64=delta,annual_64=low["combined"])


def fab_support():
    # Isolated OHT ring and a separate maintenance service pool. No global multiplier.
    cycle = 2*16+79.4/2
    demand = 200*cycle/3600
    return dict(loop_cycle_s=cycle, busy_vehicle_hours_per_hour=demand,
                loop_with_spare=ceil(demand/.8)+1,
                service_with_spare={str(t):ceil(1000*t/(4000/12))+1 for t in (1,2,4)})


def verify(book):
    b=fleet(book,6)
    a=study(b)
    for r,key in [('linked','mobile_new'),('five','independent_mobile_new'),
                  ('refurb','independent_mobile_refurb_new')]:
        d=study(b,r)['finished_units']
        if not isclose(d['M']+d['H'],b[key]):
            raise ValueError("Module orders do not match 39")
    if not (study(b,hgb=64)['logic_total']==a['logic_total'] and
            study(b,hgb=64)['finished_units']['H_ram']*2==a['finished_units']['H_ram'] and
            study(b,logic=.65)['logic_total']>a['logic_total'] and
            study(b,utilization=.7)['combined']==a['combined']):
        raise ValueError("Sensitivity check failed")
    benchmark=screening(b)
    for policy,k in [("five","low_memory_fraction"),("refurb","minimum_refurb_low_share")]:
        fraction=ceil(benchmark[k]*10000)/10000
        if not 0 < fraction <= 1:
            continue
        if not (study(b,policy,low_share=fraction)["dram_total"] <= 2111400 <
                study(b,policy,low_share=fraction-.0001)["dram_total"]):
            raise ValueError("10% capacity threshold mismatch")
    for k,n in a['die_per_wafer'].items():
        x,y=DIMS[k]
        # Independent four-corner membership test
        count=max(sum(((abs(i+dx/10)+.5)*(x+.1))**2+((abs(j+dy/10)+.5)*(y+.1))**2<=147**2
                      for i in range(-ceil(147/x),ceil(147/x)+1)
                      for j in range(-ceil(147/y),ceil(147/y)+1))
                  for dx in range(10) for dy in range(10))
        if n != count:
            raise ValueError("Grid check failed")
        supply = n*(.8 if k in LOGIC else .9)
        w = a['annual_wafers'][k]
        if not (w-1)*supply < a['finished_units'][k] <= w*supply:
            raise ValueError("Wafer rounding failed")


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('--logic',type=float,default=.8)
    parser.add_argument('--memory',type=float,default=.9)
    parser.add_argument('--utilization',type=float,default=.85)
    parser.add_argument('--hgb',type=int,default=128)
    parser.add_argument('--low-share',type=float,default=0,help='fraction of H at 64 GB, remainder at 128 GB')
    parser.add_argument('--h-ratio',type=float,default=1,help='H die area multiplier')
    parser.add_argument('--server',choices=['refurb','replace'],default='refurb')
    parser.add_argument('--spare',type=float,default=0,help='additional annual orders as a fraction')
    parser.add_argument('--mobile',type=int,default=100)
    parser.add_argument('--colocated',type=int,default=1)
    parser.add_argument('--edge',type=float,default=3.)
    parser.add_argument('--street',type=float,default=.1)
    options=vars(parser.parse_args())
    size=options.pop('mobile')
    sites=options.pop('colocated')
    path,=(ROOT/'research').glob('22_*.xlsx')
    wb=load_workbook(path,data_only=True)
    verify(wb)
    results={}
    for row in (5,6,7,8):
        base=fleet(wb,row,mobile=size,colocated=sites)
        results[base['scenario']]=[study(base,r,**options) for r in ('linked','refurb','five')]
    results["reference_checks_default_inputs_only"]=dict(screen=screening(fleet(wb,6)),support=fab_support())
    print(json.dumps(results,ensure_ascii=False,indent=2))
