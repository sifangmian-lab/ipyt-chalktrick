import fs from 'node:fs/promises';
import { createRequire } from 'node:module';
import { fileURLToPath, pathToFileURL } from 'node:url';
const runtimeRequire = createRequire('C:/Users/29125/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/.resolver.cjs');
const { Workbook, SpreadsheetFile } = await import(pathToFileURL(runtimeRequire.resolve('@oai/artifact-tool')).href);
const dir = fileURLToPath(new URL('.', import.meta.url));
const wb = Workbook.create();
const names = ['结果与流程','斜面记录','水平记录','装置与标定'];
const [summary,incline,horizontal,cal] = names.map(n=>wb.worksheets.add(n));
const colors = {ink:'#172B4D',navy:'#233B61',input:'#FFF4D6',calc:'#EDF2F7',muted:'#63758A',line:'#D9E2EC'};
function cell(sh,at,v){sh.getRange(at).values=[[v]];}
function formula(sh,at,v){sh.getRange(at).formulas=[[v]];}
function base(sh,range){sh.showGridLines=false;sh.getRange(range).format.font={name:'Microsoft YaHei',size:11,color:colors.ink};sh.getRange(range).format.rowHeight=25;sh.getRange(range).format.verticalAlignment='center';}
function header(sh,range){sh.getRange(range).format={fill:colors.navy,font:{name:'Microsoft YaHei',size:11,bold:true,color:'#FFFFFF'},wrapText:true,horizontalAlignment:'center',verticalAlignment:'center',rowHeight:50};}
function input(sh,range){sh.getRange(range).format.fill=colors.input;sh.getRange(range).setNumberFormat('0.000');}
function calcRange(sh,range){sh.getRange(range).format.fill=colors.calc;sh.getRange(range).setNumberFormat('0.0000');}
function col(sh,c,width){sh.getRange(`${c}:${c}`).format.columnWidth=width;}
function raw(sh,headers,rows,last){base(sh,`A1:${last}${rows.length+1}`);sh.getRange(`A1:${last}1`).values=[headers];sh.getRange(`A2:${last}${rows.length+1}`).values=rows;header(sh,`A1:${last}1`);sh.freezePanes.freezeRows(1);sh.freezePanes.freezeColumns(3);sh.tables.add(`A1:${last}${rows.length+1}`,true,sh===incline?'InclineRecords':'HorizontalRecords');sh.getRange(`A2:${last}${rows.length+1}`).format.rowHeight=27;}

base(summary,'A1:H64');summary.tabColor=colors.navy;
['A','B','C','D','E','F','G','H'].forEach((c,i)=>col(summary,c,[28,14,14,16,16,18,18,48][i]));
cell(summary,'A2','E1 静摩擦实验');summary.getRange('A2:H2').format.font={name:'Microsoft YaHei',size:16,bold:true,color:colors.ink};summary.getRange('A3:H3').format.borders={bottom:{style:'thin',color:colors.line}};
cell(summary,'A4','黄色格填写实测值。灰色格自动计算。所有空白均表示未测。');
cell(summary,'A5','重力加速度 g');cell(summary,'B5',9.810);cell(summary,'C5','m/s²');
cell(summary,'D5','拟合参考时间 t_ref');cell(summary,'E5',10);cell(summary,'F5','s');
cell(summary,'A6','目标时间容许偏差');cell(summary,'B6',0.1);summary.getRange('B6').setNumberFormat('0%');
cell(summary,'D6','用途');cell(summary,'E6','E1 端面接触标定');
input(summary,'B5:B6');summary.getRange('B6').setNumberFormat('0%');input(summary,'E5');
cell(summary,'A7','H 统计保留超窗有效数据，完成次数仅计达窗数据；超窗需补测。');
summary.getRange('A9:H9').values=[['条件','计划次数','有效总数','完成计划次数','μs 均值','技术重复 s','平均实际时间/s','说明']];header(summary,'A9:H9');

