"""Rebuild study 27 with python3 tools/office_coverage.py /tmp/ilo26 /tmp/report.xlsx.
Requires the study 25 workbook, pandas, openpyxl, xlsxwriter, curl.
"""
from pathlib import Path
import hashlib,subprocess,sys
import pandas as pd
import openpyxl as xl
import xlsxwriter
root=Path(sys.argv[1])
root.mkdir(exist_ok=True,parents=True)
P=Path(__file__).resolve().parents[1]/'research'
prior=next(P.glob('25_*.xlsx'))
files=[]
def fetch(name,url):
    path=root/name
    if not path.exists():
        tmp=root/(name+'.part')
        subprocess.run(['curl','-fsSL','--retry','2','--max-time','120',url,'-o',str(tmp)],check=True)
        tmp.rename(path)
    files.append((name,url,hashlib.sha256(path.read_bytes()).hexdigest()))
    return path
def ilo(name):
    return fetch(name+'.csv.gz','https://rplumber.ilo.org/data/indicator/?id='+name+'&best_source=all&format=.csv.gz')
for code in ['EMP_TEMP_SEX_OC2_NB_A','EMP_TEMP_SEX_OCU_NB_A','HOW_TEMP_SEX_OC2_NB_A','HOW_TEMP_SEX_OCU_NB_A']:ilo(code)
worldfile=fetch('EMP_2EMP_SEX_AGE_NB_A.csv.gz','https://rplumber.ilo.org/data/indicator/?id=EMP_2EMP_SEX_AGE_NB_A&format=.csv.gz')
def src(name,level):
    d=pd.read_csv(root/(name+'_TEMP_SEX_'+level+'_NB_A.csv.gz'),keep_default_na=False,low_memory=False)
    d=d[(d.sex=='SEX_T')&(d.time==2024)&(d.classif1.str.contains('ISCO08_'))].copy()
    d['obs_value']=pd.to_numeric(d.obs_value,errors='coerce')
    return d
def joint(level):
    d=src('EMP',level).merge(src('HOW',level),on=['ref_area','source','classif1','time'],suffixes=('_e','_h'),validate='one_to_one')
    d=d[d.note_source_e.eq(d.note_source_h)&d.note_indicator_h.str.contains('T11:142')].copy()
    for n in ['e','h']:d=d[d['obs_value_'+n].gt(0)&d['obs_status_'+n].isin(['','B'])]
    d['P']=d.obs_value_e*d.obs_value_h
    t=d[d.classif1.str.endswith('TOTAL')].set_index(['ref_area','source'])
    p=d[d.classif1.str.fullmatch(level+'_ISCO08_'+('[0-9]{2}' if level=='OC2' else '[0-9]'))].copy()
    j=t.join(p.groupby(['ref_area','source']).agg(E=('obs_value_e','sum'),T=('P','sum'),count=('P','size')),how='inner')
    j['rest']=j['T']/j.P
    return j,p
base=pd.read_excel(prior,sheet_name='地区核对',header=3)
base=base[base.分组.str[0].isin(['A','B'])].set_index('地区')
added={'NGA':'BX:7338','POL':'BA:2241'}
selected={**base.调查代码.to_dict(),**added}
j,p=joint('OC2')
f,r=joint('OCU')
k=list(selected.items())
b=j.loc[[i for i in k if i in j.index]]
d=f.loc[[i for i in k if i in f.index and i not in j.index]]
new=pd.concat([b,d])
r=r.set_index(['ref_area','source'])
r4=r[r.classif1.eq('OCU_ISCO08_4')]
off=r4.loc[[i for i in k if i in r4.index]]
emp=pd.read_csv(worldfile)
m=emp[(emp.time==2024)&(emp.sex=='SEX_T')&(emp.classif1=='AGE_YTHADULT_YGE15')].set_index('ref_area').obs_value
assert len(new)==len(selected)==len(off)
assert new.index.is_unique and off.index.is_unique
assert (new.P.reindex(off.index)==f.P.reindex(off.index)).all()
assert (set(b.index.get_level_values(0))&set(d.index.get_level_values(0)))==set()
assert (set(added)&set(base.index))==set()
part=p[p.classif1.str.fullmatch('OC2_ISCO08_4[1-4]')].set_index(['ref_area','source']).loc[b.index]
jp=[]
for code in ['361','369']:
    path=fetch('jp'+code+'.xlsx','https://www.e-stat.go.jp/stat-search/file-download?statInfId=000040243'+code+'&fileKind=0')
    book=xl.load_workbook(path,read_only=True,data_only=True)
    jp.append(list(book['1'].values))
    book.close()
