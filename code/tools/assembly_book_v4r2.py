from pathlib import Path
import numpy as np, pymupdf as fitz, io, cv2
from PIL import Image, ImageFont, ImageDraw, ImageColor
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from functools import lru_cache
base=Path(__file__).resolve().parents[2]
root=base/'assets/实验装置/chalk-apparatus-v4r2/_viz_stl'
out=base/'docs/实验指导/v4r2_成品零件分步爆炸组装指南_2026-12-16.pdf'
meshes={}
for path in sorted(root.glob('*.stl')):
    t=np.fromfile(path,dtype='3f4,(3,3)f4,u2',offset=84)['f1'].astype(float)
    key=path.stem.split('_')[0]
    meshes[key]=t
    if key in ['springs','plates','shims','frame','p08']:
        v,i=np.unique(t.reshape(-1,3),axis=0,return_inverse=True)
        i=i.ravel()
        n,g=connected_components(coo_matrix((np.ones(len(i)),(i,np.roll(i.reshape(-1,3),1,1).ravel()))),directed=False)
        assert n==dict(springs=8,plates=16,shims=3,frame=8,p08=4)[key]
        for j in range(n): meshes[key[0].upper().replace('P','C' if key=='p08' else 'H').replace('S','U' if key=='shims' else 'S')+str(j)]=t[g[i[::3]]==j]
for sign in [-1,1]:
    ring=np.linspace(0,2*np.pi,33)
    a=np.stack([-19.939+2*np.cos(ring),ring*0+8.25*sign,121.652+2*np.sin(ring)],1)
    b=a+[0,6*sign,0]
    meshes['pin'+str(sign)]=np.array([tri for i in range(32) for tri in [[a[i],a[i+1],b[i]],[b[i],a[i+1],b[i+1]],[a[0],a[i+1],a[i]],[b[0],b[i],b[i+1]]]])[::1,::sign]
ink='#102941';blue='#2285dc';green='#00af94';gold='#ffa724';red='#df432b';grey='#aabdcf';purple='#9165da';dark='#395572'
def group(names,col=grey,shift=(0,0,0)):
    return [(s,col,np.array(shift)) for s in names.split()]
G=group
def render(box,parts,tilt=.43,elev=.38):
    x0,y0,w,h=box
    u=np.array([1,tilt,0.]);u/=np.linalg.norm(u)
    n=np.array([tilt,-1.,elev]);n/=np.linalg.norm(n)
    v=np.cross(u,n)
    mat=np.stack([u,v,n],1)
    data=[((meshes[s]+offset)@mat,col) for s,col,offset in parts]
    xyz=np.concatenate([a for a,c in data]).reshape(-1,3)
    k=min((w-12)/np.ptp(xyz[:,0]),(h-12)/np.ptp(xyz[:,1]))
    center=(xyz.max(0)+xyz.min(0))/2
    def proj(p,w=w,h=h):return ((np.array(p)@mat-center)*k)[:2]+[x0+w/2,y0+h/2]
    w*=2;h*=2
    buf=np.full((h,w),-1e7)
    pix=np.full((h,w,3),255,np.uint8)
    for tri,col in data:
        coords=(tri-center)*k*2+[w/2,h/2,0]
        norm=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
        norm/=np.maximum(1e-10,np.linalg.norm(norm,axis=1)[:,None])
        colors=np.clip(np.array(ImageColor.getrgb(col))*(.57+.49*np.maximum(0,norm@[-.42,-.75,-.51]))[:,None]+6,0,255)
        for t,color in zip(coords[norm[:,2]<-1e-6],colors[norm[:,2]<-1e-6]):
            a,b,c=t
            left,top=np.maximum(t.min(0)[:2].astype(int),0)
            right,bot=np.minimum(t.max(0)[:2].astype(int)+1,[w,h])
            if left>=right or top>=bot: continue
            Y,X=np.ogrid[top:bot,left:right]
            B,C=b-a,c-a
            den=B[0]*C[1]-B[1]*C[0]
            if abs(den)<1e-7: continue
            i=((X-a[0])*C[1]-(Y-a[1])*C[0])/den
            j=((Y-a[1])*B[0]-(X-a[0])*B[1])/den
            z=a[2]+i*B[2]+j*C[2]
            q=buf[top:bot,left:right]
            mask=(i>=-1e-5)&(j>=-1e-5)&(i+j<=1.00001)&(z>q)
            q[mask]=z[mask]
            pix[top:bot,left:right][mask]=color
    edges=(buf-cv2.erode(buf,np.ones((3,3),np.uint8)))>7
    pix[edges]=pix[edges]*.44+[9,20,33]
    im.paste(Image.fromarray(pix),(x0*2,y0*2))
    return proj
