set -e
export BLENDER=/Applications/Blender.app/Contents/MacOS/Blender
"$BLENDER" -b --factory-startup --offline-mode --disable-autoexec -t 10 --python-exit-code 3 -P work/publish.py >work/save.log 2>&1
run_blender_file() { "$BLENDER" -b --factory-startup --offline-mode --disable-autoexec 回眸.blend -t 12 --python-exit-code 3 "$@"; }
run_blender_file -P work/verify.py -P work/scan.py -P work/hair_contact.py -P work/hair_verify.py >work/reopen.log 2>&1
python3 - <<'PY'
import json
p={k:v for k,v in json.load(open('work/hair_contact.json')).items() if v.get('triangle_hits') or v.get('miss_count')};print('contact',p)
assert not p
PY
run_blender_file -P work/export.py > work/export2.log 2>&1
bash work/site/build.sh
run_blender_file -P work/shoot.py >work/shoot.log 2>&1
tail -9 work/shoot.log
