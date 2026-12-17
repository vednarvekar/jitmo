"""Speech-to-text speed test on a 10 s clip (CPU, Linux container). One engine per call, so peak RAM is per engine.
  python -I bench_stt.py --engine whisper:/models/ggml-tiny.en-q5_1.bin --wav /clip/jfk10.wav --runs 5 --out /out
  engines: whisper:<ggml file> | moonshine:tiny | moonshine:base | parakeet-int8 | vosk-small
Real-time factor (RTF) = processing seconds / audio seconds, model already loaded when the engine allows it
(whisper-cli reloads the model on every call, so its RTF is shown both with and without load time)."""
import argparse, json, os, re, resource, statistics, subprocess, sys, time, wave

ap = argparse.ArgumentParser()
ap.add_argument('--engine', required=True); ap.add_argument('--wav', required=True)
ap.add_argument('--runs', type=int, default=5); ap.add_argument('--out', default='/out')
ap.add_argument('--threads', type=int, default=2)
a = ap.parse_args()
REF = "and so my fellow americans ask not what your country can do for you ask what you can do for your country"
w = wave.open(a.wav); dur = w.getnframes() / w.getframerate(); w.close()

def wer(hyp):
    h = re.sub(r"[^a-z ]", "", hyp.lower().replace('-', ' ')).split(); r = REF.split()
    d = list(range(len(h) + 1))
    for i, rw in enumerate(r, 1):
        prev, d[0] = d[0], i
        for j, hw in enumerate(h, 1):
            cur = min(d[j] + 1, d[j - 1] + 1, prev + (rw != hw)); prev, d[j] = d[j], cur
    return round(d[len(h)] / len(r), 3)

res = dict(engine=a.engine, audio_s=round(dur, 2), threads=a.threads,
           note='Linux container CPU numbers (2 CPUs, 6 GB). Repeat on a real Windows laptop.')
runs = []; text = ''
kind, _, arg = a.engine.partition(':')
if kind == 'whisper':
    for i in range(a.runs):
        t0 = time.time()
        p = subprocess.run(['/opt/whisper.cpp/build/bin/whisper-cli', '-m', arg, '-f', a.wav, '-t', str(a.threads), '-nt', '-np'],
                           capture_output=True, text=True)
        wall = time.time() - t0
        m = re.search(r'load time =\s*([\d.]+) ms', p.stderr)
        load = float(m.group(1)) / 1000 if m else 0
        runs.append(dict(wall=wall, load=load, proc=wall - load)); text = p.stdout.strip()
    res['peak_rss_mb'] = round(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / 1024, 0)
else:
    import numpy as np, soundfile as sf
    audio, sr = sf.read(a.wav, dtype='float32')
    if kind == 'moonshine':
        import moonshine_onnx
        t0 = time.time(); moonshine_onnx.transcribe(a.wav, 'moonshine/' + arg); res['first_call_incl_load_s'] = round(time.time() - t0, 2)
        for i in range(a.runs):
            t0 = time.time(); text = moonshine_onnx.transcribe(a.wav, 'moonshine/' + arg)[0]; runs.append(dict(proc=time.time() - t0))
    elif kind == 'parakeet-int8':
        import onnx_asr
        t0 = time.time(); m = onnx_asr.load_model('nemo-parakeet-tdt-0.6b-v2', quantization='int8'); res['load_s'] = round(time.time() - t0, 2)
        m.recognize(a.wav)
        for i in range(a.runs):
            t0 = time.time(); text = m.recognize(a.wav); runs.append(dict(proc=time.time() - t0))
    elif kind == 'vosk-small':
        import vosk
        vosk.SetLogLevel(-1)
        t0 = time.time(); m = vosk.Model(model_name='vosk-model-small-en-us-0.15'); res['load_s'] = round(time.time() - t0, 2)
        for i in range(a.runs):
            t0 = time.time(); rec = vosk.KaldiRecognizer(m, sr)
            pcm = (audio * 32767).astype('int16').tobytes()
            for k in range(0, len(pcm), 8000): rec.AcceptWaveform(pcm[k:k + 8000])
            text = json.loads(rec.FinalResult())['text']; runs.append(dict(proc=time.time() - t0))
    res['peak_rss_mb'] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 0)
procs = [r['proc'] for r in runs]
res['proc_s'] = dict(median=round(statistics.median(procs), 3), worst=round(max(procs), 3), n=len(procs))
res['rtf'] = dict(median=round(statistics.median(procs) / dur, 3), worst=round(max(procs) / dur, 3))
if runs and 'wall' in runs[0]:
    res['load_s_median'] = round(statistics.median(r['load'] for r in runs), 3)
    res['rtf_incl_load'] = dict(median=round(statistics.median(r['wall'] for r in runs) / dur, 3), worst=round(max(r['wall'] for r in runs) / dur, 3))
res['text'] = text; res['wer_vs_reference'] = wer(text)
os.makedirs(a.out, exist_ok=True)
name = re.sub(r'[^A-Za-z0-9.]+', '_', a.engine.replace('/models/', ''))
json.dump(res, open(f'{a.out}/stt_{name}.json', 'w'), indent=1)
print(json.dumps({k: v for k, v in res.items() if k != 'note'}))
