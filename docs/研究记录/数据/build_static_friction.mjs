import fs from 'node:fs/promises';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { fileURLToPath, pathToFileURL } from 'node:url';

const runtimeRequire = createRequire('C:/Users/29125/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/.resolver.cjs');
const { Workbook, SpreadsheetFile } = await import(pathToFileURL(runtimeRequire.resolve('@oai/artifact-tool')).href);
const out = fileURLToPath(new URL('.', import.meta.url));
const recordPath = fileURLToPath(new URL('../E1_斜面静摩擦原始数据_2026-10-29.md', import.meta.url));
const workbookPath = fileURLToPath(new URL('E1_斜面静摩擦_2026-10-29.xlsx', import.meta.url));
const upper = [37.4, 35.5, 35.0, 34.5, 34.0];
const lower = [33.6, 33.8, 33.9];
const boardLength = 60.0;
const rows = [...upper.map((h,i)=>[i+1,'上界',h]), ...lower.map((h,i)=>[i+1,'下界',h])];

const wb = Workbook.create();
const sheet = wb.worksheets.add('原始数据与计算');
sheet.showGridLines = false;
sheet.getRange('A1:H22').format.font = {name:'Microsoft YaHei',size:11,color:'#243247'};
sheet.getRange('A1:H22').format.rowHeight = 27;
sheet.getRange('A1:H22').format.verticalAlignment = 'center';
for (const [c,w] of Object.entries({A:10,B:11,C:20,D:23,E:19,F:23,G:3,H:61})) {
  sheet.getRange(`${c}1:${c}22`).format.columnWidth = w;
}
const value = (cell,v)=>{sheet.getRange(cell).values=[[v]];};
const formula = (cell,v)=>{sheet.getRange(cell).formulas=[[v]];};
value('A2','黑板与粉笔：斜面静摩擦数据');
sheet.getRange('A2:F2').format.font = {name:'Microsoft YaHei',size:16,bold:true,color:'#233B61'};
sheet.getRange('A3:F3').format.borders = {bottom:{style:'thin',color:'#B9C8D9'}};
value('A4','板长 L（cm）'); value('C4',boardLength);
value('A5','高度下界（cm）'); formula('C5','=MAX(C19:C21)');
value('D5','高度上界（cm）'); formula('F5','=MIN(C14:C18)');
value('A6','μs 下界'); formula('C6','=MAX(F19:F21)');
value('D6','μs 上界'); formula('F6','=MIN(F14:F18)');
value('A7','区间中点估计'); formula('C7','=AVERAGE(C6,F6)');
sheet.getRange('C4').format.fill = '#FFF1CA';
sheet.getRange('C4:C5').setNumberFormat('0.0');
sheet.getRange('F5').setNumberFormat('0.0');
sheet.getRange('C6:C7').setNumberFormat('0.0000');
sheet.getRange('F6').setNumberFormat('0.0000');
for (const range of ['C5:C7','F5:F6']) sheet.getRange(range).format.fill='#EDF2F7';
sheet.getRange('C6:C7').format.font.bold = true;
sheet.getRange('F6').format.font.bold = true;
value('A10','黄色：原始输入。灰色：计算结果。μs 无量纲。');
value('A11','来源：用户口述；记录日期 2026-10-29，实际测量日期未提供。');
sheet.getRange('A10:F11').format.font.color='#63758A';
value('H4','计算方法与假设');
sheet.getRange('H4').format.font.bold=true;
[
  ['H5','θ = arcsin(h/L)'],
  ['H6','μs = tan θ = h / √(L² − h²)'],
  ['H8','高度 h 按抬升端相对低端的竖直高差计算。'],
  ['H9','汇总假设全部上下界约束同一个起滑阈值。'],
  ['H10','各组保留口述顺序，未做跨组配对或剔除。'],
  ['H11','中点是区间估计，非重复测量均值。'],
  ['H12','区间未计板长、测高及支点位置的不确定度。'],
].forEach(([a,v])=>value(a,v));

sheet.getRange('A13:F13').values=[['组内序号','界限类别','抬升端高度 h（cm）','水平投影（cm）','倾角 θ（°）','μs 对应界限（无量纲）']];
sheet.getRange('A13:F13').format={fill:'#233B61',font:{name:'Microsoft YaHei',size:11,bold:true,color:'#FFFFFF'},horizontalAlignment:'center',verticalAlignment:'center',wrapText:true,rowHeight:40};
sheet.getRange('A14:C21').values=rows;
sheet.getRange('C14:C21').setNumberFormat('0.0');
sheet.getRange('C14:C21').format.fill='#FFF1CA';
sheet.getRange('D14:F21').format.fill='#EDF2F7';
sheet.getRange('D14:E21').setNumberFormat('0.00');
sheet.getRange('F14:F21').setNumberFormat('0.0000');
sheet.getRange('C4:F7').format.horizontalAlignment='right';
sheet.getRange('D5').format.horizontalAlignment='left';
sheet.getRange('D6').format.horizontalAlignment='left';
sheet.getRange('A14:A21').format.horizontalAlignment='right';
sheet.getRange('C14:F21').format.horizontalAlignment='right';
for (let r=14;r<=21;r++) {
  formula(`D${r}`,`=SQRT($C$4^2-C${r}^2)`);
  formula(`E${r}`,`=DEGREES(ASIN(C${r}/$C$4))`);
  formula(`F${r}`,`=C${r}/D${r}`);
}
sheet.getRange('A18:F18').format.borders={bottom:{style:'thin',color:'#B9C8D9'}};