const ih=['单次编号','任务','试样编号','跑道','目标升角速率/°每s','总质量/g','倾角读数/°','倾角零点/°','沿板长度L/mm','竖直高差h/mm','t_stop/s','t_开始升角/s','t_最后静止/s','t_首次运动/s','实际升角速率/°每s','温度/°C','相对湿度/%','视频文件','人工判定','备注','θc计算/°','t_break/s','实际静止时间/s','μs计算','μs平方','纳入统计','实测日期','测角标定编号','清洁与预滑规程版本'];
const ir=[];
for(let i=0;i<30;i++){const a=Array(26).fill(null);a[0]=`P1-${String(i+1).padStart(3,'0')}`;a[1]='P1';a[2]='S01';a[3]=['A','B','C'][i%3];ir.push(a);}
for(let i=0;i<15;i++){const a=Array(26).fill(null);a[0]=`P2-${String(i+1).padStart(3,'0')}`;a[1]='P2';a[2]='S01';a[4]=[0.1,0.2,0.5][i%3];ir.push(a);}
for(let i=0;i<30;i++){const a=Array(26).fill(null);a[0]=`B-${String(i+1).padStart(3,'0')}`;a[1]='B';a[2]=['S01','S02','S03'][i%3];ir.push(a);}
for(let i=0;i<30;i++){const a=Array(26).fill(null);a[0]=`I补-${String(i+1).padStart(3,'0')}`;ir.push(a);}
ir.forEach(a=>a.push(null,null,null));
raw(incline,ih,ir,'AC');input(incline,'D2:T106');incline.getRange('R2:T106').setNumberFormat('@');calcRange(incline,'U2:Z106');input(incline,'AA2:AC106');incline.getRange('AA2:AA106').setNumberFormat('yyyy-mm-dd');incline.getRange('AB2:AC106').setNumberFormat('@');col(incline,'AA',18);col(incline,'AB',24);col(incline,'AC',26);
for(const c of ['A','B','C','D','E','F','G','H','I','J','K','L','M','N','O','P','Q','U','V','W','X','Y','Z'])col(incline,c,c==='A'?18:16);
col(incline,'R',32);col(incline,'S',14);col(incline,'T',38);
incline.getRange('S2:S106').dataValidation={rule:{type:'list',values:['有效','无效','待判']}};
incline.getRange('B2:B106').dataValidation={rule:{type:'list',values:['P1','P2','B']}};
for(let r=2;r<=106;r++){
 formula(incline,`U${r}`,`=IF(COUNT(G${r}:H${r})=2,IF(AND(G${r}-H${r}>0,G${r}-H${r}<90),G${r}-H${r},"检查角度"),IF(COUNT(I${r}:J${r})=2,IF(AND(I${r}>0,J${r}>0,J${r}<I${r}),DEGREES(ASIN(J${r}/I${r})),"检查几何"),""))`);
 formula(incline,`V${r}`,`=IF(COUNT(M${r}:N${r})=2,IF(N${r}>=M${r},AVERAGE(M${r}:N${r}),"检查时序"),"")`);
 formula(incline,`W${r}`,`=IF(AND(ISNUMBER(V${r}),ISNUMBER(K${r})),IF(V${r}>K${r},V${r}-K${r},"检查时序"),"")`);
 formula(incline,`X${r}`,`=IF(ISNUMBER(U${r}),TAN(RADIANS(U${r})),"")`);
 formula(incline,`Y${r}`,`=IF(ISNUMBER(X${r}),X${r}^2,"")`);
 formula(incline,`Z${r}`,`=IF(S${r}="","",IF(S${r}<>"有效","否",IF(AND(ISNUMBER(X${r}),ISNUMBER(W${r}),C${r}<>"",D${r}<>"",ISNUMBER(L${r}),ISNUMBER(M${r}),ISNUMBER(N${r}),L${r}>=K${r},M${r}>=L${r}),"是","待补字段")))`);
}