jt,ht=jp
assert jt[14][8]==ht[11][8]=='2024年平均' and jt[13][38]=='万時間'
assert jt[12][38]=='延週間就業時間' and jt[12][37]=='平均週間就業時間'
hmap=dict(zip(ht[9][14:],ht[11][14:]))
names='管理 专业技术 办公事务 销售 服务 安保 农林渔 生产工序 运输与机械驾驶 建筑采掘 搬运清洁包装 未分类'.split()
jr=[]
for idx,row in enumerate(jt,1):
    if row[11]==2 and str(row[12]).startswith('(職業)'):
        label=row[12][4:]
        assert row[37]==hmap[label]
        jr.append([idx,names[len(jr)],label,*row[14:17],*row[36:39],row[38]/jt[14][38]])
assert len(jr)==12 and abs(sum(t[-2] for t in jr)-jt[14][38])<=6
cn=pd.read_excel(prior,sheet_name='中国城镇',header=3).iloc[:7,:4]
wb=xlsxwriter.Workbook(sys.argv[2],{'strings_to_urls':False})
def st(**kw):return wb.add_format(dict(font_name='Microsoft YaHei',font_size=10,valign='vcenter',**kw))
title=st(bold=True,bg_color='#12344A',font_color='white',indent=1)
heading=st(bold=True,bg_color='#117369',font_color='white',text_wrap=True,align='center')
note=st(bg_color='#E7F3F1',font_color='#164D53',text_wrap=True,indent=1)
normal=st(font_color='#1A3448',text_wrap=True)
num=st(num_format='#,##0.000',font_color='#183949')
pct=st(num_format='0.00%',font_color='#055D64')
entry=st(num_format='#,##0.00',font_color='#135FA6',bg_color='#E7F2FF')
def tab(name,info,fields,widths):
    s=wb.add_worksheet(name)
    s.freeze_panes(4,1);s.hide_gridlines(2);s.set_landscape();s.fit_to_pages(1,0);s.repeat_rows(0,3)
    s.set_tab_color('#117369')
    s.merge_range(0,0,0,len(widths)-1,'27   /   '+name+'     ·     劳动统计与办公任务研究',title)
    s.merge_range(1,0,1,len(widths)-1,info,note)
    s.set_row(0,29);s.set_row(1,42);s.set_row(3,34)
    for i,(label,width) in enumerate(zip(fields.split(),widths,strict=True)):
        s.set_column(i,i,width,normal);s.write(3,i,label,heading)
    return s
def fill(s,rows,n=(),pc=(),height=28):
    for i,row in enumerate(rows,4):
        s.set_row(i,height)
        for j,v in enumerate(row):
            if not pd.isna(v):s.write(i,j,v,pct if j in pc else num if j in n else normal)
    s.autofilter(3,0,i,len(row)-1)