@lru_cache(None)
def font(s,b):return ImageFont.truetype('C:/Windows/Fonts/msyh'+('bd' if b else '')+'.ttc',s*2)
def txt(x,y,t,s=19,c=ink,b=False,anchor='lm'):
    f=font(s,b)
    assert x*2+f.getlength(t)<=2401 or anchor=='mm',t
    d.text((x*2,y*2),t,font=f,fill=c,anchor=anchor)
def rect(x,y,w,h,c,r=0):d.rounded_rectangle((2*x,2*y,2*(x+w),2*(y+h)),2*r,c)
def arrow(a,b):
    v=b-a;v/=np.linalg.norm(v);u=v[::-1]*[1,-1]
    for col,l in [('white',9),(red,5)]:
        end=b+v*(l-5)
        d.line([tuple(2*a),tuple(2*(b-v*9))],col,l*2)
        d.polygon([tuple(p*2) for p in (end,b-16*v+(l+4)*u,b-16*v-(l+4)*u)],col)
pdf=fitz.open();toc=[]
def page(num,title,parts,items,lines,check,arr=(),view=(.43,.38),mini=None):
    global im,d
    print(num,title,flush=True)
    im=Image.new('RGB',(2400,1696),'white');d=ImageDraw.Draw(im)
    rect(0,0,1200,96,ink);rect(0,0,109,96,gold)
    txt(55,46,num,36,ink,True,'mm');txt(138,45,title,34,'white',True)
    txt(958,45,'CHALK   /   V4R2     B',19,'#bde7f7',True)
    rect(764,117,411,603,'#eff5fa',17)
    txt(789,150,'本步用件' if num!='00' else '装配路线',21,ink,True)
    for i,(col,t) in enumerate(items):
        y=193+34*i;rect(791,y-8,16,16,col,5);txt(820,y,t,18,ink,True)
    rect(790,369,355,2,'#cfdeeb')
    for i,t in enumerate(lines):
        y=404+i*39
        if t.startswith('*'):txt(791,y,t[1:],20,'#006d72',True)
        else:txt(791,y,t,18)
    p=render((27,124,712,575),parts,*view)
    for a,b in arr:arrow(p(a),p(b))
    if mini:
        x,y,w,h,m=mini
        render((x,y,w,h),m,*view)
        txt(x+w/2,y+h+13,'合拢后',15,dark,True,'mm')
    rect(25,742,1150,67,'#fff2d7',12);txt(48,775,'核对',21,'#a14b00',True);txt(119,775,check,19,ink,True)
    txt(30,828,'2026.12.16    /    首件试装    •    位置示意，尺寸单位 mm    /    红箭头表示合拢方向，紧固件部分省略',14,dark)
    txt(1115,828,f'{len(pdf)+1:02d}   /   14',14,dark,True)
    stream=io.BytesIO();im.save(stream,'JPEG',quality=95,subsampling=0)
    pg=pdf.new_page(width=842,height=595);pg.insert_image(pg.rect,stream=stream.getvalue())
    toc.append([1,num+'  '+title,len(pdf)])
    if num=='08':im.resize((1200,848)).save(base/'figures/预览/v4r2_组装指南_2026-12-16.png')
