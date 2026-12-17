"""Builds AM02-GIF/clock-views.bin from the stock layout. Opens no port.

The layout is installed once. Data then arrives in ordinary telemetry: the
launcher joins five fields into a hidden labText, and an fscript script spreads
it over the screen. view_day.py, view_signal.py and view_shift.py in the
repository root describe the frames. Frames S, P, A and B draw the chart. Frame
L reveals the Signal view on top of it, and frame Z the Shift view, assembled
from the tiles in shift.png.
"""

import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
import view_day

ART = runpy.run_path(str(HERE / "build-shift.py"))
SPRITES = "am02shift"       # image name on the panel, without the extension
TICK = 140                  # ms, one animation frame of the Shift view
AXIS, NOW = 254, 712
FONT = "SourceHanSansCN_Regular"
BOLD = "SourceHanSansCN_Bold1"

# The firmware has AWTK from November 2022. It lacks widget_get_child, and a "var"
# in a branch that did not run brings the whole engine down. Hence the names and
# global variables.
# u0-u94 bars above the axis, d0-d94 below it, n0-n6 hours, t0-t6 their ticks.
# Multiplication gives a fraction, so str() needs int() first. A malformed image
# region (#xywh) aborts the whole program, so its numbers come only from tables
# and the frame fields are clamped.
# Shift: b0-b2 desks, k0-k17 pages, c0-c89 letters.
OPEN = """
i=0
w=0
v=0
h=0
x=0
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
for(i=0;i<%(pages)d;i=i+1){
 v=int(floor(i/%(stack)d))
 h=i-v*%(stack)d
 x=int(substr('%(desks)s',v*3,3))+%(page_x)d+(h%%2)*4
 w=widget_create('view','zp',x,260-h*8,28,4)
 widget_set(w,'name','k'+str(i))
 widget_set(w,'style:normal:bg_color','#f4e9cf')
 widget_set(w,'visible',false)
 w=widget_create('view','zp',x,264-h*8,28,4)
 widget_set(w,'name','q'+str(i))
 widget_set(w,'style:normal:bg_color','#b9a988')
 widget_set(w,'visible',false)
}
for(i=0;i<%(letters)d;i=i+1){
 w=widget_create('view','zl',0,0,8,8)
 widget_set(w,'name','c'+str(i))
 widget_set(w,'visible',false)
}
global.zo=0
global.zf=0
global.zp=''
global.zq='%(blank)s'
global.zk='000000'
global.zw=-1
start_timer(%(tick_ms)d)
"""

