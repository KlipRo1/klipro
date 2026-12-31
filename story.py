# Povestea din carduri cartoon + scene full-screen (hartie, grila, crem, bleumarin). Desenat in cod, fara API.
import math, random, re
from PIL import Image, ImageDraw
import fx

K = (28,24,38); WH = (255,255,255); SKIN = (255,205,165); RED = (232,38,45); GOLD = (255,201,40); GRN = (60,190,110); BLU = (62,120,230)
TOPICS = [('bani', r'bani|banii|lei|euro|dolari?|salar\w*|profit|pret\w*|money|milion\w*|cash'),
    ('timp', r'timp|ora|ore|ani|zile?|minute?|time|years?'), ('iubire', r'iubi\w*|inima|dragoste|love|sotia|iubit\w*'),
    ('idee', r'ide[ea]\w*|secret\w*|solutie|truc\w*|gand\w*|idea'), ('munca', r'munc\w*|job\w*|laptop|firma|afacer\w*|work|business'),
    ('scoala', r'scoal\w*|carte|carti|invat\w*|liceu|facultate|profesor\w*'), ('masina', r'masin\w*|drum|condus|car'),
    ('casa', r'casa|acasa|apartament|chirie|home|house'), ('succes', r'castig\w*|succes|campion|premiu|reusit\w*|win'),
    ('crestere', r'cresc\w*|creste\w*|viral|views|vizualizari|urmaritori|grow'), ('telefon', r'telefon|tiktok|insta\w*|video\w*|online|youtube'),
    ('mancare', r'mancar\w*|mananc\w*|pizza|food'), ('frica', r'frica|teama|stres\w*|problem\w*|greu|trist\w*|pierd\w*')]
SAD = r'frica|teama|stres|problem|greu|trist|pierd|esec|plang|rau|fara'

def topic(said):
    for n, r in TOPICS:
        if any(re.fullmatch(r, w) for w in said): return n

class Pen:   # desen la 2x, contur gros ca la cartoon
    def __init__(s, w, h, bg): s.im = Image.new('RGBA', (w*2, h*2), bg); s.d = ImageDraw.Draw(s.im)
    def _b(s, b): return [v*2 for v in b]
    def el(s, b, f, o=K, w=5): s.d.ellipse(s._b(b), fill=f, outline=o, width=w*2 if o else 0)
    def rr(s, b, r, f, o=K, w=5): s.d.rounded_rectangle(s._b(b), r*2, fill=f, outline=o, width=w*2 if o else 0)
    def poly(s, p, f, o=K, w=5):
        q = [(x*2, y*2) for x, y in p]; s.d.polygon(q, fill=f)
        if o: s.d.line(q + q[:2], fill=o, width=w*2, joint='curve')
    def ln(s, p, f=K, w=8): s.d.line([(x*2, y*2) for x, y in p], fill=f, width=w*2, joint='curve')
    def arc(s, b, a, e, f=K, w=6): s.d.arc(s._b(b), a, e, fill=f, width=w*2)
    def tx(s, xy, t, size, f, anchor='mm'): s.d.text((xy[0]*2, xy[1]*2), t, font=fx.font('Anton-Regular.ttf', size*2), fill=f, anchor=anchor)