const hh=['单次编号','轮次','试样编号','目标静止时间/s','建议批次','跑道','总质量/g','校正Fcrit/N','板坡角α/°','拉力上偏角β/°','t_stop/s','t_restart/s','t_最后静止/s','t_首次运动/s','实际rF/N每s','等待末拉力/N','温度/°C','相对湿度/%','力原始文件','视频文件','人工判定','备注','t_break/s','实际静止时间/s','加载时间/s','法向力N/N','μs计算','ln(t/t_ref)','μs平方','纳入统计','目标时间窗','实测日期','测力与同步标定编号','清洁与预滑规程版本'];
let seed=20261029;
function random(){seed^=seed<<13;seed^=seed>>>17;seed^=seed<<5;return(seed>>>0)/4294967296;}
const hr=[];const schedule=[];
for(let round=1;round<=30;round++){
 const times=[2,5,10,30,60,120];for(let j=5;j>0;j--){const k=Math.floor(random()*(j+1));[times[j],times[k]]=[times[k],times[j]];}
 const sample=['S01','S02','S03'][(round-1)%3];schedule.push({round,sample,batch:Math.ceil(round/10),times});
 for(const t of times){const a=Array(31).fill(null);a[0]=`H-${sample}-R${String(round).padStart(2,'0')}-T${String(t).padStart(3,'0')}`;a[1]=round;a[2]=sample;a[3]=t;a[4]=Math.ceil(round/10);hr.push(a);}
}
for(let i=0;i<60;i++){const a=Array(31).fill(null);a[0]=`H补-${String(i+1).padStart(3,'0')}`;hr.push(a);}
hr.forEach(a=>a.push(null,null,null));
raw(horizontal,hh,hr,'AH');input(horizontal,'F2:V241');horizontal.getRange('S2:V241').setNumberFormat('@');calcRange(horizontal,'W2:AE241');input(horizontal,'AF2:AH241');horizontal.getRange('AF2:AF241').setNumberFormat('yyyy-mm-dd');horizontal.getRange('AG2:AH241').setNumberFormat('@');col(horizontal,'AF',18);col(horizontal,'AG',26);col(horizontal,'AH',26);
for(let j=0;j<31;j++){let n=j+1,c='';while(n){n--;c=String.fromCharCode(65+n%26)+c;n=Math.floor(n/26);}col(horizontal,c,j===0?34:j===18||j===19||j===21?34:j===2?14:17);}
horizontal.getRange('U2:U241').dataValidation={rule:{type:'list',values:['有效','无效','待判']}};
for(let r=2;r<=241;r++){
 formula(horizontal,`W${r}`,`=IF(COUNT(M${r}:N${r})=2,IF(N${r}>=M${r},AVERAGE(M${r}:N${r}),"检查时序"),"")`);
 formula(horizontal,`X${r}`,`=IF(AND(ISNUMBER(W${r}),ISNUMBER(K${r})),IF(W${r}>K${r},W${r}-K${r},"检查时序"),"")`);
 formula(horizontal,`Y${r}`,`=IF(AND(ISNUMBER(W${r}),ISNUMBER(L${r}),ISNUMBER(K${r})),IF(AND(W${r}>=L${r},L${r}>=K${r}),W${r}-L${r},"检查时序"),"")`);
 formula(horizontal,`Z${r}`,`=IF(COUNT(G${r}:J${r})=4,IF(AND(G${r}>0,H${r}>=0,ABS(I${r})<90,ABS(J${r})<90),G${r}/1000*'结果与流程'!$B$5*COS(RADIANS(I${r}))-H${r}*SIN(RADIANS(J${r})),"检查受力输入"),"")`);
 formula(horizontal,`AA${r}`,`=IF(ISNUMBER(Z${r}),IF(Z${r}>0,(H${r}*COS(RADIANS(J${r}))-G${r}/1000*'结果与流程'!$B$5*SIN(RADIANS(I${r})))/Z${r},"检查法向力"),"")`);
 formula(horizontal,`AB${r}`,`=IF(ISNUMBER(X${r}),IF(AND(X${r}>0,'结果与流程'!$E$5>0),LN(X${r}/'结果与流程'!$E$5),"检查参考时间"),"")`);
 formula(horizontal,`AC${r}`,`=IF(ISNUMBER(AA${r}),AA${r}^2,"")`);
 formula(horizontal,`AD${r}`,`=IF(U${r}="","",IF(U${r}<>"有效","否",IF(AND(ISNUMBER(AA${r}),ISNUMBER(X${r}),ISNUMBER(Y${r}),ISNUMBER(O${r}),ISNUMBER(M${r}),ISNUMBER(N${r}),AA${r}>=0,O${r}>0,C${r}<>"",F${r}<>"",M${r}>=L${r}),"是","待补字段")))`);
 formula(horizontal,`AE${r}`,`=IF(AND(ISNUMBER(D${r}),ISNUMBER(X${r})),IF(D${r}>0,IF(ABS(X${r}-D${r})<=D${r}*'结果与流程'!$B$6,"达窗","超窗"),"检查目标时间"),"")`);
}
for(const [sh,range,colName] of [[incline,'Z2:Z106','Z'],[horizontal,'AD2:AD241','AD']])sh.getRange(range).conditionalFormats.add('containsText',{text:'待补',format:{fill:'#FCE8E6',font:{color:'#A32725'}}});
horizontal.getRange('AE2:AE241').conditionalFormats.add('containsText',{text:'超窗',format:{fill:'#FCE8E6',font:{color:'#A32725'}}});

