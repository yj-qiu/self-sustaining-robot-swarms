"""2024 occupation coverage check. Python 3, pandas, xlsxwriter. Run with a local data cache."""
from pathlib import Path
import pandas as pd
import numpy as np
import hashlib, sys, subprocess
root=Path(sys.argv[1] if len(sys.argv)>1 else 'ilo-cache')
root.mkdir(exist_ok=True,parents=True)
files=[]
def load(name,dic=False):
    code=name+('.csv' if dic else '_A.csv.gz')
    url='https://rplumber.ilo.org/'+('metadata/dic?var='+name+'&lang=en&format=.csv' if dic else 'data/indicator/?id='+name+'_A&format=.csv.gz')
    f=root/code
    if not f.exists():
        pending=f.with_suffix('.part')
        subprocess.run(['curl','--retry','2','--fail','-LsS',url,'-o',str(pending)],check=True)
        pending.replace(f)
    files.append([code,url,hashlib.sha256(f.read_bytes()).hexdigest()])
    return pd.read_csv(f,keep_default_na=False,low_memory=False)
def sex(name):
    d=load(name)
    d=d[d.sex.eq('SEX_T')].copy()
    d['obs_value']=pd.to_numeric(d.obs_value,errors='coerce')
    return d
names=load('ref_area',True).set_index('ref_area')['ref_area.label']
occ=load('classif1',True).set_index('classif1')['classif1.label']
m=sex('EMP_2EMP_SEX_AGE_NB')
m=m[m.time.eq(2024)&m.classif1.eq('AGE_YTHADULT_YGE15')].set_index('ref_area').obs_value
world=m.X01
m=m[m.index.str.fullmatch('[A-Z]{3}')]
key=['ref_area','source','classif1','time']
def join(l):
    e,h=[sex(prefix+'_TEMP_SEX_'+l+'_NB') for prefix in ('EMP','HOW')]
    data=e.merge(h,on=key,suffixes=('_e','_h'),validate='one_to_one')
    take=data.note_indicator_h.str.contains('T11:142') & data.note_source_e.eq(data.note_source_h)
    for i in ['e','h']:
        take &= data['obs_status_'+i].isin(['','B']) & data['obs_value_'+i].gt(0)
    d=data[take].copy()
    d['P']=d.obs_value_e*d.obs_value_h
    return d,e[e.time==2024],h[h.time==2024]
two,emp,hrs=join('OC2')
one,_,_=join('OCU')
def cohort(d,prefix,year,tag,exclude):
    d=d[(d.time==year)&d.classif1.str.startswith(prefix)].copy()
    total=d[d.classif1.eq(prefix+'TOTAL')].set_index('ref_area')
    assert total.index.is_unique, 'Multiple sources for one area. Resolve before adding any totals.'
    detail=d[d.classif1.str.fullmatch(prefix+('[0-9]{2}' if prefix.startswith('OC2') else '[0-9]'))]
    detail=detail[detail.ref_area.isin(total.index.difference(exclude))].copy()
    summary=total[['source','note_source_e','obs_value_e','obs_value_h','P']].join(detail.groupby('ref_area').agg(cells=('P','size'),N=('obs_value_e','sum'),T=('P','sum')),how='inner')
    summary['scope']=tag
    summary['year']=year
    summary['nr']=summary.N/summary.obs_value_e
    summary['tr']=summary['T']/summary.P
    summary['model']=m.reindex(summary.index)
    summary['name']=names.reindex(summary.index)
    detail['scope']=tag
    print(tag, 'areas:',len(summary),'records:',len(detail))
    if len(summary)<40:print(' ',','.join(summary.index))
    return summary,detail
rows=[];cells=[];seen=set()
for d,prefix,yr,tag in [(two,'OC2_ISCO08_',2024,'A 二位'),(one,'OCU_ISCO08_',2024,'B 一位'),(two,'OC2_ISCO88_',2024,'C 旧版'),(two,'OC2_ISCO08_',2025,'D 次年'),(two,'OC2_ISCO08_',2023,'E 上年')]:
    ss,dd=cohort(d,prefix,yr,tag,seen)
    rows.append(ss);cells.append(dd)
    seen.update(ss.index)
z=pd.concat(rows);p=pd.concat(cells)
assert z.index.is_unique
print('geo',world)
for j in (1,2,3,5):
    zz=pd.concat(rows[:j])
    print(j,zz.model.count(),zz.model.sum()/world,zz.N.sum(),zz['T'].sum())


print('year24 totals',emp.ref_area.nunique(),hrs.ref_area.nunique(),len(set(emp.ref_area)&set(hrs.ref_area)),rows[0]['tr'].lt(.95).sum())

