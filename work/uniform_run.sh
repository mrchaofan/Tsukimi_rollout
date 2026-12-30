set -e
/Applications/Blender.app/Contents/MacOS/Blender -t 6 -b --factory-startup -P uniform_test.py > uniform_test.log 2>&1
tail -8 uniform_test.log
python3 - <<'PY'
from PIL import Image
im=Image.new('RGB',(1140,1480))
for i in range(4):
 im.paste(Image.open('uniform_test%d.png'%i),(i%2*570,i//2*740))
im.save('uniform_montage.png')
PY