def person(p, x, u, sad, shirt, hair, wave=True):
    y = 395 + 5*math.sin(u*3)
    p.el((x-85, 575, x+85, 610), (0,0,0,55), None)
    for dx in (-38, 38): p.ln([(x+dx*.7, y+110), (x+dx, 590)], K, 30); p.el((x+dx-30, 572, x+dx+30, 602), K, None)
    a = math.sin(u*7)*.35 if wave and not sad else 0
    hand = (x+140 + 30*a, y-70 - 40*a) if wave and not sad else (x+110, y+100)
    for pts in ([(x-55, y-20), (x-115, y+40), (x-100, y+100)], [(x+55, y-20), (x+115, y+5), hand]):
        p.ln(pts, K, 34); p.ln(pts, shirt, 22); hx, hy = pts[-1]; p.el((hx-19, hy-19, hx+19, hy+19), SKIN)
    p.rr((x-68, y-45, x+68, y+130), 45, shirt)
    hy = y-135
    p.el((x-92, hy-98, x+92, hy+70), hair); p.el((x-78, hy-70, x+78, hy+92), SKIN)
    p.poly([(x-80, hy-18), (x-62, hy-72), (x+5, hy-88), (x+72, hy-62), (x+80, hy-20), (x+25, hy-52), (x-20, hy-38)], hair, None)
    blink = (u % 2.6) > 2.45
    for dx in (-30, 30):
        if blink: p.ln([(x+dx-13, hy+2), (x+dx+13, hy+2)], K, 6)
        else: p.el((x+dx-13, hy-16, x+dx+13, hy+18), WH, K, 3); p.el((x+dx-7, hy-4, x+dx+7, hy+12), K, None); p.el((x+dx-2, hy-1, x+dx+3, hy+4), WH, None)
        p.ln([(x+dx-18, hy-30 + (-10 if sad and dx < 0 else 0)), (x+dx+18, hy-30 + (-10 if sad and dx > 0 else 0))], K, 7)
        p.el((x+dx*1.65-14, hy+24, x+dx*1.65+14, hy+42), (255,140,140,170), None)
    if sad: p.arc((x-28, hy+45, x+28, hy+85), 200, 340)
    else: p.d.chord([v*2 for v in (x-30, hy+18, x+30, hy+70)], 0, 180, fill=(120,30,45), outline=K, width=8)

