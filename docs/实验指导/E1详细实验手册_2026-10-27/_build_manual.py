from pathlib import Path
from xml.sax.saxutils import escape
import re, json

from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.platypus import Paragraph, Table, TableStyle, Spacer
from reportlab.graphics.shapes import Drawing, Line, Rect, Circle, String, Polygon
from reportlab.graphics import renderPDF

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / 'E1详细实验手册_2026-10-27.md'
TARGET = ROOT / 'E1详细实验手册_2026-10-27.pdf'
pdfmetrics.registerFont(TTFont('CN', 'C:/Windows/Fonts/simsun.ttc', subfontIndex=0))
pdfmetrics.registerFont(TTFont('CNS', 'C:/Windows/Fonts/simhei.ttf'))
INK=colors.HexColor('#111111')
BLUE=colors.HexColor('#214D67')
PALE=colors.HexColor('#F0F5F8')
GRID=colors.HexColor('#D9D9D9')
W,H=595.276,841.89
LEFT,RIGHT,TOP,BOTTOM=49,49,48,44
CW=W-LEFT-RIGHT

def rich(s):
    s=escape(s)
    s=re.sub(r'\*\*(.+?)\*\*',r'<font name="CNS">\1</font>',s)
    return s

def arrow(d,x1,y1,x2,y2,col=BLUE):
    import math
    d.add(Line(x1,y1,x2,y2,strokeColor=col,strokeWidth=1.15))
    a=math.atan2(y2-y1,x2-x1)
    pts=[x2,y2,x2-6*math.cos(a-.45),y2-6*math.sin(a-.45),x2-6*math.cos(a+.45),y2-6*math.sin(a+.45)]
    d.add(Polygon(pts,fillColor=col,strokeColor=col))

def label(d,x,y,s,size=9,col=INK):
    d.add(String(x,y,s,fontName='CN',fontSize=size,fillColor=col))

def diagram(kind):
    d=Drawing(CW,155)
    if kind=='A':
        d.add(Line(35,22,460,22,strokeColor=INK,strokeWidth=1))
        d.add(Line(65,30,395,127,strokeColor=BLUE,strokeWidth=4))
        d.add(Circle(65,30,4,fillColor=INK,strokeColor=INK))
        d.add(Line(395,30,395,127,strokeColor=INK,strokeWidth=1,dashArray=[3,3]))
        d.add(Line(65,30,435,30,strokeColor=GRID,strokeWidth=.7))
        d.add(Rect(355,22,48,23,fillColor=PALE,strokeColor=BLUE))
        d.add(Line(379,45,379,122,strokeColor=BLUE,strokeWidth=2))
        d.add(Polygon([225,77,253,85,251,96,222,88],fillColor=PALE,strokeColor=INK))
        label(d,36,43,'转轴 O')
        label(d,402,131,'测点 P')
        label(d,402,77,'h')
        label(d,150,92,'沿板距离 L')
        label(d,270,111,'低重心粉笔组件')
        label(d,332,4,'升降台或螺杆')
        label(d,75,6,'h 为 P 相对 O 的竖直高差')
        arrow(d,250,106,239,93)
        label(d,110,36,'θ')
    else:
        d.add(Rect(25,34,445,9,fillColor=PALE,strokeColor=BLUE))
        d.add(Rect(101,46,60,20,fillColor=PALE,strokeColor=INK))
        d.add(Rect(116,43,30,3,fillColor=colors.HexColor('#DDDDDD'),strokeColor=INK))
        d.add(Line(161,51,255,51,strokeColor=INK,strokeWidth=1))
        d.add(Rect(255,42,77,22,fillColor=PALE,strokeColor=BLUE))
        d.add(Line(332,51,370,51,strokeColor=INK))
        d.add(Rect(370,42,85,27,fillColor=PALE,strokeColor=INK))
        label(d,104,75,'组件和配重')
        label(d,259,75,'力传感器')
        label(d,374,79,'直线驱动')
        label(d,53,18,'固定黑板与刚性底座')
        label(d,50,111,'相机记录试样相对板面的运动')
        label(d,190,22,'仅粉笔接触板面 牵引线尽量水平')
        label(d,260,113,'同步灯与标尺进入画面')
        arrow(d,180,93,180,57)
        arrow(d,396,104,441,104)
        label(d,373,123,'牵引方向')
        arrow(d,132,95,132,69)
        label(d,137,91,'mg')
    return d