const irng=c=>`'斜面记录'!$${c}$2:$${c}$106`;const hrng=c=>`'水平记录'!$${c}$2:$${c}$241`;
const groups=[...['A','B','C'].map(t=>({label:`P1 跑道${t}`,n:10,type:'I',criteria:`${irng('B')},"P1",${irng('D')},"${t}"`,note:'同一试样，三位置交错'})),...[0.1,0.2,0.5].map(t=>({label:`P2 ${t}°/s`,n:5,type:'I',criteria:`${irng('B')},"P2",${irng('E')},${t}`,note:'筛选预实验，不证明速率无影响'})),{label:'B 斜面基线',n:30,type:'I',criteria:`${irng('B')},"B"`,note:'3 个试样，每个 10 次'},...[2,5,10,30,60,120].map(t=>({label:`H 目标${t}s`,n:30,type:'H',criteria:`${hrng('D')},${t}`,note:'每试样每档 10 次，超窗补测'}))];
function groupFormulas(r,g){
 const rg=g.type==='I'?irng:hrng;const valid=g.type==='I'?'Z':'AD',mu=g.type==='I'?'X':'AA',sq=g.type==='I'?'Y':'AC',time=g.type==='I'?'W':'X';const crit=`${g.criteria},${rg(valid)},"是"`;
 cell(summary,`A${r}`,g.label);cell(summary,`B${r}`,g.n);formula(summary,`C${r}`,`=COUNTIFS(${crit})`);
 formula(summary,`D${r}`,g.type==='I'?`=C${r}`:`=COUNTIFS(${crit},${rg('AE')},"达窗")`);
 formula(summary,`E${r}`,`=IF(C${r}>0,SUMIFS(${rg(mu)},${crit})/C${r},"")`);
 formula(summary,`F${r}`,`=IF(C${r}>1,SQRT(MAX(0,(SUMIFS(${rg(sq)},${crit})-C${r}*E${r}^2)/(C${r}-1))),"")`);
 formula(summary,`G${r}`,`=IF(C${r}>0,SUMIFS(${rg(time)},${crit})/C${r},"")`);cell(summary,`H${r}`,g.note);
}
groups.forEach((g,i)=>groupFormulas(10+i,g));
summary.getRange('B10:D22').setNumberFormat('0');summary.getRange('E10:F22').setNumberFormat('0.0000');summary.getRange('G10:G22').setNumberFormat('0.00');
cell(summary,'A24','核心计划共 255 次。P1/P2 用于筛选，基线与时间扫描须至少 3 个独立试样。');
cell(summary,'A25','同一试样重复属于技术重复。统计 s 不是均值标准误或置信区间。');
cell(summary,'A26','H 每个试样的进度');summary.getRange('A26:H26').format.font.bold=true;
summary.getRange('A28:H28').values=[['试样','目标时间/s','有效总数','达窗次数','μs 均值','技术重复 s','平均实际时间/s','每格目标 10 次']];header(summary,'A28:H28');
let sr=29;for(const sample of ['S01','S02','S03'])for(const t of [2,5,10,30,60,120]){
 const crit=`${hrng('C')},"${sample}",${hrng('D')},${t},${hrng('AD')},"是"`;
 cell(summary,`A${sr}`,sample);cell(summary,`B${sr}`,t);formula(summary,`C${sr}`,`=COUNTIFS(${crit})`);formula(summary,`D${sr}`,`=COUNTIFS(${crit},${hrng('AE')},"达窗")`);
 formula(summary,`E${sr}`,`=IF(C${sr}>0,SUMIFS(${hrng('AA')},${crit})/C${sr},"")`);
 formula(summary,`F${sr}`,`=IF(C${sr}>1,SQRT(MAX(0,(SUMIFS(${hrng('AC')},${crit})-C${sr}*E${sr}^2)/(C${sr}-1))),"")`);
 formula(summary,`G${sr}`,`=IF(C${sr}>0,SUMIFS(${hrng('X')},${crit})/C${sr},"")`);sr++;
}
summary.getRange('B29:D46').setNumberFormat('0');summary.getRange('E29:F46').setNumberFormat('0.0000');summary.getRange('G29:G46').setNumberFormat('0.00');
const steps=[
 ['1 制作试样','3 个试样优先来自 3 支粉笔。低重心载片下粘 3–5 mm 厚端面片，只让粉笔着板。'],
 ['2 预处理','统一轻磨、干擦、除尘和磨合。约 100 g 总质量作为起步建议，实测后逐次记录。'],
 ['3 标定','倾角核验，测力工作区加载卸载标定，力—视频同步。先试运行排除翻倒和碰限位。'],
 ['4 P1 / P2','A/B/C 各 10 次；0.1/0.2/0.5°/s 各 5 次。交错执行，冻结跑道和升角速率。'],
 ['5 斜面基线','水平放稳记 t_stop，等 5 s 后匀速升角。保存起滑前后两帧，3 试样各 10 次。'],
 ['6 水平扫描','统一预滑后停稳。按已保存随机顺序完成 30 轮，每轮同一试样做 6 档各一次。'],
 ['7 起滑阈值','用最后静止与首次运动同步定位 Fcrit。运动后的惯性峰不能当作静摩擦阈值。'],
 ['8 时间与力','实际静止=t_break−t_stop；加载时间=t_break−t_restart。α沿牵引上坡为正，β向上为正。'],
 ['9 判定与补测','无效记录保留，写明装置或操作原因。超窗有效记录保留按真实时间分析，另补满计划。'],
 ['10 分析','μ 对逐次 ln(t/10s) 作图，区分试样、日期、顺序及速率；不预设老化斜率为正。'],
 ['无电机方案','水平装置可用手动丝杆拉弹簧＋力传感器＋视频。逐次挂码仅适合粗测并须评估滑轮。'],
 ['随机化记录','水平表为固定随机顺序，xorshift32/Fisher–Yates，种子 20261029。建议批次不是实测日期。'],
 ['可选实验','0.5/1s 短时档通过同步和动态验证后另建记录；本表先覆盖 6 档主扫描。']
];
steps.forEach((a,i)=>{cell(summary,`A${49+i}`,a[0]);cell(summary,`B${49+i}`,a[1]);summary.getRange(`A${49+i}:H${49+i}`).format.rowHeight=28;});