s=tab('业务重组','先固定合格交付，再比较原采购、保留交易的自动化、统一调拨。基准情景只适用于不需独立计价结算、规格统一且具备调拨授权的内部需求。','环节 涉及岗位 传统采购 统一调拨方案 核算去向 保留或新增的工作量单位',[17,21,27,38,16,38])
fill(s,[
['需求发起','使用部门、计划员','提出采购需求、重复填表','使用端发出物料号、数量、交付窗口、替代条件','合并','有效需求行、变更行'],
['寻源与询价','采购、销售、供应计划','逐家询价及报价往返','取消内部报价，统一查询合格节点、库存、运输和维修能力','取消及转移','库存查询、供给方案计算'],
['规格磋商','工程、采购、质量','澄清图纸、工况和替代品','标准件按版本与接口校验。非标件进入工程变更流程','条件保留','规格冲突、工程变更单'],
['商业谈判','采购、销售、法务','价格、折扣、账期与佣金','在不发生独立交易的范围内取消，不生成虚拟合同','取消','核对原谈判工时；稀缺分配另计'],
['交付承诺','生产、调度、运输','来回确认产能与交期','受产能、路程与库存约束统一排程，记录承诺与备选','重设','排程、冲突、重排次数'],
['审批与核签','主管、采购、财务','逐笔流转审签','常规项用授权规则校验，超限与冲突另行处理','重设','规则验证、超限事件、策略维护'],
['实物履行','仓储、承运、收货','拣货、运输、验收','保留发运与实收证据，关联同一批次，不重复派单','保留','实体工时留在物流，办公只计信息处理'],
['开票与结算','销售、财务、资金','开票、验票、内部收付款','适用内部流转条件时取消商业单据与收付款；保留耗用和存量记录','取消及合并','批次事件、资源计量记录'],
['异常与索赔','质检、客服、法务','核对差异、索赔、重发','内部索赔取消，保留原因追踪、补运、回收和纠错','重设','差异单、补发与返修任务'],
['共享系统运维','数据、设备、软件运维','各节点分别维护系统','维护物料目录、计量、计算节点、备份与中断恢复','新增或替换','每年固定负荷及每次恢复的资源占用']
],height=58)
s=tab('流程工时账','按同一批交付登记旧流程各岗位净工时。空白即未知，确认为零才填 0。转移至新流程的工作另计资源。这里计算可取消的旧人时，不推定新系统零成本。','互斥主要活动 原人时 直接取消人时 合并省去人时 需承接原人时 交付及凭证编号 核查结果',[29,15,16,16,16,22,19])
for i,nm in enumerate(['需求登记','寻源与报价','规格磋商','商业谈判','交付承诺','审批与核签','发运收货记录','开票与结算','异常处置','原系统运维'],5):
    s.write(i-1,0,nm);s.set_row(i-1,30)
    for cc in [1,2,3,5]:s.write_blank(i-1,cc,None,entry)
    s.write_formula(f'G{i}',f'=IF(OR(COUNT(B{i}:D{i})<>3,F{i}=""),"待核",IF(OR(MIN(B{i}:D{i})<0,C{i}+D{i}>B{i}),"越界","有效"))',normal,'待核')
    s.write_formula(f'E{i}',f'=IF(G{i}="有效",B{i}-C{i}-D{i},"待核")',num,'待核')
s.write('A15','合计',heading)
for c in 'BCDE':
    s.write_formula(c+'15',f'=IF(COUNTIF(G5:G14,"有效")=10,SUM({c}5:{c}14),"待核")',num,'待核')
s.write('A16','重组消除比例')
s.write_formula('B16','=IF(AND(ISNUMBER(B15),B15>0),(C15+D15)/B15,"待核")',pct,'待核')
s.merge_range('A18:G18','消除比例只算取消、合并节省的原人时。仍由软件执行的工作计入需承接项。新方案增加的排程、数据与运维另列毛需求。',note);s.set_row(17,40)
s.merge_range('A19:G19','整批使用唯一交付编号，凭证关联各岗位原始日志。跨部门协作每人分别计时，同一人同一时段只能记一次。',note);s.set_row(18,34)
s=tab('范围核对','2024 年主业工时，保留第 25 册入选调查。其他来源只补相同地区、职业、年份、调查代码的人数与工时对。地区权重不等同于全球工时覆盖。','范围 地区数 职业记录 就业配对率 工时复原率 模型有权重地区 地区就业权重', [28,12,14,16,16,17,18])
rows=[]
for lab,g in [('原93地',new.loc[list(base.调查代码.items())]),('新增同源调查',new.loc[list(added.items())]),('扩大样本',new),('其中二位职业组',b),('其中一位职业组',d)]:
    weight=m.reindex(g.index.get_level_values(0))
    rows.append([lab,len(g),g['count'].sum(),g.E.sum()/g.obs_value_e.sum(),g['T'].sum()/g.P.sum(),weight.count(),weight.sum()/m.X01])
fill(s,rows,pc=[3,4,6])
for i,txt in enumerate(['职业筛查只计 ISCO-08 大类 4 文书支持人员。明细按调查原值加总，不做全球放大。','日本的实际工时包含兼业，中国的城乡差额为结构估算。两者均未合并至上表。','办公任务分布在多个职业中。使用流程表时应逐项回扣已分配职业人时。','第 25 册为旧快照。新样本替换原有地区选择表，不能再加一次原样本。'],11):
    s.merge_range(i,0,i,6,txt,note);s.set_row(i,32)
