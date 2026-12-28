"""Собрать meatmap.neurosouz.com из текущих версий публичных источников.

python3 build.py OUT [--live https://meatmap.neurosouz.com]

OUT     новая папка, в ней появится готовый сайт
--live  сравнить с опубликованным сайтом и сообщить, нужно ли публиковать

Состояние между запусками не хранится: каждый запуск собирает сайт заново.
"""
import argparse, hashlib, json, os, re, shutil, subprocess, sys, tempfile, time
import urllib.error, urllib.request
from pathlib import Path

import yaml

from landing import landing

HERE = Path(__file__).resolve().parent
GRAPH = '<script type="application/json" id="graph-data">'
COMMON = 'Исследования, эксперименты и практики сообщества. Изучай чужой опыт, проверяй решения и делись своими.'


class Stop(Exception):
    """Понятная причина остановки. Сайт при этом остаётся на прошлой версии."""


def need(ok, message):
    if not ok:
        raise Stop(message)


def warn(message):
    print(('::warning::' if os.environ.get('GITHUB_ACTIONS') else 'Внимание: ') + message)


def attempts(action, message, pause=5):
    for n in range(3):
        try:
            return action()
        except (OSError, subprocess.SubprocessError):
            if n == 2:
                raise Stop(message) from None
            time.sleep(pause)


# Источники

def git(folder, *args):
    # Только анонимное чтение: без сохранённых паролей и вопросов в терминале.
    return subprocess.run(['git', '-C', str(folder), '-c', 'credential.helper=', *args], check=True, timeout=120,
                          stdout=subprocess.PIPE, env={**os.environ, 'GIT_TERMINAL_PROMPT': '0'}).stdout


def fetch(repo, ref, folder):
    folder.mkdir(parents=True)
    git(folder, 'init', '-q', '--template=')
    attempts(lambda: git(folder, 'fetch', '-q', '--depth', '1', f'https://github.com/{repo}.git', ref),
             f'не удалось прочитать {repo}')
    return git(folder, 'rev-parse', 'FETCH_HEAD', 'FETCH_HEAD^{tree}').decode().split()


def snapshot(repo, folder):
    sha, tree = fetch(repo, 'main', folder)
    files, docs = {}, {}
    for line in git(folder, 'ls-tree', '-r', '-l', '-z', sha).decode().split('\0')[:-1]:
        meta, path = line.split('\t', 1)
        mode, kind, oid, size = meta.split()
        files[path] = [oid, 0 if size == '-' else int(size), mode]
        if kind == 'blob' and path.lower().endswith('.md'):
            docs[path] = git(folder, 'cat-file', 'blob', oid).decode()
    return dict(sha=sha, tree=tree, files=files, docs=docs)


# Страница карты

def render(config, shot, work):
    pin = json.loads((HERE / 'reader.json').read_text())
    reader = work / 'reader'
    sha, _ = fetch(pin['github'], pin['commit'], reader)
    need(sha == pin['commit'], 'получена другая версия читалки')
    git(reader, 'checkout', '-q', sha)
    (work / 'public.json').write_text(json.dumps(config, ensure_ascii=False))
    (work / 'snapshot.json').write_text(json.dumps(shot, ensure_ascii=False))
    run = subprocess.run([sys.executable, '-IB', str(reader / 'okf/build.py'), str(work / 'public.json'),
                          '--snapshot', str(work / 'snapshot.json'), '--map', str(reader / 'map.mjs'),
                          '-o', str(work / 'page')], capture_output=True, text=True, timeout=300)
    need(run.returncode == 0, 'Meat Map не принял источники. ' + run.stderr.strip()[-600:])
    return (work / 'page/index.html').read_text()


def swap(text, old, new):
    need(text.count(old) == 1, 'страница читалки изменилась, не найдено место: ' + old[:60])
    return text.replace(old, new)


def wrap(page):
    part = lambda name: (HERE / name).read_text()
    title = re.search(r'<title>[^<]*</title>', page.split('<style>', 1)[0])
    need(title, 'у страницы читалки нет заголовка')
    page = swap(page, "connect-src 'none'", 'connect-src https://neurosouz.goatcounter.com/count')
    page = page.replace(title[0], part('head.html'), 1)
    page = swap(page, '</head><body>', '<style>' + part('links.css') + '</style></head><body>')
    page = swap(page, GRAPH, '<script>' + part('site.js') + '</script>' + GRAPH)
    return swap(page, '</body></html>', part('stats.html') + '</body></html>')


def graph(page):
    return json.loads(page.split(GRAPH)[1].split('</script>')[0])['frames'][-1]


# Страницы прямых ссылок

def description(node, shot):
    for url in node['sources']:
        found = re.match(r'https://github\.com/([^/]+/[^/]+)/blob/[0-9a-f]{40}/(.+\.md)$', url)
        if found and found[2] in shot.get(found[1], {}).get('docs', {}):
            head = re.match(r'---\n(.*?)\n---\n', shot[found[1]]['docs'][found[2]], re.S)
            value = (yaml.safe_load(head[1]) or {}).get('description') if head else None
            return value if isinstance(value, str) and value.strip() else None


