"""Record in <folder>/notes.json the United Nations human rights treaties a state has ratified or acceded to, and the
complaint/inquiry procedures it has accepted, from the OHCHR treaty body database (for open-ended constitutional
references such as "all duly ratified international conventions").

    python -X utf8 tools/constitution/ratifications.py --repo DIR --folder constitution --country-id 30 \
        --country Cameroun --provision "<constitutional words>" [--src FILE]

--country-id: the database's CountryID (Burundi 28, Cameroun 30, République centrafricaine 33, Sénégal 153);
--country: the country name as the French page prints it in each row. Rows of the two status tables are read cell
by cell; a treaty is listed when its ratification/accession cell is filled, a procedure when its acceptance cell
says OUI. Other keys of notes.json are kept. Standard library only.
"""
import argparse
import html
import json
import os
import re
import urllib.request

URL = "https://tbinternet.ohchr.org/_layouts/15/TreatyBodyExternal/Treaty.aspx?CountryID=%s&Lang=FR"


def cells(tr):
    return [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", td))).strip()
            for td in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=".")
    ap.add_argument("--folder", default="constitution")
    ap.add_argument("--country-id", required=True)
    ap.add_argument("--country", required=True)
    ap.add_argument("--provision", required=True)
    ap.add_argument("--src")
    a = ap.parse_args()
    url = URL % a.country_id
    page = (open(a.src, encoding="utf-8").read() if a.src else
            urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}),
                                   timeout=60).read().decode("utf-8"))
    out = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", page, re.S):
        c = cells(tr)
        if len(c) < 8 or c[0] != a.country:
            continue
        if len(c) >= 13 and c[6]:
            out.append({"instrument": c[3], "code": c[4], "signature": c[5], "ratification_or_accession": c[6],
                        "entry_into_force": c[9], "source": url})
        elif len(c) == 8 and c[5] == "OUI":
            out.append({"instrument": c[3], "code": c[4], "accepted": c[6], "source": url})
    if not out:
        raise SystemExit("no rows read")
    path = os.path.join(a.repo, a.folder, "notes.json")
    data = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {"status": [], "notes": []}
    data["ratified_instruments"] = {
        "provision": a.provision,
        "scope": "United Nations human rights treaties and complaint procedures (OHCHR treaty body database); "
                 "regional instruments not listed",
        "source": url, "instruments": out}
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(len(out), "instruments:", ", ".join(i["code"] for i in out))


if __name__ == "__main__":
    main()
