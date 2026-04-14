"""Applies the Loi n° 2026/002 du 14 avril 2026 (Vice-President of the Republic) to the Constitution in the
cameroon-law repository (append-only: one new commit on main).

    python -X utf8 append.py --repo DIR [--src DIR] [--offline] [--dry-run]

The law, adopted by Parliament in Congress and promulgated on 14 April 2026, replaces Articles 5, 6, 7, 10, 53 and 66
of the Constitution of 2 June 1972 as revised in 1996 and 2008: the President may be assisted by an appointed
Vice-President, who completes the President's term on a vacancy. Its Article 2 orders publication by the urgent
procedure; the commit takes effect on the promulgation day, 2026-04-14.

The official text is the PDF the Presidency of the Republic publishes (PDF below). Its text layer is an OCR layer
with the site's watermark letters mixed in, so the new articles are written out below (ARTICLES) as the PDF prints
them, checked against the page images where the text layer is wrong (régime, "par le Président", "les autres",
the dashes of Article 10(1)). The script fetches the PDF (or reads it from --src, default: a src/ folder beside the
repository) and checks its sha256; when pdftotext is installed it also checks every article word for word against
the text layer, the watermark letters and the corrected OCR slips aside. It then writes the six files, updates the
folder's README.md and commits with the In-force trailer.

The commit is dated noon Africa/Douala on the in-force day; the committer is Lexifina, dated now.
"""
import argparse
import datetime as dt
import difflib
import hashlib
import os
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

PAGE = 'https://www.prc.cm/fr/actualites/actes/lois/8244-loi-n-2026-002-du-14-avril-2026-modifiant-et-completant-certaines-dispositions-de-la-constitution-du-02-juin-1972-modifiee-et-completee-par-la-loi-n-96-06-du-18-janvier-1996-et-la-loi-n-2008-001-du-14-avril-2008'
PDF = 'https://www.prc.cm/files/46/ed/95/3a411d638294c6467ca56bd0423c61fd.pdf'
SHA = 'c5e9693654271ef3c50f53c945f9f99a320317805102168d472b6943df485427'
DAY = '2026-04-14'
AUTHOR = ('Loi n° 2026/002 du 14 avril 2026', 'loi-n-2026-002-du-14-avril-2026@cm.invalid')

