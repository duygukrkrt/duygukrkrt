import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import repolari_guncelle as g


def repo(ad, **ek):
    return {
        "name": ad, "full_name": f"duygukrkrt/{ad}", "html_url": f"https://github.com/duygukrkrt/{ad}",
        "description": None, "language": None, "pushed_at": "2026-12-01T10:00:00Z",
        "fork": False, "archived": False, "private": False, **ek,
    }


class ListeTesti(unittest.TestCase):
    def test_fork_arsiv_ve_gizli_elenir_yeni_once_gelir(self):
        liste = [repo("eski"), repo("f", fork=True), repo("a", archived=True), repo("g", private=True),
                 repo("yeni", pushed_at="2026-12-20T10:00:00Z")]
        self.assertEqual([r["name"] for r in g.sec(liste)], ["yeni", "eski"])

    def test_tablo(self):
        t = g.tablo([repo("duygukrkrt"), repo("x", description="a | b\n<!-- REPOS:END -->", language="C")])
        self.assertNotIn("[duygukrkrt]", t)
        self.assertIn("a \\| b &lt;!-- REPOS:END --> | C | 01.12.2026 |", t)

    def test_yalnizca_isaretlerin_arasi_degisir(self):
        metin = f"üst\n{g.BASLANGIC}\neski\n{g.BITIS}\nalt\n"
        yeni = g.readme_yenile(metin, "T")
        self.assertEqual(yeni, f"üst\n{g.BASLANGIC}\nT\n{g.BITIS}\nalt\n")
        self.assertEqual(g.readme_yenile(yeni, "T"), yeni)

    def test_isaret_yoksa_durur(self):
        for metin in ("yok", f"{g.BITIS} {g.BASLANGIC}"):
            with self.assertRaises(SystemExit):
                g.readme_yenile(metin, "T")


class DenetimTesti(unittest.TestCase):
    def test_eksikler(self):
        self.assertEqual(g.eksikler("x", ["readme.md", "LICENSE.txt", ".gitignore"]), [])
        self.assertEqual(g.eksikler("x", ["app.py"]), ["README", "LICENSE", ".gitignore"])
        self.assertEqual(g.eksikler("Web-Lab-Dersleri-Notlarim", ["README.md"]), [".gitignore"])

    def calistir(self, issuelar, eksik):
        with mock.patch.object(g, "sayfalar", return_value=issuelar), \
             mock.patch.object(g, "api", return_value={"number": 9}) as api:
            g.issue_yenile(eksik)
            return [c.args[1:] for c in api.call_args_list]

    def issue(self, metin, durum="open", kim=g.BOT):
        return {"number": 3, "body": metin, "state": durum, "user": {"login": kim}}

    def test_tek_issue(self):
        eksik = [("x", ["LICENSE"])]
        metin = g.issue_metni(eksik)
        self.assertEqual(self.calistir([], eksik)[0][0], "POST")
        self.assertEqual(self.calistir([], []), [])
        self.assertEqual(self.calistir([self.issue(metin)], eksik), [])
        self.assertEqual(self.calistir([self.issue("eski " + g.ISSUE_ISARET)], eksik), [("PATCH", {"body": metin, "state": "open"})])
        self.assertEqual(self.calistir([self.issue(metin, "closed")], eksik)[0][0], "PATCH")
        self.assertEqual(self.calistir([self.issue(metin)], [])[0][1]["state"], "closed")
        self.assertEqual(self.calistir([self.issue(metin, kim="baskasi")], eksik)[0][0], "POST")


if __name__ == "__main__":
    unittest.main()
