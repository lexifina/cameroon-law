"""Adds the international instruments the Preamble of the Constitution names to the cameroon-law repository as
reference texts, in French (an official language of the United Nations and of Cameroon), under international/
(append-only: one new commit per instrument on HEAD).

    python -X utf8 tools/constitution/reference.py --src DIR --which udhr|charter [--commit]

The Preamble (part of the Constitution, Art. 65) affirms the people's attachment to the fundamental freedoms in "la
Déclaration universelle des droits de l'homme, la Charte des Nations Unies, la Charte africaine des droits de
l'homme et des peuples". The African Charter is not added: the African Union's French text is an image scan.

udhr: the United Nations' French edition of the Declaration (PDF, `pdftotext`). The booklet's running heads ("NATIONS
UNIES", "| Déclaration Universelle des Droits de l'homme |", "Déclaration Universelle des Droits de l'Homme" where
it is not part of the proclamation), page numbers and the large article numbers are dropped; the Preamble runs from
"Considérant que la reconnaissance" to the proclamation (its display lines joined); then the 30 articles, each opened
by the word "Article", numbered in order.

charter: the United Nations' French page of the Charter (HTML): the Preamble, then each "Article N" (h3) with its
paragraphs and list items (numbered as the page numbers them: decimal lists "1.", lower-latin lists "a)",
nested lists included); the chapter
headings (h2) go to chapitres.md with the article they open. The editorial note printed before the Preamble (on
the amendments of 1963-1973) goes to note.md.

Checks: the article count (30; 111) and that the words written are every word of the source text, headings,
list numbers and furniture aside, in order. --commit: authored by the adopting body (UN General Assembly, 1948-12-10;
UN Conference on International Organization, San Francisco, 1945-06-26), dated 1970-01-01 noon UTC (before 1970;
the true date is in the trailers); committer Lexifina, dated now, never earlier than HEAD's. Kind: reference.
"""
import argparse
import datetime as dt
import hashlib
import html
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

SRC = {
    'udhr': {'url': 'https://www.un.org/fr/udhrbook/pdf/udhr_booklet_fr_web.pdf', 'file': 'udhr-fr.pdf',
             'folder': 'international/declaration-universelle-des-droits-de-l-homme',
             'title': "Déclaration universelle des droits de l'homme",
             'body': "l'Assemblée générale des Nations Unies, résolution 217 A (III)", 'date': '1948-12-10',
             'author': ('Assemblée générale des Nations Unies', 'resolution-217-a-iii-1948-12-10@un-org.invalid')},
    'charter': {'url': 'https://www.un.org/fr/about-us/un-charter/full-text', 'file': 'charter-fr.html',
                'folder': 'international/charte-des-nations-unies', 'title': 'Charte des Nations Unies',
                'body': 'la Conférence des Nations Unies sur l\'Organisation internationale, à San Francisco',
                'date': '1945-06-26', 'in_force': '1945-10-24',
                'author': ("Conférence des Nations Unies sur l'Organisation internationale",
                           'charter-1945-06-26@un-org.invalid')},
}
WORD = re.compile(r'\w+')
HEAD = "Déclaration Universelle des Droits de l’Homme"


def fetch(s: dict, src: Path) -> bytes:
    f = src / s['file']
    if not f.exists():
        src.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(s['url'], headers={'User-Agent': 'Mozilla/5.0'})
        f.write_bytes(urllib.request.urlopen(req, timeout=120).read())
    return f.read_bytes()


def udhr(raw: bytes, path: Path) -> tuple:
    text = subprocess.run(['pdftotext', '-enc', 'UTF-8', str(path), '-'], capture_output=True).stdout.decode('utf-8')
    text = text.replace('­', '').replace('\f', '\n')
    lines = [l.strip() for l in text[text.index('Considérant que la reconnaissance'):].split('\n')]
    kept = []
    for l in lines:
        if not l or re.match(r'^(NATIONS UNIES|\| Déclaration Universelle des Droits de l’homme \||\d{1,2})$', l):
            continue
        if l == HEAD and not (kept and kept[-1] == 'proclame la présente'):
            continue
        kept.append(l)
    parts = [[]]
    for l in kept:
        if l == 'Article':
            parts.append([])
        else:
            parts[-1].append(l)
    pre, arts = parts[0], parts[1:]
    i = pre.index('L’Assemblée générale')
    pre[i:i + 4] = [' '.join(pre[i:i + 4])]
    if len(arts) != 30 or not arts[0][0].startswith('Tous les êtres humains') \
            or not arts[29][0].startswith('Aucune disposition de la présente Déclaration'):
        sys.exit('udhr: not 30 articles as expected')
    files = {'preambule.md': '# Préambule\n' + '\n'.join(pre) + '\n'}
    for n, body in enumerate(arts, 1):
        files[f'art-{n:03d}.md'] = f'# Article {n}\n' + '\n'.join(body) + '\n'
    want = WORD.findall(' '.join(l for l in kept if l != 'Article'))
    return files, want, 30


