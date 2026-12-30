"""분석(analyze)과 영상 출력(render)."""
import json, os, re, subprocess, sys, tarfile, urllib.request, shutil
import cv2
import numpy as np
import cuts as C, illust as I, painter as G, media as M, privacy as V

HERE = os.path.dirname(os.path.abspath(__file__))
B = "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/"
MODELS = [("sherpa-onnx-zipformer-korean-2024-06-24", B + "sherpa-onnx-zipformer-korean-2024-06-24.tar.bz2", "한국어 음성 인식", False),
          ("sherpa-onnx-whisper-turbo", B + "sherpa-onnx-whisper-turbo.tar.bz2", "정밀 받아쓰기", True),
          ("sface.onnx", "https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/face_recognition_sface/face_recognition_sface_2021dec.onnx", "얼굴 구분", False)]
AFPS = 5        # 분석할 때 초당 확인하는 화면 수


def ensure_models(root, precise, say):
    os.makedirs(root, exist_ok=True)
    for name, url, label, only_precise in MODELS:
        dst = os.path.join(root, name)
        if os.path.exists(dst) or (only_precise and not precise):
            continue
        tmp = dst + ".part"
        try:
            with urllib.request.urlopen(url, timeout=60) as r, open(tmp, "wb") as f:
                n, tot = 0, int(r.headers.get("Content-Length") or 0)
                while b := r.read(1 << 20):
                    f.write(b); n += len(b)
                    say(f"처음 한 번만: {label} 파일 내려받는 중 ({n >> 20}/{tot >> 20}MB)", n / tot if tot else 0)
                if tot and n != tot:
                    raise OSError("내려받기가 중간에 끊겼습니다")
        except OSError as e:
            raise RuntimeError(f"{label} 파일을 내려받지 못했습니다. 인터넷 연결을 확인하고 다시 시도해 주세요. ({e})")
        if name.endswith(".onnx"):
            os.replace(tmp, dst); continue
        say(f"{label} 파일 푸는 중", 1)
        ex = dst + ".tmp"
        shutil.rmtree(ex, ignore_errors=True)
        with tarfile.open(tmp, "r:bz2") as t:
            t.extractall(ex, filter="data")
        os.replace(os.path.join(ex, name), dst)
        shutil.rmtree(ex, ignore_errors=True); os.remove(tmp)


