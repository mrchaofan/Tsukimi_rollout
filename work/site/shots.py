from PIL import Image
im=Image.new('RGB',(1960,1775),'white')
for name,x,y,w in [('first',0,0,1050),('mobile',1050,0,325),('panel',1375,0,325),('face',0,706,980),('side',980,706,980),('clay',0,1365,610)]:
 a=Image.open(name+'.jpg');a.thumbnail((w,900));im.paste(a,(x,y))
im.save('sheet.jpg',quality=95)
