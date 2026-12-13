#!/usr/bin/env python3
"""Render a private editor design to a silent 720p/30 fps MP4. Requires Playwright and ffmpeg."""
import argparse
from base64 import b64decode
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import os
import subprocess
import threading

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


def render(page, output):
    chapters = page.evaluate('qaTourPlan()')
    if not chapters:
        raise ValueError('No usable interior route. Check the floor and room data.')
    output.parent.mkdir(parents=True, exist_ok=True)
    partial_video = output.with_suffix('.partial.mp4')
    lengths = [len(c['path']) - 1 for c in chapters]
    total = max(660, sum(lengths) * 8)
    cmd = ['ffmpeg','-loglevel','error','-y','-f','image2pipe','-framerate','30','-i','-',
           '-an','-c:v','libx264','-preset','veryfast','-pix_fmt','yuv420p','-movflags','+faststart',str(partial_video)]
    try:
        with subprocess.Popen(cmd, stdin=subprocess.PIPE) as encoder:
            pipe=encoder.stdin
            assert pipe is not None
            try:
                for chapter, length in zip(chapters,lengths):
                    frames = max(45, round(total * length / sum(lengths)))
                    print(f"Floor {chapter['level']+1}: {', '.join(chapter['names'])} ({frames} frames)", flush=True)
                    for start in range(0, frames, 24):
                        chunks = page.evaluate('qaTourFrames', dict(chapter=chapter,start=start,count=min(24,frames-start),total=frames))
                        for chunk in chunks:
                            pipe.write(b64decode(chunk, validate=True))
                pipe.close()
                if encoder.wait():
                    raise RuntimeError('MP4 encoding failed.')
            except BaseException:
                encoder.kill()
                raise
        partial_video.replace(output)
    finally:
        partial_video.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--app', type=Path, default=ROOT/'app', help='Static editor directory for the selected house')
    parser.add_argument('--generated', action='store_true', help='Use this editor directory’s pipeline JSON')
    parser.add_argument('--design', type=Path, help='Optional editor design JSON backup')
    parser.add_argument('--output', type=Path, default=ROOT/'build/tour/tour.mp4')
    args = parser.parse_args()
    with ThreadingHTTPServer(('127.0.0.1',0),partial(Handler,directory=args.app)) as srv, sync_playwright() as p:
        threading.Thread(target=srv.serve_forever,daemon=True).start()
        browser = p.chromium.launch(executable_path=os.getenv('QA_CHROMIUM'),args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        context = browser.new_context(viewport={'width':1280,'height':720})
        three = Path(os.getenv('QA_THREE', ROOT/'build/node_modules/three'))
        if three.is_dir():
            context.route('https://cdn.jsdelivr.net/npm/three@0.169.0/**', lambda r: r.fulfill(path=three/r.request.url.split('@0.169.0/',1)[1],content_type='text/javascript'))
        page = context.new_page()
        try:
            page.goto(f'http://127.0.0.1:{srv.server_port}/index.html?qa'+('&gen=1' if args.generated else ''))
            page.locator('[data-ready="true"]').wait_for()
            if args.generated and page.title() == 'Generated model unavailable':
                raise ValueError('Could not load the generated house.')
            if args.design:
                page.locator('#json-file').set_input_files(args.design)
                page.wait_for_function("/Design (loaded|not loaded)/.test(document.querySelector('#status').textContent)")
                if not page.locator('#status').inner_text().startswith('Design loaded'):
                    raise ValueError(page.locator('#status').inner_text())
            render(page,args.output)
            print(args.output)
        finally:
            browser.close()
            srv.shutdown()


if __name__ == '__main__':
    main()