s=tab('文书职业95地','分母为同调查总计行人数乘周工时。B 为序列中断。排除 U 标记、零值及空值。总计人数采用原调查口径。样本内工时占比按总量加权。','地区 调查 来源注释 层级 总计千人 总计千人时/周 文书千人 文书周时/人 文书千人时/周 文书工时占比 人数标记 工时标记 地区模型千人',[10,14,22,11,17,19,14,14,18,15,11,11,17])
fill(s,[[i[0],i[1],v.note_source_h,'二位' if i in b.index else '一位',new.loc[i,'obs_value_e'],new.loc[i,'P'],v.obs_value_e,v.obs_value_h,v.P,v.P/new.loc[i,'P'],v.obs_status_e,v.obs_status_h,m.get(i[0])] for i,v in off.sort_index().iterrows()],[4,5,6,7,8,12],[9])
s.write('A101','全样本',heading)
for colnum,L in [(4,'E'),(5,'F'),(6,'G'),(8,'I')]:s.write_formula(100,colnum,f'=SUM({L}5:{L}99)',num,[new.obs_value_e.sum(),new.P.sum(),off.obs_value_e.sum(),0,off.P.sum()][colnum-4])
s.write_formula('H101','=I101/G101',num,off.P.sum()/off.obs_value_e.sum());s.write_formula('J101','=I101/F101',pct,off.P.sum()/new.P.sum())
s=tab('文书二位明细','41 一般文书及键盘操作，42 客户服务，43 数字与物料记录，44 其他文书支持。只显示通过核查的记录。使用此表替换相应大类，禁止重复相加。','地区 调查 职业组 千人 周时/人 千人时/周 人数标记 工时标记',[11,17,22,16,15,21,13,13])
fill(s,[[i[0],i[1],v.classif1,v.obs_value_e,v.obs_value_h,v.P,v.obs_status_e,v.obs_status_h] for i,v in part.sort_index().iterrows()],[3,4,5])
s=tab('两地新增','就业人数取补充来源，工时取首选来源。两表均限定同一调查。NGA 是住户综合调查，POL 是欧盟劳动力调查。总计与职业明细不能相加。','地区 调查 职业组 千人 周时/人 千人时/周 人数首选标志 工时首选标志',[11,17,24,17,16,21,16,16])
gx=pd.concat([j.loc[list(added.items())],p.set_index(['ref_area','source']).loc[list(added.items())]])
fill(s,[[i[0],i[1],v.classif1,v.obs_value_e,v.obs_value_h,v.P,v.best_source_e,v.best_source_h] for i,v in gx.sort_index().iterrows()],[3,4,5])
s=tab('日本原表','2024 年日本劳动力调查 II-3 表第 1 页。分职业平均周工时已与 II-11-1 比对。直接采用公布的延周工时，含多份工作。万人和万小时分别取整。','表行 职业 原文 就业万人 暂休万人 实际工作万人 工时不详万人 周时/人 万人时/周 占全国工时',[9,20,29,12,12,14,13,12,15,13])
fill(s,[[15,'全国','総数',*jt[14][14:17],*jt[14][36:39],1]]+jr,pc=[9])
s=tab('中国城乡','年鉴就业构成与年末城乡就业数结合，估算职业人数结构。乡村列是差额情景，未使用城镇工时补乡村。蓝底可调。','国内职业 全国人数% 城镇人数% 城镇周时 全国估算万人 城镇估算万人 乡村差额万人 乡村人数份额',[34,14,14,12,17,17,17,17])
for i,(name,nv,cv,h) in enumerate(cn.values,5):
    s.set_row(i-1,32);s.write(i-1,0,name);s.write_row(i-1,1,[nv,cv,h],entry)
    ne=73439*nv/cn.iloc[:,1].sum();ce=47345*cv/cn.iloc[:,2].sum()
    for j0,(ex,val) in enumerate([(f'$B$14*B{i}/SUM(B$5:B$11)',ne),(f'$B$15*C{i}/SUM(C$5:C$11)',ce),(f'E{i}-F{i}',ne-ce),(f'G{i}/($B$14-$B$15)',(ne-ce)/26094)],4):s.write_formula(i-1,j0,'='+ex,pct if j0==7 else num,val)
