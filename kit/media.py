import json
import wave

from . import bounded, command, need, tool


@tool(
    "tone-generator frequency-sweep binaural-beats metronome noise-generator dtmf-generator",
    kind="generate",
    frequency="440",
    end_hz="880",
    beat_hz="5",
    bpm="120",
    digits="123",
    seconds="2",
)
def tone(k, t, p, o, d):
    import numpy as np

    rate = 44100
    seconds = bounded(o["seconds"], 1, 60)
    time = np.arange(rate * seconds) / rate
    hz = bounded(o["frequency"], 1, 20000)

    def sound(f):
        return np.sin(2 * np.pi * f * time)

    arr = sound(hz)
    if k == "frequency-sweep":
        arr = sound(hz + (bounded(o["end_hz"], 1, 20000) - hz) * time / (2 * seconds))
    elif k == "binaural-beats":
        arr = np.stack([arr, sound(hz + bounded(o["beat_hz"], 1, 100))], axis=1)
    elif k == "metronome":
        arr *= np.exp(-100 * (time % (60 / bounded(o["bpm"], 20, 400))))
    elif k == "noise-generator":
        arr = np.random.default_rng().uniform(-1, 1, len(time))
    elif k == "dtmf-generator":
        if not 0 < len(o["digits"]) <= 64:
            raise ValueError("Enter up to 64 digits")
        tones = []
        for digit in o["digits"]:
            row, col = divmod("123456789*0#".index(digit), 3)
            x = np.arange(rate // 5) / rate
            tones.append(
                np.sin(2 * np.pi * [697, 770, 852, 941][row] * x)
                + np.sin(2 * np.pi * [1209, 1336, 1477][col] * x)
            )
        arr = np.concatenate(tones)
    with wave.open(str(d / "signal.wav"), "wb") as wf:
        wf.setparams((arr.ndim, 2, rate, 0, "NONE", ""))
        wf.writeframes((arr * 4000).astype("<i2").tobytes())


def ff(*args):
    command(
        "ffmpeg",
        "-nostdin",
        "-loglevel",
        "error",
        "-threads",
        "2",
        "-filter_threads",
        "2",
        *args,
    )


@tool(
    "audio-inspector audio-waveform audio-spectrogram reverse-audio normalize-audio remove-silence stereo-to-mono audio-joiner",
    kind="audio",
)
@tool("audio-speed audio-tempo audio-pitch", kind="audio", factor="1.25")
@tool("audio-converter", kind="audio", format=("mp3", "wav", "flac", "ogg", "m4a"))
@tool("audio-fade", kind="audio", seconds="1")
@tool("audio-volume", kind="audio", gain_db="-3")
@tool("audio-trimmer", kind="audio", start="0", seconds="5")
def audio(k, t, p, o, d):
    src = need(p)
    if k.endswith("inspector"):
        return probe(src)
    args = ["-protocol_whitelist", "file", "-i", src]
    ext = o.get("format", "wav")
    if k == "audio-joiner":
        need(p, 2)
        args = ["-protocol_whitelist", "file", "-i", p[0]]
        for x in p[1:]:
            args += ["-protocol_whitelist", "file", "-i", x]
        args += [
            "-filter_complex",
            "".join(f"[{i}:a]" for i in range(len(p))) + f"concat=n={len(p)}:v=0:a=1",
        ]
    elif k in ("audio-waveform", "audio-spectrogram"):
        filt = (
            "showwavespic=s=1000x360"
            if k.endswith("waveform")
            else "showspectrumpic=s=1000x360"
        )
        ff(*args, "-lavfi", filt, "-frames:v", "1", d / "plot.png")
        return
    elif k == "audio-trimmer":
        args += ["-ss", str(float(o["start"])), "-t", str(float(o["seconds"]))]
    elif k == "stereo-to-mono":
        args += ["-ac", "1"]
    elif k != "audio-converter":
        r = float(o.get("factor", 1))
        if not 0.5 <= r <= 2:
            raise ValueError("Choose a factor between 0.5 and 2")
        speed = f"aresample=44100,asetrate={round(44100 * r)},aresample=44100"
        filt = {
            "audio-speed": speed,
            "audio-tempo": f"atempo={r}",
            "audio-pitch": speed + f",atempo={1 / r}",
            "audio-volume": f"volume={float(o.get('gain_db', 0))}dB",
            "reverse-audio": "areverse",
            "normalize-audio": "loudnorm",
            "remove-silence": "silenceremove=start_periods=1:start_threshold=-50dB:stop_periods=-1:stop_duration=0.25:stop_threshold=-50dB",
            "audio-fade": f"afade=t=in:d={float(o.get('seconds', 1))}",
        }[k]
        args += ["-af", filt]
    ff(*args, "-vn", d / ("audio." + ext))


def probe(f):
    return json.loads(
        command(
            "ffprobe",
            "-v",
            "error",
            "-protocol_whitelist",
            "file",
            "-show_format",
            "-show_streams",
            "-of",
            "json",
            f,
        )
    )


@tool(
    "video-inspector video-thumbnails video-to-gif gif-frames extract-audio video-compress mute-video gif-to-mp4",
    kind="video",
)
@tool("video-frames", kind="video", frames_per_second="1")
@tool("video-trim", kind="video", start="0", seconds="5")
@tool("video-crop", kind="video", width="100", height="100")
@tool("video-resize", kind="video", width="640")
@tool("video-rotate", kind="video", rotate=("clock", "cclock"))
@tool("video-speed", kind="video", factor="1.25")
@tool("video-converter", kind="video", format=("mp4", "webm", "mkv", "mov"))
def video(k, t, p, o, d):
    f = need(p)
    if k == "video-inspector":
        return probe(f)
    ext = o.get("format", "mp4")
    args = ["-protocol_whitelist", "file", "-i", f]
    if k in ("gif-frames", "video-frames", "video-thumbnails"):
        if k != "gif-frames":
            args += [
                "-vf",
                f"fps={bounded(o.get('frames_per_second', 2), 1, 60)}"
                + (",scale=240:-1" if k == "video-thumbnails" else ""),
            ]
        ff(*args, "-frames:v", "128", d / "frame-%03d.png")
        return
    if k == "video-to-gif":
        ext = "gif"
        args += ["-vf", "fps=12,scale=min(640\\,iw):-1"]
    if k == "extract-audio":
        ext = "wav"
        args += ["-vn"]
    if k == "video-trim":
        args += ["-ss", str(float(o["start"])), "-t", str(float(o["seconds"]))]
    if k == "video-crop":
        args += ["-vf", f"crop={bounded(o['width'])}:{bounded(o['height'])}"]
    if k == "video-resize":
        args += ["-vf", f"scale={bounded(o['width'])}:-2"]
    if k == "video-compress":
        args += ["-c:v", "libx264", "-crf", "28"]
    if k == "mute-video":
        args += ["-an", "-c:v", "copy"]
    if k == "video-rotate":
        args += ["-vf", "transpose=" + o["rotate"]]
    if k == "video-speed":
        r = float(o["factor"])
        if not 0.5 <= r <= 2:
            raise ValueError("Choose a factor from 0.5 to 2")
        args += ["-vf", f"setpts=PTS/{r}", "-af", f"atempo={r}"]
    ff(*args, d / ("video." + ext))


@tool(
    "screen-recorder webcam-recorder voice-recorder webcam-photo",
    kind="interactive",
    seconds="10",
)
def capture(k, t, p, o, d):
    seconds = str(bounded(o["seconds"], 1, 60))
    if k == "screen-recorder":
        import signal
        import subprocess

        with subprocess.Popen(
            ["wf-recorder", "-f", d / "screen.mp4"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
        ) as proc:
            try:
                proc.wait(int(seconds))
            except subprocess.TimeoutExpired:
                proc.send_signal(signal.SIGINT)
                proc.wait(10)
            if proc.returncode:
                raise ValueError("Screen recording failed")
    elif k == "voice-recorder":
        ff("-f", "pulse", "-i", "default", "-t", seconds, d / "recording.wav")
    elif k == "webcam-photo":
        ff("-f", "v4l2", "-i", "/dev/video0", "-frames:v", "1", d / "photo.png")
    else:
        ff("-f", "v4l2", "-i", "/dev/video0", "-t", seconds, d / "camera.mp4")
