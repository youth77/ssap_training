import os, re, subprocess, wave
import numpy as np

NOWIN = {"creationflags": 0x08000000} if os.name == "nt" else {}


def ff():
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def run(args):
    r = subprocess.run([ff(), "-hide_banner", "-loglevel", "error", "-nostdin", "-y", *args], capture_output=True, **NOWIN)
    if r.returncode:
        raise RuntimeError("영상 처리 오류: " + r.stderr.decode("utf-8", "replace")[-400:])


def probe(path):
    import av
    with av.open(path) as c:
        if not c.streams.video:
            raise RuntimeError("영상 화면이 없는 파일입니다.")
        if not c.streams.audio:
            raise RuntimeError("소리가 없는 영상입니다. 대본을 만들 수 없습니다.")
        v = c.streams.video[0]
        fps = float(v.average_rate or v.guessed_rate or 30)
        dur = float(c.duration or 0) / 1e6
        trc = int(getattr(v.codec_context, "color_trc", 0) or 0)
    # 회전 정보까지 적용된 실제 크기는 첫 장면을 뽑아서 확인한다
    r = subprocess.run([ff(), "-hide_banner", "-loglevel", "error", "-nostdin", "-i", path, "-map", "0:v:0", "-frames:v", "1", "-f", "image2pipe", "-c:v", "ppm", "-"], capture_output=True, **NOWIN)
    m = re.match(rb"P6\s+(\d+)\s+(\d+)", r.stdout)
    if not m:
        raise RuntimeError("영상을 읽지 못했습니다.")
    std = [23.976, 24, 25, 29.97, 30, 50, 59.94, 60]
    fps = min(std, key=lambda x: abs(x - fps)) if fps < 62 else 60
    fps = {23.976: 24000 / 1001, 29.97: 30000 / 1001, 59.94: 60000 / 1001}.get(fps, float(fps))
    return dict(w=int(m[1]), h=int(m[2]), fps=fps, dur=dur, hdr=trc in (16, 18))


def fit(w, h, long_side):
    s = min(1, long_side / max(w, h)) if long_side else 1
    return int(w * s) // 2 * 2, int(h * s) // 2 * 2


def vf(info, w, h, fps):
    f = [f"fps={fps:.6f}:start_time=0"]
    if info.get("hdr"):
        f.append("zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p")
    f.append(f"scale={w}:{h}:flags=bicubic")
    return ",".join(f)


def frames(path, info, w, h, fps):
    p = subprocess.Popen([ff(), "-hide_banner", "-loglevel", "error", "-nostdin", "-i", path, "-map", "0:v:0", "-vf", vf(info, w, h, fps),
                          "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=w * h * 3 * 2, **NOWIN)
    n = w * h * 3
    try:
        while True:
            b = p.stdout.read(n)
            if len(b) < n:
                break
            yield np.frombuffer(b, np.uint8).reshape(h, w, 3).copy()
    finally:
        p.stdout.close(); p.kill(); p.wait()


def extract_audio(path, out, sr, ch):
    run(["-i", path, "-map", "0:a:0", "-af", "aresample=async=1:first_pts=0", "-ar", str(sr), "-ac", str(ch), "-c:a", "pcm_s16le", out])


def read_wav(path):
    with wave.open(path) as w:
        a = np.frombuffer(w.readframes(w.getnframes()), np.int16).reshape(-1, w.getnchannels())
        return a, w.getframerate()


def write_wav(path, chunks, sr, ch):
    with wave.open(path, "wb") as w:
        w.setnchannels(ch); w.setsampwidth(2); w.setframerate(sr)
        for c in chunks:
            w.writeframes(c.astype("<i2").tobytes())
