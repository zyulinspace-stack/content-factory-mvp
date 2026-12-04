import os,sys,json,math
from pathlib import Path
sys.path.insert(0,os.environ['REEL_ENGINE'])
import base as B
from base import *
from layout import text_card
from iso import pawn
R=Path(__file__).resolve().parent
B.init(str(R),acc=['контент','идеи','сценарий','ролик','результаты'],sub='ИИ в работе',tag='{ content-flow }',hold=2)
TL=json.loads((R/'timeline.json').read_text())['segments']
SC=[('s'+str(i),max(0,x['start']-.1)) for i,x in enumerate(TL)]
SC[-1]=('sub',SC[-1][1])
def scene(i):
 def draw(fr,t,a,b):
  words=[w for w in B.WORDS if TL[i]['start']<=w['s']<TL[i]['end']]
  text=' '.join(w['w'] for w in words)
  # Three successive cards tied to actual spoken word boundaries.
  groups=[words[n:n+5] for n in range(0,len(words),5)][:3]
  for j,g in enumerate(groups):
   if not g:continue
   at=g[0]['s'];q=back(ramp(t,at-.1,at+.25))
   if t<at-.1:continue
   card=text_card(' '.join(w['w'] for w in g),800,fs=52,maxlines=3)
   paste(fr,card,540,440+j*230+20*(1-q),scale=.94+.06*q,alpha=clamp(q*2))
  pawn(ImageDraw.Draw(fr),540+math.sin(t*2)*15,1190,120,body=OR)
 return draw
FUN={'s'+str(i):scene(i) for i in range(len(TL)-1)}
FUN['sub']=lambda fr,t,a,b:B.sub_scene(fr,t,TL[-1]['start'],card_y=1080)
def frame(t):return B.frame_loop(t,SC,FUN)
if __name__=='__main__':B.run(frame)