// Verify that the output responds to an input change, then restore the source.
value('C4',61.0);
assert.ok(Math.abs(sheet.getRange('F14').values[0][0]-37.4/Math.sqrt(61**2-37.4**2))<1e-10);
value('C4',boardLength);
wb.recalculate();
const observed = sheet.getRange('C14:F21').values;
for(let i=0;i<rows.length;i++) {
  const h=rows[i][2];
  assert.equal(observed[i][0],h);
  assert.ok(Math.abs(observed[i][3]-Math.tan(Math.asin(h/boardLength)))<1e-10);
}
assert.ok(Math.abs(sheet.getRange('C6').values[0][0]-33.9/Math.sqrt(60**2-33.9**2))<1e-10);
assert.ok(Math.abs(sheet.getRange('F6').values[0][0]-34/Math.sqrt(60**2-34**2))<1e-10);
const inspect=await wb.inspect({kind:'table',range:'原始数据与计算!A13:F21',include:'values,formulas',tableMaxRows:9,tableMaxCols:6,maxChars:4000});
const errors=await wb.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!',options:{useRegex:true,maxResults:30},maxChars:1000,summary:'formula error scan'});
await fs.writeFile(`${out}/verification.ndjson`,`${inspect.ndjson}\n${errors.ndjson}`);
const preview=await wb.render({sheetName:'原始数据与计算',range:'A1:H22',scale:1.3,format:'png'});
await fs.writeFile(`${out}/preview.png`,new Uint8Array(await preview.arrayBuffer()));
const xlsx=await SpreadsheetFile.exportXlsx(wb);
await xlsx.save(workbookPath);

const muLower=sheet.getRange('C6').values[0][0];
const muUpper=sheet.getRange('F6').values[0][0];
const midpoint=(muLower+muUpper)/2;
const mdRows=rows.map(([i,kind,h])=>{
  const theta=Math.asin(h/boardLength)*180/Math.PI;
  const mu=h/Math.sqrt(boardLength**2-h**2);
  return `| ${kind} | ${i} | ${h.toFixed(1)} | ${boardLength.toFixed(1)} | ${theta.toFixed(2)} | ${mu.toFixed(5)} |`;
});
const md=[
'# E1 黑板与粉笔斜面静摩擦原始数据',
'',
'记录日期：2026-10-29。来源：用户在本项目对话中口述。实际测量日期、样品编号、测量仪器及测量不确定度未提供。',
'',
'板长 L = 60.0 cm，作为直角三角形的斜边；抬升端高度 h 作为竖直直角边。计算按 h 为抬升端相对低端的竖直高差处理。',
'',
'原始口述：上界 37.4、35.5、35.0、34.5、34.0 cm；下界 33.6、33.8、33.9 cm。保留原始精度和各组内顺序；两组条数不同，不建立逐次配对关系。',
'',
'临界角 θc = arcsin(h/L)，静摩擦系数 μs = tan θc = h / √(L² − h²)。各行的计算值为该高度对应的系数界限，不将每一行当作独立临界值测量。',
'',
'| 界限类别 | 组内序号 | 原始高度 h（cm） | 板长 L（cm） | 对应倾角（°） | μs 对应界限（无量纲） |',
'|---|---:|---:|---:|---:|---:|',
...mdRows,
'',
'若全部上下界是在相同条件下夹逼同一个起滑临界点，则最窄高度区间取下界最大值 33.9 cm 和上界最小值 34.0 cm：',
'',
`- 高度范围：33.9–34.0 cm。`,
`- 倾角范围：${(Math.asin(33.9/60)*180/Math.PI).toFixed(2)}–${(Math.asin(34/60)*180/Math.PI).toFixed(2)}°。`,
`- 静摩擦系数范围：${muLower.toFixed(5)}–${muUpper.toFixed(5)}。`,
`- 系数区间中点估计：${midpoint.toFixed(4)}（约 0.686）。`,
'',
'这里的区间来自所报上下界，不是统计置信区间；中点不是重复测量的平均值。测高、板长、支点位置等测量不确定度尚未计入。若上下界来自不同样品、不同条件或独立试次，应分别分析，不能合为这个夹逼区间。',
'',
'本记录保存实测口述及对应计算，不替换模型中的参数，也不补造未提供的实验条件。',
'',
'配套计算表：[黑板与粉笔静摩擦原始数据与计算](数据/E1_斜面静摩擦_2026-10-29.xlsx)。',
''
].join('\n');
await fs.writeFile(recordPath,md);
console.log(JSON.stringify({workbook:workbookPath,record:recordPath,muLower,muUpper,midpoint,formulaScan:errors.ndjson}));
