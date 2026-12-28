"""Study 41. Read cached study 22 via studies 39-40 and emit reproducible JSON.

Run from the project root. No network or workbook writes. Units are annual 300 mm
wafer starts, except for explicitly named monthly capacity (WPM) and chip counts.
"""
from argparse import ArgumentParser
from math import ceil, floor, pi, isclose
import json
from openpyxl import load_workbook

if __package__:
    from .semiconductor_capacity import ROOT, fleet, study, layout, MEM, LOGIC
else:
    from semiconductor_capacity import ROOT, fleet, study, layout, MEM, LOGIC

WSTS_2025_USD_M = dict(logic=299547, memory=230042, micro=84867, analog=86519,
                       discrete=30728, opto=43042, sensors=20894)
SI_2025_MSI = 12973
REF_DRAM_WPM = 2070000
# Full-precision model, preserve yearly rounding at the product boundary.
def allocate(order, slots=(50000,120000,37000), utilization=.85, convert=0.0):
    """Only dedicated DDR5 excess can be converted. Efficiency is net of extra loss.
    Conversion priority is LPDDR5, then LPDDR5X. Surplus cannot be pledged twice.
    """
    if len(slots)!=3 or min(slots)<0 or not 0<utilization<=1 or not 0<=convert<=1:
        raise ValueError("Invalid gross allocation or conversion efficiency")
    need={k:order['annual_wafers'][k] for k in MEM}
    available={k:floor(v*12*utilization+1e-8) for k,v in zip(MEM,slots)}
    served={k:min(need[k],available[k]) for k in MEM}
    surplus={k:available[k]-served[k] for k in MEM}
    shortage={k:need[k]-served[k] for k in MEM}
    offer=floor(surplus['C_ram']*convert+1e-8)
    transfers={}
    for k in MEM[:2]:
        transfers[k]=min(offer,shortage[k])
        shortage[k]-=transfers[k]
        offer-=transfers[k]
    gap=sum(shortage.values())
    used=sum(transfers.values())
    if (sum(served.values())+gap+used!=sum(need.values()) or
        used>surplus['C_ram']*convert+1e-6):
        raise ArithmeticError("Product balance failed")
    return dict(slots_wpm=slots,available=available,needed=need,assigned=served,
                surplus_before_transfer=surplus,transfers=transfers,unserved=shortage,
                total_gap=gap,extra_nameplate_wpm=ceil(gap/12/utilization-1e-9),
                aggregate_balance=sum(available.values())-sum(need.values()))


def screens(order,u):
    demand=order['annual_wafers']
    phone=(order['usable_memory_GB']-order['finished_units']['C']*128)/8.4
    return dict(annual_logic=order['logic_total'],annual_memory=order['dram_total'],
                share_of_2025_si_area=order['combined']*pi*(150/25.4)**2/(SI_2025_MSI*1e6),
                wpm={k:demand[k]/12/u for k in LOGIC+MEM},
                capacity_fraction_dram=order['dram_total']/(12*u*REF_DRAM_WPM),
                number_of_8_4GB_phones=phone, mobile_GB=phone*8.4,
                silicon_MSI=order['combined']*pi*(150/25.4)**2/1e6,
                no_credit_dram_wpm=order['dram_total']/(12*u),
                no_credit_logic_wpm=order['logic_total']/(12*u),
                pooled_gap_by_fraction={str(q):max(0,order['dram_total']-floor(REF_DRAM_WPM*q*12*u+1e-8))
                                        for q in (0,.05,.1,.15)})


def drives(base, wheels=2, legs=12, die_yield=.9, annual_spares=0):
    """Single reference power stage on selected axes only, no credit for used drives."""
    if not (0<=wheels<=8 and 0<=legs<=23 and 0<die_yield<=1 and annual_spares>=0):
        raise ValueError("Invalid drive assumptions")
    m,h=(base['module_new'][k] for k in ('M','H'))
    fitted=m*wheels+h*legs
    serviced=annual_spares*(base['platform']['M']*wheels+base['platform']['H']*legs)
    gross=fitted+serviced
    per=layout(6,4.36)
    wafers=ceil(gross*6/per/die_yield)
    return dict(new_M=m,new_H=h,total_axis_positions=8*m+23*h,
                selected_M=wheels*m,selected_H=legs*h,board_service=serviced,
                drivers=gross,mosfets=gross*6,per_wafer=per,annual_300mm=wafers,
                one_point_spares_boards=.01*(base['platform']['M']*wheels+base['platform']['H']*legs),
                unpriced_axes=(8-wheels)*m+(23-legs)*h)


