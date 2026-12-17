"""Buduje AM02-GIF/clock-widoki.bin z fabrycznego układu. Nie otwiera portu.

Układ wgrywa się raz. Dane przychodzą potem w zwykłej telemetrii: launcher
składa z pięciu pól ukryty labText, a skrypt fscript rozkłada go na ekran.
Format ramek opisują doba.py i sygnal.py w katalogu głównym repo. Ramki S, P,
A i B rysują wykres. Ramka L odsłania leżący na nim widok Sygnał.
"""

import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
import doba

AXIS, NOW = 254, 712
FONT = "SourceHanSansCN_Regular"
BOLD = "SourceHanSansCN_Bold1"

# Firmware ma AWTK z listopada 2022. Nie zna widget_get_child, a "var" w gałęzi,
# która się nie wykonała, wywraca cały silnik. Stąd nazwy i zmienne globalne.
# u0-u94 słupki nad osią, d0-d94 pod osią, n0-n6 godziny, t0-t6 ich kreski.
OPEN = """
i=0
w=0
for(i=0;i<%(slots)d;i=i+1){
 w=widget_create('view','b',%(first)d-i*%(step)d,0,5,0)
 widget_set(w,'name','u'+str(i))
 widget_set(w,'style:normal:round_radius',2)
 w=widget_create('view','b',%(first)d-i*%(step)d,%(below)d,5,0)
 widget_set(w,'name','d'+str(i))
 widget_set(w,'style:normal:round_radius',2)
}
for(i=0;i<%(hours)d;i=i+1){
 w=widget_create('label','g',0,355,60,32)
 widget_set(w,'name','n'+str(i))
 widget_set(w,'style:normal:font_size',25)
 widget_set(w,'style:normal:font_name','%(font)s')
 w=widget_create('view','g',-9,%(tick)d,2,6)
 widget_set(w,'name','t'+str(i))
}
global.dz=''
global.dn=''
global.da=''
global.db=''
global.dl=''
start_timer(200)
"""

