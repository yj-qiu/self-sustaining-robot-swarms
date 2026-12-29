"""Build study 33 using Python, openpyxl and headless LibreOffice. No network needed."""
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
a=source(root/'sectors/A03-dairy/model','A03-002');b=source(root/'sectors/A03-dairy/model','A03-004');c=source(res,'S01-006')
assert (a['加工资料']['C24'].value,a['加工资料']['C25'].value,a['工厂与运输']['C18'].value)==(10000,14000,5400)
assert (c['节拍与恢复']['B5'].value,c['节拍与恢复']['G5'].value)==(165,127.5)
assert (b['任务']['D15'].value,b['任务']['H15'].value)==(.005,20)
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
w=page('产能','33   /   三线液乳厂     ·     产能与公用工程','浅黄为可修改情景，浅绿为计算结果。用一升装产品核算。按第 17、20、31 册取值，未回写全球参数。')
rows(w,[
 ('灌装线数',3,'条','三套 TR/28。每台双通道的总速度只计一次。'),
 ('单线速度',14000,'包/小时','厂家上限，第 17 册加工资料 C25。'),
 ('年等效满速',5400,'小时','第 17 册工厂与运输 C18。'),
 ('净得率',.98,'比例','进厂可用乳到成品，差额单列，不与运输损失合并。',(.9,1)),
 ('进料密度',1.03,'千克/升','第 17 册工厂与运输 C9。'),
 ('单机进料',10000,'升/小时','D Base，对应第 17 册加工资料 C24。'),
 ('可用杀菌机',5,'台','正常状态。第 17 行另算其中一台停机。'),
 ('目标成品流量','=B5*B6','升/小时','一升装。'),
 ('进料需求','=B12/B8','升/小时','不含停机后另列的首批启动损失。'),
 ('进料质量流量','=B13*B9/1000','吨/小时','对照收乳工位的净能力。'),
 ('正常成品能力','=MIN(B12,B10*B11*B8)','升/小时','假设原料和公用系统满足峰值。'),
 ('年成品','=B15*B7','升/年','原料净得率与设备有效时间分列。'),
 ('停一台杀菌机','=MIN(B12,(B11-1)*B10*B8)','升/小时','含损失的成品端上限。'),
 ('停一台灌装机','=MIN((B5-1)*B6,B11*B10*B8)','升/小时','其余设备可用。'),
 ('每小时可用原料损失量','=B13-B12','升当量/小时','按体积损失估计，去向待逐厂核对。'),
 ('年进料量','=B14*B7','吨/年','用于专业液乳工厂的年总量参照。'),
 ('年综合用能低端','=B20*0.1','MWh/年','欧盟 2019/2031 表 8，含热与电，不能叠加设备能耗。'),
 ('年综合用能高端','=B20*0.6','MWh/年','年均范围不能用作黑启动功率。'),
 ('灌装生产用电功率','=68.3*B5','kW','带盖机规格，未含输送、空压、冷却等。'),
 ('灌装冷却循环最低流量','=25*B5','升/分钟','循环接口流量，不是新鲜取水量。'),
 ('灌装压缩空气上端','=1200*B5','标准升/分钟','只含三套灌装机。'),
 ('杀菌机全开冰水接口','=2200*B10*B11/1000','升/小时','按每千升能力缩放，五台额定，需供应商确认。'),
 ('杀菌机全开生产蒸汽','=21*B10*B11/1000','千克/小时','不含消毒与其他用汽点。'),
 ('清洗与其他停机年窗口','=8760-B7','小时/年','含全部降速折算，不等于可连续使用的空档。')])