TIMER = """
i=0
w=0
v=0
h=0
k=0
x=0
f=0
n=0
y=0
g=0
o=0
u=0
a=0
t=''
q=''
r=''
s=str(widget_get('labText','text'))
if(s!=global.dz){
 global.dz=s
 c=substr(s,0,1)
 p=substr(s,1,14)+substr(s,19,31)+substr(s,54,22)+substr(s,80,10)
 if(len(s)!=91){
  widget_set('sig','visible',false)
  widget_set('shift','visible',false)
  global.zo=0
 }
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
   widget_set('sig','style:normal:bg_color',bg)
   widget_set('sigbar','w',int(substr(p,4,3)))
   widget_set('sigbig','style:normal:text_color',fg)
   widget_set('sigbig','style:normal:font_size',int(substr(p,1,3)))
   widget_set('sigbig','text',trim(substr(p,7,16)))
   widget_set('sigleft','style:normal:text_color',fg)
   widget_set('sigleft','text',replace(replace(trim(substr(p,23,40)),'{','ó'),'}','ń'))
   widget_set('sigright','style:normal:text_color',fg)
   widget_set('sigright','text',trim(substr(p,63,14)))
  }
  widget_set('sig','visible',true)
  widget_set('shift','visible',false)
  global.zo=0
 }
 if(c=='S'||c=='P'||c=='A'||c=='B'){
  widget_set('b','visible',true)
  widget_set('g','visible',true)
  widget_set('sig','visible',false)
  widget_set('shift','visible',false)
  global.zo=0
 }
 if(c=='Z'){
  if(p!=global.zp){
   global.zp=p
   a=int(substr(p,2,1))
   if(a>3){a=0}
   widget_set('zm','visible',substr(p,0,1)=='1')
   widget_set('zo','visible',substr(p,1,1)=='1')
   widget_set('zc','visible',a>0)
   widget_set('zs','visible',a>0)
   for(i=0;i<3;i=i+1){
    n=int(substr(p,6+i,1))
    for(h=0;h<%(stack)d;h=h+1){
     widget_set('k'+str(int(i*%(stack)d+h)),'visible',h<n)
     widget_set('q'+str(int(i*%(stack)d+h)),'visible',h<n)
    }
   }
   q=substr(p,9,5)+'     '
   if(a>0){q='     '+substr(p,9,5)}
   q=q+substr(p,14,2)
   if(substr(p,14,1)==' '){q=q+'      '}else{q=q+'gotowe'}
   q=q+substr(p,16,60)
   if(a==0){q=q+'            '}
   if(a==1){q=q+'Claude czeka'}
   if(a==2){q=q+'Codex czeka '}
   if(a==3){q=q+'agy czeka   '}
   for(g=0;g<%(groups)d;g=g+1){
    r=substr('%(places)s',g*11,11)
    o=int(substr(r,0,2))
    n=int(substr(r,2,2))
    t=trim(substr(q,o,n))
    if(t!=trim(substr(global.zq,o,n))){
     k=int(substr(r,10,1))
     u=3
     h=42
     if(k>3){
      u=6
      h=60
     }
     w=0
     for(i=0;i<len(t);i=i+1){
      v=index_of('%(glyphs)s',substr(t,i,1))
      if(v<0){w=w+%(space)d}else{w=w+int(substr('%(widths)s',v*2,2))}
     }
     x=int(substr(r,4,3))-int(floor(w*u/2))
     y=int(substr(r,7,3))
     r=','+substr('%(inks)s',k*4,4)+','
     for(i=0;i<n;i=i+1){
      v=-1
      w=%(space)d
      if(i<len(t)){v=index_of('%(glyphs)s',substr(t,i,1))}
      if(v>=0){
       w=int(substr('%(widths)s',v*2,2))
       a='c'+str(o+i)
       widget_set(a,'x',x)
       widget_set(a,'y',y)
       widget_set(a,'w',w*u)
       widget_set(a,'h',h)
       widget_set(a,'style:normal:bg_image','%(image)s#xywh('+str(int(int(substr('%(starts)s',v*3,3))*u))+r+str(int(w*u))+','+str(h)+')')
      }
      widget_set('c'+str(o+i),'visible',v>=0)
      x=x+w*u
     }
    }
   }
   global.zq=q
  }
  widget_set('sig','visible',false)
  widget_set('b','visible',false)
  widget_set('g','visible',false)
  widget_set('shift','visible',true)
  global.zo=1
 }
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
   widget_set('axis','style:normal:bg_color',fg)
   widget_set('now','style:normal:bg_color',re)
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
   widget_set('badge','style:normal:bg_color','#ff5c4d')
  }
  if(f==2){
   ink='#04160c'
   widget_set('badge','style:normal:bg_color','#35c27a')
  }
  if(f>0){mut=ink}
  widget_set('badge','visible',f>0)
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
if(global.zo==1){
 f=global.zf+1
 if(f>=100000){f=0}
 global.zf=f
 p=global.zp
 r=''
 for(i=0;i<3;i=i+1){
  v=int(substr(p,3+i,1))
  h=0
  if((f+i*13)%%31<2){h=1}
  k=i*9
  if(v==0){
   k=k+h*2
   if((f+i*2)%%4<2){k=k+1}
  }
  if(v==1){k=k+4+h}
  if(v==4){k=k+6+h}
  if(v==5){k=k+8}
  if(v==2){k=27}
  if(v==3){k=28}
  t=str(int(k+10))
  r=r+t
  if(t!=substr(global.zk,i*2,2)){
   widget_set('b'+str(i),'style:normal:bg_image','%(image)s#xywh('+substr('%(desk_tiles)s',k*9,9)+'%(desk_size)s)')
  }
  widget_set('s'+str(i),'visible',v==4&&(f+i*3)%%10<6)
  widget_set('s'+str(i),'y',240-(f+i)%%3*4)
  k=(f+i*9)%%28
  widget_set('z'+str(i),'visible',v==5&&k<22)
  widget_set('z'+str(i),'x',int(substr('%(desks)s',i*3,3))+108+int(floor(k/8))*4)
  widget_set('z'+str(i),'y',216-int(floor(k/2))*4)
 }
 global.zk=r
 a=int(substr(p,2,1))
 if(a>0&&a<4){
  h=f%%12
  k=3
  if(f%%6<3){k=4}
  if(f%%31<2){k=k+2}
  if(h<2){k=0}
  if(h==2){k=1}
  if(h==3){k=2}
  k=k+a*7-7
  if(k!=global.zw){
   global.zw=k
   widget_set('zs','style:normal:bg_image','%(image)s#xywh('+substr('%(wave_tiles)s',k*9,9)+'%(wave_size)s)')
  }
 }
 widget_set('zd','style:normal:bg_image','%(image)s#xywh('+substr('%(led_tiles)s',f%%9*9,9)+'%(led_size)s)')
 k=16
 if(substr(p,3,1)=='0'||substr(p,4,1)=='0'||substr(p,5,1)=='0'){k=24+int(floor(f/2))%%12*4}
 widget_set('zb','w',k)
}
true
"""


