"""Animated diagrams from the Helios 522 case study, in a 1280×720 safe area."""
from functools import lru_cache
from math import atan2, cos, pi, sin

import numpy as np
from PIL import Image, ImageDraw

from .fonts import font

W, H = (1280, 720)
dark = '#0a1b2a'
panel = '#122d40'
white = '#fff4d9'
cyan = '#77d6cd'
muted = '#adc2cb'
dim = '#395569'
gold = '#ffc478'
orange = '#ff8f69'
blue = '#164358'


@lru_cache(450)
def word(s, sz, c, n):
    ft = font(sz, n)
    x, y, w, h = ft.getbbox(s)
    layer = Image.new('RGBA', (w - x + 4, h - y + 4), (0, 0, 0, 0))
    ImageDraw.Draw(layer).text((2 - x, 2 - y), s, font=ft, fill=c)
    return layer


def clamp(x):
    return max(0, min(1, x))


def ease(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


@lru_cache(2)
def grid():
    bg = Image.new('RGB', (W, H), dark)
    g = ImageDraw.Draw(bg)
    for x in range(0, W, 40):
        for y in range(0, H, 40):
            g.ellipse((x - 1, y - 1, x + 1, y + 1), fill='#193448')
    return bg


class _Frame:
    """Keep the canvas and playhead local to one invocation."""

    def __init__(self, lang: str, t: float, u: float):
        self.english = lang == 'en'
        self.clock = t
        self.u = clamp(u)
        self.image = grid().copy()
        self.pen = ImageDraw.Draw(self.image)

    def text(self, x, y, s, sz=30, c=white, n='b', mode='mid', mw=1150):
        if isinstance(s, tuple):
            s = s[self.english]
        s = str(s)
        if self.english and n in ['b', 'r']:
            n = 'e' if n == 'b' else 'l'
        img = word(s, sz, c, n)
        if img.width > mw:
            img = word(s, int(sz * mw / img.width), c, n)
        x = x - {'mid': img.width * 0.5, 'left': 0, 'right': img.width}[mode]
        self.image.paste(img, (round(x), round(y - img.height * 0.5)), img)

    def lin(self, a, b, c=dim, w=2):
        self.pen.line([a, b], fill=c, width=w)

    def dot(self, x, y, r, c, outline=None, w=2):
        self.pen.ellipse((x - r, y - r, x + r, y + r), fill=c, outline=outline, width=w)

    def box(self, x, y, w, h, r, fill=panel, out=None, th=2):
        self.pen.rounded_rectangle((x, y, x + w, y + h), r, fill=fill, outline=out, width=th)

    def arrow(self, x, y, b, h, col=cyan, w=3):
        q = atan2(h - y, b - x)
        self.lin((x, y), (b, h), col, w)
        self.pen.polygon([(b, h)] + [(b - 16 * cos(q + r), h - 16 * sin(q + r)) for r in [0.45, -0.45]], fill=col)

    def plane(self, x, y, size=1, ang=0, col=white):
        ps = [
            (53, 0), (44, 5), (13, 6), (-10, 40), (-17, 40), (-6, 6),
            (-34, 5), (-43, 17), (-49, 17), (-46, 0), (-49, -17), (-43, -17),
            (-34, -5), (-6, -6), (-17, -40), (-10, -40), (13, -6), (44, -5),
        ]
        self.pen.polygon([(x + size * (a * cos(ang) - b * sin(ang)), y + size * (a * sin(ang) + b * cos(ang))) for a, b in ps], fill=col)

    def heading(self, s):
        self.text(640, 134, s, 45, white, mw=1140)

    def rays(self, x, y):
        for i in range(2):
            r = int((self.clock * 29 + i * 32) % 64) + 15
            self.dot(x, y, r, None, dim, 1)

    def hold(self):
        self.heading(('基亚岛附近的等待航线', 'The hold near Kea'))
        x, y = (635, 356)
        for r in [60, 109, 157, 209, 270, 330, 400]:
            self.pen.arc([x - r, y - r, x + r, y + r], 0, 360, fill='#1b3949', width=1)
        for i in range(0, 360, 15):
            q = i * pi / 180
            self.lin((x + 110 * cos(q), y + 110 * sin(q)), (x + 300 * cos(q), y + 300 * sin(q)), '#173240', 1)
        v = [(x - 174, y - 103), (x + 174, y - 103)]
        v.extend((x + 174 + 103 * cos(a), y + 103 * sin(a)) for a in np.linspace(-pi / 2, pi / 2, 42))
        v.append((x - 174, y + 103))
        v.extend((x - 174 + 103 * cos(a), y + 103 * sin(a)) for a in np.linspace(pi / 2, pi * 1.5, 42))
        self.pen.line(v, fill=dim, width=4)
        q = (self.clock / 8 + 0.06) % 1

        def loc(q):
            q = q % 1 * 4
            i = int(q)
            q = q - i
            if i == 0:
                return (x - 174 + q * 348, y - 103)
            if i == 2:
                return (x + 174 - q * 348, y + 103)
            a = q * pi + (-pi / 2 if i == 1 else pi / 2)
            return (x + (174 if i == 1 else -174) + cos(a) * 103, y + sin(a) * 103)
        self.pen.line([loc(a) for a in np.linspace(q - 0.24, q, 70)], fill=cyan, width=4)
        a, b = loc(q)
        a2, b2 = loc(q + 0.004)
        self.plane(a, b, 0.64, atan2(b2 - b, a2 - a), gold)
        self.text(635, 343, 'HCY 522', 41, white, 'n')
        self.text(635, 392, 'FL 340', 26, cyan, 'n')
        self.text(640, 548, ('航迹示意   ·   非实时回放', 'Schematic track   /   Time compressed'), 23, muted, 'r')

    def airframe(self, code):
        isauto = code == 'auto'
        self.heading({
            'leak': ('排气活门没有完全关闭', 'The valve remained partly open'),
            'air': ('空气怎样进出客舱？', 'How does air move through the cabin?'),
            'auto': ('自动调节流出的空气', 'Regulating the outflow'),
        }[code])
        self.box(180, 265, 876, 182, 90, blue, muted, 3)
        for i in range(10):
            self.box(335 + i * 57, 295, 28, 38, 10, dark, muted, 2)
        self.lin((284, 404), (930, 404), muted, 2)
        for j in range(4):
            x = 41 + j * 65
            self.arrow(x, 353, x + 42, 353, cyan, 4)
        for j in range(25):
            x = 295 + (j * 33 + self.clock * 92) % 630
            y = 360 + 17 * sin(j * 1.8 + self.clock)
            self.dot(x, y, 4, cyan if j % 3 else white)
        z = 14 + 9 * sin(self.clock * 2.3) if isauto else 16
        self.box(984, 312, 143, 80, 1, dark)
        for p in [-1, 1]:
            self.lin((974, 352 + 41 * p), (1046, 352 + 41 * p), muted, 4)
            self.lin((1046, 352 + 41 * p), (1106, 352 + z * p), gold, 8)
        for j in range(6):
            self.dot(1040 + (self.clock * 87 + j * 34) % 195, 352 + sin(j * 4 + self.clock) * 9, 3, gold)
        self.text(138, 258, ('送入', 'INFLOW'), 23, cyan)
        self.text(1120, 255, ('排出', 'OUTFLOW'), 23, gold)
        if code == 'leak':
            for x in [446, 525, 604]:
                self.arrow(x, 417, x, 493, orange, 3)
            self.text(526, 528, ('额外漏气', 'Additional leakage'), 25, orange)
        else:
            self.text(634, 525, ('客舱压力', 'Cabin pressure'), 27, white)
        self.text(1038, 481, ('排气活门', 'Outflow valve'), 24, gold)

    def gauge(self, code):
        self.heading({
            'norm': ('正常增压示例', 'Normal pressurization'),
            'rise': ('爬升时的两种高度', 'Two altitudes during the climb'),
            'climb': ('警报响起的时刻', 'When the warning sounded'),
            'test': ('验证飞行', 'The reconstruction flight'),
            'est': ('事后估算', 'Estimated cabin conditions'),
            'level': ('09:24   到达巡航高度', '09:24   Level at cruise'),
            'descent': ('供氧为下降争取时间', 'Time to descend'),
            'alt': ('客舱高度是什么？', 'What is cabin altitude?'),
        }[code])
        A, B = {
            'norm': (34000, 8000),
            'rise': (12040, 10000),
            'climb': (12040, 10000),
            'test': (10000, 8000),
            'est': (34000, 24000),
            'level': (34000, 24000),
            'descent': (34000, 10000),
            'alt': (34000, 8000),
        }[code]
        M = 36000 if A >= 34000 else 14000
        for i in range(5):
            x = 170 + 170 * i
            self.lin((x, 209), (x, 477), dim, 1)
            self.text(x, 503, f'{int(i * M / 4):,}', 18, muted, 'n')
        self.text(925, 502, 'ft', 19, muted, 'i')
        cabin_color = cyan if code in ['alt', 'norm', 'descent'] else gold
        bars = [(A, white, ('飞行高度', 'Aircraft altitude')), (B, cabin_color, ('客舱高度', 'Cabin altitude'))]
        for j, (n, c, s) in enumerate(bars):
            if j and code == 'descent':
                continue
            y = 282 + j * 148
            self.text(165, y - 38, s, 24, c, 'b', 'left')
            val = ease((self.u - 0.06 * j) / 0.56)
            if code == 'descent':
                val = 1 - 24 / 34 * ease(self.u / 0.8)
            x = 170 + 680 * n / M * val
            self.box(169, y, 681, 21, 8, panel)
            if x > 173:
                self.box(169, y, x - 169, 21, 8, c)
            self.text(1016, y + 7, ('≈ ' if j and code in ['level', 'est', 'norm', 'alt'] else '') + f'{round(n * val):,}', 39, c, 'n')
        if code == 'descent':
            self.text(640, 421, ('正常下降示意', 'Illustrative descent'), 29, gold)
        if code in ['est', 'level']:
            self.text(635, 552, ('客舱高度为调查估算值', 'Cabin altitude is an estimate'), 23, gold, 'r')

    def selector(self, code):
        self.heading({
            'manual': ('地面测试', 'Ground pressure test'),
            'switch': ('增压模式选择', 'Pressurization mode'),
            'lamp': ('手动模式指示灯', 'Manual mode indicator'),
            'green': ('一盏绿色的灯', 'A green light'),
        }[code])
        self.box(274, 199, 732, 333, 18, panel, dim)
        for x in [299, 981]:
            for y in [224, 507]:
                self.dot(x, y, 5, dim)
        x, y = (506, 397)
        self.dot(x, y, 103, dark, dim, 3)
        for j, mode in enumerate(['AUTO', 'ALTN', 'MAN']):
            a = (-150 + 60 * j) * pi / 180
            self.text(x + 153 * cos(a), y + 151 * sin(a), mode, 25, gold if j == 2 else white, 'n')
            self.lin((x + 105 * cos(a), y + 105 * sin(a)), (x + 116 * cos(a), y + 116 * sin(a)), white)
        v = ease((self.u - 0.22) / 0.37) if code == 'manual' else 1
        ang = (-150 + 120 * v) * pi / 180
        self.dot(x, y, 75, '#647987', white, 2)
        self.lin((x - 46 * cos(ang), y - 46 * sin(ang)), (x + 67 * cos(ang), y + 67 * sin(ang)), white, 30)
        self.lin((x + 15 * cos(ang), y + 15 * sin(ang)), (x + 65 * cos(ang), y + 65 * sin(ang)), dark, 5)
        if code == 'lamp':
            self.text(812, 360, '?', 70, gold, 'g')
        else:
            c = '#83e39c' if v > 0.9 else dim
            self.box(709, 318, 209, 71, 8, dark, c, 2)
            self.text(814, 353, 'MANUAL', 34, c, 'n')
            self.text(814, 438, ('手动', 'Selected') if v > 0.9 else ('自动', 'Automatic'), 22, white, 'r')

    def timeline(self, code):
        self.heading({
            'route': ('计划航程', 'The scheduled route'),
            'path': ('航路点', 'Programmed waypoints'),
            'over': ('10:29   飞过雅典机场', '10:29   Over Athens Airport'),
            'check': ('三次检查机会', 'Three chances to catch it'),
            'chain': ('回看事故链条', 'Looking back at the chain'),
            'identity': ('确认身份的线索', 'Identifying the man'),
        }[code])
        labs = {
            'route': [('拉纳卡', 'Larnaca'), ('雅典', 'Athens'), ('布拉格', 'Prague')],
            'path': [('起飞', 'Departure'), ('航路点', 'Waypoints'), ('雅典', 'Athens')],
            'over': [('拉纳卡', 'Larnaca'), ('雅典机场', 'Athens Airport'), ('等待航线', 'Holding pattern')],
            'check': [('飞行前准备', 'Cockpit setup'), ('启动前', 'Before start'), ('起飞后', 'After takeoff')],
            'chain': [('维修与交接', 'Maintenance'), ('程序与警报', 'Checks & alerts'), ('培训与监督', 'Training & oversight')],
            'identity': [('制服', 'Uniform'), ('声音', 'Voice'), ('机组名单', 'Crew roster')],
        }[code]
        path = code in ['route', 'path', 'over']
        xx = [225, 640, 1055]
        yy = [391, 309, 247] if path else [350] * 3
        for j in range(2):
            self.lin((xx[j], yy[j]), (xx[j + 1], yy[j + 1]), dim, 3)
            p = ease((self.u - 0.08 - 0.31 * j) / 0.37)
            if code == 'over' and j == 1:
                continue
            x = xx[j] + 415 * p
            y = yy[j] + (yy[j + 1] - yy[j]) * p
            self.lin((xx[j], yy[j]), (x, y), cyan, 4)
            if path and 0 < p < 1:
                self.plane(x, y, 0.56, -0.18, gold)
        for j, s in enumerate(labs):
            x, y = (xx[j], yy[j])
            color = gold if self.u > 0.3 * j else muted
            self.dot(x, y, 13, dark, color, 3)
            self.dot(x, y, 5, color)
            self.text(x, y + 66, s, 29, color, 'b', 'mid', 370)
            self.text(x, y - 52, ['LCA', 'ATH', 'PRG'][j] if code == 'route' else '0' + str(j + 1), 23, muted, 'n')
        if code == 'over':
            self.text(640, 514, '34,000 ft', 38, gold, 'n')
        if code in ['route', 'path']:
            self.text(640, 535, ('航程示意图', 'Route schematic'), 23, muted, 'r')

    def waves(self, code):
        if code in ['horn', 'ground', 'sky', 'lights']:
            self.heading({
                'horn': ('同一个警报声', 'One warning horn'),
                'ground': ('地面   /   准备起飞', 'On the ground   /   Takeoff'),
                'sky': ('空中   /   爬升阶段', 'Airborne   /   Climb'),
                'lights': ('两盏独立的警告灯', 'Two distinct warning lights'),
            }[code])
            for i, title in enumerate(['TAKEOFF CONFIG', 'CABIN ALTITUDE']):
                x = 401 + i * 478
                color = orange if code == 'lights' or code == ['ground', 'sky'][i] else muted
                self.box(x - 205, 360, 410, 120, 13, panel, color, 3)
                self.text(x, 399, title, 32, color, 'n')
                self.text(x, 447, [('起飞构型', 'Takeoff configuration'), ('客舱高度', 'Cabin altitude')][i], 23, white, 'r')
            self.text(640, 535, ('警报声与面板为示意', 'Illustrative sound and panel layout'), 20, muted, 'r')
        else:
            self.heading({
                'cvrlimit': ('驾驶舱语音记录器', 'Cockpit voice recorder'),
                'chime': ('11:48   驾驶舱提示音', '11:48   Cockpit chimes'),
                'mayday': ('11:54:18   驾驶舱内的呼救', '11:54:18   The distress call'),
                'radio': ('09:20   最后的通话记录', '09:20   Last transmission in the climb'),
                'radio2': ('录下了，但没有发出去', 'Recorded but never transmitted'),
            }[code])
            if code == 'cvrlimit':
                self.text(640, 399, '30 min', 91, white, 'g')
                self.text(640, 503, ('循环记录   /   仅保留末段', 'Continuous loop   /   Final minutes only'), 26, muted)
            elif code == 'radio2':
                self.text(357, 420, ('舱内麦克风', 'Cockpit microphone'), 30, cyan)
                self.text(924, 420, ('无线电发射', 'Radio transmission'), 30, muted)
                self.lin((525, 420), (750, 420), dim, 3)
                self.lin((627, 405), (655, 435), orange, 5)
                self.lin((627, 435), (655, 405), orange, 5)
            else:
                s = {
                    'chime': ('驾驶舱舱门', 'Flight deck door'),
                    'radio': ('通话键记录中断', 'Radio keying ends'),
                    'mayday': ('求救呼叫', 'Distress call'),
                }[code]
                self.text(640, 416, s, 48, white)
                self.text(640, 508, ('示意图   /   未使用原始录音', 'Illustration   /   No original recording'), 22, gold, 'r')
        for i in range(170):
            x = 137 + i * 5.93
            h = (sin(i * 0.189) ** 4 * 0.74 + 0.19) * (23 + 29 * abs(sin(i * 10.47114 + self.clock * 1.7)))
            if code in ['ground', 'sky', 'horn', 'lights']:
                h = 34 + 13 * sin(i * 1.91) if i % 41 < 23 else 1.3
            if code == 'radio2' and i > 85:
                h = 1.4
            self.lin((x, 260 - h), (x, 260 + h), cyan if i < 170 * clamp(self.u * 1.4) else dim, 3)

    def engines(self, code):
        self.heading(('左侧发动机熄火', 'Left engine flameout') if code == 'engine1' else ('右侧发动机熄火', 'Right engine flameout'))
        self.plane(640, 368, 3.75, -pi / 2, '#a3baca')
        for j in [0, 1]:
            x = 640 + (-1 if j == 0 else 1) * 89
            c = orange if j == 0 or code == 'engine2' else cyan
            self.box(x - 21, 273, 42, 88, 13, c, dark, 4)
            xx = [282, 998][j]
            self.lin((x, 291), (xx, 291), c, 2)
            self.dot(xx, 291, 6, c)
            self.text(xx, 336, [('左侧', 'Left'), ('右侧', 'Right')][j], 23, c)
            self.text(xx, 396, ['11:49:50', '11:59:47'][j] if c == orange else '—', 39, white, 'n')
            if (j == 0) == (code == 'engine1'):
                self.rays(x, 315)

    def compare(self, code):
        self.heading({
            'oxygen': ('面罩能供氧多久？', 'How long does the oxygen last?'),
            'chem': ('化学氧气发生器', 'Chemical oxygen generator'),
            'fuel': ('每一圈都在消耗燃油', 'Every circuit uses fuel'),
            'partial': ('同样一口空气', 'The same breath of air'),
            'focus': ('缺氧与判断力', 'Hypoxia and judgment'),
            'cool': ('冷却气流不足', 'Low cooling airflow'),
            'valve': ('水池里的水位', 'What sets the water level?'),
        }[code])
        if code in ['oxygen', 'chem', 'fuel']:
            x, y = (640, 355)
            for j in range(80):
                w = pi * 0.72 + 1.56 * pi * j / 80
                c = cyan if j < (1 - self.u * 0.84) * 80 else dim
                self.lin((x + 154 * cos(w), y + 154 * sin(w)), (x + 173 * cos(w), y + 173 * sin(w)), c, 6)
            self.text(x, 349, 'FUEL' if code == 'fuel' else '12 min' if code == 'chem' else '?', 65, white, 'g')
            label = {
                'fuel': ('消耗趋势示意   /   无实测余量', 'Illustration only   /   No measured quantity'),
                'chem': ('启动后的大约时长', 'Approximate time after activation'),
                'oxygen': ('乘客氧气面罩', 'Passenger masks'),
            }[code]
            self.text(x, 526, label, 24, gold)
        elif code == 'valve':
            self.box(355, 245, 570, 210, 8, dark, white, 4)
            f = 326 + 27 * sin(self.clock * 0.84)
            self.box(360, f, 560, 450 - f, 2, blue)
            self.lin((357, f), (922, f), cyan, 3)
            self.arrow(459, 185, 459, 313, cyan, 5)
            self.arrow(810, 410, 810, 513, gold, 5)
            self.text(595, 202, ('流入', 'Inflow'), 24, cyan)
            self.text(693, 516, ('流出', 'Outflow'), 24, gold)
        elif code == 'focus':
            for j, s in enumerate([('反应', 'Reaction'), ('记忆', 'Memory'), ('判断', 'Judgment')]):
                x = 327 + j * 312
                c = cyan if self.u < 0.33 * j else gold
                self.dot(x, 335, 114, panel, dim)
                r = 30 * ease((self.u - 0.22 * j) / 0.5)
                self.dot(x, 335, 114 - r, None, c, 3)
                self.text(x, 335, s, 30, white)
            self.text(640, 531, ('判断力下降，自己却可能没有察觉', 'Impaired judgment may go unnoticed'), 24, muted)
        elif code == 'cool':
            x = 388
            y = 346
            self.dot(x, y, 130, panel, dim, 3)
            for j in range(6):
                ang = self.clock * 100 + j * 60
                self.pen.pieslice([x - 102, y - 102, x + 102, y + 102], ang, ang + 29, fill=cyan)
            self.dot(x, y, 25, white)
            for j in range(6):
                self.arrow(593, 243 + j * 37, 879, 243 + j * 37, dim, 2)
                self.dot(595 + (self.clock * 123 + 33 * j) % 251, 243 + j * 37, 6, cyan)
                self.box(920, 236 + 37 * j, 162, 15, 5, gold)
            self.text(390, 530, ('风扇', 'Fan'), 23, white)
            self.text(990, 530, ('电子设备', 'Electronics'), 23, gold)
        else:
            for j, x in enumerate([398, 882]):
                self.box(x - 176, 216, 352, 234, 18, panel, dim)
                for n in range([65, 22][j]):
                    xx = x - 150 + (n * 137 + self.clock * 23) % 300
                    y = 238 + (n * 89 + self.clock * 12) % 190
                    self.dot(xx, y, 6, cyan if n % 5 else gold)
                self.text(x, 504, [('气压较高', 'Higher pressure'), ('气压较低', 'Lower pressure')][j], 26, white)
            self.text(640, 551, ('相同体积   /   分子数量示意', 'Equal volumes   /   Illustrative particle counts'), 20, muted, 'r')

    def draw(self, code):
        if code == 'title':
            for r in range(240, 689, 90):
                self.dot(640, 340, r, None, '#1a3749', 1)
            self.lin((285, 232), (995, 232), dim)
            self.text(640, 187, '14  AUG  2005      /      AEGEAN SEA', 23, gold, 'n')
            self.text(640, 333, 'HELIOS 522', 111, white, 'g')
            self.text(640, 471, ('万米高空的沉默', 'Silence over the Aegean'), 43, cyan, 'i' if self.english else 'b')
            self.plane(260 + 760 * ease(self.u), 232, 0.5, 0, gold)
        elif code == 'hold':
            self.hold()
        elif code in ['engine1', 'engine2']:
            self.engines(code)
        elif code in ['switch', 'manual', 'lamp', 'green']:
            self.selector(code)
        elif code in ['norm', 'rise', 'alt', 'est', 'climb', 'test', 'descent', 'level']:
            self.gauge(code)
        elif code in ['radio', 'radio2', 'ground', 'sky', 'horn', 'chime', 'mayday', 'lights', 'cvrlimit']:
            self.waves(code)
        elif code in ['route', 'path', 'over', 'identity', 'chain', 'check']:
            self.timeline(code)
        elif code in ['air', 'leak', 'auto']:
            self.airframe(code)
        elif code in ['oxygen', 'chem', 'fuel', 'partial', 'focus', 'cool', 'valve']:
            self.compare(code)
        else:
            raise ValueError(f'Unknown Helios diagram: {code}')
        return self.image


def diagram(code: str, lang: str, t: float, u: float) -> Image.Image:
    """Draw a single frame at t seconds into this shot and normalized progress u."""
    if lang not in ('zh', 'en'):
        raise ValueError("Expected language 'zh' or 'en'")
    return _Frame(lang, t, u).draw(code)
