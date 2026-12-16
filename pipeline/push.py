"""Push a vetted batch into the 8K Wallpapers Hub store.

Rebuilt 2026-12-15 (original push_gh.py lost in a workspace reset).

Two halves, each independently testable:
  1. manifest  - take the live manifest as the base, append the new entries, bump the
                 version once, stamp the date, set "new", and prove nothing else moved
                 (ads{}, links{}, trending, category order and labels).
  2. images    - copy fulls and thumbs into the git clone, commit, push.

Safety rules baked in:
  - a name that already exists in the manifest or on disk is a hard error (filenames are
    immutable and never reused)
  - ads{} and links{} are compared before and after and must be identical
  - dry run writes the candidate manifest to --out and touches nothing else

Usage:
  python3 push.py --index /downloads/d<DATE>/index.json --manifest manifest_backup.json \
      --repo /workspace/gh --out /tmp/manifest_new.json [--commit] [--push]
"""
import argparse
import copy
import datetime
import json
import os
import shutil
import subprocess
import sys
import base64
import time
import urllib.request
import urllib.error


def fail(msg):
    print('ERROR:', msg)
    sys.exit(1)


def cb_request(url, token, method='GET', payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header('Authorization', 'token ' + token)
    if data is not None:
        req.add_header('Content-Type', 'application/json')
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, json.loads(r.read().decode() or '{}')
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode() or '{}')


def check_credentials(args):
    """Rule: a missing credential is a report, never a workaround. Stop before writing."""
    missing = []
    if not os.path.exists(args.cb_token_file) or not open(args.cb_token_file).read().strip():
        missing.append(f'Codeberg token file ({args.cb_token_file})')
    cred = os.path.expanduser('~/.git-credentials')
    helper = subprocess.run(['git', 'config', '--get', 'credential.helper'],
                            cwd=args.repo, capture_output=True, text=True).stdout.strip()
    if 'store --file=' in helper:
        cred = helper.split('store --file=', 1)[1].strip()
    if not os.path.exists(cred) or 'github.com' not in open(cred).read():
        missing.append(f'GitHub credential ({cred})')
    if missing:
        fail('missing credential(s): ' + '; '.join(missing) +
             ' - stop, report to Main, do not mint a replacement automatically')


def remote_head(repo):
    out = subprocess.run(['git', 'ls-remote', 'origin', 'main'], cwd=repo,
                         capture_output=True, text=True, check=True).stdout
    return out.split()[0] if out.strip() else ''


def http_ok(url):
    req = urllib.request.Request(url, method='GET')
    req.add_header('Cache-Control', 'no-cache')
    req.add_header('User-Agent', '8k-wallpapers-pipeline')
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status == 200
    except Exception:
        return False


def wait_for_site(added, timeout_s=1200, interval=30):
    """Cloudflare Pages deploys after the push; the manifest must not advance first."""
    sample = added[:3] + added[-3:]
    urls = [(f'{cid}/{name}.jpg', f'https://wallpapers-cwn.pages.dev/{cid}/{name}.jpg')
            for cid, name, _, _ in sample]
    deadline = time.time() + timeout_s
    while True:
        missing = [u for _, u in urls if not http_ok(u)]
        if not missing:
            print(f'deployed site serves the new images ({len(urls)} sampled)')
            return
        if time.time() > deadline:
            fail(f'deployed site not serving {len(missing)} of {len(urls)} sampled images after '
                 f'{timeout_s}s: {missing[0]} - manifest NOT advanced')
        print(f'waiting for deploy: {len(missing)}/{len(urls)} sampled images not live yet')
        time.sleep(interval)


def publish_manifest(repo, token_file, path, message):
    """PUT the new manifest.json into the Codeberg repo (the live manifest URL)."""
    if not os.path.exists(token_file):
        fail(f'Codeberg token file missing: {token_file}')
    token = open(token_file).read().strip()
    if not token:
        fail('Codeberg token file is empty')
    api = f'https://codeberg.org/api/v1/repos/{repo}/contents/manifest.json'
    status, cur = cb_request(api + '?ref=main', token)
    if status not in (200, 404):
        fail(f'Codeberg read failed: {status} {cur}')
    sha = cur.get('sha') if status == 200 else None
    body = open(path, 'rb').read()
    payload = {'content': base64.b64encode(body).decode(),
               'message': message + ' (manifest)',
               'branch': 'main'}
    if sha:
        payload['sha'] = sha
    status, res = cb_request(api, token, 'PUT', payload)
    if status not in (200, 201):
        fail(f'Codeberg manifest publish failed: {status} {res}')
    commit = (res.get('commit') or {}).get('sha', '?')
    print('manifest published to codeberg:', commit[:12])


