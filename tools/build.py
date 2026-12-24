import hashlib, json, os, pathlib, re, shutil, subprocess, sys, urllib.request, zipfile

# Packs one game for the launcher: the original from its own site, our changes on top, credits inside.
game = os.environ['GAME']
assert re.fullmatch(r'[a-z0-9-]{2,40}', game), 'bad folder name'
here = pathlib.Path('games', game); g = json.loads((here / 'game.json').read_text())
# every game says whose work it is and under which licence it may be changed and shared
for k in ('title', 'version', 'license', 'credits'): assert g.get(k), 'game.json needs ' + k
assert re.fullmatch(r'[0-9A-Za-z.-]{1,20}', g['version']), 'bad version'
work, out = pathlib.Path('work'), pathlib.Path('out/files'); work.mkdir(); out.mkdir(parents=True)
src = g.get('source')
if src:
    assert src['url'].startswith('https://'), 'source must be https'
    h = hashlib.sha256()
    with urllib.request.urlopen(urllib.request.Request(src['url'], headers={'User-Agent': 'madar-games'})) as r, open('src.zip', 'wb') as f:
        while b := r.read(1 << 22): h.update(b); f.write(b)
    print('source', h.hexdigest())
    assert not src.get('sha256') or src['sha256'] == h.hexdigest(), 'source file changed'
    with zipfile.ZipFile('src.zip') as z:
        for i in z.infolist():
            p = pathlib.PurePosixPath(i.filename).parts[src.get('strip', 0):]
            if not p or i.is_dir(): continue
            assert '..' not in p, 'bad path'
            t = work.joinpath(*p); t.parent.mkdir(parents=True, exist_ok=True)
            with z.open(i) as a, open(t, 'wb') as b: shutil.copyfileobj(a, b, 1 << 20)
    os.remove('src.zip')
for x in g.get('remove', []):
    t = (work / x).resolve(); assert work.resolve() in t.parents
    shutil.rmtree(t) if t.is_dir() else t.unlink()
if (here / 'files').is_dir(): shutil.copytree(here / 'files', work, dirs_exist_ok=True)
if (here / 'build.py').is_file(): subprocess.run([sys.executable, str((here / 'build.py').resolve())], cwd=work, check=True)
(work / 'CREDITS-MADAR.txt').write_text(f"{g['title']} {g['version']}\n\n{g['credits']}\n\nLicence: {g['license']}\nChanges: https://github.com/{os.environ['GITHUB_REPOSITORY']}/tree/main/games/{game}\n")
subprocess.run(['zip', '-q', '-r', '-6', '../game.zip', '.'], cwd=work, check=True)
files = [p for p in work.rglob('*') if p.is_file()]; unpacked = sum(p.stat().st_size for p in files); size = os.path.getsize('game.zip')
tag, part, parts = f"{game}-{g['version']}", 1900 * 1024 * 1024, []
n = -(-size // part)
with open('game.zip', 'rb') as f:
    for i in range(n):
        name = f'{tag}.zip' + (f'.{i + 1:03d}' if n > 1 else ''); h = hashlib.sha256(); left = part; s = 0
        with open(out / name, 'wb') as w:
            while left and (b := f.read(min(1 << 22, left))): w.write(b); h.update(b); left -= len(b); s += len(b)
        parts.append({'url': f"https://github.com/{os.environ['GITHUB_REPOSITORY']}/releases/download/{tag}/{name}", 'size': s, 'sha256': h.hexdigest()})
(out / f'{tag}.json').write_text(json.dumps({'id': game, 'title': g['title'], 'version': g['version'], 'exe': g.get('exe'), 'installedSize': unpacked, 'download': {'parts': parts, 'strip': 0}}, indent=1))
pathlib.Path('out/tag').write_text(tag); pathlib.Path('out/title').write_text(f"{g['title']} {g['version']}"); pathlib.Path('out/notes').write_text(f"{g['credits']}\n\nLicence: {g['license']}")
print(tag, len(files), 'files', size, 'bytes', n, 'parts')
