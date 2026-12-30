"""개인정보(글자, 얼굴) 찾기와 모자이크."""
import json, os, re
import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
D = r"[\s\-.·)~]*"
PAT = [
 ("주민등록번호", re.compile(r"(?<!\d)\d{2}[01]\d[0-3]\d\s*-\s*[1-8*][\d*●]{0,6}")),
 ("전화번호", re.compile(r"(?<!\d)01[016789]" + D + r"\d{3,4}" + D + r"\d{4}(?!\d)")),
 ("전화번호", re.compile(r"(?<!\d)0(?:2|[3-6]\d|70|50\d)[\-.)]\s?\d{3,4}[\-.]\s?\d{4}(?!\d)")),
 ("이메일", re.compile(r"[\w.+-]{2,}\s?@\s?[\w-]{2,}[\w.-]*")),
 ("카드번호", re.compile(r"(?<!\d)\d{4}[\s-]\d{4}[\s-]\d{4}[\s-]\d{3,4}(?!\d)")),
 ("차량번호", re.compile(r"(?<!\d)\d{2,3}\s?[가나다라마거너더러머버서어저고노도로모보소오조구누두루무부수우주바사아자하허호배]\s?\d{4}(?!\d)")),
 ("주소", re.compile(r"[가-힣]{1,5}(?:시|도|구|군|읍|면)\s?[가-힣\d]{1,10}(?:로|길|동|리)\s?\d+|[가-힣\d]+(?:대로|로|길)\s?\d+(?:번길|길)?\s?\d*.*\d+\s?호|\d{1,4}\s?동\s?\d{2,4}\s?호")),
 ("생년월일", re.compile(r"생년월일.*\d{2}|\d{4}\s?년\s?\d{1,2}\s?월\s?\d{1,2}\s?일\s?생")),
 ("이름", re.compile(r"(?:회원명|이름|성명|성함|예금주|수취인|받는\s?분|보내는\s?분)\s*[:：]?\s*[가-힣]{2,4}")),
]
LABEL = re.compile(r"^(회원명|이름|성명|성함|예금주|수취인|받는\s?분|연락처|전화번호|휴대폰|핸드폰|주소|생년월일|계좌번호|이메일)\s*[:：]?$")
ACC = re.compile(r"(?<!\d)\d{2,6}-\d{2,6}-\d{2,8}(?:-\d{1,4})?(?!\d)")
BANK = re.compile(r"은행|뱅크|계좌|예금주|농협|신협|우체국|입금")


def pii(text):
    for name, p in PAT:
        if p.search(text):
            return name
    m = ACC.search(text)
    if m and (len(re.sub(r"\D", "", m[0])) >= 10):
        # 02-123-4567 같은 번호는 위에서 처리됨
        return "계좌번호"
    return None


def mask_text(t):
    for name, p in PAT + [("계좌번호", ACC)]:
        t = p.sub("[개인정보]", t)
    return t


KNUM = "공영일이삼사오육륙칠팔구"
SPOKEN = [re.compile(r"(?:\d[\s\-.,]*){9,}\d"), re.compile(rf"(?:[{KNUM}][\s\-.,에]*){{8,}}"),
          re.compile(rf"(?:[{KNUM}\d][\s\-.,에]*){{9,}}")]


def spoken(sents):
    """말로 나온 전화번호·주민번호·계좌번호 → 소리 가림 구간"""
    out = []
    for s in sents:
        for p in SPOKEN:
            m = p.search(s["text"])
            if m:
                i, j = m.start(), min(m.end(), len(s["ct"]) - 1)
                out.append(dict(kind="audio", what="말로 나온 번호", start=round(max(0, s["ct"][i] - .15), 2),
                                end=round(max(s["ct"][j], s["ct"][i] + .5) + .3, 2), text=m[0].strip(), on=True))
                break
    return out


