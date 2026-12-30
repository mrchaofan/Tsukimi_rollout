from PIL import Image,ImageDraw,ImageFont
import numpy as np
a=np.load('work/base.npz')
e=a['e'];p=a['v']*[.8,-.78,-.76]+[0,-10,360.6]
np.save('work/prior.npy',p)
im=Image.new('RGB',(1790,1210),'#fafaf7')
d=ImageDraw.Draw(im)
font=ImageFont.truetype('/System/Library/Fonts/Menlo.ttc',10)
def draw(pt,sel,x,y,w,h,ox,oy,s):
 def xy(i):return (int(ox+(pt[i,0]-x)*s),int(oy+(pt[i,1]-y)*s))
 sel=sel&(pt[:,0]>=x)&(pt[:,0]<x+w)&(pt[:,1]>y)&(pt[:,1]<y+h)
 for i,j in e:
  if sel[i] and sel[j]:d.line([xy(i),xy(j)],'#a1acb4',1)
 for i in np.where(sel)[0]:
  xx,yy=xy(i);d.ellipse((xx-2,yy-2,xx+2,yy+2),fill='red');d.text((xx+2,yy-4),str(i),'#091839',font)
x,z,v=p.T
draw(p[:,[0,2]],(z>67)&(a['n'][:,1]<.15),8,105,44,39,0,0,18)
draw(p[:,[0,2]],(z>81)&(a['n'][:,1]<.05),-1,168,32,33,0,720,14)
draw(p[:,[0,2]],(z>88)&(a['n'][:,1]<.15),-1,140,24,34,490,720,14)
draw(p[:,[0,2]],(z>20)&(x>=0)&(a['n'][:,1]<.2),-1,75,72,155,1020,0,7.5)
draw(p[:,[0,2]],(z<20)&(z>-26)&(x>50)&(v>96),48,104,35,70,1560,400,6)
im.save('work/chart.png')
