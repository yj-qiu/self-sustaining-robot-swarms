"""Study 46. Consolidated steady-state component orders. JSON only.

Read study 22 once, reuse studies 39-42, never add sector case studies to
the global fleet. All wafer quantities are 300 mm planning equivalents.
"""
from argparse import ArgumentParser
import json
from math import ceil, floor, isclose, pi, sqrt
from openpyxl import load_workbook

if __package__:
    from .control_resources import upper_layer
    from .semiconductor_balance import ROOT, fleet, study, drives, layout, MEM, LOGIC, SI_2025_MSI
    from .dram_fab import LOT, WPM, disruption
else:
    from control_resources import upper_layer
    from semiconductor_balance import ROOT, fleet, study, drives, layout, MEM, LOGIC, SI_2025_MSI
    from dram_fab import LOT, WPM, disruption

RESERVED=(56000,128000,23000)
ROWS={'employment_refurb':6,'employment_new':5,'household_refurb':8,'household_new':7}
AXES={'lower':(2,12),'middle':(5,18),'upper':(8,23)}
SILICON_300=SI_2025_MSI*1e6/(pi*(150/25.4)**2)


def wafer(units, count, good, u):
    starts=ceil(units/count/good)
    full=ceil(starts/LOT)*LOT
    return dict(units=units, per_wafer=count, yield_fraction=good,
                raw_starts=starts, planned=full, wpm=full/(12*u),
                blocks=ceil(full/(12000*u)-1e-12)*1000)


def mos_budget(em,eh,m,h,u,per_wafer,quota=200000):
    """Hypothetical product allocation. No transfer to integrated ICs assumed."""
    full=floor(quota*12*u/LOT+1e-8)*LOT
    limit=floor(full*per_wafer*.9/6)
    def option(i,j):
        discrete=i*em+j*eh
        line=wafer(6*discrete,per_wafer,.9,u)
        return dict(M=i,H=j,discrete=discrete,integrated=(8-i)*em+(23-j)*eh,
                    starts=line['planned'],balance=full-line['planned'],
                    nominal=line['blocks'])
    return dict(quota=quota,max_channels=limit,reference=option(m,h),
                one_less_M=option(max(0,m-1),h),two_less_H=option(m,max(0,h-2)))


def check_dram(products,u):
    result={}
    for k,q in zip(MEM,RESERVED):
        def shock(wpm):
            annual=floor(wpm*12*u/LOT+1e-8)*LOT
            lost=floor(min(wpm,WPM)*12*u/LOT+1e-8)*LOT
            need=products[k]['planned']
            row=disruption(need,annual,lost,7,.01,120)
            row['routine_margin_lots']=(annual-need)//LOT
            return row
        record=shock(q)
        capacity=products[k]['blocks']
        # Above 45k WPM the largest single loss has a fixed ceiling.
        while shock(capacity)['remaining_lots']<0:
            capacity+=1000
        record.update(reserved=q,protected_wpm=capacity)
        result[k]=record
    return result