TIMER = """
i=0
w=0
v=0
h=0
k=0
x=0
s=str(widget_get('labText','text'))
if(s!=global.dz){
 global.dz=s
 c=substr(s,0,1)
 p=substr(s,1,14)+substr(s,19,31)+substr(s,54,22)+substr(s,80,10)
 if(len(s)!=91){widget_set('syg','visible',false)}
 if(len(s)!=91||c!=substr(s,90,1)){
  if(len(s)>12){
   widget_set('h1','text','')
   widget_set('h2','text',s)
  }
  c=''
 }
 if(c=='L'){
  if(p!=global.dl){
   global.dl=p
   f=int(substr(p,0,1))
   bg='#1b1d21'
   fg='#ffffff'
   if(f==1){
    bg='#ff6b12'
    fg='#140800'
   }
   if(f==2){
    bg='#35c27a'
    fg='#04160c'
   }
   if(f==3){
    bg='#0d0e11'
    fg='#d4d7dd'
   }
   if(f==4){
    bg='#000000'
    fg='#5c6068'
   }
   widget_set('syg','style:normal:bg_color',bg)
   widget_set('pasek','w',int(substr(p,4,3)))
   widget_set('duzy','style:normal:text_color',fg)
   widget_set('duzy','style:normal:font_size',int(substr(p,1,3)))
   widget_set('duzy','text',trim(substr(p,7,16)))
   widget_set('lewy','style:normal:text_color',fg)
   widget_set('lewy','text',replace(replace(trim(substr(p,23,40)),'{','ó'),'}','ń'))
   widget_set('prawy','style:normal:text_color',fg)
   widget_set('prawy','text',trim(substr(p,63,14)))
  }
  widget_set('syg','visible',true)
 }
 if(c=='S'||c=='P'||c=='A'||c=='B'){widget_set('syg','visible',false)}
 if(c=='S'){
  f=int(substr(p,0,1))
  n=f/4
  n=int(floor(n))
  f=f-n*4
  fg='#f0f1f3'
  mu='#a0a4ac'
  re='#ff5c4d'
  bg='#101113'
  if(n==1){
   fg='#74787f'
   mu='#5c6067'
   re='#8f2a26'
   bg='#060607'
  }
  if(global.dn!=str(n)){
   global.dn=str(n)
   widget_set('view','style:normal:bg_color',bg)
   widget_set('labTime','style:normal:text_color',fg)
   widget_set('os','style:normal:bg_color',fg)
   widget_set('teraz','style:normal:bg_color',re)
   widget_set('m1','style:normal:bg_color',re)
   widget_set('m2','style:normal:bg_color',re)
   widget_set('h2','style:normal:text_color',mu)
   widget_set('l1','style:normal:text_color',mu)
   widget_set('l2','style:normal:text_color',mu)
   widget_set('p3','style:normal:text_color',fg)
   widget_set('p4','style:normal:text_color',mu)
   for(i=0;i<%(slots)d;i=i+1){
    widget_set('u'+str(i),'style:normal:bg_color',fg)
    widget_set('d'+str(i),'style:normal:bg_color',fg)
   }
   for(i=0;i<%(hours)d;i=i+1){
    widget_set('n'+str(i),'style:normal:text_color',mu)
    widget_set('t'+str(i),'style:normal:bg_color',mu)
   }
  }
  if(f==1){fg=re}
  widget_set('h1','style:normal:text_color',fg)
  widget_set('h1','text',replace(replace(trim(substr(p,1,30)),'{','ó'),'}','ń'))
  widget_set('h2','text',replace(replace(trim(substr(p,31,46)),'{','ó'),'}','ń'))
 }
 if(c=='P'){
  f=int(substr(p,0,1))
  q1=trim(substr(p,1,17))
  q3=trim(substr(p,35,17))
  ink='#f0f1f3'
  mut='#a0a4ac'
  if(global.dn=='1'){
   ink='#74787f'
   mut='#5c6067'
  }
  if(f==1){
   ink='#1a0503'
   widget_set('blok','style:normal:bg_color','#ff5c4d')
  }
  if(f==2){
   ink='#04160c'
   widget_set('blok','style:normal:bg_color','#35c27a')
  }
  if(f>0){mut=ink}
  widget_set('blok','visible',f>0)
  widget_set('m1','visible',f==0&&len(q1)>0)
  widget_set('m2','visible',len(q3)>0)
  widget_set('p1','style:normal:text_color',ink)
  widget_set('p2','style:normal:text_color',mut)
  widget_set('p1','text',q1)
  widget_set('p2','text',trim(substr(p,18,17)))
  widget_set('p3','text',q3)
  widget_set('p4','text',trim(substr(p,52,17)))
 }
 if(c=='A'){global.da=p}
 if(c=='B'&&len(global.da)>0){
  p=global.da+substr(p,0,%(second)d)
  if(p!=global.db){
   global.db=p
   for(i=0;i<%(slots)d;i=i+1){
    v=index_of('%(alphabet)s',substr(p,i+4,1))
    k=int(floor(v/9))
    h=int(substr('%(heights)s',k*2,2))
    widget_set('u'+str(i),'y',%(above)d-h)
    widget_set('u'+str(i),'h',h)
    k=v-k*9
    h=int(substr('%(heights)s',k*2,2))
    widget_set('d'+str(i),'h',h)
   }
   x=%(now)d-int(substr(p,0,2))*%(step)d
   h=int(substr(p,2,2))
   for(i=0;i<%(hours)d;i=i+1){
    w='n'+str(i)
    widget_set(w,'x',x-30)
    widget_set(w,'text',str(h))
    widget_set(w,'visible',x>50&&x<%(limit)d)
    w='t'+str(i)
    widget_set(w,'x',x-1)
    widget_set(w,'visible',x>50)
    x=x-%(hour)d
    h=h-1
    if(h<0){h=23}
   }
  }
 }
}
true
"""


