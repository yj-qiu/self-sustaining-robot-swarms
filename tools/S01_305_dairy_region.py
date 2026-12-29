"""Build study 35 using Python, openpyxl and headless LibreOffice. No network needed."""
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
plant=source(res,'S01-008')
assert abs(plant['首托']['B17'].value-145.11683673)<1e-6
assert plant['首托']['B10'].value==9800 and plant['能源']['B14'].value==801.3
assert abs(plant['能源']['B8'].value-3610.8)<1e-6
assert abs(plant['能源']['B15'].value+plant['能源']['B16'].value-1975)<1e-6
w=page('区域条件','35    /    区域恢复      ·      乳业单链与公共支援','浅黄可改，浅绿为结果。主场景按外部电网中断后的 1,440 分钟计。仅做排程与物料平衡，未满足的条件不折算成有效产量。')
rows(w,[
 ('服务区数',20,'个','每区 720 头成年牛，基准各区分作 10 对。'),
 ('单区每日总产',12500,'升/日','样本设计值，非第 17 册全球牛群均值。'),
 ('单区留用与损失',500,'升/日','区域情景，实际按可放行净量核对。'),
 ('单区每日可供量','=B6-B7','升/日','每一对只收一次，需按取货时刻备妥。'),
 ('单链额定进料',10000,'升/小时','第 33 册，首条处理链。'),
 ('单链净产速率',9800,'升/小时','按 98% 得率。'),
 ('连续供料最少服务区数','=ROUNDUP(B9*24/B8,0)','个','按给定单产，未含供给冗余。'),
 ('单区电耗强度',62.6,'Wh/升','Shortall 等，7 场样本。可改为 42.34 对照。',(1,200)),
 ('牧场日用电参照','=B5*B6*B12/1000','kWh/日','基于总产与样本强度。'),
 ('单区平均用电','=B13/B5/24','kW','校验平均负荷，峰值另测。'),
 ('厂内可用原料',12000,'升','起算时已通过复核的存量。',(0,150000)),
 ('单程道路距离',30,'公里','从工厂到第一场及第二场返回工厂，两段取相同距离。',(1,150)),
 ('有效行驶速度',45,'公里/小时','含常规交通的计划速度。',(10,90)),
 ('车辆可发车时间',30,'分钟','相对断电时刻。',(0,600)),
 ('两次装车及场间转移',40,'分钟','装车各 15 分，加场间转场 10 分。',(15,240)),
 ('卸车与放行',30,'分钟','进入可用原料库存前，含验收；以现场有效结果为准。',(1,300)),
 ('每趟其他占用',90,'分钟','清洁、回位、调度和再发车准备。',(0,300)),
 ('区域电源接管时刻',180,'分钟','按各负荷均可获得供电的最晚时间，最早在第 125 分钟转接。',(125,600)),
 ('新托放行等待',30,'分钟','相对首托进入隔离位；并非食品放行标准。',(0,600)),
 ('冷链装货至目的地验收',135,'分钟','30 分装车、90 分运输、15 分验收。',(60,300)),
 ('原料开始投入时刻',125,'分钟','沿用第 33 册的独立电源和准备路径。'),
 ('首托入隔离冷位',plant['首托']['B17'].value,'分钟','对应第 33 册的 1,000 升启动额外占用，连续供料时适用。')])
w=page('收乳时窗','01    /    两场一车，库存与到车时刻','每一行是一趟。前库存出现负值表示无停机计划已经失效。后续负数为累计缺口，不能视为实物库存。',
       '趟次|出车 分|首场 分|次场 分|可供料 分|下次可派 分|到货前 升|到货后 升|距断料 分',[10,13,13,13,14,14,16,16,15])
s="'区域条件'!"
for i in range(5,15):
    row(w,i,[i-4,f'={s}B18+(A{i}-1)*B17',f'=B{i}+{s}B16*60/{s}B17',f'=C{i}+{s}B19-15',
             f'=B{i}+2*{s}B16*60/{s}B17+{s}B19+{s}B20',f'=E{i}+{s}B21',
             f'={s}B15+(A{i}-1)*B16-MAX(0,E{i}-{s}B25)*{s}B9/60',f'=G{i}+B16',f'=G{i}*60/{s}B9'])