ARTICLES = {
    5: """(1) Le Président de la République est le Chef de l'Etat.
(2) Elu de la Nation tout entière, il incarne l'unité nationale :
a) Il définit la politique de la Nation ;
b) Il veille au respect de la Constitution ;
c) Il assure, par son arbitrage, le fonctionnement régulier des pouvoirs publics ;
d) Il est le garant de l'indépendance nationale, de l'intégrité du territoire, de la permanence et de la continuité de l'Etat, du respect des traités et accords internationaux.
(3) Il peut être assisté d'un Vice-Président.""",
    6: """(1) Le Président de la République est élu au suffrage universel direct, égal et secret, à la majorité des suffrages exprimés.
(2) Le Président de la République est élu pour un mandat de sept (07) ans. Il est rééligible.
(3) L'élection a lieu vingt (20) jours au moins et cinquante (50) jours au plus avant l'expiration des pouvoirs du Président de la République en exercice.
(4) La durée des fonctions du Vice-Président ne peut excéder celle du mandat du Président.
(5) En cas de vacance de la Présidence de la République pour cause de décès ou de démission, ou en cas d'empêchement définitif dûment constaté par le Conseil Constitutionnel, le Vice-Président achève le mandat du Président de la République.
(6) Si le Vice-président est, à son tour, empêché, ou si le poste n'est pas pourvu, un scrutin est organisé en vue de l'élection du nouveau Président de la République vingt (20) jours au moins et cent vingt (120) jours au plus après l'ouverture de la vacance.
(7) Dans le cas visé à l'alinéa 6 ci-dessus, l'intérim du Président de la République est exercé de plein droit par le Président du Sénat jusqu'à l'élection du nouveau Président. Et si ce dernier est, à son tour, empêché, par son suppléant suivant l'ordre de préséance du Sénat.
(8) Le Président de la République par intérim ne peut modifier ni la Constitution, ni la composition du Gouvernement. Il ne peut recourir au référendum. Il ne peut être candidat à l'élection organisée pour la Présidence de la République. Toutefois, en cas de nécessité liée à l'organisation de l'élection présidentielle, le Président de la République par intérim peut, après consultation du Conseil Constitutionnel, modifier la composition du Gouvernement.
(9) Les candidats aux fonctions de Président de la République doivent être des citoyens camerounais d'origine, jouir de leurs droits civiques et politiques et avoir trente cinq (35) ans révolus à la date de l'élection.
(10) Le régime de l'élection à la Présidence de la République est fixé par la loi.""",
    7: """(1) Le Président de la République élu entre en fonction dès sa prestation de serment.
(2) Il prête serment devant le peuple camerounais, en présence des membres du Parlement, du Conseil Constitutionnel et de la Cour Suprême réunis en séance solennelle.
Le serment est reçu par le Président de l'Assemblée Nationale.
(3) La formule du serment et les modalités d'application des dispositions des alinéas 1 et 2 ci-dessus sont fixées par la loi.
(4) Dans les cas visés à l'article 6 alinéa 5 ci-dessus, le Vice-Président prête serment dès l'ouverture de la vacance, dans les termes et conditions précisés par la loi. Il entre en fonction dès sa prestation de serment.
(5) Les fonctions de Président de la République et de Vice-Président sont incompatibles avec toute autre fonction publique élective ou toute activité professionnelle.""",
    10: """(1) Le Président de la République nomme le Vice-Président, le Premier Ministre et, sur proposition de ce dernier, les autres membres du Gouvernement.
- Il fixe leurs attributions ;
- Il met fin à leurs fonctions ;
- Il préside les conseils ministériels.
(2) Le Président de la République peut déléguer certains de ses pouvoirs au Vice-Président, au Premier Ministre, aux autres membres du Gouvernement et à certains hauts responsables de l'administration de l'Etat, dans le cadre de leurs attributions respectives.
(3) En cas d'empêchement temporaire, le Président de la République charge le Vice-Président, le Premier Ministre ou, en cas d'empêchement de celui-ci, un autre membre du Gouvernement, d'assurer certaines de ses fonctions, dans le cadre d'une délégation expresse.""",
    53: """(1) La Haute Cour de Justice est compétente pour juger les actes accomplis dans l'exercice de leurs fonctions par :
- le Président de la République en cas de haute trahison ;
- le Vice-Président, le Premier Ministre, les autres membres du Gouvernement et assimilés, les hauts responsables de l'administration ayant reçu délégation de pouvoirs en application des articles 10 et 12 ci-dessus, en cas de complot contre la sûreté de l'Etat.
(2) Le Président de la République ne peut être mis en accusation que par l'Assemblée Nationale et le Sénat statuant par un vote identique au scrutin public et à la majorité des quatre cinquièmes (4/5) des membres les composant.
(3) Les actes accomplis par le Président de la République en application des articles 5, 8, 9 et 10 ci-dessus, sont couverts par l'immunité et ne sauraient engager sa responsabilité à l'issue de son mandat.
(4) L'organisation, la composition, les conditions de saisine, ainsi que la procédure suivie devant la Haute Cour de Justice sont déterminées par la loi.""",
    66: """Le Président de la République, le Vice-Président, le Premier Ministre, les membres du Gouvernement et assimilés, le Président et les membres du Bureau de l'Assemblée Nationale, le Président et les membres du Bureau du Sénat, les Députés, les Sénateurs, tout détenteur d'un mandat électif, les Secrétaires Généraux des ministères et assimilés, les Directeurs des administrations centrales, les Directeurs Généraux des entreprises publiques et parapubliques, les Magistrats, les personnels des administrations chargées de l'assiette, du recouvrement et du maniement des recettes publiques, tout gestionnaire de crédits et des biens publics, doivent faire une déclaration de leurs biens et avoirs au début et à la fin de leur mandat ou de leur fonction. Une loi détermine les autres catégories de personnes assujetties aux dispositions du présent article et en précise les modalités d'application.""",
}
# Text-layer slips, checked on the page images: (as the text layer reads, as printed).
OCR = [('regIme', 'régime'), ('le.', 'le'), ('le�', 'les')]
WATERMARK = {'m', 'c', '.c', 'r', '.p', 'w', 'www.pr', '.,', '3', '4', '5', '-', '«', '»'}


def words(t: str) -> list[str]:
    t = t.replace('­', '-').replace('­', '-')
    t = re.sub(r'(?<=\w)-\s+', '-', t)  # a hyphen at a line end
    t = re.sub(r'\s*([;:])', r' \1', t)
    t = re.sub(r'w(?=\()', 'w ', t)
    t = re.sub(r'w-', 'w - ', t)
    return [x for x in t.split() if x not in WATERMARK]


