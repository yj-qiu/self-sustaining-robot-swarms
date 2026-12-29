"""Build study 37 using Python, openpyxl and headless LibreOffice. No network needed."""
from pathlib import Path
import subprocess,tempfile,shutil
from openpyxl import load_workbook, Workbook
from openpyxl.styles import Alignment,Font,PatternFill
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.utils import get_column_letter as col

root=Path(__file__).resolve().parents[1]
res=root/'systems/control'
def source(folder,number):
    return load_workbook(next(folder.glob(f'{number}_*.xlsx')),data_only=True)
book=Workbook();book.remove(book.active)
def paint(cell,color,fg='1E4055',align='left',bold=False):
    cell.fill=PatternFill('solid',fgColor=color)
    cell.font=Font(name='Microsoft YaHei',size=10,color=fg,bold=bold)
    cell.alignment=Alignment(vertical='center',horizontal=align,wrap_text=True)
def banner(w,i,end,text,bg='17425C'):
    w.merge_cells(start_row=i,end_row=i,start_column=1,end_column=end)
    cell=w.cell(i,1,text);paint(cell,bg,'FFFFFF','left',True);w.row_dimensions[i].height=32
def page(name,heading,desc,fields='项目|数值|单位|计算边界与依据',width=(29,19,17,69)):
    w=book.create_sheet(name);w.freeze_panes='B5';w.sheet_view.showGridLines=False;w.sheet_view.zoomScale=85
    w.sheet_properties.pageSetUpPr.fitToPage=True
    w.page_setup.orientation='landscape';w.page_setup.fitToWidth=1;w.page_setup.fitToHeight=1
    for j,k in enumerate(width,1):w.column_dimensions[col(j)].width=k
    banner(w,1,len(width),heading);banner(w,2,len(width),desc,'355D72')
    for j,k in enumerate(fields.split('|'),1):paint(w.cell(4,j,k),'147568','FFFFFF','center',True)
    w.row_dimensions[4].height=32
    return w
def row(w,i,vals):
    w.row_dimensions[i].height=32
    for j,v in enumerate(vals,1):
        cell=w.cell(i,j,v)
        if cell.data_type=='f' or isinstance(v,(float,int)):
            paint(cell,'E1F3EF' if cell.data_type=='f' else 'ECF1F6','0C6256' if cell.data_type=='f' else '1E4055','center')
            cell.number_format='#,##0.00' if cell.data_type=='f' else 'General'
        else:paint(cell,'EFF4F7' if i%2 else 'F7F9FB')
def rows(w,items,start=5):
    for i,item in enumerate(items,start):
        row(w,i,item[:4])
        if len(item)>4:
            low,high=item[4]
            paint(w[f'B{i}'],'FFF1C7','154E8C','center',True)
            d=DataValidation(type='decimal',operator='between',formula1=str(low),formula2=str(high),allow_blank=False,showErrorMessage=True)
            w.add_data_validation(d);d.add(f'B{i}')
from itertools import product
from math import isclose
world=source(root/'sectors/A03-dairy/model','A03-002')['区域调运']
reg=source(res,'S01-010')
vol=reg['交付与互援']['B8'].value
speed=reg['区域条件']['B10'].value
delay=reg['区域条件']['B24'].value
assert (vol,speed,delay)==(11520,9800,135)
seqs=[''.join(s) for s in product('AB',repeat=4)]
def need(s,region,lag):
    # Every interval consumes continuously. The minimum is just before a truck or at close.
    times=[(i+1)*vol*60/speed+delay+lag for i in range(4)]+[480]
    return max(t*speed/60-vol*s[:i].count(region) for i,t in enumerate(times))
cases=[(3,3,0),(5,5,0),(5,5,15),(5,6,15)]
def test(a,b,d):
    return sum(need(s,'A',d)<=a*vol and need(s,'B',d)<=b*vol for s in seqs)
assert [test(*x) for x in cases]==[0,6,0,6]
w=page('双区互援','37    /    跨区域承诺与库存     ·     2026-12-27','两处产线同时停 8 小时，争用同一条备用线。黄格可调，绿色为结果。固定车次、整车交付、同路程，无跨仓二次转运。')
rows(w,[
 ('单区需求',speed,'升/小时','第 35 册「区域条件」B10。两处需求相同。'),
 ('备用线净增量',speed,'升/小时','同一能力全网只记一次。'),
 ('每车载量',vol,'升','第 35 册「交付与互援」B8，每车 12 托。'),
 ('装车至验收',delay,'分钟','第 35 册「区域条件」B24，两地等时。'),
 ('停机窗口',480,'分钟','第 35 册邻厂替供案例扩为双区同时停机。'),
 ('甲区初始整车数',5,'车','第 35 册单区基线为 3 车。',(0,30)),
 ('乙区初始整车数',5,'车','可改为 6 车，对比 15 分钟延迟情景。',(0,30)),
 ('额外动员等待',15,'分钟','从故障到备用线开始提供增量的等待。0–60 分内均有 4 车到达。',(0,60)),
 ('相邻批次间隔','=B7*60/B6','分钟','从零集货，每车只分给一地。'),
 ('可验收车次','=INT((B9-B8-B12)/B13)','车','不计途中与未确认交付的货。'),
 ('两区合计余额','=(B10+B11+B14)*B7-2*B5*B9/60','升','仅为结算时点总量，负数表示净短缺。'),
 ('可行派单序列',"=SUM('逐车验证'!F5:F20)",'条','遍历四车的 16 种整车分配，任一到货前短缺即淘汰。'),
 ('最少初始整车总数',"=MIN('逐车验证'!G5:G20)",'车','允许提前调整两地库存分布，现场库存不能动态共用。'),
 ('最有利分配下需额外补量',"=MIN('逐车验证'!H5:H20)",'升','按可拆分的期初库存计算，假设可把补量预置在需要的地点。')])
