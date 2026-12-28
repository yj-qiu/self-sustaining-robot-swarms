"""Study 50. Four-week finish-grinding dispatch. Python standard library only.

Source: Venter (2008), tables 13, 14 and 16. The continuous 16:00-21:00
window, exact maintenance times and constant withdrawals are design cases.
All times are local. Positive load reduction = reference minus rescheduled.
"""
import argparse
import csv
import json
from fractions import Fraction as F
from math import ceil

DAYS = 28
RATE, TARGET = 110, 1950
MW = F('5.75')
HISTORICAL = [3.940, 4.026, 3.873, 3.946, 4.343]
MAINTENANCE_DAYS = {1, 15}  # Mondays with a scheduled shutdown
SHIFT_DAYS = [d for d in range(1, DAYS+1) if (d-1)%7 < 5 and d not in MAINTENANCE_DAYS]
INITIAL, FLOOR, CEILING = 18000, 14400, 22800
NEEDED = F(DAYS*TARGET, RATE)
REGULAR = (NEEDED - 2*10 - 4*(21+20)) / len(SHIFT_DAYS)


def interval(day, shifted):
    """One contiguous stop each day. Maintenance includes the whole peak."""
    if day in MAINTENANCE_DAYS:
        return 'maintenance', F(7), F(21)
    if (day-1)%7 >= 5:
        return 'weekend', F(12), F(15 if day%7==6 else 16)
    end=F(21 if shifted else 16)
    return 'ordinary', end-(24-REGULAR), end


def simulate(shifted):
    stock=F(INITIAL)
    lo=hi=stock
    outputs=[]
    for d in range(1,DAYS+1):
        kind,a,b=interval(d,shifted)
        for hr in range(24):
            # Integrate through every stop and restart, including partial hours.
            points=sorted({F(hr), F(hr+1)} | {t for t in (a,b) if hr<t<hr+1})
            production=F(0)
            for left,right in zip(points,points[1:]):
                supply=0 if a<=left<b else RATE
                stock+=(supply-F(TARGET,24))*(right-left)
                production+=supply*(right-left)
                lo=min(lo,stock)
                hi=max(hi,stock)
            outputs.append((d,kind,hr,production,stock,production*MW/RATE))
    assert lo>=FLOOR and hi<=CEILING and stock==INITIAL
    assert sum(x[3] for x in outputs)==TARGET*DAYS
    assert sum(x[-1] for x in outputs)==NEEDED*MW
    return dict(min_t=lo,max_t=hi,swing_t=hi-lo,low_margin_t=lo-FLOOR,
                high_margin_t=CEILING-hi,final_t=stock,energy_MWh=NEEDED*MW),outputs


def capacity(plant,overlap=True,daily=False,extra_weekday_h=0):
    """Upper bounds, not dispatch credits. Weekend hours already include losses."""
    if plant=='C':
        q,order,maintenance,weekend=110,1950,26,4*(21+20)
    elif plant=='D':
        q,order,maintenance,weekend=150,3600,8,8*23
    else:
        raise ValueError('Unknown case')
    if not 0<=extra_weekday_h<=2:
        raise ValueError('Additional downtime outside peak must lie in [0,2] hours')
    blocks=maintenance//(13 if plant=='C' else 8)
    free=(20*23 + weekend - maintenance)
    hours=free-20*5+(5*blocks if overlap else 0)-20*extra_weekday_h
    if daily:
        hours-=weekend-8*18
    return dict(available_before_shift_h=free,unshifted_balance_t=free*q-DAYS*order,
                min_unshifted_rate_tph=DAYS*order/free,
                available_h=hours,capacity_margin_t=q*hours-DAYS*order,
                min_rate_tph=DAYS*order/hours,continuous_daily_limit_t=q*hours/DAYS)


def battery(power_mw, health=.8):
    """The same five-hour AC service, with dedicated battery units."""
    if power_mw<=0 or not 0<health<=1:
        raise ValueError('Check power and capacity retention')
    out=power_mw*5
    nominal=out/(health*.9*.95)
    count=max(ceil(nominal/5.015),ceil(power_mw/2.52))
    return dict(AC_MWh=out,nominal_MWh=nominal,units=count,installed_MWh=count*5.015,
                charge_MWh=out/.9,loss_MWh=out/.9-out)


def assess():
    reference,b=simulate(False)
    shifted,c=simulate(True)
    rows=[]
    for x,y in zip(b,c):
        d,kind,hr=x[:3]
        peak=(d-1)%7<5 and 16<=hr<21
        delta=x[-1]-y[-1]
        if peak:
            assert y[-1]==0
            assert delta==(MW if d in SHIFT_DAYS else 0)
        else:
            assert delta<=0
        rows.append([d,kind,hr,int(peak),x[3],y[3],x[4],y[4],x[5],y[5],delta])
    moved=sum(t[-1] for t in rows if t[3])
    rebound=-sum(t[-1] for t in rows if not t[3])
    assert moved==rebound==len(SHIFT_DAYS)*5*MW
    assert all(sum(t[-1] for t in rows if t[0]==d)==0 for d in range(1,DAYS+1))
    assert max(t[7]-t[6] for t in rows)==5*RATE
    assert all(t[7]>=t[6] for t in rows)
    for h in range(16,21):
        assert sum(t[-1] for t in rows if t[2]==h)==MW*len(SHIFT_DAYS)
    options={k:capacity(k) for k in ('C','D')}
    options.update(C_separate=capacity('C',False), C_daily=capacity('C',daily=True),
                   C_extra_half=capacity('C',extra_weekday_h=.5),
                   C_extra_hour=capacity('C',extra_weekday_h=1))
    return dict(days=DAYS,ordinary_h=REGULAR,required_h=NEEDED,events=len(SHIFT_DAYS),
                delivered_t=TARGET*DAYS,reference=reference,shifted=shifted,
                five_hour_draw_t=F(TARGET*5,24),early_t=5*RATE,
                relocated_MWh=moved,rebound_MWh=rebound,
                source_peak_MWh=sum(HISTORICAL),source_peak_min_MW=min(HISTORICAL),
                source_peak_mean_MW=sum(HISTORICAL)/5,
                margin_h=options['C']['available_h']-NEEDED,capacity=options,
                battery=battery(float(MW)),battery_75=battery(float(MW),.75),
                gross_period_loss_MWh=len(SHIFT_DAYS)*battery(float(MW))['loss_MWh'],
                max_extra_minutes_per_weekday=(options['C']['available_h']-NEEDED)*60/20,
                historical_floor_battery=battery(min(HISTORICAL))),rows


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--csv',help='Export the paired 672-hour dispatch')
    args=parser.parse_args()
    stats,rows=assess()
    if args.csv:
        with open(args.csv,'w',encoding='utf-8',newline='') as f:
            w=csv.writer(f,lineterminator='\n')
            w.writerow(['day','day_type','local_hour_start','weekday_peak','base_output_t',
                        'shifted_output_t','base_end_t','shifted_end_t','base_MWh',
                        'shifted_MWh','reduction_MWh'])
            w.writerows([[round(float(v),9) if isinstance(v,F) else v for v in row] for row in rows])
    print(json.dumps(stats,indent=2,default=float))