def scenario(book,row=6,u=.85,low=.67,spare=.05,axis='middle',storage=4,
             board_service=0.,moving_group=100):
    if not (0.1<=u<=1 and 0<=low<=1 and 0<=spare<=1 and 0<=board_service<=1
            and storage in (2,4,8) and axis in AXES and 1<=moving_group<=100):
        raise ValueError("Invalid input")
    base=fleet(book,row,mobile=moving_group)
    renew=row in (6,8)
    order=study(base,route='refurb' if renew else 'five',server='refurb' if renew else 'replace',
                utilization=u,low_share=low,spare=spare)
    life=6.2 if renew else 5
    relay=upper_layer()
    relay_units=(relay['regional_nodes']+relay['global_nodes'])/life*(1+spare)
    core=order['finished_units'].copy()
    core['C']+=relay_units
    core['C_ram']+=relay_units*80
    products={k:wafer(n,order['die_per_wafer'][k],.8 if k in LOGIC else .9,u)
              for k,n in core.items()}
    # One mobile SSD, two per server. Densities in Gbit per square mm.
    nand_side=sqrt(1024/14.6)
    nand=(core['M']+core['H'])*storage+core['C']*16
    products['NAND']=wafer(nand,layout(nand_side,nand_side),.9,u)

    m,h=AXES[axis]
    d=drives(base,m,h,annual_spares=board_service)
    products['MOS']=wafer(d['mosfets'],d['per_wafer'],.9,u)
    # Joint board service does not replace the position encoder by default.
    nm,nh=d['new_M'],d['new_H']
    pm,ph=base['platform']['M'],base['platform']['H']
    em,eh=nm+board_service*pm,nh+board_service*ph
    old=base['module_new']
    fixed=old['S']+old['F']
    comm=base['refurb_new_year'] if renew else base['replace_year']
    # Remaining axis positions use an integrated power stage. No external
    # MOSFETs, driver or shunt-amplifier chips are counted for those positions.
    integrated=(8-m)*em+(23-h)*eh
    channels=8*em+23*eh
    board=dict(discrete_driver=d['drivers'],current_amp=3*d['drivers'],
               integrated_driver=integrated,axis_mcu=4*em+12*eh,
               encoder=8*nm+23*nh)
    other=dict(fixed_controller=fixed,safety_mcu=fixed+nm+nh,
               camera=2*nm+4*nh,imu=nm+nh,battery_monitor=nm+nh,
               compute_pmic=core['M']+core['H'],ssd_controller=core['M']+core['H']+2*core['C'],
               mobile_radio=2*(nm+nh),fixed_phy=2*fixed,ap_controller=comm['AP'],
               switch16=comm['switch16'],switch48=comm['switch48'])
    dram=check_dram(products,u)
    classes={name:sum(products[k]['planned'] for k in keys)
             for name,keys in [('logic',LOGIC),('dram',MEM),('nand',['NAND']),('power',['MOS'])]}
    annual=sum(classes.values())
    # Area sensitivity restricted to motor electronics (one die per device
    # in this illustrative sweep). Do not add it to the eight-line subtotal.
    bounds={side:sum(wafer(n,layout(side,side),.90,u)['planned']
                     for n in board.values()) for side in (2,3,4)}
    assert isclose(integrated+d['drivers'],channels)
    assert isclose(6*d['drivers'],products['MOS']['units'])
    assert isclose(core['C_ram'],80*core['C'])
    assert isclose(core['H_ram'],(64-32*low)*core['H'])
    assert products['MOS']['raw_starts']==d['annual_300mm']
    for k,p in products.items():
        assert p['planned']%LOT==0 and 0<=p['planned']-p['raw_starts']<LOT
        assert p['planned']*p['per_wafer']*p['yield_fraction']>=p['units']-.001
        assert p['blocks']*12*u+.001>=p['planned']
    return dict(reference=base['scenario'],fleet=base['platform'],new=old,
                stock=base['stock'],relay_orders=relay_units,products=products,
                mos_budget=mos_budget(em,eh,m,h,u,d['per_wafer']),
                axis_channels=channels,board=board,single_axis_mcu=channels,other=other,
                axis_die_area_sensitivity=bounds,classes=classes,annual=annual,
                nominal_wpm=annual/(12*u),silicon_area_ratio=annual/SILICON_300,
                discrete_capacity_ratio=products['MOS']['wpm']*2.25/5600000,
                memory_capacity_ratio=(classes['dram']+classes['nand'])*2.25/(12*u*9100000),
                dram=dram,protected_dram=sum(v['protected_wpm'] for v in dram.values()),
                routine_wpm_blocks=sum(v['blocks'] for v in products.values()),
                mixed_wpm_blocks=sum(v['blocks'] for k,v in products.items() if k not in MEM)
                +sum(v['protected_wpm'] for v in dram.values()))


def evaluate(**kwargs):
    book=load_workbook(next((ROOT/'research').glob('22_*.xlsx')),data_only=True)
    try:
        cases={k:scenario(book,row,**kwargs) for k,row in ROWS.items()}
        variants={}
        for k,v in [('axis',AXES),('storage',[2,4,8]),('u',[.84,.85]),('low',[.55,.67]),
                    ('board_service',[0,.01]),('moving_group',[43,100])]:
            variants[k]={}
            for x in v:
                d=scenario(book,6,**{**kwargs,k:x})
                variants[k][x]={key:d[key] for key in ('annual','classes','protected_dram','dram',
                                   'discrete_capacity_ratio','board','other','mixed_wpm_blocks')}
        return dict(inputs=kwargs,cases=cases,variants=variants)
    finally:
        book.close()


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('--u',type=float,default=.85)
    p.add_argument('--low',type=float,default=.67)
    p.add_argument('--spare',type=float,default=.05)
    p.add_argument('--axis',choices=list(AXES),default='middle')
    p.add_argument('--storage',type=int,choices=[2,4,8],default=4)
    p.add_argument('--board-service',type=float,default=0.)
    p.add_argument('--moving-group',type=int,default=100)
    print(json.dumps(evaluate(**vars(p.parse_args())),indent=2,ensure_ascii=False))