stand=G('frame')+G('rails',dark)+G('carriage')+G('blackboard','#375e60')+G('p08',gold)
head=G('p00 p09 z',blue)
sense=G('p10a',green)+G('loadcell',gold)
body=G('p01',blue)+G('p02',green)+G('p03',purple)+G('p04a',gold)
pivot=G('p04b',blue)+G('pin-1 pin1',dark)
flex=body+pivot+G('plates',dark)+G('springs',gold)+G('shims',red)
tip=G('p04c',green)+G('chalk','#ffe9b8')
page('00','粉笔虚线装置   /   成品组装指南',stand+head+sense+flex+tip,
[(dark,'01–02   机架、滑台与黑板'),(blue,'03–04   上支座与两种接口'),(green,'05–06   夹头与三轴定位'),(purple,'07–09   三组片簧与压板'),(gold,'10–12   总装、装笔与检查')],
['*先选一种工作方式','测力标定走 04A，虚线走 04B。','两条路线都从 05 继续。','','*读图方法','按色块找件，沿红箭头合拢。','灰色通常代表已装件或参照件。','先试配，确认孔位后再紧固。'],
'图示为路线 B、G2a 锥形粉笔、测力接口。开工前按实购物核对滑台、微调台和传感器孔距。',view=(.64,.48))
page('01','搭底框，立起龙门',G('F0 F1 F4',blue)+G('F5',green,(0,0,95))+G('F2 F3 F6 F7',gold,(0,0,36)),
[(blue,'600 × 2  长梁   /   180 × 4  横撑'),(green,'390 × 2  立柱   /   220 × 1  顶梁'),(gold,'角码、M5×10、船型螺母')],
['*先在平面上拼底框','两根长梁平行，四根横撑夹在中间。','两根齐端，内两根距中心各 140。','量两条对角线，调至相等再锁紧。','*再立龙门','立柱对准右内横撑附近的长梁槽。','柱中心距底框中点向右约 141.6。','装顶梁，用角码校直两柱。'],
'底框外廓 600 × 220，整架高 430。顶梁底槽先留两颗船型螺母，供第 03 步安装 P00。',
[((141,y,109),(141,y,28)) for y in [-100,100]],(.64,.49))
page('02','安装滑台，压住黑板四角',G('rails',dark)+G('carriage',blue,(0,0,77))+G('blackboard',green,(0,0,151))+G('p08',gold,(0,0,225)),
[(dark,'STD-02   双光轴与带传动 × 1 套'),(blue,'滑板 × 1   450 × 152'),(green,'黑板 × 1   400 × 120 × 6'),(gold,'P08 × 4   配 M3 和实配垫片')],
['*从下往上叠装','双轴平行于长梁，轴心距 90。','按滑台实物固定轴座、滑块和皮带。','滑板接四滑块，黑板居中放平。','*压舌朝内','短唇搭住板面，孔位朝外。','夹码脚下配垫，对角分次轻紧。','断电手推，检查两端行程。'],
'图中省略底框。P08 台阶 5.50，配 6 厚板约差 0.50，切勿用螺钉把悬空的脚硬拉到底。',
[((x,0,z),(x,0,z-52)) for x in [-130,130] for z in [108,190]]+[((x,y,266),(x,y,212)) for x in [-205,205] for y in [-61,61]],(.46,.58))
page('03','把微调台倒装挂到顶梁下',G('p00',blue,(0,0,32))+G('p09',green)+G('z',gold,(0,0,-35)),
[(blue,'P00 × 1   顶梁转接座'),(green,'P09 × 1   十字接柱'),(gold,'RUNJIA LZ40 × 1   倒装使用'),(dark,'M5×16 × 2   /   M3×12 × 7')],
['*从顶梁下方安装','P00 两翼贴顶梁，M5 向上锁紧。','P09 上法兰 25×25 贴 P00，','从柱内向上穿入四颗 M3×12。','*倒装连接 LZ40 底座','底座 3-Ø3.5 朝上，微分头朝后。','调至 46 mm，经内腔拧入 3 颗 M3','锁入 P09 下法兰 32×32 螺纹孔。'],
'P09 上端孔距 25×25，下端 32×32 攻丝。确认螺钉不顶内部运动件，调高后旋紧侧旁锁钮。',
[((141,0,423),(141,0,397)),((141,0,286),(141,0,316))],mini=(44,146,155,210,G('p00',blue)+G('p09',green)+G('z',gold)))
page('04A','测力模式   /   安装平行梁',G('z',grey,(0,0,51))+G('p10a',green,(0,0,24))+G('loadcell',gold)+G('p01',blue,(0,0,-34)),
[(grey,'LZ40   已倒装（移动面朝下）'),(green,'P10A × 1   40×40×7'),(gold,'10 N 平行梁 × 1   /   M4×14 × 2'),(blue,'P01 × 1   第 10 步再接入')],
['*先装右侧固定端','沉孔朝上，让位槽朝下避开梁切口。','两颗 M4 从 P10A 向下锁入梁，','再用四颗 M3×12 从下向上','按 32×32 锁入 LZ40 9-M3 面。','*左侧受力端留空','P01 先取去装片簧，见第 06 步。','跳过 04B，继续 05。'],
'实物固定端、出线和孔距先核准。梁中段保持悬空，导线留松弛量。此模式不装 P10B。',
[((142,0,294),(142,0,274)),((153,0,306),(153,0,329)),((95,0,226),(95,0,257))],(.36,.32))
page('04B','虚线模式   /   换上刚性旁路',G('z',grey,(0,0,39))+G('p10b',green)+G('p01',blue,(0,0,-38)),
[(grey,'LZ40   已倒装（移动面朝下）'),(green,'P10B × 1   等高旁路桥'),(dark,'M3×12 × 4'),(blue,'P01 × 1   第 10 步再接入')],
['*只装旁路桥','40×40 敞口法兰在右，','四颗 M3×12 从四角向上','按 32×32 锁入 LZ40 9-M3 面。','*若从测力模式切换','先卸载并托住下部总成，','拆下 P01、梁与 P10A 整组，','换桥后按第 10 步重新挂接。'],
'P10B 高 19.72，独自替代 P10A 和传感器。装旁路后不能读取梁式测力信号。',
[((142,0,282),(142,0,316)),((94,0,223),(94,0,257))])