for rule in w.data_validations.dataValidation:
    if str(rule.sqref) in ('B10','B11'):rule.type='whole'
w=page('逐车验证','01    /    按每车到达时刻与期末核对库存','按前后顺序，A 为甲区，B 为乙区。必要库存取四次到货前和第 480 分钟五个时点的最大累计缺口。F 列 1 表示两区均未断供。',
       '派单序列|甲需库存 L|乙需库存 L|甲最小余量 L|乙最小余量 L|连续可供|初始整车合计|额外预置 L',[15,17,17,17,17,14,16,17])
p="'双区互援'!"
def requirement(seq,region):
    terms=[]
    for j in range(5):
        time=f'({p}B8+{p}B12+{j+1}*{p}B13)' if j<4 else p+'B9'
        terms.append(f'{time}*{p}B5/60-{seq[:j].count(region)}*{p}B7')
    return '=ROUND(MAX('+','.join(terms)+'),6)'
for i,seq in enumerate(seqs,5):
    row(w,i,[seq,requirement(seq,'A'),requirement(seq,'B'),f'={p}B10*{p}B7-B{i}',f'={p}B11*{p}B7-C{i}',
        f'=IF(MIN(D{i},E{i})>=0,1,0)',f'=ROUNDUP(B{i}/{p}B7,0)+ROUNDUP(C{i}/{p}B7,0)',f'=MAX(0,-D{i})+MAX(0,-E{i})'])
w=page('全球调拨','02    /    全球全脂乳粉跨区平衡','第 17 册「区域调运」E14:E19 的净调出量快照。正为可调出，负为需求缺口，口径为目的地净重。')
rows(w,[(world[f'B{i}'].value,world[f'E{i}'].value,'千吨/年',f'第 17 册 E{i}，基于 2022—2024 年均值的设计布局。') for i in range(14,20)])
rows(w,[
 ('调出合计','=SUMIF(B5:B10,">0")','千吨/年','仅正值。'),
 ('调入合计','=-SUMIF(B5:B10,"<0")','千吨/年','仅负值的绝对量。'),
 ('大洋洲份额','=B10/B11*100','%','设计中的跨区净供给份额。'),
 ('大洋洲可调出量降幅',.1,'比例','其他地区产能和本地需求不变。',(0,1)),
 ('新净缺口','=MAX(0,B12-B11+B10*B14)','千吨/年','其余来源已全部承诺，调换接收方不能消除差额。'),
 ('新增发运需求','=B15/0.99','千吨/年','若由新产能补足，按 1% 运输损耗倒算。'),
 ('净缺口累计 30 天','=B15*1000*30/365','吨','平滑流量、无改线且无法补产的压力情景。')],11)
w=page('信息负荷','03    /    全球摘要消息规模','此页仅估算状态摘要，参数均为场景设定。未计事件、复制、时序索引、推理、优化求解与链路开销。')
rows(w,[
 ('区域数',10000,'个','调度分区假设。',(1,10000000)),
 ('每区活跃记录',1000,'条','按品种与时间窗合并。',(1,10000000)),
 ('每条字节',256,'字节','仅应用数据。',(1,1000000)),
 ('刷新间隔',15,'分钟','常规批量刷新，紧急事件另行推送。',(0.01,1440)),
 ('每轮记录','=B5*B6','条','各区错峰发送。'),
 ('平均记录率','=B9/B8/60','条/秒','平均值不代表同步重连峰值。'),
 ('每日原始量','=B9*B7*1440/B8/10^9','GB/天','十进制。'),
 ('全部积压 1 日后追平预算',30,'分钟','追平期间仍接收日常数据。',(1,1440)),
 ('恢复期所需处理率','=B10*(1+1440/B12)','条/秒','全量回传的压力上界情景，不覆盖重试。')])
filename='S01-012_跨区域供给承诺与恢复试算_v0.1.xlsx'
with tempfile.TemporaryDirectory() as temp:
    d=Path(temp);(d/'out').mkdir()
    for i,(a,b,lag) in enumerate(cases):
        for j,v in enumerate((a,b,lag),10):book['双区互援'][f'B{j}']=v
        book.save(d/f'{i}.xlsx')
    subprocess.run(['soffice','--headless','--convert-to','xlsx','--outdir',str(d/'out'),*map(str,d.glob('*.xlsx'))],check=True,timeout=330)
    for i,case in enumerate(cases):
        x=load_workbook(d/'out'/f'{i}.xlsx',data_only=True)
        assert all(c.data_type!='e' for sh in x for r in sh.rows for c in r)
        assert x['双区互援']['B16'].value==test(*case)
        assert isclose(x['全球调拨']['B15'].value,world['E19'].value*.1)
        for j,seq in enumerate(seqs,5):
            for site,key in [('A','B'),('B','C')]:
                assert isclose(x['逐车验证'][f'{key}{j}'].value,need(seq,site,case[2]),abs_tol=1e-5)
        print(case,[x['双区互援'][f'B{r}'].value for r in range(15,19)])
    shutil.copyfile(d/'out'/'2.xlsx',res/filename)