rows(w,[
 ('每趟净乳',f'=2*{s}B8','升','两场合计'),
 ('发车间隔',f'=60*B16/{s}B9','分','定时错峰'),
 ('需用车辆','=ROUNDUP((F5-B5)/B17,0)','辆','另设备用'),
 ('首次断料',f'={s}B25+60*{s}B15/{s}B9','分','无补货'),
 ('最远单程',f'=(B19-{s}B18-{s}B19-{s}B20)*{s}B17/120','公里','无余量'),
 ('首车缺料','=MAX(0,-G5)','升','待补货量'),
 ('当日进料',f'=(1440-{s}B25)*{s}B9/60','升','含置换量'),
 ('当日到货','=COUNTIF(E5:E14,"<=1440")*B16','升','已放行'),
 ('期末原料',f'={s}B15+B23-B22','升','计划差额'),
 ('首车迟到','=MAX(0,E5-B19)','分钟','连续投料'),
 ('出车校验','=IF(AND(B18<=2,B21=0,B24>=0),"正常","需调整")','基准两车','不占备用')],16)
banner(w,27,9,'场间时长默认 10 分钟。调整合并装车时间时固定第二场装车 15 分钟，余量分给首场及转场。','355D72')
w=page('区域电力','02    /    分布式储能与区域电源','取各站保留必要停机与保冷储备后的最早时限。厂内、牧场和公共节点分别供电，不跨站虚抵。')
rows(w,[
 ('单区限额',50,'kW','设计上限，须逐站校核。',(1,200)),
 ('单区储能',300,'kWh','独立于乳厂，20 区分别配置。',(1,2000)),
 ('公共节点负荷',150,'kW','物流冷库 100、计算与通信 20、维修及启动辅助 30。',(1,500)),
 ('公共节点储能',1000,'kWh','按各子站负荷比例配置，并查独立供电通路。',(1,5000)),
 ('可交付比例',.72,'比例','标称容量 × 80% 可动用 × 90% 效率。'),
 ('工厂主电源可交付',3610.8,'kWh','第 33 册。最初 5 分钟由独立控制电源支持。'),
 ('工厂准备消耗',1975,'kWh','至第 125 分钟累计。'),
 ('单链运行负荷',801.3,'kW','含持续生产及公用。'),
 ('主厂保留',400,'kWh','为受控停机与保冷预留，待实测。',(0,1500)),
 ('工厂供电时限',f'={s}B25+(B10-B11-B13)/B12*60','分钟','保持主厂储备。'),
 ('单区供电时限','=(B6*B9-30)/B5*60','分钟','单区保留 30 kWh。'),
 ('公共站供电时限','=(B8*B9-90)/B7*60','分钟','公共站合计保留 90 kWh。'),
 ('最晚接管时刻','=MIN(B14:B16)','分钟','相对于停机时刻。'),
 ('接管余量',f'=B17-{s}B22','分钟','负数表示需提前救援。'),
 ('厂级缺口',f'=MAX(0,({s}B22-B14)*B12/60)','kWh','独立计算缺口，含保留量。'),
 ('全部牧场缺口',f'=MAX(0,({s}B22-B15)*B5/60)*{s}B5','kWh','等额供电，需逐个站点送达。'),
 ('公共站缺口',f'=MAX(0,({s}B22-B16)*B7/60)','kWh','不含车辆动力。'),
 ('接管功率预算',f'={s}B5*B5+B7+B12','kW','不含储能回充。'),
 ('单机连续净供电预算','=2500*0.90','kW','G3520H 容量级，系统折减 10% 为假设。'),
 ('功率余量','=B23-B22','kW','回充负荷与额外任务共用。'),
 ('接管至日末净电量',f'=B22*(1440-{s}B22)/60','kWh','按三类负荷预算持续运行。'),
 ('接管期燃料热值预算','=B25/0.90*9.02/1000','GJ','按 90% 送达比例及 9.02 MJ/kWh 参考，不含启动和回充。'),
 ('可用性检查',f'=IF(AND(B18>=0,B24>=0,{s}B14<=B5),"预算内","需调整")','仅必要条件','分项时限与功率同时满足。'),
 ('耗用交流电量待补',f'=B11+({s}B22-{s}B25)*B12/60+({s}B5*B5+B7)*{s}B22/60','kWh','接管前各站供电合计，未含独立控制电源。'),
 ('电池回充时间下限','=IF(B24>0,B28/(0.81*B24),"无余量")','小时','假定电池充放电往返效率 81%，全部净余量用于回充。')])
