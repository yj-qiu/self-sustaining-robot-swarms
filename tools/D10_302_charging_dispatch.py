"""Study 48. Cyclic load shifting for the 100 mobile units from study 47.

Run python3 tools/D10_302_charging_dispatch.py [--csv path.csv]. Requires openpyxl
and scipy. Exact integer max flow, followed by a separate event and energy
audit. Times in the optional CSV are elapsed minutes from 21:00 local time.
"""
import argparse
import csv
import json
from fractions import Fraction as F
from math import ceil, lcm
from scipy.sparse import lil_matrix
from scipy.sparse.csgraph import maximum_flow

if __package__:
    from .D10_301_electricity_demand import load_profile, charging
else:
    from D10_301_electricity_demand import load_profile, charging

N, K, SLOTS = 100, 3, 32
L, ON, DAY = F(3,4), F(2,3), F(24)
WORK, IDLE, ETA = F(1,2), F(3,100), F(9,10)
USABLE = F('2.88') * F('.8') ** 2
BUDGET = F('1.6')  # kWh per robot, leaving 0.2432 kWh unallocated
PEAK_START = 19  # day starts 21:00, 16:00 next day is hour 19
JOBS = N*K


def read_reference():
    hours, work, idle = load_profile("M")
    assert (work, idle) == (float(WORK), float(IDLE))
    h = F(str(hours)).limit_denominator(10000)/365
    reference = charging(float(h*365),work,idle,float(ETA),3,.8)
    assert reference['energy_feasible'] and reference['smooth']['min_work']==31
    return h,reference


def spread(n,slots):
    if not slots:
        assert n==0
        return []
    return [ceil(F((i+1)*n,slots))-ceil(F(i*n,slots)) for i in range(slots)]


def waves(ports,off=25):
    """Off-peak sessions first, then remaining sessions in the peak window."""
    eligible=min(JOBS,ports*off)
    q=spread(eligible,off)+spread(JOBS-eligible,SLOTS-off)
    assert len(q)==SLOTS and max(q)<=ports and sum(q)==JOBS
    return q


def load(starts,kw,on=ON):
    # Integrate exact charging intervals, including wrap-around at 21:00.
    events={F(h):0 for h in range(25)}
    for t in starts:
        for offset in (0,-DAY):
            a,b=max(F(0),t+offset),min(DAY,t+offset+on)
            if a<b:
                events[a]=events.get(a,0)+1
                events[b]=events.get(b,0)-1
    times=sorted(events)
    hourly=[F(0)]*24
    active=peak=other=0
    for t,u in zip(times,times[1:]):
        active+=events[t]
        hourly[(21+int(t))%24]+=active*(u-t)*kw
        if t>=PEAK_START:
            peak=max(peak,active)
        else:
            other=max(other,active)
    assert active+events[DAY]==0 and sum(hourly)==JOBS*on*kw
    return dict(peak_kWh=sum(hourly[16:21]),peak_kW=peak*kw,other_kW=other*kw,
                daily_kWh=sum(hourly),hourly_kWh=hourly)