s.write('A14','全国年末就业（万人）');s.write('B14',73439,entry);s.write('A15','城镇年末就业（万人）');s.write('B15',47345,entry)
s.write('A16','乡村年末差额（万人）');s.write_formula('B16','=B14-B15',num,26094)
s.merge_range('A18:H18','另据国家统计局时间利用调查，农村有酬劳动参与者日均 382 分钟，参与率 57.9%。调查对象为 6 岁及以上居民，不能按就业人口解释。',note);s.set_row(17,42)
s.write('A19','农村居民日均有酬劳动（分钟）');s.write_formula('B19','=382*57.9%',num,382*.579)
s.conditional_format('G5:G11',{'type':'cell','criteria':'<','value':0,'format':st(bg_color='#FADBD8')})
s=tab('保留交易算例','对照方案，限仍需处理发票的场景。美国零售商案例，工序止于进入对账队列。蓝底可调。每个例外件的处理分钟是工程输入，未实测。30 秒按单件串行占用试算，不能解释成 CPU 时间。','指标 数值 口径与依据',[35,18,76])
params=[
 ('输入发票数',1000,'统一比较单位。每张发票按一次输入计算'),
 ('人工处理下限（分/张）',3,'厂商案例的原作业时间范围'),
 ('人工处理上限（分/张）',5,'同上'),
 ('直接入队率（%）',93,'免人工检查进入对账队列的比例'),
 ('软件秒/张',30,'案例中的近似自动处理时长'),
 ('例外复核（分/张）',4,'试取原时长中点，可改为实际复核记录，默认值只用于试验'),
 ('峰日输入量',700,'案例披露的峰日发票量'),
 ('净处理窗口（小时）',8,'试验输入。假定峰日总量可在该窗口内均匀处理')]
for i,(nm,v,txt) in enumerate(params,4):
    s.set_row(i,29);s.write(i,0,nm);s.write(i,1,v,entry);s.write(i,2,txt)
s.data_validation('B8',{'validate':'decimal','criteria':'between','minimum':0,'maximum':100})
for rng in ['B5:B7','B9:B12']:s.data_validation(rng,{'validate':'decimal','criteria':'>','value':0})
for i,(nm,fx,val,txt) in enumerate([
 ('原人工下限（人时）','B5*B6/60',50,'相同工序范围'),
 ('原人工上限（人时）','B5*B7/60',1000*5/60,'不含后续审批和付款'),
 ('免检入队量（张）','B5*B8/100',930,'期望值'),
 ('待复核量（张）','B5-B15',70,'尚须交由例外处理环节'),
 ('串行占用（流程小时）','B5*B9/3600',1000/120,'假定所有输入均运行一次，未加重试'),
 ('人工复核负荷（人时）','B16*B10/60',70*4/60,'局部压力测试。还需核算抽查、纠错、维护及争议处理'),
 ('峰日串行占用（流程小时）','B11*B9/3600',700/120,'不含例外件的额外机器处理'),
 ('峰日最低并行通道数','ROUNDUP(B19/B12,0)',1,'按总量计算的理论下限。短时集中、故障及备用另计'),
 ('峰日例外量（张）','B11*(1-B8/100)',49,'按平均入队率不变推算'),
 ('峰日复核负荷（人时）','B21*B10/60',49*4/60,'若要求无人值守，应进一步设计该部分的自主处理机制')
 ],12):
    s.set_row(i,32);s.write(i,0,nm);s.write_formula(i,1,'='+fx,num,val);s.write(i,2,txt)
s=tab('来源','国际数据与日本原表见下载链接。其余来源为公开资料。国内职业份额与年末人数取第 25 册的同版数据。','来源 网址或输入 SHA-256',[38,74,48])
files.append((prior.name,'第 25 册，地区核对与中国城镇页',hashlib.sha256(prior.read_bytes()).hexdigest()))
for label,url in [('ILO 数据字典与接口','https://rplumber.ilo.org/'),('职业分类','https://webapps.ilo.org/ilostat-files/ISCO/newdocs-08-2021/ISCO-08/ISCO-08%20EN%20Vol%201.pdf'),('中国时间利用调查','https://www.stats.gov.cn/zwfwck/sjfb/202410/t20241031_1957215.html'),('日本工时定义','https://www.stat.go.jp/english/data/roudou/pdf/definite.pdf'),('UiPath 及 Accelirate 案例','https://www.uipath.com/resources/automation-case-studies/major-retailer-rpa'),('客服辅助研究','https://doi.org/10.1093/qje/qjae044'),('Oracle 内部调拨','https://docs.oracle.com/en/cloud/saas/supply-chain-and-manufacturing/26a/faims/internal-material-transfer-process-flow.html'),('SAP 收货结算','https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ed84b70c199d4470ae2e5ccb93b2e45b/1771b6531de6b64ce10000000a174cb4.html')]:files.append((label,url,''))
for i,(name,url,digest) in enumerate(files,4):
    s.set_row(i,54);s.write(i,0,name)
    if url.startswith('https'):s.write_url(i,1,url,normal)
    else:s.write(i,1,url)
    s.write(i,2,digest)
wb.close()