def watch(path, info, eyes, others, say):
    """화면을 훑어 움직임, 개인정보 글자, 얼굴을 찾는다."""
    w, h = M.fit(info["w"], info["h"], 1600)
    motion, prev, seen, hits = [], None, None, []
    txt, fac = V.Tracks(1.3), V.Tracks(.7)
    fs = min(1, 960 / max(w, h))
    for n, im in enumerate(M.frames(path, info, w, h, AFPS)):
        t = n / AFPS
        g = cv2.GaussianBlur(cv2.cvtColor(cv2.resize(im, (160, 160 * h // w)), cv2.COLOR_BGR2GRAY), (3, 3), 0).astype(np.int16)
        if prev is not None:
            motion.append((t, float(np.abs(g - prev).mean())))
        prev = g
        if n % 3 == 0:
            s = cv2.cvtColor(cv2.resize(im, (w // 3, h // 3), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY).astype(np.int16)
            # 직전 화면과 어느 곳도 달라지지 않았으면 글자 인식을 생략한다
            same = seen is not None and cv2.blur(np.abs(s - seen).astype(np.float32), (9, 9)).max() < 5
            if not same:
                hits = eyes.find_text(im); seen = s
            txt.add(t, [(b, (a, x)) for b, a, x in hits])
        if others:
            fac.add(t, eyes.faces(cv2.resize(im, None, fx=fs, fy=fs, interpolation=cv2.INTER_AREA) if fs < 1 else im))
        if n % 5 == 0:
            say(min(1, t / max(1, info["dur"])))
    out = []
    for k in txt.finish():
        kinds = [a for a, _ in k["info"]]
        out.append(V.item("text", max(set(kinds), key=kinds.count), k, 3 / AFPS + .05, text=max((x for _, x in k["info"]), key=len)))
    for i, trs in enumerate(V.people(fac.finish()), 1):
        for k in trs:
            if len(k["pts"]) < 2 and k["size"] < .06:       # 한 번만 스친 아주 작은 오검출
                continue
            out.append(V.item("face", f"다른 사람 {i}", k, 1 / AFPS + .05, text="", group=i))
    return motion, out


def analyze(job, folder, models, opt, say):
    src = job["src"]
    info = job["info"] = M.probe(src)
    ensure_models(models, opt["precise"], lambda m, f: say(m, f))
    say("소리 꺼내는 중", 0)
    M.extract_audio(src, os.path.join(folder, "a16.wav"), 16000, 1)
    M.extract_audio(src, os.path.join(folder, "a48.wav"), 48000, 2)
    a, sr = M.read_wav(os.path.join(folder, "a16.wav"))
    info["dur"] = max(info["dur"], .1) if info["dur"] else len(a) / sr
    say("말을 받아쓰는 중", 0)
    p = subprocess.Popen([sys.executable, os.path.join(HERE, "stt.py"), os.path.join(folder, "a16.wav"), os.path.join(folder, "stt.json"), models, "1" if opt["precise"] else "0"],
                         stdout=subprocess.PIPE, stderr=open(os.path.join(folder, "stt.log"), "w"), text=True, env={**os.environ, "PYTHONUTF8": "1"}, **M.NOWIN)
    for line in p.stdout:
        if line.startswith("P "): say("말을 받아쓰는 중", float(line[2:]))
    if p.wait():
        raise RuntimeError("받아쓰기 중 오류: " + open(os.path.join(folder, "stt.log"), encoding="utf-8", errors="replace").read()[-300:])
    stt = json.load(open(os.path.join(folder, "stt.json"), encoding="utf-8"))
    say("화면에서 개인정보 찾는 중", 0)
    eyes = V.Eyes(os.path.join(models, "sface.onnx"))
    motion, found = watch(src, info, eyes, opt["others"], lambda f: say("화면에서 개인정보 찾는 중", f))
    job["cuts"] = C.find(stt, a, sr, info["dur"], motion)
    # 화면에 보일 대본: 필러를 빼고 번호를 붙인다
    sents = []
    for s in stt["sents"]:
        t = re.sub(r"(?:(?<=\s)|^)(?:어+|음+|흠|으음)(?:[.…,~]+|(?=\s)|$)\s*", "", s["text"]).strip()
        if t: sents.append(dict(id=len(sents) + 1, text=t, start=round(s["start"], 2), end=round(s["end"], 2)))
    job["sents"] = sents
    job["privacy"] = found + (V.spoken(stt["sents"]))
    plan_scenes(job, opt, say, folder)


def plan_pictures(job, opt, say, folder, masked):
    """실사·세밀 일러스트. 실패하면 그림 없이 영상만 만든다."""
    look, wh = opt["look"], G.size(job["info"]["w"], job["info"]["h"])
    try:
        say("Claude가 그림이 필요한 장면을 고르는 중", 0)
        sc, usd, bad = G.plan(masked, look, opt["key"], opt["model"], lambda f: say("Claude가 그림이 필요한 장면을 고르는 중", f))
        sc = G.thin(sc, max(1, opt["imax"]))
        if not sc:
            job["note"] = "그림이 필요한 대목을 찾지 못했습니다."; set_scenes(job, []); return
        say(f"GPT가 그림 {len(sc)}장을 그리는 중", 0)
        ok, u2, bad2, miss = G.paint_all(sc, look, opt, wh, folder, lambda f: say(f"GPT가 그림 {len(sc)}장을 그리는 중", f))
        job["usage"] = dict(usd=round(usd + u2, 3))
        if miss: job["note"] = f"그림 {len(sc)}장 중 {miss}장을 그리지 못했습니다. {bad2[0] if bad2 else ''}"
        elif bad: job["note"] = f"{bad[0]} 그래서 일부 대목은 그림이 빠졌을 수 있습니다."
        set_scenes(job, ok)
    except RuntimeError as e:
        job["note"] = f"{e} 그래서 이번에는 설명 그림 없이 만들었습니다. 고친 뒤 '설명 그림 새로 만들기'를 눌러 주세요."
        set_scenes(job, [])


def redraw_one(job, opt, say, folder, n, text):
    s = next(s for s in job["scenes"] if s["id"] == n)
    say("그림을 다시 그리는 중", 0)
    name, usd = G.paint(text, s.get("look") or "detail", opt["okey"], opt["imodel"], opt["iquality"], G.size(job["info"]["w"], job["info"]["h"]), folder)
    s.update(img=name, prompt=text)
    job["usage"] = dict(usd=round(((job.get("usage") or {}).get("usd") or 0) + usd, 3)); job["dirty"] = True


def plan_scenes(job, opt, say, folder):
    cw, ch = I.canvas(job["info"]["w"], job["info"]["h"])
    masked = [dict(s, text=V.mask_text(s["text"])) for s in job["sents"]]
    for s, p in ((s, p) for s in masked for p in job["privacy"] if p["kind"] == "audio"):
        s["text"] = s["text"].replace(p["text"], "[개인정보]")
    job["note"], job["usage"] = "", None
    if opt.get("look") in G.LOOKS and opt.get("key") and opt.get("okey") and masked:
        return plan_pictures(job, opt, say, folder, masked)
    sc = None
    if opt.get("key") and masked:
        say("Claude가 설명 그림을 그리는 중", 0)
        try:
            sc, job["usage"], bad = I.claude_scenes(masked, cw, ch, opt["key"], opt["model"], lambda f: say("Claude가 설명 그림을 그리는 중", f))
            if bad: job["note"] = f"{bad[0]} 그래서 일부 대목은 그림이 빠졌을 수 있습니다."
            if not sc: job["note"] = "Claude가 설명 그림이 필요한 대목을 찾지 못해 기본 그림을 썼습니다."
        except Exception as e:
            job["note"] = f"{e} 그래서 이번에는 기본 그림을 썼습니다."
    set_scenes(job, sc or I.rule_scenes(masked, cw, ch))


def set_scenes(job, sc):
    dur = job["info"]["dur"]
    job["scenes"] = [dict(s, id=i, on=True, start=round(s["start"], 2), end=round(min(s["end"], dur), 2)) for i, s in enumerate(sc)]


def thumbs(job, folder):
    cw, ch = I.canvas(job["info"]["w"], job["info"]["h"])
    for f in os.listdir(folder):
        if f.startswith("scene_"): os.remove(os.path.join(folder, f))
    for s in job["scenes"]:
        if s.get("img"):
            im = G.read(os.path.join(folder, s["img"]))
            cv2.imencode(".jpg", cv2.resize(im, (480, 480 * im.shape[0] // im.shape[1]), interpolation=cv2.INTER_AREA))[1].tofile(os.path.join(folder, f"scene_{s['id']}.jpg"))
    drawn = [s for s in job["scenes"] if not s.get("img")]
    if drawn:
        with I.Painter() as p:
            for s in drawn:
                open(os.path.join(folder, f"scene_{s['id']}.jpg"), "wb").write(p.still(s["svg"], cw, ch, 480 if cw >= ch else 270, s["id"]))


def render(job, folder, out, opt, say):
    info, src = job["info"], job["src"]
    fps = info["fps"]
    w, h = M.fit(info["w"], info["h"], opt.get("long_side", 1920))
    total = round(info["dur"] * fps)
    segs = C.segments(job["cuts"], info["dur"], fps, total)
    if not segs:
        raise RuntimeError("남는 구간이 없습니다. 잘라낸 구간을 일부 되살려 주세요.")
    # ---- 소리 ----
    say("소리 정리하는 중", 0)
    a, sr = M.read_wav(os.path.join(folder, "a48.wav"))
    a = a.astype(np.float32)
    for p in job["privacy"]:
        if p["on"] and p["kind"] == "audio":
            i, j = int(p["start"] * sr), min(len(a), int(p["end"] * sr))
            a[i:j] = (np.sin(2 * np.pi * 900 * np.arange(max(0, j - i)) / sr) * 1800)[:, None]
    fade = int(.008 * sr)
    chunks, off_out = [], []
    n_out = 0
    for s, e in segs:
        i, j = round(s / fps * sr), round(e / fps * sr)
        want = round((n_out + e - s) / fps * sr) - round(n_out / fps * sr)
        c = np.zeros((want, a.shape[1]), np.float32)
        x = a[i:min(j, i + want)]; c[:len(x)] = x
        r = np.linspace(0, 1, min(fade, len(c)))[:, None]
        c[:len(r)] *= r; c[len(c) - len(r):] *= r[::-1]
        chunks.append(c.clip(-32768, 32767)); off_out.append(n_out); n_out += e - s
    M.write_wav(os.path.join(folder, "out.wav"), chunks, sr, a.shape[1])
    del a, chunks

    # ---- 그림 화면: 원본 시각 → 결과 프레임 ----
    def to_out(t):
        f = t * fps
        for (s, e), o in zip(segs, off_out):
            if f < s: return o
            if f <= e: return o + f - s
        return n_out
    cw, ch = I.canvas(info["w"], info["h"])
    plan, last = [], 0
    for s in sorted((s for s in job["scenes"] if s["on"]), key=lambda s: s["start"]):
        x = max(last, round(to_out(s["start"])))
        y = min(n_out, max(round(to_out(s["end"])), x + round(2 * fps)))
        if y - x >= 1.2 * fps:
            plan.append((x, y, s)); last = y
    masks = [p for p in job["privacy"] if p["on"] and p["kind"] != "audio"]
    tmp = out + ".part.mp4"
    enc = subprocess.Popen([M.ff(), "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}", "-r", f"{fps:.6f}", "-i", "-",
        "-i", os.path.join(folder, "out.wav"), "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
        "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", tmp], stdin=subprocess.PIPE, stderr=open(os.path.join(folder, "enc.log"), "w"), **M.NOWIN)
    try:
        with I.Painter() if any(not s.get("img") for *_, s in plan) else _Null() as painter:
            k = si = 0                    # 결과 프레임 번호, 현재 구간
            pi, pic = 0, None
            gen = M.frames(src, info, w, h, fps)
            im = None
            for f in range(segs[-1][1]):
                nx = next(gen, None)
                if nx is not None: im = nx
                if im is None: raise RuntimeError("영상을 읽지 못했습니다.")
                while f >= segs[si][1]: si += 1
                if f < segs[si][0]: continue
                while pi < len(plan) and k >= plan[pi][1]: pi += 1; pic = None
                if pi < len(plan) and k >= plan[pi][0]:
                    x, y, s = plan[pi]
                    if pic is None: pic = G.mover(os.path.join(folder, s["img"]), w, h, (y - x) / fps, s["id"]) if s.get("img") else cartoon(painter, s, cw, ch, w, h, (y - x) / fps)
                    fr = pic((k - x) / fps)
                else:
                    fr = im if nx is None else nx
                    t = f / fps
                    if masks and nx is None: fr = im.copy()
                    for m in masks:
                        b = V.box_at(m, t)
                        if b: V.mosaic(fr, b)
                enc.stdin.write(fr.tobytes()); k += 1
                if k % 30 == 0: say("영상 만드는 중", k / n_out)
            gen.close()
        enc.stdin.close()
        if enc.wait(): raise RuntimeError("영상 저장 오류: " + open(os.path.join(folder, "enc.log"), errors="replace").read()[-300:])
    except BrokenPipeError:
        enc.wait(); raise RuntimeError("영상 저장 오류: " + open(os.path.join(folder, "enc.log"), errors="replace").read()[-300:])
    finally:
        if enc.poll() is None: enc.kill()
    os.replace(tmp, out)
    job["result"] = dict(path=out, before=round(info["dur"], 1), after=round(n_out / fps, 1), scenes=len(plan))


def cartoon(painter, s, cw, ch, w, h, dur):
    pics, order = painter.frames(s["svg"], cw, ch, w, h, dur, s["id"])
    return lambda t: pics[order[min(len(order) - 1, int(t * I.FPS))]]


class _Null:
    def __enter__(self): return None
    def __exit__(self, *a): pass