# Shift view texts: first letter, letter count, x center, y top, ink.
PLACES = (
    (0, 5, 520, 14, "large"),       # clock
    (5, 5, 112, -4, "wall"),        # clock while someone waits
    (10, 2, 112, 200, "large"),     # how many are ready
    (12, 6, 112, 270, "wall"),      # the word for "ready"
    (18, 7, 112, 346, "gold"),
    (25, 9, 336, 346, "floor"),     # desk captions
    (34, 9, 520, 346, "floor"),
    (43, 9, 704, 346, "floor"),
    (52, 7, 348, 108, "waiting"),
    (59, 2, 76, 270, "wall"),       # how many more wait
    (61, 17, 520, 346, "floor"),
    (78, 12, 348, 50, "bubble"),
)


def shift_values():
    """Positions of tiles and letters as fixed-stride strings."""
    _, spots = ART["sheet"]()
    glyphs, inks = ART["GLYPHS"], list(ART["INKS"])
    starts, at = [], 0
    for width, _ in glyphs.values():
        starts.append(f"{at:03}")
        at += width

    def tiles(kind, count):
        return "".join("%03d,%04d," % spots[f"{kind}{i}"] for i in range(count))

    def size(width, height):
        return f"{width * 4},{height * 4}"

    letters = PLACES[-1][0] + PLACES[-1][1]
    if any(spots[k][0] for k in inks):
        raise ValueError("Letter strips must start at the left edge.")
    return {
        "image": SPRITES,
        "desks": "".join(f"{x * 4:03}" for x in ART["DESKS"]),
        "stack": 6,
        "pages": 18,
        "page_x": 116,
        "letters": letters,
        "blank": " " * letters,
        "tick_ms": TICK,
        "groups": len(PLACES),
        "places": "".join(f"{o:02}{n:02}{x:03}{y:03}{inks.index(k)}" for o, n, x, y, k in PLACES),
        "glyphs": "".join(glyphs),
        "widths": "".join(f"{w:02}" for w, _ in glyphs.values()),
        "starts": "".join(starts),
        "space": ART["SPACE"],
        "inks": "".join(f"{spots[k][1]:04}" for k in inks),
        "desk_tiles": tiles("b", 29),
        "desk_size": size(*ART["TILE"][2:]),
        "wave_tiles": tiles("m", 21),
        "wave_size": size(*ART["STAND"][2:]),
        "led_tiles": tiles("d", ART["PHASES"]),
        "led_size": size(*ART["LEDS"][2:]),
    }


