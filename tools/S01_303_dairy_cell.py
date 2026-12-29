"""Rebuild study 31 with python tools/S01_303_dairy_cell.py (openpyxl, xlsxwriter)."""
from pathlib import Path
from math import ceil
import openpyxl as xl
import xlsxwriter as xw

root=Path(__file__).resolve().parents[1]
src=xl.load_workbook(next((root/'sectors/A03-dairy/model').glob('A03-002_*')),data_only=True)
def read(tab,addr):
    return src[tab][addr].value
q=read('加工资料','C25')
h=read('工厂与运输','C18')
y=read('牧场条件','C29')
rho=read('工厂与运输','C9')
life,ext,ref=[read('设备订单',a) for a in ('G19','H19','C25')]
assert (q,h,y,rho,life,ext,round(ref,8))==(14000,5400,4000,1.03,8,4,.6)
assert '960*4/60' in xl.load_workbook(next((root/'sectors/A03-dairy/model').glob('A03-002_*')))['设备订单']['C19'].value
file=root/'systems/control'/'S01-006_乳业作业单元与黑启动试算_v0.1.xlsx'
book=xw.Workbook(file)
def style(bg,fg,bold=False,mask='General',align='center'):
    return book.add_format(dict(font_name='Microsoft YaHei',font_size=10,bold=bold,
        bg_color=bg,font_color=fg,valign='vcenter',align=align,text_wrap=True,num_format=mask))
title=style('#16324A','#FFFFFF',True,align='left')
head=style('#13786E','#FFFFFF',True)
note=style('#EFF4F8','#2C485D',align='left')
raw=style('#EFF4F8','#29465B')
inp=style('#FFF0CE','#144E89')
num=style('#E0F3EE','#07504C',mask='#,##0.00')
integer=style('#E0F3EE','#07504C',mask='#,##0')
def merged(w,r,t,n,f=note):
    w.merge_range(r-1,0,r-1,n-1,t,f);w.set_row(r-1,34)
def sheet(name,t,description,cols,width):
    w=book.add_worksheet(name);w.hide_gridlines(2);w.freeze_panes(4,1);w.set_zoom(85)
    w.set_default_row(29);w.fit_to_pages(1,1);w.set_landscape()
    for j,size in enumerate(width):w.set_column(j,j,size)
    merged(w,1,t,len(width),title);merged(w,2,description,len(width))
    w.write_row('A4',cols.split('|'),head);w.set_row(3,36)
    return w
def formula(w,where,expr,val,fmt=num):
    w.write_formula(where,'='+expr,fmt,val)
def edit(w,addr,val,lo,hi,kind='decimal'):
    w.write(addr,val,inp);w.data_validation(addr,dict(validate=kind,criteria='between',minimum=lo,maximum=hi))
s=sheet('单元参数','31   /   一升装出库     ·     单条线与独立交接站',
        '灰蓝为资料或固定工程口径，浅黄可改，浅绿为结果。参数源为第 17 册与第 30 册。试算只覆盖满托在出料架与收货架之间的交接。',
        '参数|取值|单位|来源与边界',[28,18,19,77])
params=[
 ('一升装额定速度',q,'包/小时','第 17 册「加工资料」C25。按额定峰值校核到托间隔。'),
 ('每托装包量',960,'包/托','第 17 册「设备订单」C19 公式，须另验堆码。'),
 ('全年等效满速',h,'小时/年','「工厂与运输」C18。以整线满负荷年为计算单位。'),
 ('单车年净作业',y,'台时/年','「牧场条件」C29，含出库及回程，不计待命。'),
 ('路线有效速度',.8,'米/秒','双程同速假设。含弯道、加减速，不含两端操作。',(0.1,1.2)),
 ('取托并清空原位',45,'秒','调度、识别、对位与取托的合计预算。',(1,600)),
 ('落托并确认',45,'秒','对位、卸货、退出与收货记录的合计预算。',(1,600)),
 ('停运至重新派车',600,'秒','上游继续生产。停运前队列为空，停运时恰有一托到达。',(0,7200)),
 ('乳密度',rho,'千克/升','「工厂与运输」C9。'),
 ('单包包材',30,'克/包','「资源订单」C12 设计值。'),
 ('托盘自重',25,'千克','EPAL 1 约重。'),
 ('其余包材及附件',50,'千克/托','外箱、隔板、薄膜等假设，实测后替换。',(0,500)),
 ('交接系统限载',1250,'千克','EU Pallet Lift 1350 与托架的额定值。'),
 ('整机首寿',life,'年','「设备订单」G19。'),
 ('翻新延寿',ext,'年','「设备订单」H19。'),
 ('合格翻新比例',ref,'比例','「设备订单」C25，假设仅翻新一次。')]