def prop(p, t, u):   # obiectul temei, in dreapta, animat
    cx, cy = 650, 340; bob = 10*math.sin(u*3.4); pop = fx.spring(u - .15)
    if t == 'bani':
        for c in range(3):
            for i in range(min(int(u*9) - c*2, 3 + c*2)):
                x, y = 540 + c*110, 560 - i*30; p.el((x, y-22, x+92, y+22), GOLD); p.tx((x+46, y), '$', 28, (150,100,0))
        for i in range(4):
            y = (u*230 + i*150) % 520; x = 520 + i*95 + 15*math.sin(u*4+i); w = 8 + 24*abs(math.sin(u*5+i))
            p.el((x-w, y, x+w, y+48), GOLD)
    elif t == 'timp':
        p.el((cx-150, cy-150+bob, cx+150, cy+150+bob), RED); p.el((cx-122, cy-122+bob, cx+122, cy+122+bob), WH)
        for i in range(12):
            a = i*math.pi/6; p.ln([(cx+96*math.cos(a), cy+bob+96*math.sin(a)), (cx+110*math.cos(a), cy+bob+110*math.sin(a))])
        for sp, ln in ((5, 90), (.7, 58)): p.ln([(cx, cy+bob), (cx+ln*math.sin(u*sp), cy+bob-ln*math.cos(u*sp))], K, 12)
        for dx in (-1, 1): p.el((cx+dx*135-45, cy-185+bob, cx+dx*135+45, cy-100+bob), GOLD)
    elif t == 'iubire':
        for i, (x, y, r) in enumerate(((650, 330, 120), (545, 180, 38), (770, 150, 48))):
            r *= (1 + .09*math.sin(u*8+i))*pop; y += bob
            p.poly([(x+r*16*math.sin(a)**3/15, y-r*(13*math.cos(a)-5*math.cos(2*a)-2*math.cos(3*a)-math.cos(4*a))/15) for a in [j*.2 for j in range(32)]], RED)
    elif t == 'idee':
        for i in range(10):
            a = i*.628 + u; p.ln([(cx+155*math.cos(a), 270+bob+155*math.sin(a)), (cx+195*math.cos(a), 270+bob+195*math.sin(a))], GOLD, 14)
        p.el((cx-110, 160+bob, cx+110, 380+bob), (255,225,80)); p.rr((cx-55, 365+bob, cx+55, 450+bob), 16, (150,155,170))
        p.ln([(cx-40, 300+bob), (cx-15, 260+bob), (cx+15, 300+bob), (cx+40, 260+bob)], (220,130,0))
    elif t in ('munca', 'telefon'):
        if t == 'munca':
            p.rr((505, 210, 815, 420), 16, K); p.rr((522, 227, 798, 403), 8, (120,200,255), None); p.poly([(470, 470), (850, 470), (810, 420), (510, 420)], (185,190,205))
            for i in range(int(u*5) % 6): p.ln([(545, 255+i*27), (600+(i*73) % 170, 255+i*27)], WH, 11)
            p.rr((430, 470, 870, 505), 10, (150,100,65))
        else:
            p.rr((555, 120+bob, 755, 540+bob), 34, K); p.rr((570, 148+bob, 740, 510+bob), 14, (150,100,230), None)
            p.poly([(630, 290+bob), (630, 370+bob), (695, 330+bob)], WH, None)
            for i in range(3):
                y = 500 - (u*170 + i*140) % 420; p.el((790+i*12, y, 850+i*12, y+60), RED); p.tx((820+i*12, y+29), '+1', 26, WH)
    elif t == 'scoala':
        p.poly([(480, 260+bob), (645, 300+bob), (645, 500+bob), (480, 455+bob)], WH); p.poly([(810, 260+bob), (645, 300+bob), (645, 500+bob), (810, 455+bob)], WH)
        for i in range(4):
            for x0, s in ((505, 1), (785, -1)): p.ln([(x0, 305+i*35+bob), (x0+s*115, 333+i*35+bob)], (170,170,190), 7)
        p.poly([(545, 160-bob), (650, 115-bob), (755, 160-bob), (650, 205-bob)], K)
    elif t == 'masina':
        x = 660 + 25*math.sin(u*2)
        p.ln([(440, 545), (900, 545)], (90,90,100), 14)
        p.poly([(x-110, 390), (x-60, 310), (x+70, 310), (x+125, 390)], (180,225,255)); p.rr((x-190, 385, x+190, 490), 45, RED)
        for dx in (-105, 105):
            p.el((x+dx-55, 445, x+dx+55, 555), K); p.el((x+dx-20, 480, x+dx+20, 520), (190,190,200))
            p.ln([(x+dx, 500), (x+dx+40*math.cos(u*14), 500+40*math.sin(u*14))], (190,190,200), 6)
    elif t == 'casa':
        p.rr((520, 340, 790, 550), 8, (255,235,200)); p.poly([(490, 350), (655, 190), (820, 350)], RED); p.rr((625, 440, 690, 550), 10, (140,90,60))
        for x in (545, 710): p.rr((x, 380, x+55, 435), 6, GOLD if int(u*2) % 2 else (180,225,255))
        for i in range(3): y = 220 - (u*60 + i*55) % 165; p.el((735+i*8, y, 775+i*14, y+36), (230,230,238), None)
    elif t == 'succes':
        h = 140*(1-pop)
        p.arc((500, 200+h, 610, 330+h), 90, 270, GOLD, 24); p.arc((690, 200+h, 800, 330+h), 270, 90, GOLD, 24)
        p.poly([(545, 180+h), (755, 180+h), (725, 350+h), (650, 390+h), (575, 350+h)], GOLD); p.rr((625, 385+h, 675, 470+h), 6, GOLD); p.rr((570, 460+h, 730, 520+h), 10, (140,90,60))
        p.tx((650, 265+h), '1', 90, WH)
        for i in range(30):
            x = 440 + (i*97) % 440; y = (u*190 + i*61) % 560; p.rr((x, y, x+14, y+22), 3, (RED, BLU, GRN, GOLD)[i % 4], None)
    elif t == 'crestere':
        g = fx.ease(u/1.4)
        for i, h in enumerate((90, 160, 240, 340)): p.rr((480+i*95, 550-h*g, 550+i*95, 550), 10, (BLU, GRN, GOLD, RED)[i])
        p.ln([(470, 470), (560, 400), (650, 340), (470+360*g, 470-330*g)], K, 14); x, y = 470+360*g, 470-330*g
        p.poly([(x+30, y-35), (x-30, y-18), (x+8, y+28)], K, None)
    elif t == 'mancare':
        p.poly([(500, 220+bob), (800, 220+bob), (650, 540+bob)], GOLD); p.rr((485, 180+bob, 815, 240+bob), 28, (205,135,60))
        for x, y in ((590, 290), (700, 300), (645, 390)): p.el((x-32, y-32+bob, x+32, y+32+bob), RED)
    else:   # frica / probleme: nor cu ploaie si fulger
        for x, y, r in ((560, 220, 75), (650, 180, 100), (750, 225, 80)): p.el((x-r, y-r+bob, x+r, y+r+bob), (120,125,150))
        for i in range(9): y = 310 + (u*330 + i*67) % 220; x = 520 + i*35; p.ln([(x, y), (x-14, y+38)], BLU, 9)
        if (u % 1.1) < .25: p.poly([(670, 290), (610, 410), (660, 400), (625, 510), (730, 370), (675, 380), (715, 290)], GOLD)