def solve(q,h,net,limit):
    # One job between successive dock visits. Fixed idle power is deducted
    # first. The remaining energy is expressed in equivalent work hours.
    start=[i for i,n in enumerate(q) for _ in range(n)]
    end=[start[(i+N)%JOBS]+SLOTS*(i>=JOBS-N) for i in range(JOBS)]
    hours=[(net-IDLE*((b-a)*L-ON))/(WORK-IDLE) for a,b in zip(start,end)]
    target=h*N/SLOTS
    scale=lcm(L.denominator,target.denominator,*(x.denominator for x in hours))
    assert sum(hours)==h*N and min(hours)>0 and h*N*scale<2**31
    carry=int((limit-net)/(WORK-IDLE)*scale)  # round storage capacity down
    assert carry>=0
    first=JOBS+1
    sink=first+SLOTS
    g=lil_matrix((sink+1,sink+1),dtype='int64')
    for i,(a,b,d) in enumerate(zip(start,end,hours)):
        g[0,i+1]=int(d*scale)
        # Unspent energy travels with this unit, never across units.
        g[i+1,(i+N)%JOBS+1]=carry
        for u in range(a+1,b):
            g[i+1,first+u%SLOTS]=int(L*scale)
    for s in range(SLOTS):
        g[first+s,sink]=int(target*scale)
    ans=maximum_flow(g.tocsr(),0,sink)
    if ans.flow_value!=h*N*scale:
        return None
    # Pack work into 31 full lanes plus a short final lane in each slot.
    # Each piece may wrap once, with the two parts disjoint (duration <= L).
    flow=ans.flow
    work=[[] for _ in range(N)]
    docks=[[] for _ in range(N)]
    for i,a in enumerate(start):
        docks[i%N].append(a*L)
    for s in range(SLOTS):
        cursor=F(0)
        for i in range(JOBS):
            dur=F(int(flow[i+1,first+s]),scale)
            if not dur:
                continue
            p=cursor%L
            work[i%N].append((s*L+p,s*L+min(p+dur,L)))
            if p+dur>L:
                work[i%N].append((s*L,s*L+p+dur-L))
            cursor+=dur
        assert cursor==target
    return docks,work


def audit(plan,h,net,limit,on=ON):
    """Rebuild individual timelines without access to flow variables."""
    docks,work=plan
    events={F(0):0,DAY:0}
    swings=[]
    rows=[]
    for i,(visits,runs) in enumerate(zip(docks,work)):
        assert len(visits)==K and sum(b-a for a,b in runs)==h
        actions=[(t,t+on,'charge') for t in visits]+[(t+on,t+on+F(1,12),'turn') for t in visits]
        actions.extend((a,b,'work') for a,b in runs)
        last=F(0)
        charge=F(0)
        levels=[charge]
        local=[]
        for a,b,mode in sorted(actions):
            assert last<=a<b<=DAY
            charge-=(a-last)*IDLE
            levels.append(charge)
            initial=charge
            if mode=='work':
                events[a]=events.get(a,0)+1
                events[b]=events.get(b,0)-1
                charge-=(b-a)*WORK
            elif mode=='charge':
                charge+=net
            else:
                charge-=(b-a)*IDLE
            levels.append(charge)
            local.append((i+1,mode,float(a*60),float(b*60),initial,charge))
            last=b
        charge-=(DAY-last)*IDLE
        assert charge==0 and max(levels)-min(levels)<=limit<=USABLE
        swings.append(max(levels)-min(levels))
        offset=(USABLE-min(levels)-max(levels))/2
        for idx,mode,a,b,before,after in local:
            rows.append((idx,mode,a,b,float(before+offset),float(after+offset),float(offset)))
    concurrent=[]
    active=0
    for t in sorted(events):
        active+=events[t]
        if t<DAY:
            concurrent.append(active)
    assert active==0 and min(concurrent)>=31
    return dict(min_work=min(concurrent),max_work=max(concurrent),
                swing_kWh=max(swings),margin_kWh=USABLE-max(swings)),rows