for i,row in enumerate(params,5):
    s.write(f'A{i}',row[0],raw);s.write(f'C{i}',row[2],raw);s.write(f'D{i}',row[3],note)
    if len(row)>4:edit(s,f'B{i}',row[1],*row[4])
    else:s.write(f'B{i}',row[1],raw)
for r,key,expr,value,unit,helptext in [
 (21,'到托间隔','3600*B6/B5',3600*960/q,'秒','相邻两托的理想到达时间差。'),
 (22,'年托数','B5*B7/B6',78750,'托/年','一条线全年等效满速生产的托数。'),
 (23,'托盘总重','B6*(B13+B14/1000)+B15+B16',1092.6,'千克','载荷验算还需检查重心与稳定性。'),
 (24,'限载余量','B17-B23',157.4,'千克','若为负值，停用当前装托方案并重新设计。'),
 (25,'单车节拍距离上限','(B21-B10-B11)*B9/2',62.742857142857,'米','仅考虑到托节拍。不含等待，负数表示交接时间已超限。'),
 (26,'单车年时距离上限','(B8*3600/B22-B10-B11)*B9/2',37.142857142857,'米','仅考虑年净作业小时。两项上限均须满足。')]:
    s.write(f'A{r}',key,raw);formula(s,f'B{r}',expr,value);s.write(f'C{r}',unit,raw);s.write(f'D{r}',helptext,note)
t=sheet('节拍与恢复','02   /   距离、车时与恢复能力',
        '各行独立。第 5 行为推荐布置，可修改单程距离。第 7 行用 60 米还原原有 4 分钟设计。台数是工作量下界，单一串行通道若超限，增加车辆也不能直接恢复通行能力。',
        '单程 m|周期 秒|单趟余量 秒|全年台时|按年需车|按峰需车|首托确认 秒|最低空位|追赶趟数|复派后追平 分|单车节拍',[11,12,14,14,11,11,13,12,12,15,15])
S="'单元参数'!"
gap=3600*960/q
for r,d in enumerate((30,45,60,75),5):
    if r==5:edit(t,'A5',d,0,2000)
    else:t.write(f'A{r}',d,raw)
    cycle=2*d/.8+90;hours=78750*cycle/3600
    n=ceil(600/(gap-cycle)) if gap>cycle else None
    cols=[(f'2*A{r}/{S}B9+{S}B10+{S}B11',cycle,num),
          (f'{S}B21-B{r}',gap-cycle,num),(f'B{r}*{S}B22/3600',hours,num),
          (f'ROUNDUP(D{r}/{S}B8,0)',ceil(hours/y),integer),
          (f'ROUNDUP(B{r}/{S}B21,0)',ceil(cycle/gap),integer),
          (f'A{r}/{S}B9+{S}B10+{S}B11',90+d/.8,num),
          (f'INT(({S}B12+{S}B10)/{S}B21)+1',3,integer),
          (f'IF(C{r}>0,ROUNDUP({S}B12/C{r},0),"不追平")',n if n else '不追平',integer),
          (f'IF(C{r}>0,I{r}*B{r}/60,"不追平")',n*cycle/60 if n else '不追平',num),
          (f'IF({S}B24<0,"超重",IF(C{r}>0,"可追赶","无余量"))','可追赶' if n else '无余量',raw)]
    for col,(expr,value,fmt) in zip('BCDEFGHIJK',cols):formula(t,col+str(r),expr,value,fmt)
    if n:
        # Check analytic queue clearance against a deterministic sequence of arrivals.
        available=600
        for j in range(n):
            assert available>j*gap-1e-6
            available+=cycle
        assert available<=n*gap+1e-6