def check_text_layer(pdf: Path):
    raw = subprocess.run(['pdftotext', '-enc', 'UTF-8', str(pdf), '-'], capture_output=True).stdout.decode('utf-8', 'replace')
    body = raw[raw.index('« ARTICLE 5'):raw.index('ARTICLE 2.-')]
    body = re.sub(r'ARTICLE 1 0', 'ARTICLE 10', body)
    got = words(body)
    for a, b in OCR:
        got = [b if w == a else w for w in got]
    want = []
    for n, t in ARTICLES.items():
        want += ['ARTICLE', f'{n}.-', '(nouveau)'] + words(t)
    want = [w for w in want if w != '-']
    sm = difflib.SequenceMatcher(None, got, want, autojunk=False)
    bad = [(op, got[i1:i2], want[j1:j2]) for op, i1, i2, j1, j2 in sm.get_opcodes() if op != 'equal']
    assert not bad, bad[:5]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', required=True, type=Path)
    ap.add_argument('--src', type=Path)
    ap.add_argument('--offline', action='store_true')
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    repo = a.repo.resolve()
    src = (a.src or repo.parent / 'src').resolve()
    pdf = src / 'loi-2026-002.pdf'
    if not pdf.exists() and not a.offline:
        src.mkdir(parents=True, exist_ok=True)
        pdf.write_bytes(urllib.request.urlopen(urllib.request.Request(PDF, headers={'User-Agent': 'Mozilla/5.0'}),
                                               timeout=120).read())
    if not pdf.exists():
        sys.exit(f'missing {pdf}')
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == SHA, 'not the PDF expected'
    if shutil.which('pdftotext'):
        check_text_layer(pdf)

    for n, t in ARTICLES.items():
        p = repo / f'constitution/art-{n:03d}.md'
        assert p.read_text(encoding='utf-8').startswith(f'# Article {n}\n') or p.read_text(encoding='utf-8').startswith(f'# Article {n}\r\n')
        p.write_text(f'# Article {n}\n{t}\n', encoding='utf-8', newline='\n')

    rp = repo / 'constitution/README.md'
    readme = rp.read_text(encoding='utf-8').replace('\r\n', '\n')
    readme, k = re.subn(r'(\d+) versions, from 2008-04-14 \(latest in force: [\d-]+\)',
                        lambda m: f'{int(m.group(1)) + 1} versions, from 2008-04-14 (latest in force: {DAY})', readme, count=1)
    assert k == 1
    for n in ARTICLES:
        row = f'| Article {n} | [art-{n:03d}.md](art-{n:03d}.md) | 0 |  |'
        assert row in readme, row
        readme = readme.replace(row, f'| Article {n} | [art-{n:03d}.md](art-{n:03d}.md) | 1 | {DAY} |')
    readme = readme.rstrip('\n') + (f'\n\nArticles 5, 6, 7, 10, 53 and 66 as replaced by the Loi n° 2026/002 du 14 avril 2026: '
                                    f'official text from the Presidency of the Republic (<{PAGE}>, PDF <{PDF}>, sha256 {SHA}).\n')
    rp.write_text(readme, encoding='utf-8', newline='\n')

    msg = f'''Constitution: Articles 5, 6, 7, 10, 53 and 66 (Loi n° 2026/002 du 14 avril 2026)

Loi n° 2026/002 du 14 avril 2026 modifiant et complétant certaines dispositions de la Constitution du
02 juin 1972, modifiée et complétée par la loi n° 96/06 du 18 janvier 1996 et la loi n° 2008/001 du
14 avril 2008, adopted by Parliament in Congress and promulgated on 14 April 2026. The President may be
assisted by a Vice-President he appoints (Art. 5, 10); on a vacancy the Vice-President completes the
President's term (Art. 6, 7); the Vice-President is added to Art. 53 (High Court of Justice) and Art. 66
(declaration of assets).

Text: official text from the Presidency of the Republic, the PDF's OCR text layer corrected against the
page images. In force from 2026-04-14, the promulgation day (published by the urgent procedure, Art. 2).

Kind: constitution
In-force: {DAY}
Law: Loi n° 2026/002 du 14 avril 2026
Enacted: {DAY}
Affecting: Constitution Articles 5, 6, 7, 10, 53, 66
Source: {PAGE}
Source-pdf: {PDF}
Source-sha256: {SHA}
'''
    paths = [f'constitution/art-{n:03d}.md' for n in ARTICLES] + ['constitution/README.md', 'tools/constitution/append.py']
    me, tool = Path(__file__).resolve(), repo / 'tools/constitution/append.py'
    if me != tool:
        tool.parent.mkdir(parents=True, exist_ok=True)
        tool.write_bytes(me.read_bytes())
    if a.dry_run:
        print(msg)
        return
    subprocess.run(['git', 'add', '--', *paths], cwd=repo, check=True)
    env = {**os.environ, 'GIT_AUTHOR_NAME': AUTHOR[0], 'GIT_AUTHOR_EMAIL': AUTHOR[1],
           'GIT_AUTHOR_DATE': f'{DAY}T12:00:00+0100', 'GIT_COMMITTER_NAME': 'Lexifina',
           'GIT_COMMITTER_EMAIL': 'cameroon-law@lexifina.com',
           'GIT_COMMITTER_DATE': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S+0000')}
    subprocess.run(['git', '-c', 'user.name=Lexifina', '-c', 'user.email=cameroon-law@lexifina.com', 'commit', '-q',
                    '-F', '-'], cwd=repo, input=msg, text=True, encoding='utf-8', env=env, check=True)


if __name__ == '__main__':
    main()
