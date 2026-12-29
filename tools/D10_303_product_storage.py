"""Study 49. Deterministic cyclic mass balance for three liquid milk fillers.

Run python3 tools/D10_303_product_storage.py [--csv path]. No external dependencies.
One tick is 1/27 minute. Material is counted in litres of finished equivalent
until the raw tank calculation. Clock time starts at local midnight.
"""
import argparse
import csv
import json
from collections import Counter, deque
from math import ceil, floor

M=27
H=60*M
DAY=24*H
FILL=12960
PALLET=960
YIELD=.98
RAW_CAP=180000
Q_CAP=24
POWER=68.3
PREHEAT=67.3
TARGET=120
SCHEMES={'battery':(0,8,16),'mixed':(8,21.5,23.5),'stock':(21.5,22.5,23.5)}


def dispatch(starts,reroute=False,lag=30):
    # Last completed pallet and first new pallet may belong to different days.
    jobs=[int(x*H) for x in starts]
    release=Counter()
    packed=Counter()
    for s in jobs:
        for i in range(1,217):
            t=(s+i*120)%DAY
            packed[t]+=1
            release[(t+lag*M)%DAY]+=1
    # Raw unloading is uniform within each 35-minute slot.
    trucks=list(range(0,1440,60))
    if reroute:
        trucks=[30,75]+list(range(120,1260,60))+[1320,1380,1425]
    assert len(trucks)==24
    arrivals=Counter()
    for a in trucks:
        for tick in range(35*M):
            arrivals[(a*M+tick)%DAY]+=1
    assert max(arrivals.values())<=1
    # Half-hour process plan. One D Base supplies 4,900 finished litres per
    # complete slot. End the last active slot with the exact residual volume.
    demand=[sum((t-s)%DAY<16*H for s in jobs)*6480 for t in range(0,DAY,H//2)]
    last=max(i for i,d in enumerate(demand) if d)
    processing=[]
    filled=processed=0
    for i,d in enumerate(demand):
        filled+=d
        goal=filled if i>=last else filled//4900*4900
        processing.append(divmod(goal-processed,4900))
        processed=goal
    assert processed==filled==622080
    assert all(0<=n+(r>0)<=5 for n,r in processing)
    inter=raw2=0
    i_min=i_max=a_min=a_max=0
    raw=stock=0
    # Raw stock is represented in 35*M subdivisions of a finished litre.
    raw_min=raw_max=lo=hi=0
    logs=[]
    peak=[]
    kwmax=0
    for t in range(DAY):
        n=sum((t-s)%DAY<16*H for s in jobs)
        warming=sum((s-t)%DAY in range(1,H//2+1) for s in jobs)
        grid=POWER*n+PREHEAT*warming
        if 16*H<=t<21*H:
            peak.append(grid)
        kwmax=max(kwmax,grid)
        stock+=release[t]
        hi=max(hi,stock)
        if t%(20*M)==0:
            stock-=9
        lo=min(lo,stock)
        full,part=processing[t//(H//2)]
        module=H//2
        residual=min(4900,max(0,part*module-4900*(t%module)))
        # Exact within-tick volume integration for the final partial run.
        v=full*4900+residual
        if t%(5*M)==0:
            logs.append([t//M,n,warming,round(grid,2),raw/(35*M)/YIELD,stock,raw2/(35*M*module)/YIELD,inter/module])
        inter+=v-n*8*module
        raw2+=25920*arrivals[t]*module-v*35*M
        i_min=min(i_min,inter)
        i_max=max(i_max,inter)
        a_min=min(a_min,raw2)
        a_max=max(a_max,raw2)
        raw+=25920*arrivals[t]-n*8*35*M
        raw_min=min(raw,raw_min)
        raw_max=max(raw,raw_max)
    assert stock==raw==inter==raw2==0 and sum(release.values())==648
    for line in logs:
        line[4]=round(line[4]-raw_min/(35*M)/YIELD,3)
        line[5]-=lo
        line[6]=round(line[6]-a_min/(35*M*module)/YIELD,3)
        line[7]=round(line[7]-i_min/module,3)
    # Earliest released pallets ship first. Carry the prior day into midnight.
    before=[]
    for t in sorted(release):
        before.extend([t-DAY]*release[t])
    fifo=deque(before[lo:] if lo else [])
    wait=[]
    q=0
    occupied=deque()
    for t in range(-lag*M,DAY):
        while occupied and occupied[0]<=t:
            occupied.popleft()
        occupied.extend([t+lag*M]*packed[t%DAY])
        if t<0:
            continue
        q=max(q,len(occupied))
        fifo.extend([t]*release[t])
        if t%(20*M)==0:
            for _ in range(9):
                wait.append((t-fifo.popleft())/H+lag/60)
    assert [t-DAY for t in fifo]==(before[lo:] if lo else [])
    assert len(wait)==648 and min(wait)>=lag/60
    swing=(raw_max-raw_min)/(35*M)/YIELD
    r2=(a_max-a_min)/(35*M*module)/YIELD
    return dict(process_raw_L=r2,process_margin_L=RAW_CAP-r2,
                inter_L=(i_max-i_min)/module,process_slots=processing,
                starts=starts,regular_slots=hi-lo,quarantine=q,
                raw_swing_L=swing,raw_margin_L=RAW_CAP-swing,
                fill_to_dispatch_h=max(wait),mean_fill_to_dispatch_h=sum(wait)/648,
                peak_kW=max(peak),daily_max_kW=kwmax,
                extra_intervention_kW=2*POWER-max(peak),
                daily_production_L=648*PALLET),logs


def battery(kw,health=.8,eff=.90):
    e=kw*5
    deliverable=229*health*.90*.95
    n=max(ceil(e/deliverable),ceil(kw/110))
    return dict(cabinets=n,ac_out=e,loss=e*(1/eff-1),charge=e/eff,
                minimum_nominal_kWh=e/(health*.90*.95),
                kWh=229*n,kW=110*n,tonnes=2.9*n,remaining_kWh=n*deliverable-e,
                variable_cost_USD=n*(229*253+110*968))


def compare(days=90,free=0,volume=5,sec=55.8):
    if not (1<=days<=365 and free>=0 and volume>0 and sec>=0):
        raise ValueError('Check number of events, spare slots, volume and cold-store intensity')
    cases={}
    series={}
    for idx,(name,start) in enumerate(SCHEMES.items()):
        r,series[name]=dispatch(start,name=='stock')
        if idx==0:
            base=r['regular_slots']
        extra=r['regular_slots']-base
        new=max(0,extra-free)
        batt=battery(TARGET-60*idx)
        cold=new*volume*sec
        r.update(extra_slots=extra,new_slots=new,battery=batt,
                 cold_kWh_year=cold,annual_extra_kWh=cold+days*batt['loss'],
                 cold_avg_kW=cold/8760,
                 peak_headroom_kW=r['extra_intervention_kW']-60*idx,
                 aged75_cabinets=battery(TARGET-60*idx,.75)['cabinets'])
        if idx:
            saved=cases['battery']['battery']['variable_cost_USD']-batt['variable_cost_USD']
            allow=days*(battery(TARGET)['loss']-batt['loss'])
            resized=60*idx*(5/(.8*.90*.95)*253+968)
            r.update(resized_variable_USD=resized,resized_USD_per_extra_slot=resized/extra,
                     variable_capex_ceiling_USD=saved,
                     per_new_slot_USD=saved/new if new else None,
                     max_new_slots_energy=floor((allow+1e-8)/(sec*volume)) if sec else None)
        cases[name]=r
    return dict(cases=cases,regular_raw_stock_case=dispatch(SCHEMES['stock'])[0],
                one_hour_hold={k:dispatch(v,k=='stock',60)[0] for k,v in SCHEMES.items()},
                annual_events=days,spare_slots=free,volume_m3_per_slot=volume,sec=sec),series


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--days',type=int,default=90)
    p.add_argument('--free',type=int,default=0)
    p.add_argument('--volume',type=float,default=5)
    p.add_argument('--sec',type=float,default=55.8)
    p.add_argument('--csv')
    args=p.parse_args()
    result,data=compare(args.days,args.free,args.volume,args.sec)
    if args.csv:
        with open(args.csv,'w',encoding='utf-8',newline='') as f:
            w=csv.writer(f,lineterminator='\n')
            w.writerow(['case','local_time','running','preheating','filler_kW',
                        'continuous_raw_L','released_pallets_after_dispatch',
                        'scheduled_raw_L','intermediate_L'])
            for k,rows in data.items():
                for t,*row in rows:
                    w.writerow([k,f'{t//60:02}:{t%60:02}',*row])
    print(json.dumps(result,indent=2))