class Eyes:
    def __init__(self, sface):
        import onnxruntime as ort
        from rapidocr import RapidOCR
        rd = lambda n: np.fromfile(n, np.uint8)
        self.det = cv2.FaceDetectorYN.create("onnx", rd(os.path.join(HERE, "assets", "yunet.onnx")), np.array([], np.uint8), (320, 320), .65, .3, 200)
        self.rec = cv2.FaceRecognizerSF.create("onnx", rd(sface), np.array([], np.uint8))
        import logging
        logging.getLogger("RapidOCR").setLevel(logging.ERROR)
        self.ocr = RapidOCR()
        self.ko = ort.InferenceSession(open(os.path.join(HERE, "assets", "ko_rec.onnx"), "rb").read(), providers=["CPUExecutionProvider"])
        self.chars = json.load(open(os.path.join(HERE, "assets", "ko_chars.json"), encoding="utf-8"))

    def faces(self, im):
        h, w = im.shape[:2]
        self.det.setInputSize((w, h))
        r = self.det.detect(im)[1]
        out = []
        for f in (r if r is not None else []):
            x, y, bw, bh = f[:4]
            if bw < 9:
                continue
            emb = None
            if bw >= 36:
                emb = self.rec.feature(self.rec.alignCrop(im, f))[0].copy()
                emb /= np.linalg.norm(emb) + 1e-6
            out.append((np.array([x / w, y / h, (x + bw) / w, (y + bh) / h]), emb))
        return out

    def korean(self, g):
        h, w = g.shape
        g = cv2.resize(g, (min(2400, max(32, int(w * 64 / h))), 64), interpolation=cv2.INTER_CUBIC).astype("float32") / 127.5 - 1
        y = self.ko.run(None, {"x": g[None, None]})[0][0]
        i = y.argmax(1)
        return "".join(self.chars[a] for k, a in enumerate(i) if a and (k == 0 or a != i[k - 1]))

    def texts(self, im):
        """[(상자, 한글 인식, 숫자·영문 인식)]"""
        r = self.ocr(im, use_det=True, use_rec=True, use_cls=False, text_score=0.0)
        if r is None or getattr(r, "boxes", None) is None:
            return []
        H, W = im.shape[:2]
        out = []
        for b, other in zip(r.boxes, getattr(r, "txts", None) or [""] * len(r.boxes)):
            b = np.array(b, np.float32)
            w = int(max(np.linalg.norm(b[0] - b[1]), np.linalg.norm(b[2] - b[3]))) + 8
            h = int(max(np.linalg.norm(b[0] - b[3]), np.linalg.norm(b[1] - b[2]))) + 4
            if h < 8 or w < 14 or h > w * 1.6:
                continue
            M = cv2.getPerspectiveTransform(b, np.array([[4, 2], [w - 4, 2], [w - 4, h - 2], [4, h - 2]], np.float32))
            crop = cv2.cvtColor(cv2.warpPerspective(im, M, (w, h), borderMode=cv2.BORDER_REPLICATE), cv2.COLOR_BGR2GRAY)
            x0, y0 = b.min(0); x1, y1 = b.max(0)
            out.append((np.array([x0 / W, y0 / H, x1 / W, y1 / H]), self.korean(crop), other))
        return out

    def find_text(self, im):
        ts, hit = self.texts(im), []
        for b, k, o in ts:
            what = pii(k) or pii(o)
            if what:
                hit.append((b, what, k if pii(k) else o)); continue
            if LABEL.match(k.strip()):        # '연락처' 같은 제목 칸의 오른쪽 값
                h = b[3] - b[1]
                right = [t for t in ts if t[0][0] > b[2] - h and abs((t[0][1] + t[0][3]) / 2 - (b[1] + b[3]) / 2) < h * .7]
                if right:
                    t = min(right, key=lambda t: t[0][0])
                    if not LABEL.match(t[1].strip()):
                        hit.append((t[0], k.strip(" :："), t[1]))
        return hit


def iou(a, b):
    w = min(a[2], b[2]) - max(a[0], b[0]); h = min(a[3], b[3]) - max(a[1], b[1])
    if w <= 0 or h <= 0:
        return 0
    i = w * h
    return i / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - i)


def near(a, b):
    ca, cb = (a[:2] + a[2:]) / 2, (b[:2] + b[2:]) / 2
    s = max(a[2] - a[0], a[3] - a[1], b[2] - b[0], b[3] - b[1])
    return np.abs(ca - cb).max() < s * .6


def differ(infos, e):
    """두 사람이 스쳐 지나갈 때 얼굴이 서로 바뀌어 이어지는 것을 막는다."""
    if not isinstance(e, np.ndarray):
        return False
    last = next((x for x in reversed(infos) if x is not None), None)
    return last is not None and float(np.dot(last, e)) < .2


class Tracks:
    def __init__(self, hold):
        self.live, self.done, self.hold = [], [], hold

    def add(self, t, items):
        """items: [(상자, 정보)]"""
        self.done += [k for k in self.live if t - k["pts"][-1][0] > self.hold]
        self.live = [k for k in self.live if t - k["pts"][-1][0] <= self.hold]
        used = set()
        pairs = sorted(((-iou(k["pts"][-1][1], b), i, j) for i, k in enumerate(self.live) for j, (b, _) in enumerate(items)
                        if (iou(k["pts"][-1][1], b) > .1 or near(k["pts"][-1][1], b)) and not differ(k["info"], items[j][1])))
        tk = set()
        for _, i, j in pairs:
            if i in tk or j in used:
                continue
            tk.add(i); used.add(j)
            self.live[i]["pts"].append((t, items[j][0])); self.live[i]["info"].append(items[j][1])
        for j, (b, info) in enumerate(items):
            if j not in used:
                self.live.append(dict(pts=[(t, b)], info=[info]))

    def finish(self):
        r = self.done + self.live
        self.live, self.done = [], []
        return sorted(r, key=lambda k: k["pts"][0][0])