def parse_page(text,scale=1):
    fs=10.5*scale
    styles={
        'body':ParagraphStyle('body',fontName='CN',fontSize=fs,leading=16.5*scale,textColor=INK,wordWrap='CJK',spaceAfter=7*scale),
        'h1':ParagraphStyle('h1',fontName='CNS',fontSize=23*scale,leading=31*scale,spaceAfter=15*scale,textColor=colors.black,wordWrap='CJK'),
        'h2':ParagraphStyle('h2',fontName='CNS',fontSize=17*scale,leading=24*scale,spaceAfter=12*scale,textColor=colors.black,wordWrap='CJK'),
        'h3':ParagraphStyle('h3',fontName='CNS',fontSize=11.7*scale,leading=18*scale,spaceBefore=6*scale,spaceAfter=6*scale,textColor=colors.black,wordWrap='CJK'),
        'math':ParagraphStyle('math',fontName='CN',fontSize=10.7*scale,leading=18*scale,alignment=TA_CENTER,textColor=INK,wordWrap='CJK',spaceBefore=3*scale,spaceAfter=9*scale,backColor=PALE,borderPadding=7*scale),
        'cell':ParagraphStyle('cell',fontName='CN',fontSize=9.1*scale,leading=13.2*scale,textColor=INK,wordWrap='CJK'),
        'th':ParagraphStyle('th',fontName='CNS',fontSize=9.1*scale,leading=13.2*scale,textColor=INK,wordWrap='CJK'),
    }
    lines=text.strip().splitlines(); out=[];i=0
    while i<len(lines):
        line=lines[i].strip()
        if not line:i+=1;continue
        if line.startswith('|'):
            rows=[]
            while i<len(lines) and lines[i].strip().startswith('|'):
                row=[x.strip() for x in lines[i].strip().strip('|').split('|')]
                if not all(re.fullmatch(r':?-+:?',x) for x in row):rows.append(row)
                i+=1
            n=len(rows[0])
            if n==3:
                head=rows[0][0]
                widths=([.12,.52,.36] if head=='页码' else [.13,.37,.50] if head=='时间' else [.26,.34,.40] if head=='器材' else [.29,.34,.37])
            elif n==5:widths=[.10,.55,.10,.15,.10]
            elif n==6:widths=[.12,.17,.22,.17,.12,.20]
            elif n==7:widths=[.11,.17,.21,.12,.11,.10,.18]
            else:widths=[1/n]*n
            data=[[Paragraph(rich(x),styles['th' if k==0 else 'cell']) for x in row] for k,row in enumerate(rows)]
            t=Table(data,colWidths=[CW*v for v in widths],repeatRows=1,hAlign='LEFT')
            ts=[('GRID',(0,0),(-1,-1),.45,GRID),('BACKGROUND',(0,0),(-1,0),colors.HexColor('#DDE9EF')),('VALIGN',(0,0),(-1,-1),'MIDDLE'),('LEFTPADDING',(0,0),(-1,-1),7*scale),('RIGHTPADDING',(0,0),(-1,-1),7*scale),('TOPPADDING',(0,0),(-1,-1),6*scale),('BOTTOMPADDING',(0,0),(-1,-1),6*scale)]
            for k in range(1,len(rows)):
                if k%2==0:ts.append(('BACKGROUND',(0,k),(-1,k),colors.HexColor('#F7F9FA')))
            t.setStyle(TableStyle(ts));out.extend([t,Spacer(1,11*scale)]);continue
        if line.startswith('【图 '):
            out.extend([diagram('A' if 'A ' in line else 'B'),Spacer(1,7)]);i+=1;continue
        if line.startswith('$$'):
            out.append(Paragraph(rich(line.strip('$').strip()),styles['math']));i+=1;continue
        typ='h3' if line.startswith('### ') else 'h2' if line.startswith('## ') else 'h1' if line.startswith('# ') else 'body'
        s=re.sub(r'^#{1,3} ','',line)
        if s.startswith('- '):s='□ '+s[2:]
        out.append(Paragraph(rich(s),styles[typ]));i+=1
    return out

def height(flow):
    total=0
    for f in flow:
        _,h=f.wrap(CW,10000)
        total+=h+getattr(f,'getSpaceBefore',lambda:0)()+getattr(f,'getSpaceAfter',lambda:0)()
    return total

parts=SOURCE.read_text(encoding='utf8').split('<!-- page -->')
c=canvas.Canvas(str(TARGET),pagesize=(W,H))
c.setTitle('E1 粉笔与黑板静摩擦详细实验手册')
c.setAuthor('虚线戏法实验项目')
report=[]
for pno,part in enumerate(parts,1):
    scale=1.0
    flow=parse_page(part,scale)
    available=H-TOP-BOTTOM-20
    while height(flow)>available and scale>.87:
        scale-=.015;flow=parse_page(part,scale)
    content_h=height(flow)
    if content_h>available:raise RuntimeError(f'page {pno} overflow: {content_h} > {available}')
    c.setFont('CN',8);c.setFillColor(colors.HexColor('#555555'))
    if pno>1:c.drawString(LEFT,H-27,'E1 实验手册  |  粉笔与黑板的静摩擦及静置时间依赖')
    c.drawString(LEFT,23,'2026年10月27日  ·  实验设计与操作规程')
    c.drawRightString(W-RIGHT,23,f'{pno} / {len(parts)}')
    y=H-TOP
    for f in flow:
        y-=getattr(f,'getSpaceBefore',lambda:0)()
        _,fh=f.wrap(CW,10000)
        if isinstance(f,Drawing):renderPDF.draw(f,c,LEFT,y-fh)
        else:f.drawOn(c,LEFT,y-fh)
        y-=fh+getattr(f,'getSpaceAfter',lambda:0)()
    report.append({'page':pno,'scale':round(scale,3),'height':round(content_h,1),'bottom':round(y,1)})
    c.showPage()
c.save()
(ROOT/'_layout_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps({'pdf':str(TARGET),'pages':len(parts),'layout':report},ensure_ascii=False))
