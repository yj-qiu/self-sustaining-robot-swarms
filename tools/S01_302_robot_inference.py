"""Rebuild research 29 via python tools/S01_302_robot_inference.py. Requires xlsxwriter."""
from pathlib import Path
from math import ceil, floor
import xlsxwriter as xw

OUT = Path(__file__).resolve().parents[1]/'systems/control'/'S01-003_机器人推理负荷与GPU共享试算_v0.1.xlsx'
ARM = 'https://arxiv.org/pdf/2608.00337'
PI = 'https://arxiv.org/pdf/2410.24164'
# Armory Table 1, L40S, and Table 5. The homogeneous case is excluded:
# Section 4.1 and Table 5 use different labels for the task and speed tier.
LAT = (73.,109.8,142.4,177.5,211.1)
DATA = [
 (1,'EDF',3.67,8.81,83.,13.37,43.27,10.05),
 (1,'RR',2.,9.04,83.33,12.90,43.31,9.52),
 (1,'LA ×1',3.67,9.85,92.33,12.37,42.68,9.01),
 (1,'LA ×5',8.33,10.04,98.67,15.18,13.10,15.41),
 (5,'EDF',3.13,9.4,62.67,24.93,42.09,7.78),
 (5,'RR',3.87,9.07,64.67,24.66,41.26,8.05),
 (5,'LA ×1',3.6,9.67,66.33,25.55,42.69,8.41),
 (5,'LA ×5',6.13,6.53,63.33,39.42,32.72,46.13)]
def plan(h,b,delay=10,cap=.8,hours=8):
    t=LAT[b-1]
    lag=ceil((t+delay)*30/1000)
    steps=h-lag
    k=floor(steps*1000*cap/(30*t)) if steps>=5 else 0
    period=max(0,steps)*1000/30
    if k:
        # Check evenly staggered batches over repeated periods. Each group has its own observation clock.
        assert k*t<=cap*period+1e-7
        for j in range(k):
            start=period*j/k
            for tick in range(5):
                a=start+tick*period
                assert a+t<=a+period/k+1e-7
                assert a+period+t+delay<=a+h*1000/30+1e-7
    return (lag,steps,period,k,k*b,k*t/period if k else 0,hours*t/(period*b) if k else '—')
def capacity(h,delay=10,cap=.8):
    return max(plan(h,b,delay,cap)[4] for b in range(1,6))
assert [(capacity(10,d,u),capacity(20,d,u)) for d,u in [(10,.8),(10,1),(30,.8),(10,.7)]]==[(2,8),(3,10),(2,6),(2,6)]
for f,_,x,y,total,avg,a,b in DATA:
    assert abs(f*x+(10-f)*y-total)<.06 and abs((f*a+(10-f)*b)/10-avg)<.02
book=xw.Workbook(OUT)
def fmt(**args):
    return book.add_format(dict(font_name='Microsoft YaHei',font_size=10,valign='vcenter',**args))
title=fmt(bg_color='#15324B',font_color='white',bold=True,align='left',indent=1)
head=fmt(bg_color='#146960',font_color='white',bold=True,align='center',text_wrap=True)
note=fmt(bg_color='#EDF4F7',font_color='#28465D',text_wrap=True,indent=1)
formats={}
def cell(kind='raw',mask='General'):
    if (kind,mask) not in formats:
        fg,bg={'raw':('#254659','#F1F5F7'),'calc':('#095A4B','#E5F5F0'),'input':('#11489B','#FFF1C9')}[kind]
        formats[kind,mask]=fmt(bg_color=bg,font_color=fg,num_format=mask,align='center',border=1,border_color='#FFFFFF')
    return formats[kind,mask]
def page(name,label,desc,widths):
    w=book.add_worksheet(name)
    w.hide_gridlines(2);w.freeze_panes(4,2);w.set_zoom(86)
    w.set_landscape();w.fit_to_pages(1,1);w.set_default_row(25)
    for j,width in enumerate(widths):w.set_column(j,j,width)
    w.merge_range(0,0,0,len(widths)-1,label,title);w.set_row(0,34)
    msg(w,2,desc,len(widths))
    return w
def msg(w,r,s,n,ht=36):
    w.merge_range(r-1,0,r-1,n-1,s,note);w.set_row(r-1,ht)
def header(w,r,s):
    w.write_row(r-1,0,s.split('|'),head);w.set_row(r-1,34)
def calc(w,loc,formula,v,mask='0.00'):
    w.write_formula(loc,'='+formula,cell('calc',mask),v)
def param(w,loc,val,mask,low,high,kind='decimal'):
    w.write(loc,val,cell('input',mask))
    w.data_validation(loc,dict(validate=kind,criteria='between',minimum=low,maximum=high))
