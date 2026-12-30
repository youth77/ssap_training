import winfix  # noqa
import json, os, re, shutil, socket, subprocess, sys, threading, time, traceback, uuid, webbrowser
import cv2
import numpy as np
from flask import Flask, abort, jsonify, request, send_file, Response
import engine as E, illust as I, painter as G, media as M, privacy as V

HERE = os.path.dirname(os.path.abspath(__file__))
HOME = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~/.local/share"), "AutoCut")
JOBS, MODELS, SET = os.path.join(HOME, "jobs"), os.path.join(HOME, "models"), os.path.join(HOME, "settings.json")
OUT = os.path.join(os.path.dirname(HERE), "결과")
os.makedirs(JOBS, exist_ok=True)
DEF = dict(key="", model="claude-sonnet-5-6", precise=True, others=True, long_side=1920,
           look="detail", okey="", imodel="gpt-image-2.6-sunburst", iquality="medium", imax=20)
app = Flask(__name__)
jobs, work, PORT = {}, threading.Lock(), 8765


def settings():
    try: return {**DEF, **json.load(open(SET, encoding="utf-8"))}
    except (OSError, ValueError): return dict(DEF)


def folder(i): return os.path.join(JOBS, i)


def save(j):
    p = os.path.join(folder(j["id"]), "project.json")
    json.dump(j, open(p + ".tmp", "w", encoding="utf-8"), ensure_ascii=False); os.replace(p + ".tmp", p)


def get(i):
    if not re.fullmatch(r"[0-9a-f]{12}", i): abort(404)
    if i not in jobs:
        try: jobs[i] = json.load(open(os.path.join(folder(i), "project.json"), encoding="utf-8"))
        except (OSError, ValueError): abort(404)
        if jobs[i]["state"] == "working":
            jobs[i].update(state="error", msg="작업 중에 프로그램이 닫혔습니다. 영상을 다시 올려 주세요.")
    return jobs[i]


@app.before_request
def guard():
    # 다른 웹사이트가 이 프로그램을 몰래 조작하지 못하게 막는다
    if request.host not in (f"127.0.0.1:{PORT}", f"localhost:{PORT}"): abort(403)
    if request.method not in ("GET", "HEAD") and request.headers.get("X-App") != "1": abort(403)


@app.errorhandler(400)
@app.errorhandler(409)
def bad(e): return jsonify(error=e.description), e.code


def outname(j):
    os.makedirs(OUT, exist_ok=True)
    b = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", os.path.splitext(j["name"])[0]).strip(" .")[:80] or "영상"
    n = 1
    while os.path.exists(p := os.path.join(OUT, f"{b}_편집본{n if n > 1 else ''}.mp4")): n += 1
    return p


def task(j, *steps):
    if j["state"] == "working": abort(409, "이미 작업 중입니다.")
    j.update(state="working", msg="차례를 기다리는 중", frac=0)

    def say(m, f=0): j.update(msg=m, frac=round(float(f), 3))

    def go():
        with work:
            try:
                opt = {**settings(), **j["opt"]}
                for s in steps: s(j, opt, say)
                j.update(state="done", msg="", frac=1)
            except Exception as e:
                traceback.print_exc()
                j.update(state="error", msg=str(e) or type(e).__name__)
            save(j)
    threading.Thread(target=go, daemon=True).start()


def s_analyze(j, o, say): E.analyze(j, folder(j["id"]), MODELS, o, say)
def s_thumbs(j, o, say): say("설명 그림 준비하는 중"); E.thumbs(j, folder(j["id"])); j["rev"] = time.time()
def s_plan(j, o, say): E.plan_scenes(j, o, say, folder(j["id"]))
def s_render(j, o, say): E.render(j, folder(j["id"]), outname(j), o, say); j["dirty"] = False


@app.get("/")
def home(): return send_file(os.path.join(HERE, "index.html"))


@app.get("/api/settings")
def gset():
    s = settings(); s["has_key"] = bool(s.pop("key")); s["has_okey"] = bool(s.pop("okey")); return jsonify(s)