def cards(frame, shot, saved):
    """Ручной текст действует, пока не изменился исходный, для которого он написан."""
    def shown(key, field, current):
        entry = saved['article'].get(key, {}).get(field)
        return entry['shown'] if entry and entry['source'] == current else current
    nodes = {n['id']: n for n in frame['nodes']}
    paths = {p['id']: p['title'] for p in frame['paths']}
    rows = {}
    for key, node in nodes.items():
        text = shown(key, 'description', description(node, shot))
        if not text:
            warn(f'у «{node["title"]}» нет description, в превью будет общий текст')
        rows['article', key] = dict(kind='article', id=key, title=shown(key, 'title', node['title']),
                                    description=text or COMMON)
    for old, new in saved['moved'].items():
        need(new in nodes, f'cards.json: {old} переехал в {new}, но такой статьи нет')
        if old not in nodes:
            rows['article', old] = rows['article', new]
    for key, text in saved['branch'].items():
        new = key if key in nodes else saved['moved'].get(key)
        need(new, f'ветка {key} исчезла с карты, укажи замену в cards.json → moved')
        rows['branch', key] = dict(kind='branch', id=new, title='Ветка · ' + nodes[new]['title'], description=text)
    for key, text in saved['path'].items():
        need(key in paths, f'маршрут {key} исчез из public.json, но на него есть прямая ссылка')
        rows['path', key] = dict(kind='path', id=key, title='Маршрут · ' + paths[key], description=text)
    return rows


# Опубликованный сайт

def published(base, name):
    request = urllib.request.Request(f'{base.rstrip("/")}/{name}?t={time.time_ns()}', headers={'Cache-Control': 'no-cache'})
    def read():
        try:
            with urllib.request.urlopen(request, timeout=30) as answer:
                return answer.read()
        except urllib.error.HTTPError as error:
            if error.code == 404:
                return None
            raise
    return attempts(read, 'не удалось прочитать опубликованный сайт')


def lost(page, rows):
    """Статьи, которые сейчас открываются по прямой ссылке, а после выпуска перестали бы."""
    try:
        return sorted(n['id'] for n in graph(page.decode())['nodes'] if ('article', n['id']) not in rows)
    except (IndexError, KeyError, ValueError, AttributeError):
        warn('на опубликованном сайте нет карты, сравнить статьи не с чем')
        return []


def build(out, live=None):
    need(not out.exists(), 'папка для сайта уже есть')
    config, saved = (json.loads((HERE / n).read_text()) for n in ('public.json', 'cards.json'))
    with tempfile.TemporaryDirectory() as temp:
        work, shot = Path(temp), {}
        for row in config['sources']:
            one = shot[row['github']] = snapshot(row['github'], work / 'sources' / row['name'])
            row.update(commit=one['sha'], tree=one['tree'])
        page = wrap(render(config, shot, work))
        frame = graph(page)
        rows = cards(frame, shot, saved)
        if live:
            gone = lost(published(live, 'index.html'), rows)
            need(not gone, 'статьи исчезли с карты: ' + ', '.join(gone) + '. Укажи, куда они переехали, в cards.json → moved')
        site = {'index.html': page.encode()}
        site.update({f'{kind}/{key}/index.html': landing(row) for (kind, key), row in rows.items()})
        site.update({p.name: p.read_bytes() for p in sorted((HERE / 'static').iterdir())})
        listing = ''.join(f'{hashlib.sha256(site[k]).hexdigest()}  {k}\n' for k in sorted(site))
        revisions = dict(schema='neurosouz-site/1', html_sha256=hashlib.sha256(site['index.html']).hexdigest(),
                         site_sha256=hashlib.sha256(listing.encode()).hexdigest(),
                         sources={k: dict(sha=v['sha'], tree=v['tree']) for k, v in shot.items()})
        site['revisions.json'] = (json.dumps(revisions, sort_keys=True, ensure_ascii=False, indent=2) + '\n').encode()
        publish = not live or published(live, 'revisions.json') != site['revisions.json']
        ready = work / 'site'
        for name, body in site.items():
            path = ready / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(body)
        shutil.copytree(ready, out)
    return publish, f'{len(frame["nodes"])} карточек, {len(rows)} прямых ссылок, ' + \
        ('есть изменения' if publish else 'сайт уже свежий')


def output(**values):
    if os.environ.get('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'], 'a') as file:
            file.writelines(f'{k}={" ".join(str(v).split())}\n' for k, v in values.items())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('out', type=Path)
    parser.add_argument('--live')
    args = parser.parse_args()
    try:
        publish, summary = build(args.out.resolve(), args.live)
    except Stop as error:
        output(error=error)
        sys.exit(f'Сборка остановлена: {error}')
    output(publish=str(publish).lower())
    print(summary)