# Reporting tables. Country aggregates and details are snapshots, not live formulas.
import xlsxwriter as xw
from xlsxwriter.utility import xl_col_to_name as col
out=Path(sys.argv[2]) if len(sys.argv)>2 else root/'audit.xlsx'
wb=xw.Workbook(out,{'strings_to_urls':False})
def fmt(**kw):
    return wb.add_format(dict(font_name='Microsoft YaHei',font_size=10,valign='vcenter',**kw))
title=fmt(bold=True,bg_color='#17344D',font_color='white',indent=1)
note=fmt(bg_color='#EAF1F6',font_color='#27465D',text_wrap=True,indent=1)
head=fmt(bg_color='#106C70',font_color='white',bold=True,text_wrap=True,align='center')
num=fmt(num_format='#,##0.000',font_color='#174B54')
pct=fmt(num_format='0.00%',font_color='#105856')
ink=fmt(text_wrap=True,font_color='#183449')
blue=fmt(num_format='#,##0.00',font_color='#1253A1',bg_color='#E6F2FF')
alert=fmt(bg_color='#FFECD4',font_color='#923F22')
def tab(name,caption,info,fields,widths):
    sh=wb.add_worksheet(name)
    sh.freeze_panes(4,1);sh.hide_gridlines(2);sh.set_landscape();sh.fit_to_pages(1,0);sh.repeat_rows(0,3)
    sh.set_tab_color('#106C70');sh.set_row(0,28);sh.set_row(1,38);sh.set_row(3,32)
    sh.merge_range(0,0,0,len(widths)-1,caption,title)
    sh.merge_range(1,0,1,len(widths)-1,info,note)
    for j,(h,w) in enumerate(zip(fields,widths,strict=True)):
        sh.set_column(j,j,w,ink)
        sh.write(3,j,h,head)
    return sh
def data(sh,rows,nums=(),pcts=(),height=23):
    for i,vals in enumerate(rows,4):
        sh.set_row(i,height)
        for j,v in enumerate(vals):
            if pd.isna(v): continue
            sh.write(i,j,v,pct if j in pcts else num if j in nums else ink)
    sh.autofilter(3,0,i,len(vals)-1)
s=tab('总览','24–25   /   2024 年职业工时配对与缺口','A、B 同年同版且不重叠。C 至 E 仅备查。地区权重只反映入选地区在 ILO 模型中的就业规模，不能当作已观测工时比例。中国另页。',['样本','地区数','职业记录','就业配对率','工时复原率','有模型权重地区','地区权重','适用范围'],[17,12,13,16,16,15,14,47])
coh=[rows[0],rows[1],pd.concat(rows[:2]),*rows[2:]]
labels=['A 二位','B 一位','A+B','C 旧版','D 次年','E 上年']
notes=['2024 年二位组。含 %d 个口径特殊地区'%rows[0].note_source_e.ne('R1:3513').sum(),'2024 年在一位表补充配对','2024 年 ISCO-08 合并样本，不叠加 C–E','2024 年 ISCO-88','2025 年二位表。含跨年及地域限制','2023 年二位表']
data(s,[[l,len(g),g.cells.sum(),g.N.sum()/g.obs_value_e.sum(),g['T'].sum()/g.P.sum(),g.model.count(),g.model.sum()/world,n] for l,g,n in zip(labels,coh,notes)],(),[3,4,6],33)
for i,t in enumerate(['就业配对率 = 入选职业就业人数 / 同一批调查的总计人数。工时复原率 = 分职业人数与周工时乘积之和 / 总计人数与总计周工时乘积之和。',
    '地区权重 = 可匹配地区的 ILO 2024 年 15 岁以上模型就业数 / 世界模型就业数（千人） '+f'{world:,.3f}。口径受限地区仍使用全区权重。缺失权重不填零。',
    '分组与明细为 原始表提取快照。中国城镇和货运两页的蓝底数值可改。来源与脚本见工作记录。'],11):
    s.merge_range(i,0,i,7,t,note);s.set_row(i,32)
