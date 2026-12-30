"""무음과 필러를 찾아 잘라낼 구간을 정한다."""
import numpy as np

FILLER = {"어", "음", "으", "엄", "흠", "어어", "음음", "으음", "어음", "어어어"}
PRE, POST, POST_END = .10, .16, .34      # 말 앞, 말 뒤, 문장 끝에 남기는 여유(초)


def norm(w):
    return w.strip(" .,?!…~")


def rms_db(a, sr, s, e):
    x = a[int(max(0, s) * sr):int(e * sr)].astype(np.float32) / 32768
    return 20 * np.log10(np.sqrt((x ** 2).mean()) + 1e-6) if len(x) else -120


def find(stt, a, sr, dur, motion):
    """motion: [(시각, 움직임)] / 반환: [{start,end,kind,why,on}]  on=False 는 일부러 남긴 구간"""
    words, a = stt["words"], a[:, 0]
    if not words:
        return []
    fill, keep, held = [], [], []
    for i, w in enumerate(words):
        prev = words[i - 1]["e"] if i else 0
        nxt = words[i + 1]["s"] if i + 1 < len(words) else dur
        if norm(w["w"]) in FILLER:
            alone = nxt - w["s"] >= .3 or w["s"] - prev >= .15
            lo, hi = max(prev + .02, w["s"] - .12), min(nxt - .05, w["s"] + 1.6)
            # 말이 이어지는 음성 덩어리의 끝까지만 필러로 본다
            for s, e in stt["vad"]:
                if s - .1 <= w["s"] <= e:
                    hi = min(hi, e + .05)
            if hi - lo < .12:
                continue
            (fill if alone else held).append((lo, hi))
            if not alone:
                keep.append((w["s"], w["e"], False))
        else:
            keep.append((w["s"], w["e"], w["w"][-1] in ".?!"))
    # 글자로 인식되지 않았지만 말소리로 잡힌 구간은 지키되, 필러는 뺀다
    for s, e in stt["vad"]:
        parts = [(s, e)]
        for x, y in fill:
            parts = [q for p, r in parts for q in ((p, min(r, x)), (max(p, y), r)) if q[1] - q[0] > .12]
        keep += [(p, r, False) for p, r in parts]
    keep.sort()
    spans = []
    for s, e, end in keep:
        if spans and s <= spans[-1][1] + .02:
            if e >= spans[-1][1] - .15: spans[-1][2] = end or (spans[-1][2] and e <= spans[-1][1])
            spans[-1][1] = max(spans[-1][1], e)
        else:
            spans.append([s, e, end])
    speech = np.median([rms_db(a, sr, w["s"], w["e"]) for w in words])
    mv = np.array(motion) if len(motion) else np.zeros((1, 2))
    base = np.median(mv[:, 1]) + 1e-3
    out = []
    bounds = [[0, 0, False]] + spans + [[dur, dur, False]]
    for (_, e, end), (s, _, _) in zip(bounds, bounds[1:]):
        fs = [f for f in fill if f[0] < s and f[1] > e]
        lo = e + (0 if e == 0 else POST_END if end else POST)
        hi = s - (0 if s >= dur else PRE)
        if fs:
            if fs[0][0] - e < POST_END: lo = min(lo, max(e, fs[0][0]))
            if s - fs[-1][1] < PRE: hi = max(hi, min(s, fs[-1][1]))
        if hi - lo < (.12 if fs else .25):
            continue
        item = dict(start=round(float(lo), 3), end=round(float(hi), 3), kind="filler" if fs else "silence", why="", on=True)
        # 조용한 부분만 따로 재서, 소리가 있거나 동작을 보여 주는 구간은 남긴다
        quiet, t = [], lo
        for x, y in fs + [(hi, hi)]:
            if x - t > .3: quiet.append((t, x))
            t = max(t, y)
        loud = [q for q in quiet if rms_db(a, sr, *q) > speech - 14]
        sel = mv[(mv[:, 0] >= lo) & (mv[:, 0] <= hi), 1]
        if hi - lo > 1.5 and len(sel) and sel.mean() > max(base * 1.8, 2.5):
            item.update(on=False, why="말없이 동작을 보여 주는 구간")
        elif loud and hi - lo > .8:
            item.update(on=False, why="말은 없지만 소리가 나는 구간")
        if not item["on"] and fs:         # 이런 구간에서는 필러만 자른다
            for x, y in fs:
                out.append(dict(start=round(float(x), 3), end=round(float(y), 3), kind="filler", why="", on=True))
            item["kind"] = "silence"
            for x, y in quiet:
                out.append(dict(item, start=round(float(x), 3), end=round(float(y), 3)))
            continue
        out.append(item)
    out += [dict(start=round(x, 3), end=round(y, 3), kind="filler", why="앞뒤 말과 붙어 있어 자르면 어색한 곳", on=False) for x, y in held]
    return sorted(out, key=lambda c: c["start"])


def segments(cuts, dur, fps, total):
    """남길 구간을 프레임 번호로 돌려준다."""
    cur, out = 0, []
    for c in sorted((c for c in cuts if c["on"]), key=lambda c: c["start"]):
        s, e = round(c["start"] * fps), round(c["end"] * fps)
        if s > cur: out.append((cur, min(s, total)))
        cur = max(cur, e)
    if cur < total: out.append((cur, total))
    return [(a, b) for a, b in out if b - a >= 2]
