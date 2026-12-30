import numpy as np
from PIL import Image
rng=np.random.default_rng(4762)
def save(c,n):
 a=np.clip(c,0,1);p=np.where(a<=.0031308,a*12.92,1.055*a**(1/2.4)-.055)
 Image.fromarray(np.uint8(p*255+.5)).save('work/'+n+'.png')
def mix(old,new,w):return old+(np.array(new)-old)*np.clip(w,0,1)[...,None]
def soft(a):return np.clip(a,0,1)**2*(3-2*np.clip(a,0,1))
def face():
 global skin
 v,x=np.mgrid[0:256:.125,-128:128:.125].astype('f');x+=.0625;v+=.0625
 x0=x;x=abs(x)
 def g(u,h,w,z):return np.exp(-((x-u)/w)**2-((v-h)/z)**2)
 skin=np.broadcast_to(np.float32([.64,.408,.317]),(*x.shape,3)).copy()
 def add(c,f):
  global skin
  skin[:]=mix(skin,c,f)
 add([.75,.521,.429],.38*g(0,142,49,71)+.24*g(0,191,30,20))
 add([.68,.245,.224],.36*g(36,148,18,12)+.29*g(0,159,9,6))
 add([.51,.185,.119],.19*g(12,164,5,3.7)+.35*g(29,132,15,5.0))
 add([.21,.083,.061],.52*g(27,120,18,7.5)+.13*g(12,125,5.6,9.5)+.14*g(20,182.6,3.1,2.8)+.1*g(0,196,8,2.8))
 brow=109.8-3.1*np.exp(-((x-33)/13)**2)+.32*np.maximum(0,x-42)
 thick=np.interp(x,[11,15,26,34,42,49],[.25,2.3,2.6,2.3,1.5,.2])
 add([.054,.027,.022],np.exp(-((v-brow)/thick)**2)*soft((x-11)/7)*soft((50-x)/10)*.64)
 add([.043,.015,.013],.60*g(29,121,13,2.8)+.66*g(39,124,5,1.9)+.49*g(31,129,10,1.4)+.4*g(16,129,2.8,1.8))
 add([.155,.068,.049],np.exp(-((v-(116.6+.024*(x-29)**2))/1.04)**2)*g(29,118,12,6)*.33)
 add([.235,.091,.073],np.exp(-((v-(135.5-.02*(x-27)**2))/1.61)**2)*g(28,133,10,6)*.21)
 add([.48,.17,.142],g(0,185,16,7)*.35)
 edge=177.9-1.24*np.exp(-((x-4.6)/2.85)**2)+5.3*(x/19)**1.5
 bot=191.8-7.9*(x/19)**2.45
 center=183.8-.58*np.exp(-((x-6.5)/4)**2)-.32*x/19
 mask=soft((v-edge+1.35)/2.45)*soft((bot-v+1.2)/2.4)*soft((20-x)/3.1)
 add([.362,.146,.13],mask)
 add([.56,.222,.19],mask*soft((v-center)/3.1)*.91)
 add([.099,.022,.019],.94*np.exp(-((v-center)/1.25)**2)*soft((21-x)/5))
 add([.091,.032,.028],.69*g(7,163.4,3.3,1.5))
 add([.37,.16,.13],.31*g(67,142,12,17))
 add([.32,.136,.108],.17*g(41,151.1,.49,.42)+.11*g(5,148,.31,.32))
 grain=rng.normal(0,.0095,x.shape).astype('f');skin+=grain[...,None]
 save(skin,'camellia')
def eye():
 y,x=np.mgrid[-20:20:1024j,-20:20:1024j];r=np.hypot(x,y);a=np.arctan2(y,x)
 c=np.broadcast_to([.56,.47,.41],(*r.shape,3))
 c=mix(c,[.505,.226,.18],soft((r-7)/7)*.65)
 t=.42+.18*np.sin(231*a+2*np.sin(3*r))+.14*np.sin(78*a+r)+.17*np.sin(143*a+3*np.sin(r))+.28*np.sin(37*a+.5*r)+.27*np.sin(7.8*r+.6*np.cos(12*a))
 b=.25+.85*soft((y+3)/8)
 c=mix(c,[.012,.006,.006],soft((6.49-r)/.68))
 c=mix(c,[.072,.035,.019],(.45+.6*t)*b*soft((5.7-r)/.94)*soft((r-2.38)/1.2))
 c=mix(c,[.002,.0015,.002],soft((3.08-r)/.52))
 c=mix(c,[.86,.91,1],.95*soft((.91-np.hypot(x+1.72,y+2.3))/.3)+.7*soft((.36-np.hypot(x-1.7,y-2.75))/.17))
 save(c,'iris')
face();eye()