def src(w,row,ref,desc,n):
    w.merge_range(row-1,0,row-1,n-1,'')
    w.write_url(row-1,0,ref,string=desc)
a=page('配置试算','29    /    推理设备配置     ·     第一阶段 L0     /     2026-12-26',
       '浅黄为可修改的情景输入，浅绿为计算结果，灰蓝为资料或固定口径。仅比较动作推理所需的在用卡。各行是独立方案，不相加。',[20,15,16,17,17,17,17,16])
header(a,4,'网络往返 ms|推理时间上限占比|每日推理作业 h|动态臂数|静态臂数|动态臂 / 卡|静态臂 / 卡|在用卡合计')
for loc,v,mask,lo,hi in [('A5',10,'0.0',0,500),('B5',.8,'0%',.01,1),('C5',8,'0.0',0,24),('D5',5,'0',0,100000),('E5',5,'0',0,100000)]:
    param(a,loc,v,mask,lo,hi,'integer' if loc[0] in 'DE' else 'decimal')
calc(a,'F5',"MAX('分批推理'!I5:I9)",2,'0')
calc(a,'G5',"MAX('分批推理'!I10:I14)",8,'0')
def cards(r):
    return (f'IF(OR(AND(D{r}>0,F{r}=0),AND(E{r}>0,G{r}=0)),"无解",'
            f'ROUNDUP(D{r}/MAX(1,F{r}),0)+ROUNDUP(E{r}/MAX(1,G{r}),0))')
calc(a,'H5',cards(5),4,'0')
msg(a,7,'动态与静态分别配卡，末批空位按补齐处理。每类选择可容纳臂数最多的等量分批方案。无解表示输入下没有符合时间预算的固定分批方案。',8)
header(a,9,'对照情景|网络往返 ms|推理占比上限|动态臂数|静态臂数|动态臂 / 卡|静态臂 / 卡|在用卡合计')
for r,(name,d,u) in enumerate([('留出两成时间',10,.8),('增加通信延迟',30,.8),('留出三成时间',10,.7),('用满时间预算',10,1.)],10):
    a.write(f'A{r}',name,cell());a.write(f'B{r}',d,cell());a.write(f'C{r}',u,cell('raw','0%'))
    for col in 'DE':calc(a,col+str(r),col+'5',5,'0')
    for col,h in [('F',10),('G',20)]:
        start=18+(r-10)*10+(5 if h==20 else 0)
        calc(a,f'{col}{r}',f"MAX('分批推理'!I{start}:I{start+4})",capacity(h,d,u),'0')
    calc(a,f'H{r}',cards(r),sum(ceil(5/capacity(h,d,u)) for h in [10,20]),'0')
msg(a,15,'对照情景只联动第 5 行的臂数。作业小时数影响每日推理时间，不改变同时在线的数量。卡数不含备份、主机、视觉前处理、冷却及网络设备。',8)
msg(a,16,'本表用固定延迟估计动作能否及时接续。共享实测结果见「实机核对」。两套调度的假设不同，不能据此推算分拣速度或设备净节省。',8)
msg(a,17,'资料来自 Armory 表 1、表 5 和 π₀ 表 I。各页附原文链接。情景仅用于检验单机与共享推理的配置。',8)
b=page('实机核对','01    /    十台 PiPER 共用一张 L40S     ·     Armory 表 5',
       '每种配置及算法各做 3 次 60 秒测试。动态为转盘取件，静态为按颜色分拣。每臂产量是组内均值，总产量直接取原表，等待为无动作可执行的控制步占比。',[11,11,14,13,13,14,13,13,13,16,16])
header(b,4,'动态臂|静态臂|调度方法|动态件/分/臂|静态件/分/臂|总件/分|平均等待|动态等待|静态等待|卡时/千件|臂时/千件')
for r,(f,m,x,y,t,s,fs,ss) in enumerate(DATA,5):
    for j,val in enumerate((f,10-f,m,x,y,t,s/100,fs/100,ss/100)):
        b.write(r-1,j,val,cell('raw','General' if j<3 else ('0.00' if j<6 else '0.00%')))
    calc(b,f'J{r}',f'1000/(F{r}*60)',1000/t/60,'0.000')
    calc(b,f'K{r}',f'J{r}*(A{r}+B{r})',10000/t/60,'0.000')