base(cal,'A1:L125');['A','B','C','D','E','F','G','H','I','J','K','L'].forEach((c,i)=>col(cal,c,[26,24,18,24,14,20,20,40,3,3,28,23][i]));
cal.getRange('A1:D1').values=[['装置与当天记录','实测值 / 填写项','单位','要求或定义']];header(cal,'A1:D1');
const configs=[['日期',null,'','每个实验日复制本页另存记录；原记录保留'],['操作者',null,'',''],['黑板编号',null,'','固定同一材质与涂层'],['粉笔品牌与批次',null,'',''],['S01 来源粉笔编号',null,'',''],['S02 来源粉笔编号',null,'',''],['S03 来源粉笔编号',null,'',''],['接触形式与端面尺寸',null,'mm','单端面与三触点分别建数据集'],['载片和牵引点高度',null,'mm','低重心，只让粉笔触板'],['干擦与除尘规程',null,'','起步可同向干擦3次，固定并验证'],['磨合与预滑规程',null,'mm/s，mm','可从10 mm/s、20 mm探索，验证后冻结'],['斜面L及测高基准',null,'mm','L为沿板长，h为转轴至测点竖直高差'],['测角设备与零点编号',null,'','在实际工作角度做独立核验'],['质量校验记录',null,'g','称粉笔、载片、连接件、配重总质量'],['力标定编号与工作区',null,'N','留约20%量程余量，保留加载卸载残差'],['重启程序与实测rF',null,'N/s','起步探索约0.5–1，验证后冻结'],['实际采样率',null,'sample/s','建议从1000起步，核验峰形和动态响应'],['视频实际帧率',null,'fps','普通起滑60–120；短时优先120–240'],['滤波设置与延迟',null,'','记录采集器与传感器的滤波'],['同步偏差与抖动',null,'s','同一触发事件，至少验证5次'],['起滑位移阈值',null,'mm','起步max(0.10mm,3σx)，后续3帧同向运动'],['停止后残余力协议',null,'','停止等待重启与卸载等待不能混合'],['板坡与拉线角定义',null,'°','α沿牵引上坡为正，β相对板面向上为正'],['环境温湿度与变化',null,'°C，%','每轮记录；环境变化时加密'],['原始文件目录及批次',null,'','力文件与视频使用相同单次编号']];
cal.getRange('A2:D26').values=configs;input(cal,'B2:B26');cal.getRange('B2:B26').setNumberFormat('@');col(cal,'D',48);cal.getRange('D2:D26').format.wrapText=true;cal.getRange('A2:D26').format.rowHeight=36;
cal.getRange('A29:H29').values=[['标定编号','标准力/N','原始输出q','加载/卸载','重复号','校正力/N','残差/N','说明']];header(cal,'A29:H29');
const cr=[];for(let point=0;point<6;point++)for(const direction of ['加载','卸载'])for(let rep=1;rep<=3;rep++)cr.push([null,null,null,direction,rep,null,null,`第${point+1}点：参考力以实际砝码总质量计算`]);cal.getRange('A30:H65').values=cr;input(cal,'A30:C65');cal.getRange('A30:A65').setNumberFormat('@');calcRange(cal,'F30:G65');
cell(cal,'K29','力标定 F = a q + b');cell(cal,'K30','拟合斜率 a');cell(cal,'K31','拟合截距 b');input(cal,'L30:L31');
for(let r=30;r<=65;r++){formula(cal,`F${r}`,`=IF(COUNT(C${r},$L$30:$L$31)=3,C${r}*$L$30+$L$31,"")`);formula(cal,`G${r}`,`=IF(AND(ISNUMBER(F${r}),ISNUMBER(B${r})),F${r}-B${r},"")`);}
cell(cal,'A67','标准力按挂钩、托盘和砝码总质量乘 g 计算。通过滑轮标定需评估两侧张力差。');
cell(cal,'A68','拟合 a、b 后填 L30:L31；逐次阈值用起滑同步区间的校正力，填水平表 H 列。');
cal.getRange('A71:H71').values=[['标定编号','标准角/°','仪器读数/°','接近方向','重复号','读数减标准/°','高度h/mm','沿板长L/mm']];header(cal,'A71:H71');
const ar=[];for(const theta of [10,20,30,40,50])for(const direction of ['上升','下降'])for(let rep=1;rep<=3;rep++)ar.push([null,theta,null,direction,rep,null,null,null]);cal.getRange('A72:H101').values=ar;input(cal,'C72:C101');input(cal,'G72:H101');calcRange(cal,'F72:F101');
for(let r=72;r<=101;r++)formula(cal,`F${r}`,`=IF(COUNT(B${r}:C${r})=2,C${r}-B${r},"")`);
cell(cal,'A103','10/20/30/40/50° 为预排标定点，可按实际工作区修改；应填写独立几何标准角。');
cal.getRange('A106:D106').values=[['零点重复号','水平角读数/°','备注','']];header(cal,'A106:C106');for(let i=0;i<5;i++)cell(cal,`A${107+i}`,i+1);input(cal,'B107:B111');
cal.getRange('A114:D114').values=[['质量重复号','总质量/g','备注','']];header(cal,'A114:C114');for(let i=0;i<3;i++)cell(cal,`A${115+i}`,i+1);input(cal,'B115:B117');
cell(cal,'A120','依据：E1详细实验手册（2026-10-27），第1、3、5–15节。');
cell(cal,'A121','无电机方案依据：挂重滑轮替代电机驱动的可行性分析（2026-10-28），第3、5节。');
cell(cal,'A122','尺寸、载荷、速率及仪器配置均为起步建议，须经本装置预实验验证。');
cell(cal,'A123','本文件为空白记录模板。预排编号、时间、顺序和标定角不属于实测结果。');