def card(t, said, u, label, seed):
    sad = t == 'frica' or any(re.match(SAD, w) for w in said)
    bgs = [(255,236,179), (187,229,255), (210,245,214), (255,214,224), (226,214,255)]
    p = Pen(920, 660, bgs[seed % 5] if not sad else (176,188,214)); r = random.Random(seed)
    for i in range(14):   # raze care se rotesc in spate
        a = i*math.pi/7 + u*.25; p.d.polygon([(580, 660), (580+1800*math.cos(a), 660+1800*math.sin(a)), (580+1800*math.cos(a+.2), 660+1800*math.sin(a+.2))], fill=(255,255,255,55))
    for i in range(3):
        x = (r.random()*900 + u*(18+i*7)) % 1100 - 90; y = 50 + i*42
        for dx, rr in ((0, 28), (32, 40), (70, 27)): p.el((x+dx-rr, y-rr, x+dx+rr, y+rr), (255,255,255,210), None)
    p.el((-200, 540, 560, 860), (120,200,120) if not sad else (110,130,140)); p.el((360, 565, 1150, 900), (95,180,105) if not sad else (95,112,125))
    person(p, 240, u, sad, (BLU, RED, GRN, (150,90,220))[seed % 4], ((60,40,30), (30,30,40), (170,100,45))[seed % 3])
    prop(p, t, u)
    for i in range(5):   # sclipiri
        x, y = r.randint(400, 880), r.randint(60, 300); s = 16*max(0, math.sin(u*4 + i*1.7))
        p.poly([(x, y-s), (x+s*.3, y-s*.3), (x+s, y), (x+s*.3, y+s*.3), (x, y+s), (x-s*.3, y+s*.3), (x-s, y), (x-s*.3, y-s*.3)], WH, None)
    p.rr((30, 24, 34 + 30*len(label) + 40, 100), 18, K, None); p.tx((54, 62), label, 44, WH, 'lm')
    im = p.im.reduce(2); m = Image.new('L', im.size); ImageDraw.Draw(m).rounded_rectangle((0, 0, 919, 659), 44, fill=255); im.putalpha(m)
    d = ImageDraw.Draw(im); d.rounded_rectangle((0, 0, 919, 659), 44, outline=WH, width=16); d.rounded_rectangle((15, 15, 904, 644), 32, outline=K, width=5)
    return im

FULL = ('grid', 'paper', 'cream', 'navy')

def assign(sc, idx):
    """storyboard: carduri pe teme; la 2 din 3 clipuri si scene full-screen ca in referinta"""
    c = fx.cfg('storyboard'); left = c.get('carduri_max', 5); gap = int(c.get('full_la_fiecare', 3)); n = 0; last = -9
    for i, s in enumerate(sc):
        if not i or s['kind'] == 'broll' or s['b'] - s['a'] < 1.0: continue
        said = {fx.plain(w[0]).strip('.,!?;:"') for w in s['w']}; t = topic(said)
        if t and left > 0 and i - last > 1: s.update(kind='story', topic=t, said=said); left -= 1; last = i
        elif idx % 3 != 2 and i % gap == gap - 1 and s['b'] - s['a'] <= 4: s.update(kind='full', look=FULL[(idx + n) % 4]); n += 1