s=tab('地区核对','01   /   地区总计与职业明细的差额','按组内工时复原率由低到高排列。橙色低于 95% 或高于 100%，仅作复核提示。模型权重按统一的 2024 年计算。',['地区','分组','年份','调查代码','职业数','总计千人','配对千人','配对率','总计周时/人','配对千人时/周','复原率','模型千人','口径备注','英文地区名'],[11,12,10,15,10,16,16,12,12,19,13,16,23,31])
extra={'S3:26':'非日历年','S4:34':'不含部分地区','S4:33':'主要城市或都市区','T3:104':'最高74岁','S3:9':'第二季度','T2:85':'最低16岁','T3:94':'最高64岁','S3:21':'10月','S4:6333':'不含加沙地带'}
data(s,[[k,r.scope,r.year,r.source,r.cells,r.obs_value_e,r.N,r.nr,r.obs_value_h,r['T'],r.tr,r.model,extra.get(r.note_source_e.split('_')[-1],''),r['name']] for k,r in z.sort_values(['scope','tr']).iterrows()],[5,6,8,9,11],[7,10],30)
s.conditional_format('K5:K'+str(4+len(z)),{'type':'cell','criteria':'not between','minimum':.95,'maximum':1,'format':alert})
s=tab('职业明细','02   /   每行对应一个地区、调查、年度和职业组','人数以千人为单位。周工时按主业口径取值。B 表示序列中断，U 已剔除。工时乘积为周量。按地区代码可回查总计。',['地区','分组','年份','调查代码','职业组','千人','小时/人周','千人时/周','人数标记','工时标记','职业说明'],[11,12,9,15,21,14,13,18,10,10,75])
data(s,[[r.ref_area,r.scope,r.time,r.source,r.classif1,r.obs_value_e,r.obs_value_h,r.P,r.obs_status_e,r.obs_status_h,occ[r.classif1]] for r in p.itertuples()],[5,6,7],(),34)
s=tab('补查清单','03   /   模型内有规模、A+B 未覆盖的地区','按 ILO 模型就业人数排序。两列调查代码来自 2024 年二位表。空白表示该表未见相应记录。标记 C–E 的地区已有其他口径可供参照。',['地区','名称','模型千人','世界占比','人数表来源','工时表来源','后备数据'],[11,41,19,16,22,22,29])
def src(d,k):return ','.join(d.loc[d.ref_area.eq(k),'source'].unique())
data(s,[[k,names[k],v,v/world,src(emp,k),src(hrs,k),z.loc[k,'scope'] if k in z.index else ('另见中国城镇' if k=='CHN' else '')] for k,v in m[~m.index.isin(coh[2].index)].sort_values(ascending=False).items()],[2],[3],27)
s=tab('中国城镇','04   /   2024 年中国城镇职业结构及周工时','表 2-8 与 2-21 的原始构成分别合计 99.99% 和 100.01%。按各列总和归一。F 列是每 100 名城镇就业者贡献的周人时。全国列仅供对照。',['国内职业','全国就业构成 %','城镇就业构成 %','城镇周时/人','城镇就业权重','每百人周人时','城镇工时权重','工时与人数份额差（百分点）'],[33,15,15,14,16,17,16,18])
cn=['单位负责人','专业技术人员','办事人员和有关人员','社会生产服务和生活服务人员','农林牧渔业生产及辅助人员','生产制造及有关人员','其他']
nat=[1.49,9.87,10.16,34.38,22.07,21.98,.04]
ct=[2.05,13.37,13.75,42.09,7.4,21.31,.04]
hr=[49.8,44.5,45.4,51.1,37.2,52.2,49.2]
avg=np.average(hr,weights=ct)
for i,(nm,n,c,h) in enumerate(zip(cn,nat,ct,hr),5):
    s.set_row(i-1,29);s.write(i-1,0,nm,ink);s.write_row(i-1,1,[n,c,h],blue)
    v=c/sum(ct)
    for j,(fx,res,style) in enumerate([(f'C{i}/SUM(C$5:C$11)',v,pct),(f'100*E{i}*D{i}',100*v*h,num),(f'F{i}/SUM(F$5:F$11)',v*h/avg,pct),(f'(G{i}-E{i})*100',100*v*(h/avg-1),num)],4):
        s.write_formula(i-1,j,'='+fx,style,res)
s.data_validation('B5:D11',{'validate':'decimal','criteria':'>=','value':0})
s.write('A12','合计或均值',head)
for j,v in enumerate([sum(nat),sum(ct),avg,1,100*avg,1,0],1):
    c=col(j);s.write_formula(11,j,'=F12/100' if j==3 else f'=SUM({c}5:{c}11)',pct if j in [4,6] else num,v)