def script(text):
    values = {
        **shift_values(),
        "slots": view_day.SLOTS,
        "hours": 7,
        "first": NOW - 2 - view_day.STEP,
        "step": view_day.STEP,
        "hour": 60 // view_day.MINUTES * view_day.STEP,
        "above": AXIS - 3,
        "below": AXIS + 3,
        "tick": AXIS - 3,
        "now": NOW - 2,
        "limit": NOW - 18,
        "font": FONT,
        "second": view_day.SLOTS - view_day.FIRST_PART,
        "alphabet": view_day.ALPHABET,
        "heights": "".join(f"{h:02}" for h in view_day.HEIGHTS),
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


def picture(name, rect, tile=None):
    """A tile. rect is in large pixels, tile is its place in the sheet."""
    out = view(name, [v * 4 for v in rect])
    if tile:
        x, y = tile
        out["props"].append(["style:normal:bg_image",
                             f"{SPRITES}#xywh({x},{y},{rect[2] * 4},{rect[3] * 4})"])
    return out


def scene():
    _, spots = ART["sheet"]()
    whole = [0, 0, 960, 400]
    out = view("shift", whole, "#1d4048", visible="false")
    dx, dy, dw, dh = ART["TILE"]
    bubble = view("zc", whole, visible="false")
    bubble["children"] = [
        view("", [208, 48, 280, 128], ART["CREAM"]),
        view("", [204, 52, 288, 120], ART["CREAM"]),
        view("", [216, 176, 16, 8], ART["CREAM"]),
        view("", [216, 184, 8, 8], ART["CREAM"]),
    ]
    zzz = []
    for i in range(3):
        z = view(f"z{i}", [0, 0, 16, 16], visible="false")
        z["children"] = [view("", r, "#ffffff") for r in (
            [0, 0, 16, 4], [8, 4, 4, 4], [4, 8, 4, 4], [0, 12, 16, 4])]
        zzz.append(z)
    out["children"] = [
        picture("zt", [0, 0, 240, 100], spots["room"]),
        picture("zo", ART["WINDOW"], spots["day"]),
        picture("zd", ART["LEDS"]),
        view("zb", [844, 164, 16, 16], ART["GREEN"]),
        *(picture(f"b{i}", [x + dx, dy, dw, dh]) for i, x in enumerate(ART["DESKS"])),
        view("zp", whole),
        *(view(f"s{i}", [x * 4 + 116, 240, 4, 8], "#5c7f86", visible="false")
          for i, x in enumerate(ART["DESKS"])),
        *zzz,
        bubble,
        picture("zs", ART["STAND"]),
        view("zl", whole),
        view("zm", whole, "rgba(4,12,16,0.64)", visible="false"),
    ]
    return out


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
    # The launcher still sets these three labels, so they stay, just off screen.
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
        view("axis", [44, AXIS - 1, NOW - 46, 2]),
        view("now", [NOW - 2, 154, 4, 200]),
        view("badge", [726, 160, 190, 84], visible="false",
             **{"style:normal:round_radius": 4}),
        view("m1", [734, 170, 7, 26], visible="false"),
        view("m2", [734, 270, 7, 26], visible="false"),
        label("p1", [752, 164, 190, 38], 27, color=light),
        label("p2", [752, 202, 190, 38], 27),
        label("p3", [752, 264, 190, 38], 27, color=light),
        label("p4", [752, 302, 190, 38], 27),
    ]
    # Visible from the start, so no empty chart flashes before the first frame.
    lamp = view("sig", [0, 0, 960, 400], "#101113")
    lamp["children"] = [
        view("sigbar", [0, 0, 0, 400], "#e04c00"),
        label("sigbig", [42, -60, 910, 426], 100, font=BOLD),
        label("sigleft", [48, 306, 864, 64], 58, font=BOLD),
        label("sigright", [612, 306, 300, 64], 58, "right", font=BOLD),
    ]
    screen["children"] += [lamp, scene()]
    out = codec["encode"](tree)
    if codec["decode"](out) != tree:
        raise ValueError("The layout changed after encoding.")
    return out


if __name__ == "__main__":
    codec = runpy.run_path(str(HERE / "am02-inspect.py"))
    data = build((HERE.parent / "clock-stock.bin").read_bytes(), codec)
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent / "clock-views.bin"
    target.write_bytes(data)
    print(target, len(data), "B")
