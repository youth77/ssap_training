"""손그림 카툰 + 플랫 벡터 그림 부품. 각 부품은 200x200 칸 안에 그려져 있다."""
INK = "#2D2A32"; SKIN = "#FFD3B0"; RED = "#FF6B5E"; BLUE = "#4D8DFF"; YEL = "#FFC93C"
GRN = "#3DBE8B"; NAVY = "#3B4A7A"; SKY = "#BFE3FF"; WHITE = "#FFFFFF"; GRAY = "#C9CED8"


def limb(pts, color, w=20):
    p = " ".join(f"{x},{y}" for x, y in pts)
    a = 'fill="none" stroke-linecap="round" stroke-linejoin="round"'
    return (f'<polyline points="{p}" {a} stroke="{INK}" stroke-width="{w + 9}"/>'
            f'<polyline points="{p}" {a} stroke="{color}" stroke-width="{w}"/>')


def face(x, y, mood="smile", r=27):
    e = f'<circle cx="{x-9}" cy="{y}" r="3.4" fill="{INK}" stroke="none"/><circle cx="{x+9}" cy="{y}" r="3.4" fill="{INK}" stroke="none"/>'
    m = {"smile": f'<path d="M{x-9} {y+9} q9 9 18 0" fill="none" stroke-width="4"/>',
         "sad": f'<path d="M{x-8} {y+15} q8 -9 16 0" fill="none" stroke-width="4"/>',
         "flat": f'<path d="M{x-6} {y+12} h12" fill="none" stroke-width="4"/>',
         "open": f'<ellipse cx="{x}" cy="{y+12}" rx="7" ry="6" fill="{RED}" stroke-width="3.5"/>'}[
        {"sleep": "flat", "pain": "sad"}.get(mood, mood)]
    if mood == "sleep":
        e = f'<path d="M{x-14} {y} q5 5 10 0 M{x+4} {y} q5 5 10 0" fill="none" stroke-width="4"/>'
    if mood == "pain":
        e = f'<path d="M{x-14} {y-5} l8 5 l-8 5 M{x+14} {y-5} l-8 5 l8 5" fill="none" stroke-width="4"/>'
    hair = f'<path d="M{x-r} {y-2} C{x-r-3} {y-r-16} {x+r+3} {y-r-16} {x+r} {y-2} C{x+r-6} {y-15} {x+4} {y-16} {x-4} {y-15} C{x-14} {y-14} {x-r+4} {y-12} {x-r} {y-2} Z" fill="{NAVY}"/>'
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{SKIN}"/>{hair}{e}{m}'


def person(head, mood, torso, legs, arms, shirt=RED, front=""):
    s = "".join(limb(l, NAVY, 21) for l in legs)
    s += limb(arms[0], SKIN, 15) if len(arms) > 1 else ""
    s += limb(torso, shirt, 42) + face(*head, mood)
    return s + front + limb(arms[-1], SKIN, 15)


def bar(x1, y, x2):
    return (f'<path d="M{x1} {y} H{x2}" stroke-width="8"/>' +
            "".join(f'<rect x="{x}" y="{y-28}" width="15" height="56" rx="6" fill="{BLUE}"/>' for x in (x1 - 4, x2 - 11)))