// Verify representative live calculations, then restore every temporary input.
const tests=[];
function assertNear(label,actual,expected,tol=1e-6){if(typeof actual!=='number'||Math.abs(actual-expected)>tol)throw new Error(`${label}: ${actual} != ${expected}`);tests.push({label,actual,expected});}
const i2=incline.getRange('A2:T2').values;
cell(incline,'G2',30);cell(incline,'H2',0);cell(incline,'K2',0);cell(incline,'L2',5);cell(incline,'M2',154.99);cell(incline,'N2',155.01);cell(incline,'S2','有效');
wb.recalculate();assertNear('incline 30deg',incline.getRange('X2').values[0][0],Math.tan(Math.PI/6));assertNear('incline actual time',incline.getRange('W2').values[0][0],155);assertNear('incline summary valid count',summary.getRange('C10').values[0][0],1);
cell(incline,'G2',null);cell(incline,'H2',null);cell(incline,'I2',400);cell(incline,'J2',200);wb.recalculate();assertNear('geometry L400 h200',incline.getRange('X2').values[0][0],1/Math.sqrt(3));
incline.getRange('A2:T2').values=i2;
const h2=horizontal.getRange('A2:V2').values;
cell(horizontal,'F2','A');cell(horizontal,'G2',100);cell(horizontal,'H2',0.608);cell(horizontal,'I2',0);cell(horizontal,'J2',0);cell(horizontal,'K2',12.4);cell(horizontal,'L2',21.95);cell(horizontal,'M2',22.649);cell(horizontal,'N2',22.651);cell(horizontal,'O2',0.8);cell(horizontal,'U2','有效');
wb.recalculate();assertNear('horizontal normal load',horizontal.getRange('Z2').values[0][0],0.981);assertNear('horizontal mu',horizontal.getRange('AA2').values[0][0],0.608/0.981);assertNear('actual time',horizontal.getRange('X2').values[0][0],10.25);assertNear('loading time',horizontal.getRange('Y2').values[0][0],0.7);assertNear('out-of-window count',summary.getRange('D20').values[0][0],0);
cell(horizontal,'D2',10);wb.recalculate();assertNear('in-window count',summary.getRange('D19').values[0][0],1);
const h3=horizontal.getRange('A3:V3').values;horizontal.getRange('F3:V3').values=horizontal.getRange('F2:V2').values;cell(horizontal,'H3',0.7);wb.recalculate();assertNear('two-trial mean',summary.getRange('E19').values[0][0],(0.608+0.7)/(2*0.981));assertNear('two-trial sample sd',summary.getRange('F19').values[0][0],Math.abs(0.7-0.608)/0.981/Math.sqrt(2));horizontal.getRange('A3:V3').values=h3;
cell(horizontal,'J2',3);wb.recalculate();assertNear('upward pulling correction',horizontal.getRange('AA2').values[0][0],0.608*Math.cos(Math.PI/60)/(0.981-0.608*Math.sin(Math.PI/60)));
cell(horizontal,'J2',0);cell(horizontal,'I2',2);wb.recalculate();assertNear('uphill correction',horizontal.getRange('AA2').values[0][0],(0.608-0.981*Math.sin(Math.PI/90))/(0.981*Math.cos(Math.PI/90)));
cell(horizontal,'G2',null);wb.recalculate();if(horizontal.getRange('AA2').values[0][0]!=='')throw new Error('missing mass should leave mu blank');
horizontal.getRange('A2:V2').values=h2;
wb.recalculate();
console.log((await wb.inspect({kind:'table',range:'结果与流程!A9:H22',include:'values,formulas',tableMaxRows:14,tableMaxCols:8,maxChars:4000})).ndjson);
console.log((await wb.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!',options:{useRegex:true,maxResults:30},summary:'final formula error scan',maxChars:2000})).ndjson);
await fs.writeFile(`${dir}/verification.json`,JSON.stringify({tests,schedule},null,2));
for(const [sheetName,range,label] of [['结果与流程','A1:H25','summary'],['结果与流程','A49:H61','workflow'],['斜面记录','A1:J10','incline_inputs'],['斜面记录','S1:AC10','incline_calculations'],['水平记录','A1:J10','horizontal_inputs'],['水平记录','U1:AH10','horizontal_calculations'],['装置与标定','A1:D14','setup'],['装置与标定','A29:H37','force_calibration']]){
 const preview=await wb.render({sheetName,range,scale:1.3,format:'png'});await fs.writeFile(`${dir}/${label}.png`,new Uint8Array(await preview.arrayBuffer()));
}
const out=await SpreadsheetFile.exportXlsx(wb);await out.save(`${dir}/E1实验记录与计算表.xlsx`);
console.log(JSON.stringify({output:`${dir}/E1实验记录与计算表.xlsx`,sheets:names,inclinePlanned:75,horizontalPlanned:180,checks:tests.length}));
