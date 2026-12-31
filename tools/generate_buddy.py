"""Generate the original geometric hanging spider mascot. Build-time Pillow only."""
from pathlib import Path
from math import sin,cos,pi
import json
from PIL import Image,ImageDraw

OUT=Path(__file__).resolve().parents[1]/'assets'/'buddy_loop'
OUT.mkdir(parents=True,exist_ok=True)
W,H=240,166
S=3
anchors=[]
heads=[]
def point(xy):return tuple(round(x*S) for x in xy)
def polyline(draw,points,fill,width):
    draw.line([point(p) for p in points],fill=fill,width=round(width*S),joint='curve')
def ellipse(draw,bounds,fill,outline=None,width=1):
    draw.ellipse(point(bounds),fill=fill,outline=outline,width=round(width*S))

for i in range(121):
    phase=2*pi*i/120
    cx=120+73*sin(phase)
    top=19
    cy=77+8*(1-cos(phase*2))
    hy=cy+28
    im=Image.new('RGBA',(W*S,H*S),(0,0,0,0));d=ImageDraw.Draw(im)
    # Eight geometric articulated legs: each uses two strokes for dimensionality.
    for side in (-1,1):
        for j,(dy,ax,ay,bx,by) in enumerate(((-18,21,-37,34,-43),(-6,28,-12,40,-19),(5,28,14,42,24),(14,22,38,33,47))):
            bend=2.4*sin(phase*2+j*.8+side)
            pts=[(cx+side*13,cy+dy),(cx+side*ax,cy+ay+bend),(cx+side*bx,cy+by+bend)]
            polyline(d,pts,(12,30,44,255),5)
            polyline(d,pts,(62,103,120,255),2.4)
            x,y=pts[-1];ellipse(d,(x-2,y-2,x+2,y+2),(112,187,183,255))
    # Body, pale metal rim and eight subtle dots; an original abstract robot-spider.
    ellipse(d,(cx-20,cy-30,cx+20,cy+20),(18,37,52,255),(102,155,164,255),2)
    ellipse(d,(cx-11,cy-24,cx+11,cy+12),(35,85,91,255))
    polyline(d,[(cx,top),(cx,cy-29)],(111,183,190,255),2)
    for side in (-1,1):
        for k in range(3):
            x=cx+side*(5+k*3);y=cy-14+k*7
            ellipse(d,(x-1.7,y-1.7,x+1.7,y+1.7),(122,203,192,255))
    # Hanging head with a simple pair of warm lights, no human mask or branding.
    ellipse(d,(cx-15,hy-15,cx+15,hy+13),(12,27,43,255),(121,211,192,255),2)
    for side in (-1,1):
        x=cx+side*6
        ellipse(d,(x-3,hy-2,x+3,hy+4),(248,223,158,255))
    im.resize((W,H),Image.Resampling.LANCZOS).save(OUT/f'frame-{i+1:03}.png',optimize=True)
    anchors.append(round(cx,2));heads.append([round(cx,2),round(hy,2)])
(OUT/'anchors.json').write_text(json.dumps(anchors)+'\n',encoding='utf8')
(OUT/'head-anchors.json').write_text(json.dumps(heads)+'\n',encoding='utf8')
print('Generated',len(anchors),'original frames in',OUT.name)