w=page('交付与互援','03    /    第一日冷链交付及邻厂替供','主场景从首托放行开始计合格品。邻厂替供是另一独立试验，假定邻厂可立即追加产量和运力。')
rows(w,[
 ('相邻托间隔',f'=960*60/{s}B10','分钟','单机有效产量，首托后按均匀节拍。'),
 ('首托放行时刻',f'={s}B26+{s}B23','分钟','未放行不得装车。'),
 ('每车托数',12,'托','每托 960 升，需复核托位、温控和实际总重。'),
 ('每车净载量','=B7*960','升','一车一批。'),
 ('整车间隔','=B5*B7','分钟','连续运行。'),
 ('首车开始装车','=B6+(B7-1)*B5','分钟','第一托出现时只差其余 11 托。'),
 ('首次送达',f'=B10+{s}B24','分钟','到区域冷库完成验收。'),
 ('冷车并发','=ROUNDUP(480/B9,0)','辆','8 小时全周转，另备一车。'),
 ('首日已放行整托','=MAX(0,INT((1440-B6)/B5)+1)','托','整托计数。'),
 ('首日送达整车','=MAX(0,INT((1440-B11)/B9)+1)','车','日末还在途中或装车的批次不计入。'),
 ('送达量试算','=B14*B8','升','依赖连续供料、按时供电与质量放行。'),
 ('已放行尚未送达','=B13*960-B15','升','含装车中、在途与等候集货的产品。'),
 ('计划联检',"=IF(AND('收乳时窗'!B26=\"正常\",'区域电力'!B27=\"预算内\",INT('区域条件'!B23/B5)+1<=24),\"预算内\",\"不可承诺\")",'联检','不满足时不将上方试算量作为供货承诺。'),
 ('邻厂新增首车送达',f'=B9+{s}B24','分钟','独立情景。邻厂已运转，从零开始凑齐一车合格货。'),
 ('首车前需要整车库存','=ROUNDUP(B18/B9,0)','车','本地库存覆盖需求直到第一次替供。'),
 ('本地冷库起始下限','=B19*B8','升','整车进位。'),
 ('8 小时运到车数','=MAX(0,INT((480-B18)/B9)+1)','车','不动用邻厂既有成品。'),
 ('8 小时结束库存',f'=B20+B21*B8-8*{s}B10','升','区域需求在 8 小时内保持恒定。'),
 ('允许的邻厂动员时长','=B19*B9-B18','分钟','按当前已进位车数，若延迟更长需增加库存。')])
w=page('首日时序','04    /    冷链逐车验收','按装车启动时刻调配车辆，车辆编号循环使用。日末 1,440 分钟截账。若联检未通过，表内仅表示原计划。',
       '批号|车辆|首托放行 分|装车开始 分|到库验收 分|车辆复用 分|到货 升|累计 升',[10,10,17,16,16,16,15,17])
k="'交付与互援'!"
for i in range(5,25):
    row(w,i,[i-4,f'=MOD(A{i}-1,{k}B12)+1',f'={k}B6+(A{i}-1)*{k}B9',f'={k}B10+(A{i}-1)*{k}B9',f'=D{i}+{s}B24',f'=D{i}+480',f'=IF(E{i}<=1440,{k}B8,0)',f'=SUM(G5:G{i})'])
filename='S01-010_区域恢复时窗与物料平衡_v0.1.xlsx'
with tempfile.TemporaryDirectory() as temp:
    d=Path(temp);(d/'out').mkdir()
    for path,km,t in [(filename,30,180),('far.xlsx',40,180),('late.xlsx',30,240)]:
        book['区域条件']['B16']=km;book['区域条件']['B22']=t
        book.save(d/path)
    subprocess.run(['soffice','--headless','--convert-to','xlsx','--outdir',str(d/'out'),*map(str,d.glob('*.xlsx'))],check=True,timeout=300)
    for path in (d/'out').glob('*.xlsx'):
        v=load_workbook(path,data_only=True)
        for ws in v:
            for line in ws:
                assert all(c.data_type!='e' for c in line)
        assert v['交付与互援']['B15'].value==v['首日时序']['H24'].value==184320
        assert (v['交付与互援']['B17'].value=='预算内')==(path.name==filename)
        assert (v['区域电力']['B19'].value>0)==(path.name=='late.xlsx')
        assert (v['收乳时窗']['B21'].value>0)==(path.name=='far.xlsx')
        print(path.name,v['收乳时窗']['B21'].value,v['区域电力']['B19'].value,v['交付与互援']['B17'].value)
    assert len(list((d/'out').glob('*.xlsx')))==3
    shutil.copyfile(d/'out'/filename,res/filename)
