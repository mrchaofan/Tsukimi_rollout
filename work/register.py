import json,subprocess,os,hashlib,sys,numpy as np
from PIL import Image,ImageDraw
wd=os.environ['SKILL_DIR']+'/scripts/'
def sha(p):return hashlib.sha256(open(p,'rb').read()).hexdigest()
p=np.load('work/prior.npy')
# Manually traced design constraints in original pixel space. Paired arcs expressed in the visible half only.
marks={'front':{'eyes.inner':[354,129],'eyes.outer':[381,124],'eyes.inner2':[325,129],'eyes.outer2':[299,124],'nose.ala':[355,161],'nose.ala2':[325,161],'nose.tip':[340,157],'mouth.near':[359,183],'mouth.far':[321,183],'mouth.c':[340,184],'ear.base':[406,154],'ear.base2':[274,154],'chin.check':[340,215]},
'side':{'eyes.outer':[922,129],'nose.tip':[883,161],'nose.ala':[904,164],'mouth.near':[909,191],'mouth.c':[895,190],'ear.top':[994,120],'ear.base':[985,169],'brow.root':[900,126],'chin.check':[915,224]},
'angle':{'eyes.inner':[230,295],'eyes.outer':[289,285],'eyes.inner2':[178,295],'eyes.outer2':[141,282],'nose.ala':[225,368],'nose.tip':[166,357],'mouth.near':[243,422],'mouth.far':[176,419],'mouth.c':[194,419],'ear.top':[443,266],'ear.base':[415,376],'chin.check':[222,496]}}
idx={'eyes.inner':3055,'eyes.outer':1842,'nose.ala':1872,'nose.tip':3111,'mouth.near':2488,'mouth.far':2488,'mouth.c':3102,'ear.top':2983,'ear.base':2964,'brow.root':3117,'chin.check':3069}
reg={'scope':'full','required_parts':['eyes','nose','chin','ear'],'files':[dict(id='sheet',path='参考图.png',digest=sha('参考图.png'),size=[1360,1536],regions=['front','side']),dict(id='cam3',path='work/angle.png',digest=sha('work/angle.png'),size=[1254,1254],regions=['angle'])],'views':[]}
im=Image.open('参考图.png').convert('RGB')
plate=Image.new('RGB',(1667,496),'#999999');plate.paste(im.crop((210,0,470,248)).resize((520,496)));plate.paste(im.crop((858,0,1118,248)).resize((520,496)),(520,0));plate.paste(Image.open('work/angle.png').resize((627,627)),(1040,-80));dd=ImageDraw.Draw(plate)
for i,view in enumerate(marks):
 t={'view':view,'requested':{'yaw':[0,90,45][i],'elevation':0},'points':[]}
 for id,(u,v) in marks[view].items():
  x,d,h=p[idx[id.strip('2')]];x*=(-1 if id.endswith('2') or id.endswith('far') else 1)
  uv=[u,v] if i!=2 else [2*u,2*v]
  tx,ty=[((u-210)*2,v*2),(520+(u-858)*2,v*2),(1040+u,v-80)][i];dd.ellipse((tx-4,ty-4,tx+4,ty+4),fill='#22dfc6' if 'check' not in id else '#ffd998',outline='#302218',width=1);dd.text((tx+4,ty-12),str(len(t['points'])+1),'#003838',stroke_width=1,stroke_fill='#ffffff')
  t['points'].append(dict(id=id,group=id.split('.')[0],xyz=[x,125-h,d],uv=uv,sigma=[3,4,18][i],role='check' if 'check' in id else 'fit'))
 fn='work/'+view
 json.dump(t,open(fn+'.json','w'),indent=1);r=subprocess.run([sys.executable,wd+'fit_view.py'],input=json.dumps(t).encode(),capture_output=True)
 open(fn+'-fit.json','wb').write(r.stdout)
 a=json.loads(r.stdout); q=a.get('free',{});print(view,str(q)[:400]);print(str(a.get('leave_out'))[:180])
 reg['views'].append(dict(id=view,kind='ai',pixels=view,origin='supplement' if i==2 else 'original',mirrored=False,baseline_visible=True,crop=[[0,0,680,1536],[680,0,1360,1536],[0,0,1254,1254]][i],camera=dict(yaw=q.get('yaw'),elevation=q.get('elevation'),roll=q.get('roll'),yaw_range=[[-1,1],[85,93],[34,43]][i],elevation_range=[[7,9.5],[-2,5],[1,7.5]][i],stable=True,proof=fn+'-fit.json'),parts={k:'DESIGN' for k in reg['required_parts']}))
json.dump(reg,open('work/registry.json','w'),indent=2,ensure_ascii=False);plate.save('锚点图.png')
