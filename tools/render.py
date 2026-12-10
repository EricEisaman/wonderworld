"""Render the film in headless Chrome or Edge, one browser per worker, each chunk piped raw into its own ffmpeg.
    python render.py OUTDIR [--w 1920] [--spp 4] [--step 1] [--workers 2] [--chunk 120] [--start 0] [--end 3000] [--only 3,4] [--crf 12]
A chunk that already exists complete is skipped, so a stopped render resumes where it was."""
import sys, os, argparse, subprocess, time, json, traceback
from multiprocessing import Process

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import serve

ap = argparse.ArgumentParser()
ap.add_argument('out'); ap.add_argument('--w', type=int, default=1920); ap.add_argument('--spp', type=int, default=4)
ap.add_argument('--step', type=int, default=1); ap.add_argument('--workers', type=int, default=2); ap.add_argument('--chunk', type=int, default=120)
ap.add_argument('--start', type=int, default=0); ap.add_argument('--end', type=int, default=3000); ap.add_argument('--only', default='')
ap.add_argument('--crf', type=int, default=12)


def frames_in(path):
    if not os.path.exists(path):
        return 0
    r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-count_packets', '-show_entries', 'stream=nb_read_packets',
                        '-of', 'csv=p=0', path], capture_output=True, text=True)
    try:
        return int(r.stdout.strip().strip(','))
    except ValueError:
        return 0


def worker(a, wid, jobs):
    from playwright.sync_api import sync_playwright
    H = a.w * 9 // 16
    state = {'ff': None, 'n': 0}

    def sink(path, data):
        state['ff'].stdin.write(data)
        state['n'] += 1

    srv, url = serve.start(sink)
    with sync_playwright() as p:
        b, pg = serve.open_film(p, url, a.w, a.spp)
        for ci, frames in jobs:
            fn = os.path.join(a.out, 'chunk_%03d.mp4' % ci)
            fps = 60 // a.step
            for attempt in range(3):
                tmp = fn + '.part.mp4'
                cmd = ['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgba', '-s', '%dx%d' % (a.w, H),
                       '-framerate', str(fps), '-i', '-', '-vf', 'vflip,scale=in_range=full:out_color_matrix=bt709:out_range=tv,format=yuv420p',
                       '-c:v', 'libx264', '-preset', 'medium', '-crf', str(a.crf), '-g', str(fps), '-bf', '2',
                       '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-color_range', 'tv', tmp]
                state['ff'] = subprocess.Popen(cmd, stdin=subprocess.PIPE); state['n'] = 0
                t0 = time.time()
                try:
                    for k, f in enumerate(frames):
                        pg.evaluate("([f, u]) => film.send(f, u)", [f, url + 'frame/%d' % f])
                    state['ff'].stdin.close(); state['ff'].wait()
                    if state['n'] != len(frames) or state['ff'].returncode != 0:
                        raise RuntimeError('chunk %d: %d of %d frames' % (ci, state['n'], len(frames)))
                    os.replace(tmp, fn)
                    print('[w%d] chunk %3d  frames %4d-%4d  %5.2f s/frame' % (wid, ci, frames[0], frames[-1], (time.time() - t0) / len(frames)), flush=True)
                    break
                except Exception:
                    traceback.print_exc()
                    try:
                        state['ff'].stdin.close(); state['ff'].kill()
                    except Exception:
                        pass
                    try:
                        b.close()
                    except Exception:
                        pass
                    time.sleep(5)
                    b, pg = serve.open_film(p, url, a.w, a.spp)
        b.close()
    srv.shutdown()


if __name__ == '__main__':
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    allf = list(range(a.start, a.end, a.step))
    per = max(1, a.chunk // a.step)
    chunks = [(i, allf[k:k + per]) for i, k in enumerate(range(0, len(allf), per))]
    if a.only:
        keep = set(int(x) for x in a.only.split(','))
        chunks = [c for c in chunks if c[0] in keep]
    todo = [c for c in chunks if frames_in(os.path.join(a.out, 'chunk_%03d.mp4' % c[0])) != len(c[1])]
    print('%d frames in %d chunks, %d to render' % (len(allf), len(chunks), len(todo)), flush=True)
    t0 = time.time()
    # dealt out in turn so each worker gets a share of the cheap and the dear scenes
    procs = [Process(target=worker, args=(a, w, todo[w::a.workers])) for w in range(a.workers) if todo[w::a.workers]]
    for pr in procs:
        pr.start()
        time.sleep(3)
    for pr in procs:
        pr.join()
    left = [c[0] for c in chunks if frames_in(os.path.join(a.out, 'chunk_%03d.mp4' % c[0])) != len(c[1])]
    if left:
        raise SystemExit('missing chunks: %s' % left)
    if not a.only:
        lst = os.path.join(a.out, 'list.txt')
        with open(lst, 'w', encoding='utf-8') as f:
            for ci, _ in chunks:
                f.write("file 'chunk_%03d.mp4'\n" % ci)
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', os.path.join(a.out, 'video.mp4')], check=True)
    print('done in %.0f s' % (time.time() - t0), flush=True)