page('05','将夹持体装入转座',G('p04a',gold)+G('p04b',blue,(0,0,37))+G('pin-1',green,(0,-23,0))+G('pin1',green,(0,23,0)),
[(gold,'P04A × 1   交叉片簧动座'),(blue,'P04B × 1   调角夹持体'),(green,'定位销 Ø4 × 6   左右各 1'),(dark,'M3×35 × 1   配 M3 螺母')],
['*对准两侧枢轴孔','先在带六角窝的一侧放入螺母。','夹持体置于两侧板之间，夹紧耳','朝图中右侧，弧槽对准锁角孔。','*先入销，再穿锁角螺钉','两侧各装一枚短销，试转夹持体。','从平孔侧穿过弧槽，拧入对侧','螺母。暂时轻锁，装笔时再调角。'],
'两销同轴，单侧销座总深 6.10。若销孔错位，先退出检查。不要用锁角螺钉强行拉正。',
[((-20,0,144),(-20,0,129))]+[((-20,34*s,121.65),(-20,15*s,121.65)) for s in [-1,1]],(.95,.54), (40,140,157,132,G('p04a',gold)+pivot))
page('06','先锁零位，再装片簧',body+G('U2',red,(0,0,36))+G('U0',red,(0,0,25))+G('U1',red,(37,0,0)),
[(blue,'P01 × 1   固定基座'),(green,'P02 × 1   中桥'),(purple,'P03 × 1   浮台'),(gold,'P04A   取第 05 步组件'),(red,'H03 × 3   /   M4×18 × 3')],
['*平放支撑，预装防转螺母','按图对齐四件，留出三处锁止缝。','Y 轴在 P01 与 P02 之间。','X 轴在 P02 与 P03 之间。','θ 轴在 P03 与 P04A 之间。','*让 U 形开口套住螺杆','上两片向下插，最下片从右插。','每处一颗 M4，贴合后锁住。'],
'每片厚 2.00，槽宽 2.10。三枚都应自然滑入，第四枚备用。为看清锁口，图中隐藏夹持体。',
[((8,-13,268),(8,-13,244)),((-20,20,172),(-20,20,156)),((33,5,136),(9,5,136))],(.6,.25))
yp=G('p01 p02')
page('07','Y 轴   /   上下各装一片',yp+sum([G('S'+str(6+j),gold,(0,0,23*s))+G(['H12 H14','H13 H15'][j],blue,(0,0,44*s)) for j,s in enumerate([-1,1])],[]),
[(grey,'P01 与 P02   保持锁定'),(gold,'S02 × 2   70 × 24 × 0.50'),(blue,'H01 × 4   24 × 10 × 2'),(dark,'M3 紧固点 × 8')],
['*先装上面，再翻面重复','长片水平跨接中桥与基座。','每端放一块长压板，双孔对齐。','螺钉依次穿过压板、片簧。','P01 端用攻丝孔，P02 端配螺母。','*两端轮流收紧','先让所有螺钉带上几扣。','确认片簧平直后再交替紧固。'],
'上下两片平行，中段悬空。首件用 S02，勿混用较薄的 S05。以下三步均保留 H03，局部图已隐藏。',
[((x,0,z),(x,0,e)) for x in [9,69] for z,e in [(292,258),(187,222)]],(.39,.45))
xp=G('p02 p03')
page('08','X 轴   /   左右各装一片',xp+G('S0',gold,(-23,0,0))+G('S5',gold,(23,0,0))+G('H0 H1',blue,(-45,0,0))+G('H10 H11',blue,(45,0,0)),
[(grey,'P02 与 P03   保持锁定'),(gold,'S04 × 2   68 × 24 × 0.15'),(blue,'H01 × 4   24 × 10 × 2'),(dark,'M3 紧固点 × 8')],
['*两片竖放，分列左右','每片上端接中桥，下端接浮台。','从窗口将螺母放到孔后。','每端盖一块 H01，双孔朝外。','*左右交替紧固','从外向内穿入螺钉。','确认两边上下孔均能自然对齐。','薄片有预弯时，松开重新定位。'],
'两步共用完 8 块 H01。S04 与备选 S01 厚度相同，按料袋编号取件。这里仅显示中桥和浮台。',
[((x,0,z),(e,0,z)) for x,e in [(-81,-43),(42,3)] for z in [155,213]],(.68,.32))
tp=G('p03 p04a')
cross=G('S1 S2',gold)+G('S3 S4',green)
page('09','转轴   /   两侧各装一对交叉片簧',tp+G('S1 S2',gold,(-33,0,33))+G('S3 S4',green,(33,0,33))+G('H4 H5 H8 H9',blue,(-49,0,49))+G('H2 H3 H6 H7',blue,(49,0,49)),
[(grey,'P03 与 P04A   保持锁定'),(green,'S06 内侧 × 2   33 × 9 × 0.15'),(gold,'S06 外侧 × 2   同规格'),(blue,'H02 × 8   9 × 9 × 2'),(dark,'M3 紧固点 × 8')],
['*先内侧，后外侧','内片接左上与右下两个斜座。','外片接右上与左下两个斜座。','每端各盖一块小方压板。','*另一侧重复','从侧面看，两片相交成 X。','两片分处不同位置，交点不锁。','逐端轻紧，确保中段不擦碰。'],
'绿色和橙色都是 S06，仅用颜色区分内外位置。压板贴合斜面，检查两侧共 4 片、8 块小压板。',
[((-41,-26,163),(-30,-26,151)),((1,-19,163),(-10,-19,151))],(.08,.62),(39,507,163,145,tp+cross+G('H2 H3 H4 H5 H6 H7 H8 H9',blue)))
def move(parts,xyz):return [(s,c,a+xyz) for s,c,a in parts]
page('10','托住下部总成，向上挂接',head+sense+move(flex,(0,0,-69)),
[(blue,'上部支座与 P01 基座'),(gold,'图示为 04A 测力梁'),(green,'04B 则接旁路桥左端'),(dark,'M4×25 × 2   从底部向上')],
['*在黑板上方留出操作空间','先移开黑板滑台，托稳下部总成。','使 P01 长臂朝右，底槽朝下。','对准梁受力端或旁路薄端两孔。','*从底槽伸入内六角扳手','两颗螺钉先试旋，交替收紧。','检查有效牙深，避免顶穿或顶底。','确认牢固后再撤去支撑。'],
'测力时梁中段不得碰 P01。检查三枚 H03 仍锁紧，确认悬挂件与机架无干涉后再装笔。',
[((x,0,193),(x,0,256)) for x in [84,99]],(.4,.28))
page('11','插入衬套，装好粉笔',G('p04b',blue)+G('p04c',green,(-3.06,0,-35))+G('chalk',gold,(-9.45,0,-108)),
[(blue,'P04B   已装夹持体'),(green,'P04C × 1   锥形开槽衬套'),(gold,'G2a × 1   锥形粉笔'),(dark,'M3 夹紧螺钉与螺母 × 1 组')],
['*从夹持体下口装入','松开夹紧耳，衬套法兰留在下方。','沿孔轴推到法兰贴住端面。','粉笔粗端向上，轻推至尾部挡肩。','*轻夹并调角','旋紧夹耳至粉笔不滑、不裂。','松第 05 步锁角螺钉，调到 −5°。','重新锁角，确认笔尖偏向图中左侧。'],
'G2a 标称长 78.54、外伸 60.54。直径 7 或 10 的圆柱笔分别改用 P04D 或 P04E，每次只装一个衬套。',
[((-22.5,0,99),(-21,0,109)),((-26,0,28),(-23,0,73))],(.43,.32),(64,157,176,286,G('p04b',blue)+G('p04c',green)+G('chalk',gold)))
page('12','整机复核   /   选择锁止状态',stand+head+sense+flex+tip,
[(red,'红色 H03   按模式保留或取出'),(gold,'测力标定   04A ＋ 三轴全锁'),(green,'力矩对照   04A ＋ 仅锁 X、Y'),(blue,'周期虚线   04B ＋ 三轴全放开')],
['*切换前先让笔尖离板','托住运动件，再松对应锁止螺钉。','释放时取出垫片与妨碍运动的螺杆。','确认没有松散螺母留在机构内。','*断电手推检查','全行程无碰撞，线缆不牵拉。','测力先归零，缓慢调 Z 至接触。','旁路模式需另行标定预载。'],
'10 N 梁不可用来试探机械限位。S02 满行程估算约 13 N，测力前须核实过载保护。图示为三轴全锁。',
view=(.32,.22))
assert len(pdf)==14
pdf.set_toc(toc)
pdf.set_metadata({'title':'粉笔虚线装置 v4r2 | 成品零件分步爆炸组装指南'})
pdf.save(out,garbage=4,deflate=True)
