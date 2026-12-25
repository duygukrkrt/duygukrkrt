"""Profil README'sindeki repo listesini ve eksik dosya issue'sunu günceller.

Yalnızca REPOS:START ile REPOS:END işaretlerinin arasını değiştirir.
GITHUB_TOKEN ortam değişkeninden okunur, koda yazılmaz.
"""

import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path

KULLANICI = "duygukrkrt"
PROFIL = f"{KULLANICI}/{KULLANICI}"
README = Path(__file__).resolve().parent.parent / "README.md"
BASLANGIC, BITIS = "<!-- REPOS:START -->", "<!-- REPOS:END -->"

ISSUE_BASLIK = "Eksik dosyası olan repolar"
ISSUE_ISARET = "<!-- repo-denetimi -->"
BOT = "github-actions[bot]"

# Ders ve kurs içeriği başkasına ait olabileceği için lisansı bilerek eklenmeyen repolar.
LISANS_ARANMAYAN = {"Web-Lab-Dersleri-Notlarim", "Atil-Samancioglu-Python-Kamp-Notlarim"}

ARANAN = {
    "README": re.compile(r"readme(\..+)?", re.I),
    "LICENSE": re.compile(r"(licen[sc]e|copying)([.-].+)?", re.I),
    ".gitignore": re.compile(r"\.gitignore"),
}


def api(yol, metot="GET", veri=None):
    istek = urllib.request.Request(
        "https://api.github.com" + yol,
        method=metot,
        data=None if veri is None else json.dumps(veri).encode("utf-8"),
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
            "User-Agent": "repo-listesi",
        },
    )
    with urllib.request.urlopen(istek, timeout=30) as cevap:
        return json.load(cevap)


def sayfalar(yol):
    """Listeleme adresinin bütün sayfalarını okur."""
    hepsi, sayfa = [], 1
    while True:
        liste = api(f"{yol}{'&' if '?' in yol else '?'}per_page=100&page={sayfa}")
        hepsi += liste
        if len(liste) < 100:
            return hepsi
        sayfa += 1


def sec(repolar):
    """Fork, arşiv ve gizli repoları eler, en son güncelleneni başa alır."""
    uygun = [r for r in repolar if not (r["fork"] or r["archived"] or r["private"])]
    return sorted(uygun, key=lambda r: r["pushed_at"] or "", reverse=True)


def hucre(metin):
    """Metnin tabloyu veya REPOS işaretlerini bozmasını önler."""
    return " ".join((metin or "").split()).replace("<", "&lt;").replace("|", "\\|") or "-"


def tablo(repolar):
    satirlar = ["| Repo | Açıklama | Dil | Son güncelleme |", "|---|---|---|---|"]
    for r in repolar:
        # Bu workflow'un kendi commit'i profil reposunun tarihini değiştirir.
        # Profil reposu listede olsaydı her hafta gereksiz bir commit oluşurdu.
        if r["full_name"].lower() == PROFIL:
            continue
        tarih = ".".join(reversed((r["pushed_at"] or "")[:10].split("-"))) or "-"
        satirlar.append(f"| [{r['name']}]({r['html_url']}) | {hucre(r['description'])} | {r['language'] or '-'} | {tarih} |")
    return "\n".join(satirlar)


def readme_yenile(metin, yeni):
    if metin.count(BASLANGIC) != 1 or metin.count(BITIS) != 1:
        raise SystemExit("README'de REPOS:START ve REPOS:END işaretleri birer kez bulunmalı.")
    once, kalan = metin.split(BASLANGIC)
    if BITIS not in kalan:
        raise SystemExit("REPOS:END işareti REPOS:START'tan sonra gelmeli.")
    sonra = kalan.split(BITIS)[1]
    return f"{once}{BASLANGIC}\n{yeni}\n{BITIS}{sonra}"


def eksikler(ad, dosyalar):
    """Reponun ana klasöründe bulunmayan dosyaları döndürür."""
    return [
        tur
        for tur, desen in ARANAN.items()
        if not (tur == "LICENSE" and ad in LISANS_ARANMAYAN)
        and not any(desen.fullmatch(d) for d in dosyalar)
    ]


def dosya_adlari(tam_ad):
    try:
        return [d["name"] for d in api(f"/repos/{tam_ad}/contents/") if d["type"] != "dir"]
    except urllib.error.HTTPError as hata:
        if hata.code == 404:  # boş repo
            return []
        raise


def issue_metni(eksik):
    if not eksik:
        return f"{ISSUE_ISARET}\nBütün repolarda README, LICENSE ve .gitignore var."
    satirlar = [f"- [ ] [{ad}](https://github.com/{KULLANICI}/{ad}): {', '.join(liste)}" for ad, liste in eksik]
    return "\n".join([
        ISSUE_ISARET,
        "Şu repolarda eksik dosya var. Bu liste haftada bir kendiliğinden yenilenir.",
        "",
        *satirlar,
        "",
        f"Lisansı bilerek eklenmeyen repolar: {', '.join(sorted(LISANS_ARANMAYAN))}.",
    ])


def issue_yenile(eksik):
    """Hep aynı issue'yu kullanır: varsa günceller, yoksa ve eksik varsa açar."""
    metin, durum = issue_metni(eksik), "open" if eksik else "closed"
    acilanlar = sayfalar(f"/repos/{PROFIL}/issues?state=all&sort=created&direction=asc")
    issue = next(
        (i for i in acilanlar if i["user"]["login"] == BOT and ISSUE_ISARET in (i["body"] or "") and "pull_request" not in i),
        None,
    )
    if issue is None:
        if not eksik:
            return "Eksik yok, issue gerekmedi."
        yeni = api(f"/repos/{PROFIL}/issues", "POST", {"title": ISSUE_BASLIK, "body": metin})
        return f"Issue #{yeni['number']} açıldı."
    if issue["body"].replace("\r\n", "\n") == metin and issue["state"] == durum:
        return f"Issue #{issue['number']} zaten güncel."
    api(f"/repos/{PROFIL}/issues/{issue['number']}", "PATCH", {"body": metin, "state": durum})
    return f"Issue #{issue['number']} güncellendi."


def main():
    repolar = sec(sayfalar(f"/users/{KULLANICI}/repos?type=owner"))
    if not repolar:
        raise SystemExit("GitHub boş liste döndürdü, hiçbir şey değiştirilmedi.")

    eski = README.read_text(encoding="utf-8")
    yeni = readme_yenile(eski, tablo(repolar))
    if yeni != eski:
        README.write_text(yeni, encoding="utf-8")
    print("README değişti." if yeni != eski else "README zaten güncel.")

    denetim = [(r["name"], eksikler(r["name"], dosya_adlari(r["full_name"]))) for r in repolar]
    print(issue_yenile(sorted((ad, liste) for ad, liste in denetim if liste)))


if __name__ == "__main__":
    main()