def item(kind, what, tr, step, **kw):
    p = tr["pts"]
    return dict(kind=kind, what=what, start=round(max(0, p[0][0] - step), 2), end=round(p[-1][0] + step, 2),
                pts=[[round(t, 2), *[round(float(v), 4) for v in b]] for t, b in p], on=True, **kw)


def people(tracks):
    """얼굴 묶음마다 주인공인지 판단해서 '다른 사람' 묶음만 돌려준다."""
    if not tracks:
        return []
    groups = []
    size = lambda k: float(np.median([b[3] - b[1] for _, b in k["pts"]]))
    for k in tracks:
        k["size"] = size(k); k["w"] = k["size"] * len(k["pts"])
        es = [e for e in k["info"] if e is not None]
        k["emb"] = None
        if es:
            m = np.mean(es, 0); k["emb"] = m / (np.linalg.norm(m) + 1e-6)
    for k in sorted(tracks, key=lambda k: -k["w"]):
        g = None
        if k["emb"] is not None:
            sc = [(float(max(np.dot(k["emb"], x) for x in g["embs"])), i) for i, g in enumerate(groups) if g["embs"]]
            if sc and max(sc)[0] > .36: g = groups[max(sc)[1]]
        if g is None:
            g = dict(tr=[], embs=[], w=0); groups.append(g)
        g["tr"].append(k); g["w"] += k["w"]
        if k["emb"] is not None: g["embs"].append(k["emb"])
    main = max(groups, key=lambda g: g["w"])
    # 옆모습 등으로 끊긴 주인공 얼굴: 같은 자리에서 바로 이어지고 크기가 비슷하면 주인공으로 본다
    changed = True
    while changed:
        changed = False
        for g in groups:
            if g is main:
                continue
            for k in list(g["tr"]):
                clash = any(m["pts"][0][0] <= k["pts"][-1][0] and k["pts"][0][0] <= m["pts"][-1][0] for m in main["tr"])
                sim = max([float(np.dot(k["emb"], e)) for e in main["embs"]] or [0]) if k["emb"] is not None else .2
                joins = any((0 <= k["pts"][0][0] - m["pts"][-1][0] < 1.5 and near(k["pts"][0][1], m["pts"][-1][1])) or
                            (0 <= m["pts"][0][0] - k["pts"][-1][0] < 1.5 and near(k["pts"][-1][1], m["pts"][0][1])) for m in main["tr"])
                if not clash and joins and sim > .12 and .55 < k["size"] / max(1e-6, float(np.median([m["size"] for m in main["tr"]]))) < 1.8:
                    g["tr"].remove(k); main["tr"].append(k); changed = True
    return [g["tr"] for g in groups if g is not main and g["tr"]]


def box_at(it, t):
    """시각 t의 모자이크 상자(비율 좌표). 움직임이 빠르면 더 넓게 덮는다."""
    if not it["start"] <= t <= it["end"]:
        return None
    p = it["pts"]
    i = next((k for k, q in enumerate(p) if q[0] > t), len(p))
    if i == 0:
        b, v = np.array(p[0][1:]), 0
    elif i == len(p):
        b, v = np.array(p[-1][1:]), 0
    else:
        a, c = np.array(p[i - 1]), np.array(p[i])
        f = (t - a[0]) / max(1e-6, c[0] - a[0])
        b = a[1:] + (c[1:] - a[1:]) * f
        v = np.abs(c[1:] - a[1:]).max() * .25
    w, h = b[2] - b[0], b[3] - b[1]
    mx, my = (0, 0) if it["kind"] == "manual" else (w * .18, h * .22) if it["kind"] == "face" else (h * .4 if h < w else w * .1, h * .3)
    return b[0] - mx - v, b[1] - my - v, b[2] + mx + v, b[3] + my + v


def mosaic(im, box):
    H, W = im.shape[:2]
    x0, y0, x1, y1 = [int(round(v)) for v in (box[0] * W, box[1] * H, box[2] * W, box[3] * H)]
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
    if x1 - x0 < 2 or y1 - y0 < 2:
        return
    r = im[y0:y1, x0:x1]
    n = max(10, min(y1 - y0, x1 - x0) / 3)         # 짧은 변이 최대 3칸이 되도록 크게 뭉갠다
    s = cv2.resize(r, (max(1, round((x1 - x0) / n)), max(1, round((y1 - y0) / n))), interpolation=cv2.INTER_AREA)
    im[y0:y1, x0:x1] = cv2.resize(s, (x1 - x0, y1 - y0), interpolation=cv2.INTER_NEAREST)
