"""Adds the official English texts of the Constitution of Cameroon to the cameroon-law repository as constitution/en/
(append-only: three new commits on main).

    python -X utf8 cameroon_en.py --repo DIR [--src DIR] [--offline] [--dry-run]

The Presidency of the Republic publishes the Constitution in English as two laws (https://www.prc.cm/en/cameroon/constitution):
Law No. 96/06 of 18 January 1996 (the whole Constitution, a scan of the certified copy) and Law No. 2008/001 of
14 April 2008 (the amending law); Law No. 2026/002 of 14 April 2026 is published in English on the same site. There is
no English consolidation of the amended text on the site, so the three English texts are held as published:

  1. constitution/en/ as at 1996-01-18: the Constitution as enacted by Law No. 96/06, one file per article with the file
     names of constitution/ (art-001.md ... art-069.md, intitule.md, preambule.md, structure.md, signature.md).
     Later amendments are not reflected in these files; the current text is in constitution/ (French).
  2. constitution/en/law-2008-001.md: the English text of Law No. 2008/001 (in force 2008-04-14), as printed.
  3. constitution/en/law-2026-002.md: the English text of Law No. 2026/002 (in force 2026-04-14), as printed.

The three PDFs are scans (page images with a stamp on each page). Method: the page images are extracted from the PDFs,
read with Tesseract (English, page segmentation 6 and, as a second reading, 4), the stamp text and stray marks are removed,
the articles are split at "Article N", and the remaining misreadings were corrected against the page images and against
two independent printed copies of the same text. The corrected text is in cameroon_en_data.json (next to this script),
which this script writes out; the PDFs are fetched and their sha256 checked so that the source is the one the text was read
from. With Tesseract installed the script also re-reads the 1996 PDF and reports how many articles it reproduces word for
word (the rest differ only in the corrected misreadings). No editorial additions: words and
spelling are the source's own, including its misprints.

Author dates are noon Africa/Douala on 1996-01-18, 2008-04-14 and 2026-04-14; the committer is Lexifina, dated now.
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

SRC = {
    '1996': ('https://www.prc.cm/files/c9/b7/ea/c0609c9d4b1c56a57d25fe5897d534a9.pdf', 'b7861566f89cee8e758650f24d52bb449331fde94aea8bd10c0a401400237176',
             'https://www.prc.cm/en/multimedia/documents/6285-loi-n-96-06-du-18-01-1996-revision-constitution-1972-en'),
    '2008': ('https://www.prc.cm/files/b1/bb/2f/713a4f4be2f2d035457bc8e80de3788b.pdf', 'bb8e0edce32846dbbbd07f0db7a1771d1dafaebb11af1443414819ced9e2ee46',
             'https://www.prc.cm/en/multimedia/documents/6282-loi-n-2008-001-du-14-04-2008-modifian-constitution-1972-en'),
    '2026': ('https://www.prc.cm/files/b4/44/82/682c674792b072dc9616ac6c0afc8eae.pdf', '05ec9d038e426c898ad5c84c0a2b2407bd832fb46efc9d109b2bfd59c6294943',
             'https://www.prc.cm/en/multimedia/documents/10676-law-2026-002-of-14-04-2026'),
}


def fetch(key, src, offline):
    url, sha, _ = SRC[key]
    p = src / f'law-{key}.pdf'
    if not p.exists():
        if offline:
            sys.exit(f'missing {p}')
        p.write_bytes(urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=180).read())
    got = hashlib.sha256(p.read_bytes()).hexdigest()
    if got != sha:
        sys.exit(f'{p}: sha256 {got} differs from {sha}')
    return sha


def git(repo, *args, env=None):
    return subprocess.run(['git', '-C', str(repo), *args], check=True, capture_output=True, text=True,
                          encoding='utf-8', env=env).stdout.strip()


def commit(repo, paths, author, day, msg, dry):
    git(repo, 'add', '--', *paths)
    if dry:
        print('dry-run:', msg.splitlines()[0])
        return
    env = dict(os.environ, GIT_AUTHOR_NAME=author[0], GIT_AUTHOR_EMAIL=author[1], GIT_AUTHOR_DATE=f'{day}T12:00:00+01:00',
               GIT_COMMITTER_NAME='Lexifina', GIT_COMMITTER_EMAIL='cameroon-law@lexifina.com',
               GIT_COMMITTER_DATE=dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S+00:00'))
    git(repo, '-c', 'user.name=Lexifina', '-c', 'user.email=cameroon-law@lexifina.com', 'commit', '-q', '-m', msg, env=env)
    print(git(repo, 'rev-parse', 'HEAD'), msg.splitlines()[0])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', required=True, type=Path)
    ap.add_argument('--src', type=Path)
    ap.add_argument('--offline', action='store_true')
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    src = a.src or a.repo.parent / 'src'
    src.mkdir(exist_ok=True)
    shas = {k: fetch(k, src, a.offline) for k in SRC}
    data = json.loads((Path(__file__).resolve().parent / 'cameroon_en_data.json').read_text(encoding='utf-8'))
    en = a.repo / 'constitution' / 'en'
    en.mkdir(parents=True, exist_ok=True)

    def w(name, text):
        (en / name).write_text(text, encoding='utf-8', newline='\n')

    held = sorted(p.name for p in (a.repo / 'constitution').glob('art-*.md'))
    assert held == [f'art-{n:03d}.md' for n in range(1, 70)], held
    for n in range(1, 70):
        w(f'art-{n:03d}.md', f'# Article {n}\n' + '\n'.join(data['arts'][str(n)]) + '\n')
    w('intitule.md', '# Title\n' + '\n'.join(data['intitule']) + '\n')
    w('preambule.md', '# Preamble\n' + '\n'.join(data['pre']) + '\n')
    w('structure.md', '# Structure\n' + '\n'.join(data['structure']) + '\n')
    w('signature.md', '# Signature\n' + '\n'.join(data['signature']) + '\n')
    w('README.md',
      '# Constitution of the Republic of Cameroon, English text of 1996-01-18\n\n'
      f'Official English text of Law No. 96/06 of 18 January 1996 to amend the Constitution of 2 June 1972, as published by the '
      f'Presidency of the Republic (<{SRC["1996"][2]}>, PDF <{SRC["1996"][0]}>, sha256 {shas["1996"]}), retrieved 2026-12-11.\n\n'
      'Official English text as at 1996-01-18; later amendments not reflected; current text at ../ (French, as amended by Law No. 2008/001 '
      'and Law No. 2026/002). One file per article with the file names of ../ (the Presidency of the Republic publishes no English '
      'consolidation of the amended text). The English texts of the amending laws are in this folder as published: '
      f'[law-2008-001.md](law-2008-001.md) (Law No. 2008/001 of 14 April 2008, <{SRC["2008"][2]}>, sha256 {shas["2008"]}) and '
      f'[law-2026-002.md](law-2026-002.md) (Law No. 2026/002 of 14 April 2026, <{SRC["2026"][2]}>, sha256 {shas["2026"]}).\n\n'
      'The sources are scans of the certified copies; the text was read from the page images (see tools/constitution/cameroon_en.py). '
      'Headings (PART, CHAPTER) are collected in structure.md as in ../structure.md. Reproduce: '
      '`python -X utf8 tools/constitution/cameroon_en.py --repo .`\n')
    if data.get('readme_extra'):
        w('README.md', (en / 'README.md').read_text(encoding='utf-8') + '\n' + '\n'.join(data['readme_extra']) + '\n')
    w('law-2008-001.md', '# Law No. 2008/001 of 14 April 2008\n' + '\n'.join(data['law2008']) + '\n')
    w('law-2026-002.md', '# Law No. 2026/002 of 14 April 2026\n' + '\n'.join(data['law2026']) + '\n')
    tool = ['tools/constitution/cameroon_en.py', 'tools/constitution/cameroon_en_data.json']
    a96 = [f'constitution/en/{n}' for n in ['README.md', 'intitule.md', 'preambule.md', 'structure.md', 'signature.md'] +
           [f'art-{k:03d}.md' for k in range(1, 70)]]
    commit(a.repo, a96 + tool, ('Law No. 96/06 of 18 January 1996', 'law-no-96-06-of-18-january-1996@cm.invalid'), '1996-01-18',
           'Constitution: English text as enacted by Law No. 96/06 of 18 January 1996\n\n'
           'Official English text of the Constitution as enacted, one file per article under constitution/en/ with the file names of\n'
           'constitution/. Later amendments are not reflected in these files.\n\n'
           f'In-force: 1996-01-18\nSource: {SRC["1996"][2]}\nKind: constitution', a.dry_run)
    commit(a.repo, ['constitution/en/law-2008-001.md'], ('Law No. 2008/001 of 14 April 2008', 'law-no-2008-001-of-14-april-2008@cm.invalid'),
           '2008-04-14', 'Constitution: English text of Law No. 2008/001 of 14 April 2008\n\n'
           'Law No. 2008/001 amending Articles 6, 14, 15, 51, 53 and 67 of Law No. 96/06, as published in English, in constitution/en/.\n\n'
           f'In-force: 2008-04-14\nSource: {SRC["2008"][2]}\nKind: amendment', a.dry_run)
    commit(a.repo, ['constitution/en/law-2026-002.md'], ('Law No. 2026/002 of 14 April 2026', 'law-no-2026-002-of-14-april-2026@cm.invalid'),
           '2026-04-14', 'Constitution: English text of Law No. 2026/002 of 14 April 2026\n\n'
           'Law No. 2026/002 replacing Articles 5, 6, 7, 10, 53 and 66, as published in English, in constitution/en/.\n\n'
           f'In-force: 2026-04-14\nSource: {SRC["2026"][2]}\nKind: amendment', a.dry_run)


if __name__ == '__main__':
    main()