P = {
 "person-stand": person((100, 42), "smile", [(100, 92), (100, 116)], [[(90, 136), (86, 184)], [(110, 136), (114, 184)]], [[(78, 88), (62, 128)], [(122, 88), (138, 128)]]),
 "person-happy": person((100, 48), "open", [(100, 98), (100, 120)], [[(90, 140), (78, 184)], [(110, 140), (122, 184)]], [[(80, 92), (48, 48)], [(120, 92), (152, 48)]], YEL),
 "person-sad": person((100, 50), "sad", [(100, 100), (100, 122)], [[(90, 140), (88, 184)], [(110, 140), (112, 184)]], [[(80, 98), (74, 142)], [(120, 98), (126, 142)]], GRAY),
 "person-think": person((100, 46), "flat", [(100, 96), (100, 118)], [[(90, 138), (88, 184)], [(110, 138), (112, 184)]], [[(80, 94), (68, 128)], [(120, 96), (140, 112), (118, 78)]], GRN),
 "person-point": person((84, 46), "open", [(84, 96), (84, 118)], [[(74, 138), (70, 184)], [(94, 138), (98, 184)]], [[(66, 94), (54, 130)], [(104, 94), (158, 70)]], BLUE),
 "person-pain": person((78, 56), "pain", [(84, 104), (96, 124)], [[(92, 140), (112, 156), (98, 186)], [(108, 138), (134, 152), (128, 186)]], [[(70, 104), (108, 140)], [(98, 104), (128, 142)]], RED,
     f'<path d="M152 128 l16 -8 M156 146 l20 0 M152 164 l16 8" stroke="{RED}" stroke-width="7" fill="none"/>'),
 "person-squat": person((92, 40), "flat", [(88, 88), (72, 116)], [[(74, 134), (124, 134), (110, 182)], [(70, 134), (116, 138), (100, 184)]], [[(94, 84), (146, 88)]], RED,
     f'<path d="M96 188 h28" stroke-width="9"/>'),
 "person-lift": bar(22, 26, 178) + person((100, 66), "flat", [(100, 114), (100, 130)], [[(90, 146), (76, 186)], [(110, 146), (124, 186)]], [[(80, 106), (58, 74), (60, 28)], [(120, 106), (142, 74), (140, 28)]], BLUE),
 "person-run": person((116, 40), "smile", [(106, 86), (96, 112)], [[(92, 126), (58, 142), (36, 122)], [(102, 126), (136, 138), (128, 182)]], [[(92, 84), (64, 102), (48, 84)], [(120, 86), (142, 108), (162, 90)]], GRN,
     '<path d="M14 72 h26 M8 96 h22" stroke-width="6"/>'),
 "person-stretch": person((74, 58), "smile", [(66, 106), (56, 132)], [[(58, 150), (112, 158), (164, 160)], [(62, 158), (110, 168), (166, 168)]], [[(80, 102), (120, 116), (154, 138)]], GRN),
 "person-sleep": f'<rect x="14" y="118" width="172" height="44" rx="12" fill="{NAVY}"/><path d="M26 162 v20 M174 162 v20" stroke-width="10"/><rect x="22" y="94" width="58" height="32" rx="14" fill="{WHITE}"/>'
     + face(60, 88, "sleep") + f'<path d="M78 126 C84 84 150 84 182 104 L184 134 H76 Z" fill="{SKY}"/><path d="M118 62 h16 l-16 18 h16 M148 26 h22 l-22 24 h22" fill="none" stroke-width="6"/>',
 "group": "".join(f'<g transform="translate({x} {y}) scale(.62)">{person((100, 42), m, [(100, 92), (100, 116)], [[(90, 136), (86, 184)], [(110, 136), (114, 184)]], [[(78, 88), (62, 128)], [(122, 88), (138, 128)]], c)}</g>'
     for x, y, m, c in ((-16, 30, "smile", GRN), (92, 30, "smile", YEL), (38, 62, "open", RED))),
 "knee": f'<path d="M62 14 C60 60 58 80 66 104 C70 130 60 160 62 188 H108 C108 160 122 132 120 104 C124 72 128 50 130 14 Z" fill="{SKIN}"/><path d="M80 98 q14 -14 28 0" fill="none"/><circle cx="96" cy="106" r="42" fill="{RED}" fill-opacity=".45" stroke="{RED}" stroke-dasharray="4 14"/><path d="M150 84 l24 -14 M154 108 h28 M150 132 l24 14" stroke="{RED}" stroke-width="8"/>',
 "ankle": f'<path d="M66 14 C70 60 66 96 60 128 C48 142 44 160 52 178 H164 C172 156 146 150 124 138 C112 124 114 60 118 14 Z" fill="{SKIN}"/><path d="M148 162 v14 M134 160 v16" stroke-width="4"/><path d="M134 70 a44 44 0 0 1 30 46 m-14 -10 l14 14 l14 -16" fill="none" stroke="{BLUE}" stroke-width="9"/><circle cx="88" cy="136" r="11" fill="{YEL}"/>',
 "back": f'<path d="M58 20 C52 60 70 90 62 122 C56 150 60 170 64 186 H136 C140 170 144 150 138 122 C130 90 148 60 142 20 Z" fill="{SKIN}"/>' + "".join(f'<rect x="88" y="{y}" width="24" height="15" rx="6" fill="{WHITE}"/>' for y in range(30, 170, 23)) + f'<circle cx="100" cy="138" r="30" fill="{RED}" fill-opacity=".45" stroke="{RED}" stroke-dasharray="4 14"/>',
 "muscle": f'<path d="M28 158 C24 116 52 104 76 104 L92 48 C96 28 140 26 142 48 C144 66 124 68 118 70 L116 92 C160 82 184 118 176 150 C160 184 60 188 28 158 Z" fill="{SKIN}"/><path d="M116 92 C102 98 98 108 98 118 M126 146 q24 0 34 -18" fill="none"/><path d="M160 34 l12 -14 M172 56 l18 -4" stroke="{YEL}" stroke-width="8"/>',
 "heart": f'<path d="M100 176 C20 122 22 52 66 42 C86 38 98 54 100 66 C102 54 114 38 134 42 C178 52 180 122 100 176 Z" fill="{RED}"/><path d="M34 106 H74 L88 80 L106 134 L120 106 H166" fill="none" stroke="{WHITE}" stroke-width="8"/>',
 "brain": f'<path d="M98 44 C78 22 50 36 50 60 C26 66 22 100 42 112 C36 140 62 160 80 148 C88 162 98 158 100 150 C102 158 112 162 120 148 C138 160 164 140 158 112 C178 100 174 66 150 60 C150 36 122 22 102 44 Z" fill="#FF9EB5"/><path d="M100 46 V150 M72 70 q14 4 12 20 M62 116 q18 0 18 -14 M128 70 q-14 4 -12 20 M138 116 q-18 0 -18 -14" fill="none" stroke-width="5"/>',
 "bulb": f'<path d="M70 126 C38 102 48 40 100 38 C152 40 162 102 130 126 V142 H70 Z" fill="{YEL}"/><rect x="74" y="142" width="52" height="28" rx="8" fill="{GRAY}"/><path d="M88 126 L84 96 L100 106 L116 96 L112 126" fill="none" stroke-width="5"/><path d="M100 8 v14 M28 36 l12 10 M172 36 l-12 10 M14 88 h16 M170 88 h16" stroke-width="7"/>',
 "clock": f'<circle cx="100" cy="102" r="74" fill="{WHITE}"/><circle cx="100" cy="102" r="60" fill="{SKY}"/><path d="M100 62 V102 L128 120" fill="none" stroke-width="9"/><circle cx="100" cy="102" r="6" fill="{RED}"/>',
 "calendar": f'<rect x="28" y="40" width="144" height="136" rx="14" fill="{WHITE}"/><path d="M28 78 V54 q0 -14 14 -14 H158 q14 0 14 14 V78 Z" fill="{RED}"/><path d="M64 26 v26 M136 26 v26" stroke-width="10"/>' + "".join(f'<rect x="{x}" y="{y}" width="20" height="18" rx="4" fill="{GRN if (x + y) % 3 else SKY}" stroke-width="4"/>' for x in (48, 78, 108, 138) for y in (92, 118, 144)),
 "moon": f'<path d="M132 26 C70 30 48 110 96 152 C120 172 152 168 170 146 C118 148 96 76 132 26 Z" fill="{YEL}"/><path d="M44 40 l5 11 l12 2 l-9 8 l2 12 l-10 -6 l-11 6 l2 -12 l-8 -8 l12 -2 Z M168 70 l4 9 l10 1 l-7 7 l2 10 l-9 -5 l-9 5 l2 -10 l-7 -7 l10 -1 Z" fill="{WHITE}" stroke-width="4"/>',
 "dumbbell": f'<path d="M60 100 H140" stroke-width="16"/><rect x="38" y="54" width="28" height="92" rx="10" fill="{BLUE}"/><rect x="134" y="54" width="28" height="92" rx="10" fill="{BLUE}"/><rect x="16" y="72" width="22" height="56" rx="8" fill="{NAVY}"/><rect x="162" y="72" width="22" height="56" rx="8" fill="{NAVY}"/>',
 "chart-up": f'<rect x="28" y="128" width="32" height="48" rx="5" fill="{SKY}"/><rect x="76" y="98" width="32" height="78" rx="5" fill="{BLUE}"/><rect x="124" y="64" width="32" height="112" rx="5" fill="{GRN}"/><path d="M14 178 H182" stroke-width="8"/><path d="M26 92 L76 58 L100 70 L160 20 M136 16 L164 16 L160 44" fill="none" stroke="{RED}" stroke-width="10"/>',
 "chart-down": f'<rect x="28" y="64" width="32" height="112" rx="5" fill="{BLUE}"/><rect x="76" y="98" width="32" height="78" rx="5" fill="{SKY}"/><rect x="124" y="136" width="32" height="40" rx="5" fill="{GRAY}"/><path d="M14 178 H182" stroke-width="8"/><path d="M40 28 L92 62 L112 54 L166 108 M166 78 L168 112 L136 110" fill="none" stroke="{RED}" stroke-width="10"/>',
 "money": f'<rect x="20" y="66" width="140" height="80" rx="10" fill="{GRN}"/><circle cx="90" cy="106" r="24" fill="{WHITE}"/><path d="M78 98 l6 20 l6 -16 l6 16 l6 -20 M74 108 h32" fill="none" stroke-width="4"/><circle cx="154" cy="146" r="30" fill="{YEL}"/><circle cx="154" cy="146" r="18" fill="none" stroke-width="4"/>',
 "protein": f'<path d="M52 72 H148 L140 172 q-2 10 -12 10 H72 q-10 0 -12 -10 Z" fill="{WHITE}"/><path d="M56 112 H144 L139 172 q-2 10 -12 10 H72 q-10 0 -12 -10 Z" fill="#E8A66B"/><rect x="44" y="44" width="112" height="30" rx="8" fill="{NAVY}"/><rect x="86" y="20" width="28" height="26" rx="6" fill="{RED}"/>',
 "food": f'<path d="M22 104 H178 C174 156 140 176 100 176 C60 176 26 156 22 104 Z" fill="{SKY}"/><path d="M34 102 C34 66 70 72 74 78 C84 48 124 54 126 76 C150 62 170 80 166 102 Z" fill="{GRN}"/><circle cx="104" cy="84" r="17" fill="{RED}"/><path d="M52 92 q12 -12 24 0" fill="none" stroke-width="5"/>',
 "water": f'<rect x="80" y="14" width="40" height="26" rx="7" fill="{BLUE}"/><path d="M72 42 H128 q16 14 16 36 V170 q0 14 -14 14 H70 q-14 0 -14 -14 V78 q0 -22 16 -36 Z" fill="{WHITE}"/><path d="M57 98 q22 -14 43 0 q22 14 43 0 V170 q0 14 -14 14 H70 q-13 0 -13 -14 Z" fill="{SKY}"/>',
 "warning": f'<path d="M100 22 L184 168 q4 10 -8 10 H24 q-12 0 -8 -10 Z" fill="{YEL}"/><path d="M100 74 V124" stroke-width="15"/><circle cx="100" cy="150" r="7" fill="{INK}"/>',
 "check": f'<circle cx="100" cy="100" r="76" fill="{GRN}"/><path d="M62 102 L90 130 L142 72" fill="none" stroke="{WHITE}" stroke-width="19"/>',
 "cross": f'<circle cx="100" cy="100" r="76" fill="{RED}"/><path d="M72 72 L128 128 M128 72 L72 128" stroke="{WHITE}" stroke-width="19"/>',
 "arrow": f'<path d="M20 82 H112 V48 L182 100 L112 152 V118 H20 Z" fill="{YEL}"/>',
 "question": f'<path d="M24 30 H176 q12 0 12 12 V132 q0 12 -12 12 H96 L58 180 V144 H24 q-12 0 -12 -12 V42 q0 -12 12 -12 Z" fill="{WHITE}"/><path d="M80 72 C80 44 124 46 122 74 C120 90 100 88 100 106" fill="none" stroke="{BLUE}" stroke-width="12"/><circle cx="100" cy="126" r="4" fill="{BLUE}" stroke="{BLUE}"/>',
 "house": f'<path d="M38 92 V176 H162 V92 Z" fill="{WHITE}"/><path d="M16 100 L100 28 L184 100 Z" fill="{RED}"/><rect x="82" y="122" width="36" height="54" rx="4" fill="{BLUE}"/>',
 "gym": f'<rect x="20" y="52" width="160" height="124" rx="8" fill="{SKY}"/><rect x="20" y="36" width="160" height="38" rx="8" fill="{NAVY}"/><path d="M76 55 h48" stroke="{WHITE}" stroke-width="7"/><path d="M76 45 v20 M124 45 v20" stroke="{WHITE}" stroke-width="10"/><path d="M78 176 V108 H122 V176 M100 108 V176" fill="{WHITE}"/><rect x="34" y="96" width="30" height="34" rx="4" fill="{YEL}"/><rect x="136" y="96" width="30" height="34" rx="4" fill="{YEL}"/>',
 "phone": f'<rect x="52" y="14" width="96" height="172" rx="18" fill="{NAVY}"/><rect x="62" y="34" width="76" height="126" rx="6" fill="{SKY}"/><circle cx="100" cy="173" r="5" fill="{WHITE}" stroke="none"/><path d="M88 72 V122 L124 97 Z" fill="{RED}"/>',
 "gear": "".join(f'<rect x="86" y="14" width="28" height="40" rx="7" fill="{GRAY}" transform="rotate({a} 100 100)"/>' for a in range(0, 360, 45)) + f'<circle cx="100" cy="100" r="58" fill="{GRAY}"/><circle cx="100" cy="100" r="24" fill="{WHITE}"/>',
 "search": f'<path d="M124 124 L176 176" stroke-width="24"/><path d="M130 130 L174 174" stroke="{YEL}" stroke-width="12"/><circle cx="84" cy="84" r="58" fill="{SKY}"/><path d="M52 76 q8 -24 32 -26" fill="none" stroke="{WHITE}" stroke-width="9"/>',
 "shoe": f'<path d="M22 72 C44 88 62 80 72 62 L132 108 C160 118 184 122 182 154 H20 Z" fill="{RED}"/><path d="M14 154 H186 q0 22 -16 22 H30 q-16 0 -16 -22 Z" fill="{WHITE}"/><path d="M90 78 l-12 14 M106 90 l-12 14 M122 102 l-12 14" stroke="{WHITE}" stroke-width="7"/>',
 "fire": f'<path d="M104 14 C112 54 160 74 156 128 C154 164 128 186 100 186 C70 186 44 164 44 130 C44 104 62 94 66 72 C80 80 84 92 84 100 C100 80 108 50 104 14 Z" fill="{RED}"/><path d="M102 98 C108 122 128 128 126 150 C124 168 112 176 100 176 C86 176 74 166 74 150 C74 134 98 126 102 98 Z" fill="{YEL}"/>',
 "scale": f'<rect x="24" y="52" width="152" height="124" rx="20" fill="{WHITE}"/><path d="M62 112 A38 38 0 0 1 138 112 Z" fill="{SKY}"/><path d="M100 110 L118 84" stroke="{RED}" stroke-width="8"/><path d="M52 146 h30 M118 146 h30" stroke="{GRAY}" stroke-width="10"/>',
 "book": f'<path d="M100 56 C76 36 44 34 18 42 V160 C44 152 76 154 100 172 C124 154 156 152 182 160 V42 C156 34 124 36 100 56 Z" fill="{WHITE}"/><path d="M100 56 V172 M38 70 q22 -4 42 6 M38 98 q22 -4 42 6 M120 76 q20 -10 42 -6 M120 104 q20 -10 42 -6" fill="none" stroke-width="5"/>',
 "battery-low": f'<rect x="18" y="58" width="148" height="86" rx="14" fill="{WHITE}"/><rect x="168" y="84" width="16" height="34" rx="5" fill="{GRAY}"/><rect x="32" y="72" width="28" height="58" rx="6" fill="{RED}"/>',
 "battery-full": f'<rect x="18" y="58" width="148" height="86" rx="14" fill="{WHITE}"/><rect x="168" y="84" width="16" height="34" rx="5" fill="{GRAY}"/>' + "".join(f'<rect x="{x}" y="72" width="28" height="58" rx="6" fill="{GRN}"/>' for x in (32, 70, 108)),
 "target": f'<circle cx="96" cy="106" r="76" fill="{RED}"/><circle cx="96" cy="106" r="50" fill="{WHITE}"/><circle cx="96" cy="106" r="24" fill="{RED}"/><path d="M96 106 L168 34 M150 28 l4 20 l22 4" fill="none" stroke-width="8"/>',
}