s.merge_range('A14:H14','国家统计局公布的年末就业人数用于核对人口范围。此处不以年末人数代替全年平均人数。',note)
s.write('A15','全国年末就业（万人）');s.write('B15',73439,blue);s.write('A16','城镇年末就业（万人）');s.write('B16',47345,blue)
s.write('A17','乡村年末差额（万人）');s.write_formula('B17','=B15-B16',num,26094)
s.write('A18','年鉴城镇总计周工时');s.write('B18',48.6,blue);s.write('A19','加权与公布差（小时）');s.write_formula('B19','=D12-B18',num,avg-48.6)
s=tab('货运对照','05   /   同量交付试验 · 轮胎从工厂运往郡山配送中心','数据见东北运输局实证第 14–16 页。蓝底为输入。列 B–D 依次为原工艺、报告单趟比较、两趟一次空架装卸。车辆以单车连续占用计算。',['项目','散装','架运·每趟返架','架运·两趟一次','解释'],[34,18,19,20,62])
inputs=[('每趟轮胎（条）',850,476,476,'试验采用 14 架，每架 34 条'),('往返行驶（分）',179,179,179,'按报告比较表的去程90、回程89分钟'),('装车（分）',90,30,30,'原工艺为报告设定的对照'),('装车人数',3,2,2,'含检验等直接人员'),('卸车（分）',120,15,15,'仓库卸车'),('卸车人数',3,2,2,'不另加司机'),('每趟空架作业次数',0,1,.5,'0.5 仅代表试验日的分摊，长期返架能力需复核'),('空架装卸总分/次',0,17,17,'7 分钟装、10 分钟卸'),('空架作业人数',0,2,2,'装与卸各两人')]
for i,(nm,b,c,d,nt) in enumerate(inputs,4):
    s.set_row(i,28);s.write(i,0,nm);s.write_row(i,1,[b,c],blue);s.write(i,4,nt)
    if i==10:s.write(i,3,d,blue)
    else:s.write_formula(i,3,'=C'+str(i+1),num,d)
s.data_validation('B5:C5',{'validate':'integer','criteria':'>','value':0})
s.data_validation('D11',{'validate':'decimal','criteria':'>=','value':0})
s.data_validation('B6:C13',{'validate':'decimal','criteria':'>=','value':0})
s.data_validation('D11',{'validate':'decimal','criteria':'>=','value':0})
for j,k in enumerate('BCD',1):
    q,v,l,a,u,b,f,t,n=[r[j] for r in inputs]
    minutes=v+l+u+f*t;labor=l*a+u*b+f*t*n
    for i,(nm,expr,val,style,nt) in enumerate([
        ('装卸人分/趟','@7*@8+@9*@10+@11*@12*@13',labor,num,'含空架，不含行车、额外备货和未记录待命'),
        ('车分/趟','@6+@7+@9+@11*@12',minutes,num,'行车及已列作业，未计休息'),
        ('装卸人时/千条','@14*1000/@5/60',labor*1000/q/60,num,'稳态满载折算，非单批整数派车'),
        ('车辆小时/千条','@15*1000/@5/60',minutes*1000/q/60,num,'周转约束'),
        ('装卸人时变化','@16/$B16-1',labor/q*850/630-1,pct,'负数表示减少'),
        ('车辆时间变化','@17/$B17-1',minutes/q*850/389-1,pct,'正数表示等量交付更占用车辆'),
        ('车时持平所需最低载量（条）','ROUNDUP(@15*$B5/$B15,0)',int(np.ceil(minutes*850/389)),num,'假定周转时间固定，未考虑架位取整与载重验收')],13):
        if j==1:s.write(i,0,nm);s.write(i,4,nt);s.set_row(i,30)
        s.write_formula(i,j,'='+expr.replace('@',k),style,val)
for name,url in [('ILOSTAT 数据说明','https://ilostat.ilo.org/data/bulk/'),('中国口径','https://www.stats.gov.cn/hd/lyzx/zxgk/202504/t20250430_1959536.html'),('中国年末就业','https://www.stats.gov.cn/zwfwck/sjfb/202502/t20250228_1958817.html'),('年鉴表2-8','https://dashboard.laodongqushi.com/yearbook/2025/2-8/'),('年鉴表2-21','https://dashboard.laodongqushi.com/yearbook/2025/2-21/'),('年鉴表2-25','https://dashboard.laodongqushi.com/yearbook/2025/2-25/'),('轮胎运输试验','https://wwwtb.mlit.go.jp/tohoku/fs/pdf-file/fs-yu034.pdf#page=17'),('自动卸车案例','https://www.joloda.com/media/ecvj20dk/mm-packaging-case-study_digital.pdf#page=8')]:files.append([name,url,''])
s=tab('资料','06   /   资料与版本核对','ILOSTAT 文件可由复算脚本下载。在线库会修订，先核对压缩文件摘要。年鉴数据来自中国劳动数据台的公开转录。',['表名','链接','SHA-256（提取文件）'],[35,65,49])
for i,(nm,url,digest) in enumerate(files,4):
    s.set_row(i,53);s.write(i,0,nm);s.write_url(i,1,url,ink);s.write(i,2,digest)
wb.close()