def background(look, u, col):
    r = random.Random(5)
    if look == 'grid':
        p = Pen(540, 960, (5,5,6,255))
        for i in range(-1, 9): x = i*80 + (u*18) % 80; p.ln([(x, 0), (x-60, 960)], (48,48,54), 1)
        for i in range(-1, 13): y = i*80 + (u*18) % 80; p.ln([(0, y), (540, y+25)], (48,48,54), 1)
    elif look == 'paper':
        p = Pen(540, 960, (222,218,205,255))
        for i in range(48):   # taieturi de ziar
            x, y = r.randint(-60, 500), r.randint(-40, 940); b = Image.new('RGBA', (320, 210), (236+r.randint(-14, 10),)*2 + (218, 255)); d = ImageDraw.Draw(b)
            d.rectangle((16, 14, 250, 36), fill=(65,62,58))
            for j in range(9):
                for col_ in (16, 166): d.line((col_, 56+j*16, col_+r.randint(80, 135), 56+j*16), fill=(128,123,115), width=5)
            b = b.rotate(r.uniform(-35, 35), expand=True); p.im.alpha_composite(b, (max(0, x*2), max(0, y*2)))
            p.im.alpha_composite(Image.new('RGBA', p.im.size, (235,232,222,8)))
    elif look == 'cream': p = Pen(540, 960, (236,233,210,255))
    else:
        p = Pen(540, 960, (8,8,96,255))
        for i, (x, y, c) in enumerate(((-30, 20, (255,122,20)), (420, 70, (70,60,160)), (-40, 700, RED), (400, 790, (40,190,200)))):
            q = fx.spring(u - .1*i - .1); x += (-260 if x < 200 else 260)*(1-q); p.rr((x, y + 8*math.sin(u*2+i), x+180, y+190 + 8*math.sin(u*2+i)), 18, c, None)
    return p.im.resize((fx.W, fx.H), Image.BILINEAR).convert('RGB')

def full(s, t, C):
    """cuvintele apar pe masura ce sunt rostite; cuvantul cheie: cutie rosie / cerc / serif"""
    import numpy as np
    look = s['look']; u = t - s['a']
    key = 'bg' if look in ('cream', 'paper') else ('bg', int(u*15))
    if C.get('bgk') != key: C['bgk'] = key; C['bgim'] = background(look, u, s['th'][0])
    im = C['bgim'].copy().convert('RGBA'); d = ImageDraw.Draw(im)
    ink = WH if look in ('grid', 'navy') else (16,14,16)
    if 'lay' not in C:
        rows = [[]]; wd = 0; big = 150 if look == 'cream' else 112
        for j, w in enumerate(s['w']):
            txt = w[0].strip('.,!?;:"…'); serif = look == 'cream' and j == s['big']
            F = fx.font('DMSerifDisplay-Italic.ttf' if serif else 'Anton-Regular.ttf', big*1.25 if serif else big)
            L = F.getlength(txt)
            if L > 900: F = fx.font('Anton-Regular.ttf', big*900/L); L = F.getlength(txt)
            if rows[-1] and wd + L > 920: rows.append([]); wd = 0
            rows[-1].append((j, txt, F, L, w[1])); wd += L + 34
        rows = rows[:6]; C['lay'] = []; y = 900 - len(rows)*85
        for row in rows:
            x = (fx.W - sum(c[3] for c in row) - 34*(len(row)-1))/2
            for j, txt, F, L, at in row: C['lay'].append((j, txt, F, x, y, L, at)); x += L + 34
            y += 175
    for j, txt, F, x, y, L, at in C['lay']:
        v = t - at
        if v < 0: continue
        dy = 45*(1 - fx.spring(v)); key_ = j == s['big']; c = ink
        if key_ and look in ('grid', 'navy'):
            d.rounded_rectangle((x-18, y-88+dy, x-18 + (L+36)*fx.ease(v/.3), y+78+dy), 10, fill=RED); c = WH
        d.text((x, y+dy), txt, font=F, fill=c, anchor='lm', stroke_width=0)
        if key_ and look == 'paper':
            d.arc((x-45, y-105, x+L+45, y+100), -160, -160 + 385*fx.ease(v/.45), fill=RED, width=12)
        if key_ and look == 'cream': d.line((x, y+95, x + L*fx.ease(v/.35), y+88), fill=RED, width=10)
    a = np.asarray(im.convert('RGB'))
    return fx.zoom(a, 1 + .04*u/(s['b'] - s['a'] + .01))
