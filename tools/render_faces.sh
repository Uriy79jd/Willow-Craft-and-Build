#!/bin/bash
# Renders face close-ups for each expression and puts them in one sheet.
cd "$(dirname "$0")/.."
i=0
for f in "neutral:" "smile:Smile:1" "laugh:Smile:1,MouthOpen:0.7" "sad:Sad:1" "angry:Angry:1" "cry:Sad:1,Cry:1" "surprised:BrowsUp:1,EyesWide:1,MouthOpen:0.6" "blink:Blink:1"; do
  name=${f%%:*}; face=${f#*:}
  SKIP_PAINT=1 ZOOM=face FACE="$face" SAMPLES=${SAMPLES:-20} RES_X=420 RES_Y=420 OUT=/tmp/faces/$i-$name.png \
    /tmp/bpyenv/bin/python tools/build_character.py --render > /tmp/faces/log$i.txt 2>&1 || echo "fail $name"
  i=$((i+1))
done
python3 - <<'PY'
from PIL import Image, ImageDraw
import glob
fs=sorted(glob.glob('/tmp/faces/*.png'))
ims=[Image.open(f) for f in fs]
W=420; sheet=Image.new('RGB',(W*4,W*2+0),(235,230,224))
for k,(f,im) in enumerate(zip(fs,ims)):
    sheet.paste(im.crop((0,0,W,W)),((k%4)*W,(k//4)*W))
    ImageDraw.Draw(sheet).text(((k%4)*W+12,(k//4)*W+10),f.split('-',1)[1][:-4],fill=(40,30,30))
sheet.save('renders/expressions.png')
PY