# API가 없을 때 쓰는 단어 → 그림 표 (위에 있을수록 먼저)
WORDS = [
 ("무릎", "knee"), ("발목", "ankle"), ("허리|척추|등이 ", "back"), ("스쿼트|쪼그", "person-squat"), ("스트레칭|유연", "person-stretch"),
 ("데드리프트|역도|바벨|클린|스내치|저크", "person-lift"), ("덤벨|웨이트|중량|무게", "dumbbell"), ("달리|러닝|뛰|유산소", "person-run"),
 ("근육|근력|근성장|힘", "muscle"), ("심장|심박|혈관|혈압", "heart"), ("뇌|집중|기억", "brain"), ("잠|수면|자야|휴식|쉬는", "person-sleep"),
 ("단백질|보충제|프로틴", "protein"), ("식단|음식|먹|채소|영양", "food"), ("물을|수분|물 ", "water"), ("체중|몸무게|다이어트|살을|살이", "scale"),
 ("지방|칼로리|태우|열량", "fire"), ("신발|운동화", "shoe"), ("헬스장|체육관|박스", "gym"), ("아프|아픈|통증|부상|다치|부담", "person-pain"),
 ("위험|주의|조심|안 됩니다|안 된다", "warning"), ("올라갑|늘어|증가|성장|향상|좋아집|매출", "chart-up"), ("줄어|감소|떨어|나빠", "chart-down"),
 ("돈|비용|가격|수익|원을|만원", "money"), ("매일|매주|일주일|개월|달 뒤|날짜|꾸준", "calendar"), ("시간|초씩|분씩|분간|초간", "clock"),
 ("피곤|지치|지쳐", "battery-low"), ("회복|충전", "battery-full"), ("목표|정확", "target"), ("방법|비결|팁|꿀팁|아이디어", "bulb"),
 ("왜|이유|궁금", "question"), ("연구|논문|공부|책", "book"), ("핸드폰|휴대폰|영상|앱|유튜브", "phone"), ("찾아|검색|확인", "search"),
 ("시스템|원리|기능|자동", "gear"), ("집에서|집 ", "house"), ("사람들|분들|함께|회원", "group"), ("성공|기뻐|축하", "person-happy"),
]


def defs():
    return "".join(f'<symbol id="{k}" viewBox="0 0 200 200" overflow="visible"><g stroke="{INK}" stroke-width="6" stroke-linecap="round" stroke-linejoin="round">{v}</g></symbol>' for k, v in P.items())
