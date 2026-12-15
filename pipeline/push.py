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
import urllib.request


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
    ap.add_argument('--no-pull', dest='pull', action='store_false',
                    help='do not sync the clone to origin/main before copying files')
    ap.add_argument('--cleanup', nargs='*', default=[],
                    help='directories to delete after a successful push (batch staging, sheets)')
    args = ap.parse_args()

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
    subprocess.run(['git', 'add', '-A'], cwd=args.repo, check=True)
    subprocess.run(['git', 'commit', '-m', msg], cwd=args.repo, check=True)
    print('committed')
    if args.push:
        subprocess.run(['git', 'push', 'origin', 'HEAD:main'], cwd=args.repo, check=True)
        print('pushed')
        if not args.no_cb:
            publish_manifest(args.cb_repo, args.cb_token_file, args.out, msg)
        for d in args.cleanup:
            shutil.rmtree(d, ignore_errors=True)
            print('cleaned', d)
    else:
        print('not pushed (--push not given)')


if __name__ == '__main__':
    main()