@app.post("/api/settings")
def pset():
    s, d = settings(), request.get_json()
    for k in ("model", "precise", "others", "long_side", "look", "imodel", "iquality", "imax"):
        if k in d and isinstance(d[k], type(DEF[k])): s[k] = d[k]
    if d.get("key", "").strip():
        k = d["key"].strip()
        if not re.fullmatch(r"sk-ant-[\w-]{20,}", k): abort(400, "API 키 모양이 아닙니다. sk-ant- 로 시작하는 글자를 통째로 붙여 넣어 주세요.")
        try: I.call_claude(k, s["model"], "'확인'이라고만 답하세요.", 2000)
        except RuntimeError as e: abort(400, str(e))
        s["key"] = k
    if d.get("okey", "").strip():
        k = d["okey"].strip()
        if not re.fullmatch(r"sk-[\w-]{20,}", k) or k.startswith("sk-ant-"): abort(400, "OpenAI API 키 모양이 아닙니다. sk- 로 시작하는 글자를 통째로 붙여 넣어 주세요.")
        try: G.ask("/models/" + s["imodel"], k, timeout=30)
        except RuntimeError as e: abort(400, str(e))
        s["okey"] = k
    if d.get("clear_okey"): s["okey"] = ""
    if d.get("clear_key"): s["key"] = ""
    json.dump(s, open(SET, "w", encoding="utf-8")); return gset()


@app.put("/api/upload")
def upload():
    name = os.path.basename(request.args.get("name", "영상.mp4").replace("\\", "/"))
    ext = os.path.splitext(name)[1].lower()
    if ext not in (".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v", ".mts", ".ts", ".wmv"): abort(400, "영상 파일만 올릴 수 있습니다.")
    i = uuid.uuid4().hex[:12]; os.makedirs(folder(i))
    src, n, want = os.path.join(folder(i), "src" + ext), 0, request.content_length or 0
    try:
        if shutil.disk_usage(HOME).free < want * 2 + (2 << 30): raise OSError("디스크 공간이 부족합니다.")
        with open(src, "wb") as f:
            while b := request.stream.read(1 << 20): f.write(b); n += len(b)
        if not n or n != want: raise OSError("파일을 끝까지 받지 못했습니다. 다시 올려 주세요.")
    except OSError as e:
        shutil.rmtree(folder(i), ignore_errors=True); abort(400, str(e))
    s = settings()
    j = jobs[i] = dict(id=i, name=name, src=src, state="new", at=time.time(), opt={k: s[k] for k in ("precise", "others", "long_side", "look")})
    task(j, s_analyze, s_thumbs, s_render); save(j)
    return jsonify(id=i)


@app.get("/api/jobs")
def lst():
    r = []
    for i in os.listdir(JOBS):
        if os.path.exists(os.path.join(folder(i), "project.json")):
            j = get(i); r.append(dict(id=i, name=j["name"], at=j["at"], state=j["state"]))
    return jsonify(sorted(r, key=lambda x: -x["at"]))


@app.get("/api/job/<i>")
def job(i):
    j = get(i)
    if j["state"] == "working": return jsonify({k: j.get(k) for k in ("id", "name", "state", "msg", "frac")})
    d = {k: v for k, v in j.items() if k not in ("src", "opt")}; d["look"] = j["opt"].get("look", "cartoon")
    d["scenes"] = [{k: v for k, v in s.items() if k != "svg"} for s in j.get("scenes", [])]
    d["privacy"] = [{k: v for k, v in p.items() if k != "pts"} for p in j.get("privacy", [])]
    return jsonify(d)


@app.post("/api/job/<i>/toggle")
def toggle(i):
    j, d = get(i), request.get_json()
    if j["state"] == "working": abort(409, "작업이 끝난 뒤에 고칠 수 있습니다.")
    if d["list"] not in ("cuts", "scenes", "privacy"): abort(400, "잘못된 요청입니다.")
    for n in d["idx"]: j[d["list"]][int(n)]["on"] = bool(d["on"])
    j["dirty"] = True; save(j); return jsonify(ok=1)


@app.post("/api/job/<i>/mosaic")
def add(i):
    j, d = get(i), request.get_json()
    if j["state"] == "working": abort(409, "작업이 끝난 뒤에 고칠 수 있습니다.")
    b = [min(1, max(0, float(v))) for v in d["box"]]; s, e = float(d["start"]), float(d["end"])
    if b[2] - b[0] < .005 or b[3] - b[1] < .005 or e <= s: abort(400, "가릴 영역과 시간을 확인해 주세요.")
    j["privacy"].append(dict(kind="manual", what="직접 추가", start=round(s, 2), end=round(e, 2), pts=[[s, *b]], on=True, text=""))
    j["dirty"] = True; save(j); return jsonify(ok=1)


@app.post("/api/job/<i>/render")
def rend(i): j = get(i); task(j, s_render); return jsonify(ok=1)


@app.get("/api/job/<i>/prompt")
def prm(i):
    j = get(i); cw, ch = I.canvas(j["info"]["w"], j["info"]["h"])
    ms = [dict(s, text=V.mask_text(s["text"])) for s in j["sents"]]
    for s in ms:
        for p in j["privacy"]:
            if p["kind"] == "audio": s["text"] = s["text"].replace(p["text"], "[개인정보]")
    return Response(I.prompt(ms, cw, ch), mimetype="text/plain")


