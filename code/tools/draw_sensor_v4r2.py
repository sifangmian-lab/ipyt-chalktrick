from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageColor
root=Path('assets/实验装置/chalk-apparatus-v4r2/_viz_stl')
S=2
W,H=1600,1000
ink='#102d43'
teal='#007f77'
orange='#b9500a'
im=Image.new('RGB',(W*S,H*S),'#f4f8fb')
d=ImageDraw.Draw(im)
def label(x,y,s,n=25,c=ink,b=False):
    d.text((x*S,y*S),s,font=ImageFont.truetype('C:/Windows/Fonts/msyh'+('bd' if b else '')+'.ttc',n*S),fill=c,anchor='lm')
def line(points,color,width=2):
    d.line([(int(x*S),int(y*S)) for x,y in points],color,width*S)
def dot(x,y,c,r=6):
    d.ellipse(((x-r)*S,(y-r)*S,(x+r)*S,(y+r)*S),fill=c,outline='white',width=2*S)
def render(box,origin,k,parts,tilt):
    x0,y0,x1,y1=box
    w,h=(x1-x0)*S,(y1-y0)*S
    buf=np.full((h,w),-np.inf)
    pix=np.array(im.crop(tuple(i*S for i in box)))
    u=np.array([1,tilt,0.]); u/=np.linalg.norm(u)
    n=np.array([tilt,-1.,tilt*1.2]); n/=np.linalg.norm(n)
    v=np.cross(u,n)
    def project(x,y,z):
        p=np.array([x,y,z])-[84.06081,0,266.02206]
        return (origin[0]+k*p@u,origin[1]+k*p@v)
    for name,col,shift in parts:
        tri=np.fromfile(root/(name+'.stl'),dtype='3f4,(3,3)f4,u2',offset=84)['f1'].astype(float)
        tri-=[84.06081,0,266.02206-shift]
        norm=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
        norm/=np.maximum(1e-10,np.linalg.norm(norm,axis=1)[:,None])
        coords=(tri@np.stack([u,v,n],axis=1)*k+[origin[0]-x0,origin[1]-y0,0])*S
        for t,l in zip(coords,norm):
            if l@n<1e-6: continue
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
            lum=.58+.47*max(0,l@[-.32,-.51,.79])
            pix[top:bot,left:right][mask]=np.clip(np.array(ImageColor.getrgb(col))*lum+9,0,255)
    im.paste(Image.fromarray(pix),(x0*S,y0*S))
    return project
parts=[('p01_base','#3289d9',-12),('loadcell','#ff9a28',0),('p10a_spacer','#00bfa9',12),('z_stage','#acbbc8',25)]
p=render((0,165,1600,905),(464,505),9.8,parts,.38)
label(55,63,'10 N 平行梁传感器  /  固定位置放大图',43,ink,True)
label(56,118,'v4r2    ·    测力模式    /    主图沿竖直方向拉开，虚线表示螺钉轴线',23)
line([(55,151),(1545,151)],'#bbcbd6')
for x,lo,hi,c in [(84.06081,247.65,259.67,'#c43034'),(99.06081,247.65,259.67,'#185990'),(134.06081,272.37,291.39,teal),(149.06081,272.37,291.39,teal)]:
    for z in np.arange(lo,hi,1.4):
        line([p(x,0,z),p(x,0,min(hi,z+.8))],c,3)
    dot(*p(x,0,lo if x>110 else hi),c)
label(55,204,'装配状态  ·  侧视',23,ink,True)
render((55,232,396,483),(117,363),3.1,[(a,b,0) for a,b,_ in parts],0)
def call(x,y,title,desc,c,target,start):
    label(x,y,title,27,c,True)
    label(x,y+40,desc,21)
    line([start,(target[0],start[1]),target],c)
    dot(*target,c)
call(405,215,'固定端  /  P10A 垫块','2 × M4×14 向下锁入传感器',teal,p(130,-16,287),(425,287))
call(1280,195,'LZ40 微调台 (倒装)','4 × M3×12 锁入 32×32 移动面',ink,p(153,-20,311),(1500,263))
call(1200,718,'10 N 测力传感器','橙色梁体，中部为弹性区',orange,p(152,-6.35,266),(1480,790))
call(784,807,'受力端  /  P01 基座','2 × M4×25 从底部向上锁入','#155eaa',p(104,-16,242),(810,877))
line([(55,913),(1545,913)],'#bbcbd6')
label(55,955,'孔位待核对',24,'#c43034',True)
label(225,955,'红点处的螺钉轴线落在梁体左端边缘。传感器为简化占位件，加工前请按实物孔位图校正。',23)
im.save('figures/结果图/v4r2_传感器固定放大_2026-12-16.png')
