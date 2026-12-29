"""Verify the shared inputs and default results of studies 29–38. Requires openpyxl."""
from pathlib import Path
from itertools import product
from math import ceil, floor, isclose
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
def read(folder, number):
    path, = folder.glob(f'{number}_*.xlsx')
    book = load_workbook(path, data_only=True)
    for sheet in book:
        for row in sheet.rows:
            for cell in row:
                if cell.data_type == 'e':
                    raise ValueError((path.name, sheet.title, cell.coordinate, cell.value))
    return book

def check(x, y):
    if not isclose(x, y, abs_tol=1e-6, rel_tol=1e-10):
        raise ValueError(f'{x} differs from {y}')

world = read(ROOT/'sectors/A03-dairy/model','A03-002')['区域调运']
gpu, cell, plant, region, cross = [read(ROOT/'systems/control',i) for i in ('S01-003','S01-006','S01-008','S01-010','S01-012')]
for i, (horizon, count) in enumerate([(10,2),(20,8)]):
    loads = []
    for size, ms in enumerate([73,109.8,142.4,177.5,211.1],1):
        period = horizon-ceil((ms+10)*.03)
        if period>=5:
            loads.append(size*floor(.8*period/(.03*ms)))
    check(max(loads),count)
    check(gpu['配置试算'][('F5','G5')[i]].value,count)

schedule=cell['节拍与恢复']
for r,distance in enumerate((30,45,60,75),5):
    period=2*distance/.8+90
    check(schedule[f'B{r}'].value,period)
    if period<960*3600/14000:
        elapsed=600
        n=0
        while elapsed>n*960*3600/14000:
            elapsed+=period
            n+=1
        check(schedule[f'J{r}'].value,(elapsed-600)/60)
    elif schedule[f'J{r}'].value!='不追平':
        raise ValueError('Unstable transport queue')
check(cell['黑启动']['B15'].value,300+schedule['G5'].value)
check(plant['首托']['B15'].value,schedule['G5'].value/60)
check(plant['共享资源']['B6'].value,3*schedule['D5'].value)
check(plant['首托']['B17'].value,region['区域条件']['B26'].value)
check(plant['首托']['B18'].value,region['交付与互援']['B6'].value)
power=region['区域电力']
energy=plant['能源']
check(power['B10'].value,energy['B8'].value)
check(power['B11'].value,energy['B15'].value+energy['B16'].value)
check(power['B12'].value,energy['B14'].value)
check(power['B14'].value,125+energy['B22'].value+plant['首托']['B19'].value
      -plant['首托']['B16'].value-60*power['B13'].value/power['B12'].value)
check(power['B28'].value,1975+801.3*55/60+1150*3)
check(power['B29'].value,power['B28'].value/(.81*(2250-1951.3)))

inbound=region['收乳时窗']
for i in range(5,15):
    if i>=7 and inbound[f'B{i}'].value<inbound[f'F{i-2}'].value:
        raise ValueError('Tanker assigned twice')
    check(inbound[f'G{i}'].value,12000+24000*(i-5)-(inbound[f'E{i}'].value-125)*10000/60)
delivery=region['交付与互援']
trips=region['首日时序']
for i in range(12,25):
    if trips[f'D{i}'].value<trips[f'F{i-7}'].value:
        raise ValueError('Cold truck assigned twice')
check(trips['H24'].value,delivery['B15'].value)
check(delivery['B13'].value*960,delivery['B15'].value+delivery['B16'].value)
check(delivery['B15'].value,184320)

model=cross['双区互援']
check(model['B5'].value,plant['首托']['B10'].value)
check(model['B7'].value,delivery['B8'].value)
check(model['B8'].value,region['区域条件']['B24'].value)
for a,b,lag,expected in [(3,3,0,0),(5,5,0,6),(5,5,15,0),(5,6,15,6)]:
    feasible=0
    for seq in product((0,1),repeat=4):
        stock=[a*11520,b*11520]
        last=0
        ok=True
        for i,dest in enumerate((*seq,None),1):
            t=135+lag+i*11520*60/9800 if dest is not None else 480
            stock=[v-(t-last)*9800/60 for v in stock]
            ok=ok and min(stock)>=-1e-6
            if dest is not None:
                stock[dest]+=11520
            last=t
        feasible+=int(ok)
    check(feasible,expected)
check(model['B18'].value,1460)
check(cross['全球调拨']['B15'].value,world['E19'].value*.1)
check(cross['信息负荷']['B13'].value,10000000/900*49)
print('OK: control design, studies 17 and 29–37, four joint outage scenarios')