@app.post("/api/job/<i>/answer")
def ans(i):
    j = get(i); sc = I.parse_scenes(request.get_json().get("text", ""), j["sents"])
    if j["state"] == "working": abort(409, "작업이 끝난 뒤에 고칠 수 있습니다.")
    if not sc: abort(400, "답변에서 그림을 찾지 못했습니다. Claude의 답변 전체를 복사했는지 확인해 주세요.")
    E.set_scenes(j, sc); j["note"], j["usage"] = "", None
    task(j, s_thumbs, s_render); return jsonify(n=len(sc))


@app.post("/api/job/<i>/redraw")
def redraw(i):
    j = get(i); look = (request.get_json(silent=True) or {}).get("look")
    if j["state"] == "working": abort(409, "이미 작업 중입니다.")
    if look in ("photo", "detail", "cartoon"): j["opt"]["look"] = look
    task(j, s_plan, s_thumbs, s_render); return jsonify(ok=1)


@app.post("/api/job/<i>/scene/<int:n>/redraw")
def redraw1(i, n):
    j, t = get(i), " ".join(request.get_json().get("prompt", "").split())[:2000]
    if not t: abort(400, "그림 설명을 적어 주세요.")
    if not settings()["okey"]: abort(400, "설정에서 OpenAI API 키를 먼저 넣어 주세요.")
    if not any(s["id"] == n and s.get("img") for s in j["scenes"]): abort(404)
    task(j, lambda j, o, say: E.redraw_one(j, o, say, folder(i), n, t), s_thumbs); return jsonify(ok=1)


@app.get("/api/job/<i>/scene/<int:n>")
def scene(i, n):
    get(i); p = os.path.join(folder(i), f"scene_{n}.jpg")
    return send_file(p) if os.path.exists(p) else abort(404)


@app.get("/api/job/<i>/frame")
def frame(i):
    j = get(i); t = min(max(0, float(request.args.get("t", 0))), max(0, j["info"]["dur"] - .1))
    info = j["info"]; w, h = M.fit(info["w"], info["h"], 960)
    r = subprocess.run([M.ff(), "-hide_banner", "-loglevel", "error", "-nostdin", "-ss", f"{t:.3f}", "-i", j["src"], "-frames:v", "1", "-vf", M.vf({**info}, w, h, info["fps"]).split(",", 1)[1],
                        "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True, **M.NOWIN).stdout
    if len(r) < w * h * 3: abort(404)
    im = np.frombuffer(r[:w * h * 3], np.uint8).reshape(h, w, 3).copy()
    for m in j["privacy"]:
        if m["kind"] == "audio": continue
        b = V.box_at(m, t)
        if not b: continue
        if m["on"]: V.mosaic(im, b)
        else: cv2.rectangle(im, (int(b[0] * w), int(b[1] * h)), (int(b[2] * w), int(b[3] * h)), (94, 107, 255), 2)
    return Response(cv2.imencode(".jpg", im)[1].tobytes(), mimetype="image/jpeg")


@app.get("/api/job/<i>/video")
def video(i):
    r = get(i).get("result")
    return send_file(r["path"], conditional=True) if r and os.path.exists(r["path"]) else abort(404)


@app.post("/api/open")
def opn():
    os.makedirs(OUT, exist_ok=True)
    if os.name == "nt": os.startfile(OUT)
    return jsonify(ok=1)


def tidy():
    """프로그램 안에 복사해 둔 작업본은 최근 5개만 남긴다(원본과 결과 영상은 건드리지 않는다)."""
    ds = sorted((d for d in os.listdir(JOBS) if re.fullmatch(r"[0-9a-f]{12}", d)), key=lambda d: -os.path.getmtime(folder(d)))
    for d in ds[5:]: shutil.rmtree(folder(d), ignore_errors=True)


if __name__ == "__main__":
    url = f"http://127.0.0.1:{PORT}"
    with socket.socket() as s:
        if s.connect_ex(("127.0.0.1", PORT)) == 0:
            print("이미 실행 중입니다. 브라우저에서 엽니다."); webbrowser.open(url); sys.exit()
    tidy()
    print(f"\n  자동 컷 편집기가 켜졌습니다: {url}\n  쓰는 동안 이 창을 닫지 마세요. 끝내려면 이 창을 닫으면 됩니다.\n")
    if "--no-browser" not in sys.argv: threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    import logging; logging.getLogger("werkzeug").setLevel(logging.ERROR)
    app.run("127.0.0.1", PORT, threaded=True)