def charter(raw: bytes, path: Path) -> tuple:
    page = raw.decode('utf-8')
    i = page.index('<h2 class="heading-underlined-blue">Préambule</h2>')
    note_start = page.rindex('<h2', 0, i - 1) if '<h2' in page[:i] else None
    j = page.index('</p>', page.index('FAIT à San Francisco', i)) + 4  # the Charter ends with its signing formula
    body = page[i:j]
    clean = lambda s: ' '.join(html.unescape(re.sub(r'<[^>]+>', ' ', s)).replace('\xa0', ' ').split())
    blocks = re.findall(r'<(h2|h3|p|li|ol|/ol)\b([^>]*)>(.*?)(?=<(?:h2|h3|p|li|ol|/ol)\b|$)', body, re.S)
    files, chapters, cur, pre, lists = {}, [], None, [], []  # lists: a stack of [kind, items so far]
    want_text = []
    for tag, attrs, inner in blocks:
        t = clean(inner)
        if tag == 'ol':
            lists.append(['a' if 'latin' in attrs or 'alpha' in attrs else '1', 0])
            continue
        if tag == '/ol':
            lists.pop()
            continue
        if not t:
            continue
        if tag == 'h2':
            if t != 'Préambule':
                chapters.append(t)
                want_text.append(t)
            continue
        if tag == 'h3' and re.match(r'^Article \d+$', t):
            cur = int(t.split()[1])
            files[f'art-{cur:03d}.md'] = [f'# {t}']
            if chapters and not chapters[-1].endswith(')'):
                chapters[-1] += f' (Article {cur})'
            continue
        want_text.append(t)
        if tag == 'li':
            lists[-1][1] += 1
            kind, count = lists[-1]
            t = (f'{chr(96 + count)}) ' if kind == 'a' else f'{count}. ') + t
        (files[f'art-{cur:03d}.md'] if cur else pre).append(t)
    out = {'preambule.md': '# Préambule\n' + '\n'.join(pre) + '\n'}
    out.update({k: '\n'.join(v) + '\n' for k, v in files.items()})
    out['chapitres.md'] = '# Chapitres\n' + '\n'.join(chapters) + '\n'
    if note_start is not None:
        out['note.md'] = '# Note\n' + clean(page[note_start:i]) + '\n'
    want = WORD.findall(clean(re.sub(r'<h2\b.*?</h2>|<h3\b[^>]*>\s*Article \d+\s*</h3>', ' ', body, flags=re.S)))
    got = [w for k in ['preambule.md'] + sorted(files) for l in out[k].split('\n')[1:]
           for w in WORD.findall(re.sub(r'^(?:\d+\.|[a-z]\)) ', '', l))]
    if got != want:
        k = next((i for i, (x, y) in enumerate(zip(got, want)) if x != y), min(len(got), len(want)))
        sys.exit(f'charter: the words written differ from the page at {k}: {got[k-3:k+3]} vs {want[k-3:k+3]}')
    print(f'{len(got)}/{len(want)} words match')
    return out, None, 111


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', required=True, type=Path)
    ap.add_argument('--which', required=True, choices=sorted(SRC))
    ap.add_argument('--commit', action='store_true')
    a = ap.parse_args()
    s = SRC[a.which]
    raw = fetch(s, a.src)
    sha = hashlib.sha256(raw).hexdigest()
    files, want, n = (udhr if a.which == 'udhr' else charter)(raw, a.src / s['file'])
    arts = [k for k in files if k.startswith('art-')]
    if len(arts) != n:
        sys.exit(f'{len(arts)} articles, not {n}')
    if want is not None:
        got = [w for k, t in files.items() for w in WORD.findall(t.split('\n', 1)[1])]
        if got != want:
            sys.exit('the words written differ from the source')
        print(f'{len(got)}/{len(want)} words match')
    files['README.md'] = (
        f'# {s["title"]}\n\n'
        f'Texte de référence, adopté par {s["body"]}, le {s["date"]}. Le Préambule de la Constitution, qui en fait '
        'partie intégrante (article 65), affirme l\'attachement du peuple camerounais aux libertés fondamentales '
        'qu\'il inscrit ([`constitution/`](../../constitution/)). Ce n\'est pas une loi camerounaise.\n\n'
        f'- Source : édition des Nations Unies en français, <{s["url"]}> (consultée le 2026-12-10) ; sha256 : `{sha}`.\n'
        f'- Un fichier par article ({n}) et le préambule.\n'
        f'- Reproduire : `python -X utf8 tools/constitution/reference.py --src DIR --which {a.which} --commit`.\n')
    d = Path(s['folder'])
    d.mkdir(parents=True, exist_ok=True)
    for name, t in files.items():
        (d / name).write_text(t, encoding='utf-8', newline='\n')
    print(f'{a.which}: {len(files)} files, {len(arts)} articles; sha256 {sha}')
    if a.commit:
        git = lambda *x, env=None: subprocess.run(['git', *x], check=True, capture_output=True,
                                                  env=env).stdout.decode('utf-8').strip()
        now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
        when = max(now, dt.datetime.fromisoformat(git('log', '-1', '--format=%cI')) + dt.timedelta(seconds=1))
        env = dict(os.environ, GIT_AUTHOR_NAME=s['author'][0], GIT_AUTHOR_EMAIL=s['author'][1],
                   GIT_AUTHOR_DATE='1970-01-01T12:00:00+00:00', GIT_COMMITTER_DATE=when.isoformat())
        git('add', '--sparse', str(d), 'tools/constitution/reference.py')
        msg = (f'{s["title"]}: reference text named by the Preamble of the Constitution\n\n'
               f'Adopted by {s["body"]} on {s["date"]}; the French text from the United Nations, one file per\n'
               f'article ({n}), under {s["folder"]}/. Dated 1970-01-01: adopted before 1970.\n\n'
               'tools/constitution/reference.py recreates this commit.\n\n'
               f'Kind: reference\nIn-force: {s.get("in_force", s["date"])}\nAdopted: {s["date"]}\nNamed-by: constitution (Préambule)\n'
               f'Source: {s["url"]}\nSource-sha256: {sha}\n')
        git('-c', 'user.name=Lexifina', '-c', 'user.email=cameroon-law@lexifina.com', 'commit', '-q', '-m', msg,
            env=env)
        print(git('log', '-1', '--format=%H'))


if __name__ == '__main__':
    main()