def design(base, budget, u, spare, block=1000):
    """Smallest 64GB fraction at 0.01 percentage point precision without conversion.
    For a given mix the componentwise ceilings are necessary and sufficient.
    """
    def required(bp):
        r=study(base,'refurb',low_share=bp/10000,spare=spare)
        return [block*ceil(r['annual_wafers'][k]/(12*u*block)-1e-10) for k in MEM]
    if sum(required(10000))>budget:
        return dict(feasible=False,required_at_all_64=required(10000))
    lo,hi=-1,10000
    while hi-lo>1:
        mid=(lo+hi)//2
        if sum(required(mid))<=budget:
            hi=mid
        else:
            lo=mid
    if hi and sum(required(hi-1))<=budget:
        raise ArithmeticError("Nonminimal tier share")
    return dict(feasible=True,minimum_share=hi/10000,minimum_slots=required(hi),
                unused=budget-sum(required(hi)))


def evaluate(book,slots=(50000,120000,37000),utilization=.85, low_share=.55,
             spare=0.,convert=.8, household=False):
    row=8 if household else 6
    b=fleet(book,row)
    variants={'five':study(b,'five',spare=spare),'mixed':study(b,'refurb',low_share=low_share,spare=spare)}
    out={}
    for label,d in variants.items():
        raw=allocate(d,slots,utilization)
        excess=raw['surplus_before_transfer']['C_ram']
        short=sum(raw['unserved'][k] for k in MEM[:2])
        out[label]=dict(summary=screens(d,utilization),dedicated=raw,
                        conversion=allocate(d,slots,utilization,convert),
                        perfect_transfer=allocate(d,slots,utilization,1),
                        required_conversion_ratio=short/excess if excess else None)
    out["design_at_same_total"] = design(b,sum(slots),utilization,spare)
    out["minimum_wpm_for_selected_mix"] = {
        k:1000*ceil(variants["mixed"]["annual_wafers"][k]/(12000*utilization)-1e-10)
        for k in MEM}
    out['drive_scenarios']={'legs_and_base':drives(b),'all_axes':drives(b,8,23),
                            'base_and_half_legs':drives(b,2,6),
                            'platform_replace':drives(fleet(book,row-1)),
                            'one_percent_spares':drives(b,annual_spares=.01)}
    out['reference_inputs']=dict(wsts_millions=WSTS_2025_USD_M,utilization=utilization,
        household=household,conversion=convert,additional_module_spares=spare,share64=low_share)
    return out


def checks(book):
    if abs(sum(WSTS_2025_USD_M.values())-795640)>1:
        raise ValueError("WSTS sum")
    b=fleet(book,6)
    d=study(b,'refurb',low_share=.55)
    no=allocate(d,(0,0,0))
    cap=allocate(d,convert=1)
    dedicated=allocate(d)
    if no['total_gap']!=d['dram_total'] or cap['total_gap'] or not dedicated['total_gap']>0:
        raise ValueError("Dedicated capacity test")
    if any(allocate(d,convert=i/100)['total_gap']<allocate(d,convert=(i+1)/100)['total_gap']
           for i in range(100)):
        raise ValueError("Conversion monotonicity")
    if not (allocate(d,convert=.8426)['total_gap']==0 and allocate(d,convert=.8425)['total_gap']>0):
        raise ValueError('Transfer rounding')
    for spare,share in [(0,.5346),(.05,.6358)]:
        result=design(b,207000,.85,spare)
        if result['minimum_share']!=share:
            raise ValueError('Tier share')
        test=study(b,'refurb',low_share=share,spare=spare)
        if allocate(test,result['minimum_slots'])['total_gap']!=0:
            raise ValueError('Insufficient dedicated lines')
    if not (allocate(d,convert=.843)['total_gap']==0 and allocate(d,convert=.80)['total_gap']>0):
        raise ValueError("Conversion boundary")
    expected=(b["platform"]["M"]*2+b["platform"]["H"]*12)/10.4
    if drives(b,0,0)["annual_300mm"] or drives(b,8,23)["unpriced_axes"] or not isclose(drives(b)["drivers"],expected):
        raise ValueError("Drive basis")


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('--slots',nargs=3,type=int,metavar=('LPDDR5','LPDDR5X','DDR5'),default=[50000,120000,37000])
    p.add_argument('--utilization',type=float,default=.85)
    p.add_argument('--low-share',type=float,default=.55)
    p.add_argument('--spare',type=float,default=0.)
    p.add_argument('--convert',type=float,default=.80)
    p.add_argument('--household',action='store_true')
    path,=(ROOT/'research').glob('22_*.xlsx')
    book=load_workbook(path,data_only=True)
    checks(book)
    print(json.dumps(evaluate(book,**vars(p.parse_args())),ensure_ascii=False,indent=2))