merged(t,10,'停运最少空位按第一次取托腾位前的到货数计算，同时到货优先。若已有滞留托，应额外加位。单车追平指回到出料架时不再有原本应当开工的任务排队。',11)
merged(t,11,'只在下游能及时腾空收货位、通道畅通、无二次停运的条件下使用追赶时间。单车无正余量时，最低空位仅覆盖首轮停运。',11)
t.write_row('A13',['推荐线方案','配置车数','整换新造/年','翻新新造/年','翻新/年','年台时余量'],head)
t.set_row(12,37)
for r,n in [(14,1),(15,2)]:
    t.write(f'A{r}',f'{n} 车',raw);t.write(f'B{r}',n,raw)
    formula(t,f'C{r}',f'B{r}/{S}B18',n/8)
    formula(t,f'D{r}',f'B{r}/({S}B18+{S}B19*{S}B20)',n/10.4)
    formula(t,f'E{r}',f'D{r}*{S}B20',n*.6/10.4)
    formula(t,f'F{r}',f'B{r}*{S}B8-D5',n*4000-3609.375)
merged(t,17,'年度更新为车体长期平均数。年台时余量为负则需增配或改线。第 17 册已含运输车，核算时须按现场配置替换分摊，禁止直接叠加。',11)
u=sheet('黑启动','03   /   全部主控停机后，交付第一托既有成品',
        '仅在有独立启动能源、车辆有电、已有合格满托、收货位可用且交接条件通过时适用。均为设计预算。自动唤醒须另验，不能用正常电网下的运行数据替代。',
        '步骤或资源|输入或结果|单位|边界与判定',[29,18,16,77])
for r,(item,v,unit,noteval,lo,hi) in enumerate([
 ('独立启动电源上电',30,'秒','目标。独立触发器可用。',0,3600),('本地控制及通信恢复',90,'秒','目标。恢复控制器、调度、网络与本地台账。',0,3600),
 ('首车自检与定位',120,'秒','目标。整车重新上电后确认状态。',0,3600),('核对托位与授权',60,'秒','目标。核对实物、任务、质检记录与本地许可。',0,3600),
 ('第一托交付时限',600,'秒','相对于独立启动触发时刻。',1,7200),
 ('控制与通信负载',400,'瓦','两端读码、传感、控制和通信的合计预算，未含车辆及制冷。',1,10000),
 ('储能标称容量',.5,'千瓦时','仅供上项负载，按停机后可用电量复核。',.01,100),
 ('可用电量比例',.8,'比例','含初始荷电、老化和保留余量的合并情景。',.01,1),
 ('供电效率',.9,'比例','直流与逆变环节的合计假设。',.01,1),
 ('要求控制维持',30,'分钟','含启动及交付，仍须校验瞬时功率。',1,720)],5):
    u.write(f'A{r}',item,raw);edit(u,f'B{r}',v,lo,hi);u.write(f'C{r}',unit,raw);u.write(f'D{r}',noteval,note)
for r,desc,expr,value,unit,txt in [
 (15,'首托交付','SUM(B5:B8)+\'节拍与恢复\'!G5',427.5,'秒','第一托落位、车辆脱离且目的位确认，不要求先空返。'),
 (16,'距交付时限余量','B9-B15',172.5,'秒','负数表示超时。'),
 (17,'可维持时间','B11*B12*B13*60000/B10',54,'分钟','按恒定负载估计。'),
 (18,'最低标称容量','B10*MAX(B14,B15/60)/60000/B12/B13',.4*.5/.72,'千瓦时','要求至少维持到交付，并满足维持时间目标。'),
 (19,'时限与能量核对','IF(AND(B16>=0,B11>=B18,\'单元参数\'!B24>=0),"预算内","调整")','预算内','仅算术','不含安全、冷链、自动重启、过载和单点故障验收。')]:
    u.write(f'A{r}',desc,raw);formula(u,f'B{r}',expr,value);u.write(f'C{r}',unit,raw);u.write(f'D{r}',txt,note)
merged(u,21,'上游灌装、码垛、下游收货输送和冷库制冷均未计入。若没有已放行的成品，不能用本表估计恢复新产品生产的时间。',4)
book.close()
print(file)
