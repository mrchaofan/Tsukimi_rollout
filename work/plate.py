from PIL import Image, ImageDraw, ImageFilter, ImageFont
import numpy as np,json,os
def paste(im,p,box):
 if isinstance(p,str):p=Image.open(p)
 a=p.convert('RGBA');im.paste(a,box,a.getchannel('A'))
def background(w,h):
 y,x=np.mgrid[0:h,0:w].astype('f');x=x/w;y=y/h
 r= (.93*np.exp(-((x-.49)/.64)**2-((y-.49)/.79)**2)+.27*y-.1)
 return Image.fromarray(np.uint8([174,174,184]+r[...,None]*[37,35,32]))
def plate():
 w=2320;h=2056
 im=background(w,h)
 panels=[]
 for i,a in enumerate([0,90,180]):
  p=Image.open('work/render%d.png'%a).convert('RGBA')
  x=[424,1131,1894][i]-425;y=63
  # Soft contact and cast shadows under each shoe pair
  bx=p.getbbox();foot=bx[3]+y
  alpha=p.getchannel('A')
  for dy,blur,amt in [(98,33,.23),(35,13,.34),(9,4,.52)]:
   tile=Image.new('L',im.size,0)
   strip=alpha.crop((0,bx[3]-dy,p.width,bx[3])).resize((p.width,int(dy*.27)+5))
   tile.paste(strip,(x-int(dy*.13),foot-int(dy*.21)-3))
   tile=tile.filter(ImageFilter.GaussianBlur(blur)).point(lambda f:f*amt)
   im.paste((18,16,26),(0,0,*im.size),tile)
  panels.append((p,(x,y)))
 for p,b in panels:paste(im,p,b)
 im.save('三视图.png')
 im.resize((1160,1028),Image.Resampling.LANCZOS).save('work/sheet.jpg',quality=95)
 p=Image.open('work/detail36.png');im=background(*p.size);paste(im,p,(0,0));im.save('近景.png')
def quad():
 w=440;gap=16;left=48
 im=Image.new('RGB',(left*2+4*w+3*gap,1576),'#efeeed')
 font=lambda s:ImageFont.truetype('/System/Library/Fonts/STHeiti Medium.ttc',s)
 d=ImageDraw.Draw(im)
 d.text((left,36),'回眸   /   头部造型对照',fill='#242433',font=font(38))
 for j,t in enumerate(['设计参考','裸头拟合','装配灰模','材质渲染']):
  x=left+j*(gap+w);d.text((x,117),t,fill='#413f48',font=font(24))
 for i,a in enumerate([0,36,90]):
  for j in range(4):
   x=left+j*(gap+w);y=164+i*(w+gap)
   if not j:
    if a==36:p=Image.open('work/angle.png').crop((52,0,1206,1154))
    else:p=Image.open('参考图.png').crop((206,0,474,268) if a==0 else (858,0,1126,268))
   else:
    t={1:'grayA',2:'grayC',3:'detail'}[j]
    r=Image.open('work/%s%d.png'%(t,a))
    p=Image.new('RGB',r.size,'#c2c0c5');paste(p,r,(0,0))
    if a==36 and j==3:p=p.crop((193,19,927,753))
   im.paste(p.resize((w,w),Image.Resampling.LANCZOS),(x,y))
 d.text((left,1538),'上、下两排取自原图。中排为补充视角，镜头与模型均约为 36°。',font=font(19),fill='#4c4c59')
 im.save('对比图.png')
def viewer():
 files=['first','face','side','clay'];im=Image.new('RGB',(1440,968),'white')
 for i,n in enumerate(files):
  p=Image.open('work/site/'+n+'.jpg');im.paste(p.resize((720,484)),(720*(i%2),484*(i//2)))
 im.save('work/views.jpg',quality=92)
if __name__=='__main__':plate();quad();viewer()