def quarter_tasks(ports,minutes):
    """Non-preemptible tasks of 15 min. Exactly 30 per robot per day.
    Flow lower bounds reserve a minimum job count between successive visits.
    With three visits, the cyclic energy swing is the fixed charge increment
    plus the maximum absolute deviation of one interval's use from that increment.
    """
    on=F(minutes,60)
    occupied=on+F(1,12)
    h=F(15,2)
    kw=(h*WORK+(DAY-h)*IDLE)/K/on/ETA
    net=on*(kw*ETA-IDLE)
    start=[(i//ports)*occupied for i in range(JOBS)]
    end=[start[(i+N)%JOBS]+DAY*(i>=JOBS-N) for i in range(JOBS)]
    assert start[-1]+on<=PEAK_START and start[-1]+occupied<=DAY
    low,high=[],[]
    for a,b in zip(start,end):
        possible=[v for v in range(31)
                  if abs(net-IDLE*(b-a-on)-(WORK-IDLE)*v/4)<=BUDGET-net]
        low.append(min(possible))
        high.append(max(possible))
    first=N+JOBS+1
    sink=first+96+1
    g=lil_matrix((sink+1,sink+1),dtype='int64')
    for r in range(N):
        g[0,r+1]=30-sum(low[r::N])
    for i,(a,b) in enumerate(zip(start,end)):
        g[0,N+i+1]=low[i]
        g[1+i%N,N+i+1]=high[i]-low[i]
        for u in range(ceil((a+occupied)*4),int(b*4)):
            g[N+i+1,first+u%96]=1
    for s in range(96):
        g[first+s,sink]=31
        g[first+s,sink-1]=1
    g[sink-1,sink]=24
    ans=maximum_flow(g.tocsr(),0,sink)
    assert ans.flow_value==3000
    runs=[[] for _ in range(N)]
    for i in range(JOBS):
        for s in ans.flow.getrow(N+i+1).indices:
            if first<=s<first+96 and ans.flow[N+i+1,s]>0:
                runs[i%N].append((F(int(s)-first,4),F(int(s)-first+1,4)))
    docks=[start[i::N] for i in range(N)]
    checks,rows=audit((docks,runs),h,net,BUDGET,on)
    profile=load(start,kw,on)
    assert profile['peak_kWh']==0 and profile['other_kW']==ports*kw
    return dict(ports=ports,charge_minutes=minutes,draw_kW=kw,delivered_kW=kw*ETA,
                daily_kWh=profile['daily_kWh'],max_kW=profile['other_kW'],
                pre_peak_margin_min=(PEAK_START-start[-1]-on)*60,
                **checks),rows


def evaluate(csv_path=None):
    h,ref=read_reference()
    per_day=h*WORK+(DAY-h)*IDLE
    net=per_day/K-ON*IDLE
    kw=per_day/K/ON/ETA
    base=load([DAY*i/JOBS for i in range(JOBS)],kw)
    assert abs(float(base['daily_kWh'])-ref['grid_kWh_day'])<1e-8
    profiles={'uniform':base}
    results=[]
    for ports in (10,11,12):
        for off in sorted({25,ceil(JOBS/ports)}):
            q=waves(ports,off)
            plan=solve(q,h,net,BUDGET)
            assert plan is not None
            checks,records=audit(plan,h,net,BUDGET)
            flat=sorted(t for visits in plan[0] for t in visits)
            assert [flat.count(s*L) for s in range(SLOTS)]==q
            profile=load(flat,kw)
            assert profile['daily_kWh']==base['daily_kWh']
            if off==25:
                profiles[str(ports)]=profile
            results.append(dict(ports=ports,early_slots=off,counts=q,**checks,
                                zero_end_minutes=(DAY-flat[-1]-ON)*60,
                                shifted_kWh=base['peak_kWh']-profile['peak_kWh'],
                                peak_kWh=profile['peak_kWh'],peak_kW=profile['peak_kW'],
                                other_kW=profile['other_kW']))
    # Comparative run with no energy carried across successive visits.
    no_carry=solve(waves(12),h,net,net)
    discrete=[]
    for n,minutes in [(10,33),(12,40)]:
        info,rows=quarter_tasks(n,minutes)
        discrete.append(info)
        if n==10 and csv_path:
            with open(csv_path,'w',newline='',encoding='utf-8') as f:
                writer=csv.writer(f,lineterminator='\n')
                writer.writerow(['robot','dock','state','start_min_since_21','end_min_since_21',
                                 'start_usable_kWh','end_usable_kWh','initial_usable_kWh'])
                for idx,mode,a,b,*energy in rows:
                    dock=(idx-1)%n+1 if mode!='work' else ''
                    writer.writerow([idx,dock,mode,int(a),int(b),*energy])
    return dict(quarter_hour_tasks=discrete,daily_work_h=h*N,port_grid_kW=kw,charge_increment_kWh=net,
                no_carry_feasible=no_carry is not None,profiles=profiles,results=results)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--csv',help='Optional 10-port schedule for 15-minute tasks, excluding idle periods')
    print(json.dumps(evaluate(p.parse_args().csv),default=float,indent=2))