msg(b,14,'EDF 优先处理截止时间最早的请求。RR 轮询。LA 为前瞻调度，×1 与 ×5 表示动态任务的相对权重。卡时按整卡分配的墙钟时间计算，含空闲时间。',11)
msg(b,15,'仅在同一任务组合内比较。若两类产量必须同时满足要求，应分别核对 D、E 列。不同组合之间的件数不能直接折算成相同产能。',11)
msg(b,16,'论文第 4.1 节对同质组作业内容的描述与表 5 的 All Fast 标签容易混淆，本表只收录两组混合作业。',11)
src(b,18,ARM+'#page=19','Bansal 等 · Armory · 附录 A.8 表 5，实机分组与实验限制',11)
c=page('分批推理','02    /    π₀.₅ 固定分批     ·     L40S 推理时间与动作接续',
       '同批同步取样，各批错峰，网络和推理可重叠。每批只含同类任务。前 10 行数据联动「配置试算」第 5 行，后续为四组固定对照。横线表示该批量不满足预算。',[13,12,12,14,12,12,15,12,12,13,17])
labels='任务|有效步数|批量|整批推理 ms|延迟步数|间隔步数|更新周期 ms|批数 / 卡|臂数 / 卡|推理时间占比|每日推理卡时/臂'
header(c,4,labels);header(c,17,labels)
msg(c,15,'更新周期由有效步数减去推理和往返延迟所占步数确定，间隔不足 5 步则排除。最后一列为满批时每臂分摊的推理时间，不含网络与闲置。',11)
for start,rr,d,u in [(5,5,10,.8),(18,10,10,.8),(28,11,30,.8),(38,12,10,.7),(48,13,10,1.)]:
    for j in range(10):
        r=start+j;h=10 if j<5 else 20;k=j%5+1
        link="'配置试算'!"
        delay=link+('A5' if rr==5 else 'B'+str(rr))
        cap=link+('B5' if rr==5 else 'C'+str(rr))
        c.write(f'A{r}',('动态' if h==10 else '静态')+('' if rr==5 else f' · {rr}'),cell())
        c.write(f'B{r}',h,cell());c.write(f'C{r}',k,cell())
        if r<10:c.write(f'D{r}',LAT[k-1],cell('raw','0.0'))
        else:calc(c,f'D{r}','D'+str(k+4),LAT[k-1],'0.0')
        vals=plan(h,k,d,u)
        forms=[f'ROUNDUP((D{r}+{delay})*30/1000,0)',f'B{r}-E{r}',f'MAX(0,F{r})*1000/30',
               f'IF(F{r}<5,0,INT(G{r}*{cap}/D{r}))',f'C{r}*H{r}',f'IF(H{r}=0,0,H{r}*D{r}/G{r})',
               f'IF(H{r}=0,"—",{link}C5*D{r}/(G{r}*C{r}))']
        for col,form,v,mask in zip('EFGHIJK',forms,vals,['0','0','0.0','0','0','0.0%','0.000']):
            calc(c,col+str(r),form,v,mask)
msg(c,59,'对照行任务名中的数字指向「配置试算」的行号。推理延迟采用论文表 1，控制频率 30 Hz，最小间隔 5 步，动态与静态的有效动作段分别为 10 与 20 步。',11)
src(c,60,ARM+'#page=15','Armory · 附录 A.2 表 1，批量 1 至 5 的推理延迟',11)
src(c,61,ARM+'#page=6','Armory · 第 4.1 节，实机控制条件',11)
c.fit_to_pages(1,2);c.set_portrait();c.repeat_rows(3,3)
e=page('单机负荷','03    /    π₀ 单机推理     ·     RTX 4090',
       '本页为另一项实验。原论文三路图像，推理耗时 73 毫秒。机外通信另加 13 毫秒，不能重复计入 GPU。按固定调用频率且不合批测算。',[19,14,14,15,16,14,16,18])
header(e,4,'实验组|控制 Hz|步 / 次|次 / 秒|推理 ms / 次|次 / 小时|推理卡时 / h|每日推理卡时')
for r,(name,freq,n) in enumerate([('UR5e / Franka',20,16),('50 Hz 组',50,25)],5):
    for j,val in [(0,name),(1,freq),(2,n),(4,73)]:e.write(r-1,j,val,cell())
    rate=freq/n
    calc(e,f'D{r}',f'B{r}/C{r}',rate);calc(e,f'F{r}',f'D{r}*3600',rate*3600,'0')
    calc(e,f'G{r}',f'D{r}*E{r}/1000',rate*.073,'0.00000')
    calc(e,f'H{r}',f"G{r}*'配置试算'!C5",rate*.073*8,'0.000')
msg(e,8,'推理卡时是由单次延迟累加得到的串行服务时间估算。它只涵盖动作模型调用，与「实机核对」每千件占用的整卡时间口径不同。',8)
src(e,10,PI+'#page=16','Black 等 · π₀ · 表 I 及相邻频率说明',8)
book.close()
print(OUT)
