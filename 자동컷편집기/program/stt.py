"""음성 인식 (별도 프로세스로 실행): python stt.py 소리.wav 결과.json 모델폴더 정밀여부"""
import winfix  # noqa
import difflib, glob, json, os, re, sys
import numpy as np
from media import read_wav


def log(f):
    print(f"P {f:.3f}", flush=True)


def main(wav, out, models, precise):
    import sherpa_onnx as so
    here = os.path.dirname(os.path.abspath(__file__))
    a, sr = read_wav(wav)
    a = a[:, 0].astype(np.float32) / 32768
    peak = np.percentile(np.abs(a), 99.9) or 1
    a = np.clip(a * min(8, .6 / max(peak, 1e-4)), -1, 1)
    th = max(1, min(8, (os.cpu_count() or 2) - 1))

    c = so.VadModelConfig()
    c.silero_vad.model = os.path.join(here, "assets", "silero_vad.onnx")
    c.silero_vad.threshold = .4; c.silero_vad.min_silence_duration = .25
    c.silero_vad.min_speech_duration = .1; c.silero_vad.max_speech_duration = 18
    c.sample_rate = sr
    vad = so.VoiceActivityDetector(c, buffer_size_in_seconds=60)
    segs, W = [], c.silero_vad.window_size

    def drain():
        while not vad.empty():
            s = vad.front; segs.append((s.start / sr, (s.start + len(s.samples)) / sr)); vad.pop()
    for i in range(0, len(a) - W + 1, W):
        vad.accept_waveform(a[i:i + W]); drain()
    vad.flush(); drain()

    # 가까운 말 덩어리를 묶어 인식 단위(최대 20초)로 만든다
    def group(limit):
        g = []
        for s, e in segs:
            if g and e - g[-1][0] <= limit and s - g[-1][1] < 3:
                g[-1][1] = e
            else:
                g.append([s, e])
        return g
    d = os.path.join(models, "sherpa-onnx-zipformer-korean-2024-06-24", "")
    zip_ = so.OfflineRecognizer.from_transducer(encoder=glob.glob(d + "encoder*int8.onnx")[0], decoder=d + "decoder-epoch-99-avg-1.onnx",
                                                joiner=glob.glob(d + "joiner*int8.onnx")[0], tokens=d + "tokens.txt", num_threads=th)

    def hear(r, s, e):
        i, j = max(0, int((s - .25) * sr)), min(len(a), int((e + .3) * sr))
        st = r.create_stream(); st.accept_waveform(sr, a[i:j]); r.decode_stream(st)
        return st.result, i / sr
    toks, gs = [], group(20)
    for k, (s, e) in enumerate(gs):
        r, off = hear(zip_, s, e)
        ts = [t + off for t in r.timestamps]
        for i, (t, x) in enumerate(zip(ts, r.tokens)):
            toks.append([x.replace("\u2581", " "), t, ts[i + 1] if i + 1 < len(ts) else e])
        log((k + 1) / len(gs) * (.2 if precise else 1))
    # 토큰 → 단어
    words = []
    for x, t, nxt in toks:
        body = x.strip()
        new = x.startswith(" ") or not words
        if new:
            words.append(dict(w=body, s=t, last=t, cap=nxt))
        else:
            words[-1]["w"] += body
        if body and not re.fullmatch(r"[.?!,]+", body):
            words[-1]["last"] = t; words[-1]["cap"] = nxt
    words = [w for w in words if w["w"].strip(".?!, ")]
    for i, w in enumerate(words):
        e = min(w["last"] + .32, max(w["cap"], w["last"] + .1))
        if i + 1 < len(words):
            e = min(e, words[i + 1]["s"])
        w["e"] = max(e, w["s"] + .08); del w["last"], w["cap"]

    sents = None
    if precise and segs:
        t = os.path.join(models, "sherpa-onnx-whisper-turbo", "")
        wh = so.OfflineRecognizer.from_whisper(encoder=t + "turbo-encoder.int8.onnx", decoder=t + "turbo-decoder.int8.onnx",
                                               tokens=t + "turbo-tokens.txt", language="ko", num_threads=th)
        sents, gs = [], group(26)
        for k, (s, e) in enumerate(gs):
            r, off = hear(wh, s, e)
            sents += align(r.text, [w for w in words if s - .3 <= w["s"] <= e + .3], s, e)
            log(.2 + .8 * (k + 1) / len(gs))
    if not sents:
        sents = plain(words)
    json.dump(dict(vad=segs, words=words, sents=sents), open(out, "w", encoding="utf-8"), ensure_ascii=False)


def plain(words):
    out, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        gap = words[i + 1]["s"] - w["e"] if i + 1 < len(words) else 9
        if w["w"][-1] in ".?!" or gap > 1.2 or cur[-1]["e"] - cur[0]["s"] > 14:
            t = " ".join(x["w"] for x in cur)
            out.append(dict(text=t, start=cur[0]["s"], end=w["e"], ct=times(cur, t))); cur = []
    return out


def times(ws, text):
    """글자마다 시각"""
    ct = []
    for w in ws:
        n = len(w["w"])
        ct += [round(w["s"] + (w["e"] - w["s"]) * i / n, 2) for i in range(n)] + [round(w["e"], 2)]
    return ct[:len(text)]


def align(text, ws, s, e):
    """정밀 인식 글자에 빠른 인식의 시각을 입힌다."""
    text = text.strip()
    if not ws or not text:
        return plain(ws)
    ref, rt = "", []
    for w in ws:
        n = len(w["w"])
        for i, c in enumerate(w["w"]):
            if c.isalnum():
                ref += c; rt.append(w["s"] + (w["e"] - w["s"]) * i / n)
    idx = [i for i, c in enumerate(text) if c.isalnum()]
    m = difflib.SequenceMatcher(None, ref, "".join(text[i] for i in idx), autojunk=False)
    xs, ys = [], []
    for b in m.get_matching_blocks():
        for k in range(b.size):
            xs.append(idx[b.b + k]); ys.append(rt[b.a + k])
    if len(xs) < .35 * len(idx):       # 두 결과가 너무 다르면 빠른 인식을 쓴다
        return plain(ws)
    if xs[0] > 0: xs.insert(0, 0); ys.insert(0, ws[0]["s"])
    if xs[-1] < len(text) - 1: xs.append(len(text) - 1); ys.append(max(ys[-1], ws[-1]["e"]))
    ct = np.interp(range(len(text)), xs, ys)
    out = []
    for p in re.finditer(r"[^.?!]*(?:[.?!](?=\S)[^.?!]*)*[.?!]*\s*", text):
        t = p[0].strip()
        if not t or not re.search(r"\w", t):
            continue
        i = p.start() + len(p[0]) - len(p[0].lstrip()); j = i + len(t)
        last = max([w["e"] for w in ws if w["s"] <= ct[j - 1] + .05] or [ct[j - 1] + .3])
        out.append(dict(text=t, start=float(ct[i]), end=float(max(last, ct[i] + .3)), ct=[round(float(x), 2) for x in ct[i:j]]))
    return out


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4] == "1")
