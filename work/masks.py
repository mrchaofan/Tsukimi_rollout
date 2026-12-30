from PIL import Image,ImageFilter
import numpy as np,json
im=np.array(Image.open('参考图.png').convert('RGB')).astype(float)
stats={}
for idx,ang in enumerate([0,90]):
 c=im[:,680*idx:680*(idx+1)]
 b=(np.median(c[:,:70],axis=1)+np.median(c[:,-70:],axis=1))*.5
 mask=(np.linalg.norm(c-b[:,None,:],axis=2)>27)
 mask[:,:85]=False;mask[:,592:]=False
 mask[-72:,:130]=False;mask[-72:,565:]=False
 def morph(a):
  i=Image.fromarray((a*255).astype('uint8'))
  return np.array(i.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.MinFilter(9)).filter(ImageFilter.MedianFilter(5)))>127
 mask=morph(mask)
 final=np.array(Image.open('work/render%d.png'%ang).getchannel('A').resize((680,1536),Image.Resampling.LANCZOS))>127
 # Orthographic side projection center is u=1020 on the reference if y=0.
 if idx:final=np.roll(final,-20,axis=1)
 exc=mask^final
 v=np.full((1536,680,3),[240,239,238],dtype='uint8')
 v[mask&final]=[66,68,87];v[exc&mask]=[0,161,160];v[exc&final]=[231,135,67]
 Image.fromarray(v).save('work/diff%d.png'%ang)
 info={}
 for tag,h,stop in [('all',0,1536),('head',0,222),('uniform',222,835),('lower',835,1536)]:
  use=np.s_[h:stop];info[tag]=round((mask&final)[use].sum()/(mask|final)[use].sum(),5).item()
 stats[str(ang)]=info
print(stats)
json.dump(stats,open('work/coverage.json','w'),indent=2)
from plate import paste
a=Image.new('RGB',(1360,1536));a.paste(Image.open('work/diff0.png'));a.paste(Image.open('work/diff90.png'),(680,0));a.save('work/轮廓差.png')
a.thumbnail((460,540));b=Image.open('对比图.png');b.thumbnail((770,648));m=Image.new('RGB',(b.width+a.width,b.height),'#eeeded');m.paste(b);m.paste(a,(b.width,60));m.save('work/summary.jpg',quality=94)