def script(text):
    values = {
        "slots": doba.SLOTS,
        "hours": 7,
        "first": NOW - 2 - doba.STEP,
        "step": doba.STEP,
        "hour": 60 // doba.MINUTES * doba.STEP,
        "above": AXIS - 3,
        "below": AXIS + 3,
        "tick": AXIS - 3,
        "now": NOW - 2,
        "limit": NOW - 18,
        "font": FONT,
        "second": doba.SLOTS - doba.FIRST_PART,
        "alphabet": doba.ALPHABET,
        "heights": "".join(f"{h:02}" for h in doba.HEIGHTS),
    }
    return "\n".join(line.strip() for line in (text % values).strip().splitlines())


def view(name, rect, color=None, **props):
    style = [["style:normal:bg_color", color]] if color else []
    return node("view", name, rect, style, props)


def label(name, rect, size, align="left", text="", color="#a0a4ac", font=FONT):
    return node(
        "label",
        name,
        rect,
        [
            ["style:normal:font_size", str(size)],
            ["style:normal:text_align_h", align],
            ["style:normal:text_color", color],
            ["style:normal:font_name", font],
            ["text", text],
        ],
    )


def node(kind, name, rect, styles, props=None):
    extra = [[k, str(v)] for k, v in (props or {}).items()]
    return {
        "type": kind,
        "rect": rect,
        "props": [["name", name], *styles, *extra],
        "children": [],
    }


def build(stock, codec):
    tree = codec["decode"](stock)
    tree["props"] += [["on:window_open", script(OPEN)], ["on:timer", script(TIMER)]]
    screen = tree["children"][0]["children"][0]
    by_name = {dict(n["props"])["name"]: n for n in screen["children"]}
    # Launcher dalej ustawia te trzy etykiety, więc zostają, tylko poza ekranem.
    for name in ("labAMPM", "labDayMouthYear", "labText"):
        by_name[name]["rect"] = [0, 500, 10, 10]
    time = by_name["labTime"]
    time["rect"] = [40, 12, 380, 132]
    replace = {"style:normal:font_size": "124", "style:normal:text_align_h": "left"}
    time["props"] = [[k, replace.get(k, v)] for k, v in time["props"]]
    light = "#f0f1f3"
    screen["children"] += [
        label("h1", [400, 30, 516, 50], 38, "right", color=light),
        label("h2", [400, 82, 516, 40], 29, "right"),
        label("l1", [44, 152, 300, 32], 25, text="Claude"),
        label("l2", [44, 326, 300, 32], 25, text="Codex, agy"),
        view("g", [0, 0, 960, 400]),
        view("b", [0, 0, 960, 400]),
        view("os", [44, AXIS - 1, NOW - 46, 2]),
        view("teraz", [NOW - 2, 154, 4, 200]),
        view("blok", [726, 160, 190, 84], visible="false",
             **{"style:normal:round_radius": 4}),
        view("m1", [734, 170, 7, 26], visible="false"),
        view("m2", [734, 270, 7, 26], visible="false"),
        label("p1", [752, 164, 190, 38], 27, color=light),
        label("p2", [752, 202, 190, 38], 27),
        label("p3", [752, 264, 190, 38], 27, color=light),
        label("p4", [752, 302, 190, 38], 27),
    ]
    # Widoczny od startu, żeby przed pierwszą ramką nie mignął pusty wykres.
    lamp = view("syg", [0, 0, 960, 400], "#101113")
    lamp["children"] = [
        view("pasek", [0, 0, 0, 400], "#e04c00"),
        label("duzy", [42, -60, 910, 426], 100, font=BOLD),
        label("lewy", [48, 306, 864, 64], 58, font=BOLD),
        label("prawy", [612, 306, 300, 64], 58, "right", font=BOLD),
    ]
    screen["children"].append(lamp)
    out = codec["encode"](tree)
    if codec["decode"](out) != tree:
        raise ValueError("Układ zmienił się po zapisie.")
    return out


if __name__ == "__main__":
    codec = runpy.run_path(str(HERE / "am02-inspect.py"))
    data = build((HERE.parent / "clock-stock.bin").read_bytes(), codec)
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent / "clock-widoki.bin"
    target.write_bytes(data)
    print(target, len(data), "B")