def ensure_clone(repo, url, cred_file):
    """Create the clone as a shallow, blobless, sparse checkout when it is missing.

    blob:none keeps the history's image blobs on the server, so the clone does not
    carry every wallpaper ever pushed.
    """
    if os.path.isdir(os.path.join(repo, '.git')):
        return
    print('clone missing, creating shallow blobless sparse clone at', repo)
    parent = os.path.dirname(os.path.abspath(repo))
    os.makedirs(parent, exist_ok=True)
    subprocess.run(['git', 'clone', '--depth', '1', '--filter=blob:none', '--sparse',
                    url, repo], check=True)
    subprocess.run(['git', 'config', 'credential.helper', 'store --file=' + cred_file],
                   cwd=repo, check=True)
    print('clone created')


def ensure_sparse(repo):
    """Keep the working tree to root files plus pipeline/ so the clone never holds every image."""
    subprocess.run(['git', 'sparse-checkout', 'set', '--cone', 'pipeline'],
                   cwd=repo, check=True)
    print('sparse checkout ensured (root files + pipeline/ only)')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--index', required=True)
    ap.add_argument('--manifest', required=True)
    ap.add_argument('--repo', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--commit', action='store_true')
    ap.add_argument('--push', action='store_true')
    ap.add_argument('--message', default=None)
    ap.add_argument('--cb-repo', default='8kwallpapershub/wallpapers',
                    help='Codeberg repo that serves manifest.json')
    ap.add_argument('--cb-token-file', default='/workspace/.cb_token_8k',
                    help='file holding the Codeberg token (write:repository)')
    ap.add_argument('--no-cb', action='store_true',
                    help='skip publishing manifest.json to Codeberg')
    ap.add_argument('--github-url', default='https://github.com/imade4565/wallpapers.git',
                    help='origin URL used when the clone has to be recreated')
    ap.add_argument('--cred-file', default='/workspace/.git-credentials',
                    help='git credential store file (GitHub)')
    ap.add_argument('--no-pull', dest='pull', action='store_false',
                    help='do not sync the clone to origin/main before copying files')
    ap.add_argument('--cleanup', nargs='*', default=[],
                    help='directories to delete after a successful push (batch staging, sheets)')
    args = ap.parse_args()

    ensure_clone(args.repo, args.github_url, args.cred_file)
    ensure_sparse(args.repo)

    idx = json.load(open(args.index))
    base = json.load(open(args.manifest))
    if not idx:
        fail('index.json is empty')

    cats = {c['id']: c for c in base['categories']}
    existing = {}
    for cid, c in cats.items():
        for w in c.get('walls', []):
            existing[(cid, str(w.get('name')))] = True

    added = []
    for e in idx:
        cid, name = e['cat'], f"w{e['w']}"
        if cid not in cats:
            fail(f'unknown category {cid}')
        if (cid, name) in existing:
            fail(f'{cid}/{name} already in the manifest')
        full = e['full']
        thumb = e['thumb']
        if not (os.path.exists(full) and os.path.exists(thumb)):
            fail(f'missing file for {cid}/{name}')
        for p in (f"{args.repo}/{cid}/{name}.jpg", f"{args.repo}/{cid}/thumbs/{name}.jpg"):
            if os.path.exists(p):
                fail(f'{p} already on disk')
        added.append((cid, name, full, thumb))
        existing[(cid, name)] = True

    new = copy.deepcopy(base)
    before_ads = json.dumps(base.get('ads'), sort_keys=True)
    before_links = json.dumps(base.get('links'), sort_keys=True)
    before_trending = json.dumps(base.get('trending'), sort_keys=True)
    before_counts = {c['id']: len(c.get('walls', [])) for c in base['categories']}

    for c in new['categories']:
        c.setdefault('walls', [])
    label = {c['id']: (c.get('label') or c.get('catLabel') or c['id'].title()) for c in new['categories']}
    for cid, name, _f, _t in added:
        c = cats and next(x for x in new['categories'] if x['id'] == cid)
        c['walls'].append({
            'name': name,
            'cat': cid,
            'catLabel': label[cid],
            'url': f"https://wallpapers-cwn.pages.dev/{cid}/{name}.jpg",
            'thumb': f"https://wallpapers-cwn.pages.dev/{cid}/thumbs/{name}.jpg",
        })

    new['version'] = int(base['version']) + 1
    new['updated'] = datetime.date.today().isoformat()
    new['new'] = [f"{cid}/{name}" for cid, name, _f, _t in added]

    # invariants
    if json.dumps(new.get('ads'), sort_keys=True) != before_ads:
        fail('ads{} changed')
    if json.dumps(new.get('links'), sort_keys=True) != before_links:
        fail('links{} changed')
    if json.dumps(new.get('trending'), sort_keys=True) != before_trending:
        fail('trending changed')
    for c in new['categories']:
        want = before_counts[c['id']] + sum(1 for a in added if a[0] == c['id'])
        if len(c['walls']) != want:
            fail(f'count mismatch in {c["id"]}: {len(c["walls"])} != {want}')
    old_keys = set(base) - {'version', 'updated', 'new', 'categories'}
    if old_keys != (set(new) - {'version', 'updated', 'new', 'categories'}):
        fail('top level keys changed')
    for c_old, c_new in zip(base['categories'], new['categories']):
        if {k: v for k, v in c_old.items() if k != 'walls'} != {k: v for k, v in c_new.items() if k != 'walls'}:
            fail(f'category metadata changed for {c_old["id"]}')

    json.dump(new, open(args.out, 'w'), indent=1, ensure_ascii=False)
    total = sum(len(c['walls']) for c in new['categories'])
    print(f"manifest ok: v{base['version']} -> v{new['version']}, +{len(added)} walls, total {total}")
    print('categories:', {c['id']: len(c['walls']) for c in new['categories']})

    if not args.commit:
        print('dry run: no files copied, nothing committed')
        return

    if args.push:
        check_credentials(args)

    if args.pull:
        subprocess.run(['git', 'fetch', '--depth', '1', 'origin', 'main'],
                       cwd=args.repo, check=True)
        subprocess.run(['git', 'reset', '--hard', 'FETCH_HEAD'], cwd=args.repo, check=True)
        print('synced clone to origin/main')

    for cid, name, full, thumb in added:
        os.makedirs(f'{args.repo}/{cid}/thumbs', exist_ok=True)
        shutil.copy(full, f'{args.repo}/{cid}/{name}.jpg')
        shutil.copy(thumb, f'{args.repo}/{cid}/thumbs/{name}.jpg')
    print('copied', len(added) * 2, 'files into', args.repo)

    msg = args.message or f'Batch: {len(added)} wallpapers across the twelve categories'
    subprocess.run(['git', 'add', '-A', '--sparse'], cwd=args.repo, check=True)
    subprocess.run(['git', 'commit', '-m', msg], cwd=args.repo, check=True)
    print('committed')
    if args.push:
        subprocess.run(['git', 'push', 'origin', 'HEAD:main'], cwd=args.repo, check=True)
        print('pushed')

        local_head = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=args.repo,
                                    capture_output=True, text=True, check=True).stdout.strip()
        if remote_head(args.repo) != local_head:
            fail('GitHub commit verification failed: origin/main does not match the local commit '
                 '- manifest NOT advanced')
        print('github commit verified:', local_head[:12])

        wait_for_site(added)

        if not args.no_cb:
            publish_manifest(args.cb_repo, args.cb_token_file, args.out, msg)
            status, live = cb_request(
                f'https://codeberg.org/api/v1/repos/{args.cb_repo}/contents/manifest.json?ref=main',
                open(args.cb_token_file).read().strip())
            if status != 200:
                fail(f'manifest read-back failed: {status}')
            live_bytes = base64.b64decode(live.get('content', '').replace('\n', ''))
            live_ver = json.loads(live_bytes.decode()).get('version')
            want = json.load(open(args.out)).get('version')
            if live_ver != want:
                fail(f'manifest read-back mismatch: live v{live_ver}, expected v{want}')
            print(f'manifest verified live at v{live_ver}')
        for d in args.cleanup:
            shutil.rmtree(d, ignore_errors=True)
            print('cleaned', d)
    else:
        print('not pushed (--push not given)')


if __name__ == '__main__':
    main()
