#!/usr/bin/env python3
"""Weekly: check kitchen prices, and if any verified price changed, put them on designease.org.

Steps (script-only, no AI):
 1. tools/refresh_kitchen_catalog.py (writes research/kitchen-2027/live-prices.json in the main checkout).
 2. Build app/data/kitchen-live-prices.data.js from it (tools/apply_live_prices.py) in a private worktree
    at the source commit the LIVE site was built from (read from the site repo's last commit message).
 3. If the overlay changed: commit it there, fast-forward `main` when safe, package with build/stage_public.sh,
    confirm the site wasn't republished meanwhile, commit site/index.html and push from her screen session.
 4. Verify https://designease.org serves the new file. Print one plain-English line for the chat.
Exits non-zero with a plain reason if anything fails; the live site is left untouched on failure.
"""
import hashlib, json, os, re, subprocess, sys, time, urllib.request
from pathlib import Path

os.environ['PATH'] = '/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:' + os.environ.get('PATH', '')
HOME = Path.home()
REPO = HOME / '.hermes/projects/live-oak-3d'
SITE = REPO / 'site'
WT = HOME / '.hermes/cache/designease-prices-wt'
PUSH_CMD = HOME / '.hermes/cache/designease-prices-push.command'
PUSH_LOG = HOME / '.hermes/cache/designease-prices-push.log'
LINKS = ['photos', 'source', 'training/houses', 'pipeline/cache', 'pipeline/inputs', 'build/node_modules']
QUIET = '--quiet-if-unchanged' in sys.argv


def run(cmd, cwd=None, check=True, **kw):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, **kw)
    if check and r.returncode:
        raise RuntimeError(f"{' '.join(map(str, cmd))[:120]} failed: {(r.stderr or r.stdout)[-400:]}")
    return r.stdout.strip()


def git(*a, cwd=REPO, check=True):
    return run(['git', *a], cwd=cwd, check=check)


def live_source():
    git('fetch', '-q', cwd=SITE)
    msg = git('log', '-1', '--format=%B', 'origin/main', cwd=SITE)
    m = re.search(r'from source (?:[\w-]+ )?([0-9a-f]{7,40})', msg)
    if not m:
        raise RuntimeError('could not tell which source commit the live site was built from')
    return git('rev-parse', 'origin/main', cwd=SITE), git('rev-parse', m.group(1))


def main():
    # 1. price check
    r = subprocess.run(['/opt/homebrew/bin/uv', 'run', '-q', str(REPO / 'tools/refresh_kitchen_catalog.py')], cwd=REPO,
                       capture_output=True, text=True, timeout=3300)
    check_line = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else ''
    if r.returncode:
        raise RuntimeError('price check failed: ' + (r.stderr or r.stdout)[-300:])
    site_head, src = live_source()
    # 2. private worktree at the live source
    if WT.exists():
        git('worktree', 'remove', '--force', str(WT), check=False)
    git('worktree', 'add', '-q', '--detach', str(WT), src)
    try:
        if git('cat-file', '-t', f'{src}:app/live-prices.js', check=False) != 'blob':
            raise RuntimeError('the live site predates weekly prices; nothing to update yet')
        for l in LINKS:
            (WT / l).parent.mkdir(parents=True, exist_ok=True)
            if not (WT / l).exists():
                (WT / l).symlink_to(REPO / l)
        live_json = REPO / 'research/kitchen-2027/live-prices.json'
        (WT / 'research/kitchen-2027').mkdir(parents=True, exist_ok=True)
        (WT / 'research/kitchen-2027/live-prices.json').write_bytes(live_json.read_bytes())
        out = run([sys.executable, 'tools/apply_live_prices.py'], cwd=WT)
        if out == 'unchanged':
            if not QUIET:
                print(f'DesignEase kitchen prices: {check_line} No verified price changed, so the site was left as is.')
            return 0
        n = json.loads(re.sub(r'^.*?export default ', '', (WT / 'app/data/kitchen-live-prices.data.js').read_text(), flags=re.S).rstrip(';\n'))
        git('add', 'app/data/kitchen-live-prices.data.js', cwd=WT)
        git('-c', 'user.name=Ace', '-c', 'user.email=ace@designease.org', 'commit', '-qm',
            f"Weekly kitchen prices: {len(n['prices'])} verified, {len(n['gone'])} pages gone", cwd=WT)
        new_src = git('rev-parse', 'HEAD', cwd=WT)
        # fast-forward main only if it still equals the live source and isn't checked out anywhere
        if git('rev-parse', 'main') == src and '[main]' not in git('worktree', 'list'):
            git('update-ref', 'refs/heads/main', new_src, src)
        # 3. package + publish
        run(['bash', 'build/stage_public.sh'], cwd=WT, timeout=900)
        page = WT / 'build/public-site/index.html'
        sha = hashlib.sha256(page.read_bytes()).hexdigest()
        git('fetch', '-q', cwd=SITE)
        if git('rev-parse', 'origin/main', cwd=SITE) != site_head:
            raise RuntimeError('someone published the site during the price update; will retry next week')
        if git('status', '--porcelain', cwd=SITE):
            raise RuntimeError('site folder has unsaved changes; left untouched')
        git('merge', '-q', '--ff-only', 'origin/main', cwd=SITE)
        (SITE / 'index.html').write_bytes(page.read_bytes())
        git('add', 'index.html', cwd=SITE)
        git('commit', '-qm', f"DesignEase: weekly kitchen prices\n\nPasswordless Live Oak-only package from source {new_src[:7]}.", cwd=SITE)
        PUSH_LOG.unlink(missing_ok=True)
        PUSH_CMD.write_text(f"#!/bin/bash\ncd '{SITE}' && git push origin main > '{PUSH_LOG}' 2>&1; echo \"exit $?\" >> '{PUSH_LOG}'\n")
        PUSH_CMD.chmod(0o755)
        run(['open', str(PUSH_CMD)])
        for _ in range(60):
            if PUSH_LOG.exists() and 'exit ' in PUSH_LOG.read_text():
                break
            time.sleep(5)
        log = PUSH_LOG.read_text() if PUSH_LOG.exists() else 'no push result'
        if 'exit 0' not in log:
            git('reset', '-q', '--hard', site_head, cwd=SITE)
            raise RuntimeError('could not upload to the site (is the Mac signed in?): ' + log[-200:])
        # 4. verify live
        for _ in range(40):
            try:
                body = urllib.request.urlopen('https://designease.org/', timeout=60).read()
                if hashlib.sha256(body).hexdigest() == sha:
                    print(f"DesignEase kitchen prices updated on designease.org: {len(n['prices'])} prices checked live"
                          f"{', ' + str(len(n['gone'])) + ' product pages gone (flagged in the app)' if n['gone'] else ''}.")
                    return 0
            except Exception:
                pass
            time.sleep(20)
        raise RuntimeError('uploaded, but designease.org has not shown the new version after 13 minutes')
    finally:
        git('worktree', 'remove', '--force', str(WT), check=False)


if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception as e:
        print(f'DesignEase weekly kitchen prices did not finish: {e}')
        sys.exit(1)