w=page('共享资源','02   /   车辆轮换、异常与维护','各线保持 30 米独立通道，跨线换车在通道外完成。时数、冗余和现场覆盖分别核算。')
rows(w,[
 ('年搬运量',"='产能'!B16/960",'托/年','960 包/托。'),
 ('车辆总作业','=B5*165/3600','台时/年','第 31 册 30 米周期 165 秒。'),
 ('仅按年作业量最低车辆','=ROUNDUP(B6/4000,0)','台','4,000 净台时，另审并发与故障。'),
 ('分线独立配置',"='产能'!B5*2",'台','每线两车轮换。'),
 ('共享车队',"='产能'!B5+2",'台','每线一车，另设轮换车和独立故障备车。'),
 ('每小时轮换充电位占用',30,'分钟','每小时换一台，暂按充电半小时，余下时间供转场。',(1,60)),
 ('满产年充电占位',"='产能'!B7*B10/60",'位时/年','按等效生产时长估算，空闲待命损耗需另测。'),
 ('共享车队整换新造','=B9/8','台/年','第 17 册车体首寿 8 年。'),
 ('共享车队翻新线新造','=B9/(8+0.6*4)','台/年','60% 合格、延寿 4 年、最多翻新一次。'),
 ('共享车队合格翻新','=B13*0.6','台/年','不含返修周转。'),
 ('工厂异常复核暴露量',"=(1+'产能'!B11+'产能'!B5)*'产能'!B7",'工序时/年','按一条等效收乳通道、五套处理、三套灌装的上限。'),
 ('异常复核次数','=B15*0.005','次/年','第 20 册任务 D15。非首批必做检查。'),
 ('异常复核工位负荷','=B16*20/60','小时/年','第 20 册任务 H15。'),
 ('故障或检修持续',8,'小时','按无补产、无成品库存抵扣的连续满产窗口。',(0,72)),
 ('杀菌停一台欠产',"=('产能'!B15-'产能'!B17)*B18",'升','上游相应限量，不能用暂存罐抵消等量长期差额。'),
 ('灌装停一台欠产',"=('产能'!B15-'产能'!B18)*B18",'升','以出厂可供量计。'),
 ('常规支援工时预算',1,'小时/套·周','维护情景，非厂商故障统计。',(0,24)),
 ('重点设备数',"='产能'!B11+'产能'!B5+B9",'套','仅杀菌机、灌装机、运输车三类。'),
 ('维护操作机年度占用','=B21*B22*52','台时/年','按 52 周算。另留应急接管机，其他工种另计。'),
 ('单台利用量','=B23/4000','台当量','不能单凭平均值取消备用。')])
w=page('首托','03   /   黑启动计时     ·     从停机到新托放行','假定本地清洁状态、原料和记录可复核。所有时间都是计划预算。放行时间只作排程输入，任何检测未完成均须继续隔离。')
rows(w,[
 ('独立控制电源启动',5,'分钟','含主电源可用性核对。独立控制电源另算。',(1,60)),
 ('冷源、热源与公用恢复',30,'分钟','并行恢复的最长分支，含冷库确认、水、压缩空气。',(1,240)),
 ('清洗与设备状态复核',60,'分钟','一个恢复单元的关键路径。实际清洗取已验证的工艺时间。',(1,360)),
 ('启动处理与稳定',30,'分钟','含 D Base 资料中的典型启动环节与稳定余量。',(1,180)),
 ('首批额外占用乳量',1000,'升','启动置换、管路存量及首批剔除的时间与物料预算。',(0,10000)),
 ('单机有效产品流量',"='产能'!B10*'产能'!B8",'升/小时','一台杀菌机、一个灌装单元。'),
 ('启动额外占时',"=B9/'产能'!B10*60",'分钟','按单机原料流量。'),
 ('积满第一托净料','=960/B10*60','分钟','在中间罐先积满，后续生产与灌装可并行。'),
 ('灌装 960 包',"=960/'产能'!B6*60",'分钟','单台额定速度，后续按供料间歇运行。'),
 ('包装与码垛尾时',2,'分钟','前段并行，最后一包至托盘就绪。',(0,30)),
 ('送入隔离冷位','=127.5/60','分钟','第 31 册落位确认，未含空返。'),
 ('入隔离位后等待',30,'分钟','从首托到位算起，非行业放行时长。',(0,1440)),
 ('新托入隔离冷位','=SUM(B5:B8)+SUM(B11:B15)','分钟','不计为合格交付。'),
 ('首托合格交付目标','=B17+B16','分钟','已核准全部条件后，原位切换为可用库存。'),
 ('运行段总时长','=SUM(B11:B16)','分钟','保持单机连续处理，灌装按流量间歇运行。'),
 ('累计原料需求',"=B19*'产能'!B10/60",'升','从首批置换到首托放行。'),
 ('持续隔离所需托位','=INT(B16*B10/57600)+1','位','到货优先，托位独立于出料端。'),
 ('控制侧独立供电负载',10,'kW','初始五分钟，含本地控制、调度、通信。',(1,100)),
 ('独立控制电量','=B22*B5/60','kWh','主储能上线前的交流侧需求。')])
