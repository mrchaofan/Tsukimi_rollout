from PIL import Image
import sys
files=sys.argv[2:]
n=int(sys.argv[1])
res=Image.open(files[0]).size
m=Image.new('RGB',(n*res[0],((len(files)+n-1)//n)*res[1]),'#bbb9bf')
for i,f in enumerate(files):
 im=Image.open(f).convert('RGBA')
 m.paste(im,(i%n*res[0],i//n*res[1]),im.getchannel('A'))
m.save('work/m.png')