w=page('能源','04   /   首条线孤岛电力预算','功率按本阶段同时运行设备分组。储能只供首条生产链。容量校核不替代电气瞬态、保护、工艺和质量验收。')
rows(w,[
 ('储能标称容量',5015,'kWh','以 PowerTitan 2.0 容量级为参照。',(1,50000)),
 ('可动用电量比例',.8,'比例','含初始电量、老化与保留。',(.05,1)),
 ('交流侧输出效率',.9,'比例','情景参数。',(.1,1)),
 ('交流侧可用电量','=B5*B6*B7','kWh','主储能口径。'),
 ('基础公用功率',350,'kW','控制 10、冷源和库区 200、空压与水 100、其他 40。',(10,2000)),
 ('电热转换单耗',.8,'kWh/kg','每千克蒸汽等效电耗假设，含热源损耗。',(.1,2)),
 ('清洗启动蒸汽预算',1000,'千克/小时','首条链含热源预热和其他用汽负荷，按整个准备段计。',(0,5000)),
 ('生产段蒸汽预算',300,'千克/小时','一台 D Base 约 210，另留 90。',(210,2000)),
 ('准备段功率','=B9+50+B10*B11','kW','50 kW 清洗泵等。灌装机预热在运行段开始。'),
 ('运行段功率','=B9+B10*B12+15+68+68.3+60','kW','主机 15、均质 68、灌装 68.3、其他生产设备 60。'),
 ('恢复公用电量',"=B9*'首托'!B6/60",'kWh','基础公用需在该段内稳定，含电热设备之外的辅助系统。'),
 ('准备电量',"=B13*('首托'!B7+'首托'!B8)/60",'kWh','从清洗开始至稳定。'),
 ('运行电量',"=B14*'首托'!B19/60",'kWh','从首批额外占用开始，至第一托放行。'),
 ('主电源累计供电','=SUM(B15:B17)','kWh','不含启动控制电源。'),
 ('供电余量','=B8-B18','kWh','负数为缺口。'),
 ('最低标称容量','=B18/B6/B7','kWh','按本表利用率及效率。'),
 ('稳态最大功率预算','=MAX(B9,B13,B14)','kW','不含短时启动冲击。'),
 ('最长放行等待',"=(B8-B15-B16)*60/B14-('首托'!B19-'首托'!B16)",'分钟','从首托入位起，单线连续运行。负值表示到达前已耗尽。'),
 ('控制侧最低标称容量',"='首托'!B23/B6/B7",'kWh','控制侧用相同可动用比例和效率，独立于主储能。')])
w=page('等待敏感性','05   /   放行时间、隔离库与供电','只改变等待时长。假设生产持续且首条链没有再次停机。负余量表示原配置不能维持至交付。',
       '等待 分|总时间 分|待放行托位|原料 升|供电 kWh|余量 kWh|最低标称 kWh|主储能判断',[13,16,16,16,16,16,19,20])
for r,v in enumerate([0,30,60,120,240],5):
    row(w,r,[v,f"='首托'!B17+A{r}",f"=INT(A{r}*'首托'!B10/57600)+1",f"=('首托'!B19-'首托'!B16+A{r})*'产能'!B10/60",f"='能源'!B15+'能源'!B16+D{r}/'产能'!B10*'能源'!B14",f"='能源'!B8-E{r}",f"=E{r}/'能源'!B6/'能源'!B7",f'=IF(F{r}<0,"缺口","电量满足")'])
banner(w,11,8,'参照文献及计算思路见第 32 册。原料、制冷、蒸汽和输送未就绪时，时间必须顺延。','355D72')
filename='S01-008_三线液乳厂产能共享与黑启动_v0.1.xlsx'
with tempfile.TemporaryDirectory() as temp:
    folder=Path(temp);(folder/'out').mkdir()
    book.save(folder/filename)
    for key,wait in [('late',120),('zero',0)]:
        book['首托']['B16']=wait
        book.save(folder/(key+'.xlsx'))
    subprocess.run(['soffice','--headless','--convert-to','xlsx','--outdir',str(folder/'out'),*map(str,folder.glob('*.xlsx'))],check=True,timeout=240)
    for path in (folder/'out').glob('*.xlsx'):
        v=load_workbook(path,data_only=True)
        for ws in v:
            for line in ws:
                assert all(c.data_type!='e' for c in line)
        assert abs(v['产能']['B16'].value-226800000)<.01
        assert abs(v['共享资源']['B6'].value-10828.125)<.01
        idx={'late.xlsx':8,'zero.xlsx':5,filename:6}[path.name]
        assert abs(v['等待敏感性'][f'E{idx}'].value-v['能源']['B18'].value)<1e-6
        assert (v['能源']['B19'].value<0)==(idx==8)
        print(path.name,v['首托']['B18'].value,v['能源']['B18'].value,v['能源']['B19'].value)
    assert len(list((folder/'out').glob('*.xlsx')))==3
    shutil.copyfile(folder/'out'/filename,res/filename)
