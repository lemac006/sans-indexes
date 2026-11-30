"""Teste pentru tvtool.py cu un ADB simulat (teste/fake_adb.py). Rulare:

    python3 -m unittest discover -s philips-55pus6482/teste -v
"""

import copy
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

AICI = Path(__file__).resolve().parent
PROIECT = AICI.parent
TVTOOL = PROIECT / "tvtool.py"
FAKE_ADB = AICI / "fake_adb.py"
SERIAL = "192.168.1.50:5555"

sys.path.insert(0, str(PROIECT))
import tvtool  # noqa: E402

PROJECTIVY = "com.spocky.projengmenu/.ui.home.MainActivity"
GOOGLE_HOME = "com.google.android.tvlauncher/.MainActivity"


def pachet(enabled=True, system=True, tvinput_perm=False):
    return {"enabled": enabled, "system": system, "tvinput_perm": tvinput_perm}


STARE_DE_BAZA = {
    "serial": SERIAL,
    "state": "device",
    "connected": True,
    "props": {
        "ro.product.manufacturer": "Philips",
        "ro.product.model": "TPM171E",
        "ro.product.device": "PH7M_EU_5596",
        "ro.build.version.release": "8.0.0",
        "ro.build.version.sdk": "26",
        "ro.build.version.security_patch": "2021-01-05",
        "ro.product.cpu.abi": "armeabi-v7a",
        "ro.tpvision.product.swversion": "TPM171E_R.107.001.143.000",
    },
    "mem_total_kb": 1945600,
    "mem_avail_kb": 620000,
    "df_total_kb": 11756388,
    "df_avail_kb": 6000000,
    "latency_ms": 4,
    "emmc": None,
    "log_errors": 0,
    "cpuinfo": "Load: 1.0 / 1.0 / 1.0\n  3% 812/system_server: 2% user + 1% kernel\n"
               "12% TOTAL: 8% user + 3% kernel + 1% iowait\n",
    "packages": {
        "com.google.android.feedback": pachet(),
        "com.google.android.tvtutorials": pachet(),
        "org.droidtv.candeebug": pachet(),
        "org.droidtv.gel": pachet(),
        "tv.inscape.tvclient.inscapeacr": pachet(),
        "org.droidtv.usagelogger": pachet(tvinput_perm=True),
        "org.droidtv.demome": pachet(tvinput_perm=True),
        "com.ted.android.tv": pachet(),
        "org.droidtv.playtv": pachet(),
        "org.droidtv.eum": pachet(),
        "com.mediatek.tvinput": pachet(tvinput_perm=True),
        "com.google.android.gms": pachet(),
        "com.google.android.tvlauncher": pachet(),
        "com.google.android.tvrecommendations": pachet(),
        "com.netflix.ninja": pachet(system=False),
        "de.zdf.android.mediathek": pachet(system=False),
    },
    "tvinput_providers": ["com.mediatek.tvinput", "com.mediatek.agent"],
    "home_candidates": [GOOGLE_HOME, "com.android.tv.settings/.FallbackHome"],
    "home": GOOGLE_HOME,
    "settings": {k: "1.0" for k in tvtool.ANIMATII},
}


class BazaTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.cale_stare = self.dir / "stare.json"
        self.rezultate = self.dir / "rezultate"
        self.scrie_stare(copy.deepcopy(STARE_DE_BAZA))
        FAKE_ADB.chmod(FAKE_ADB.stat().st_mode | stat.S_IXUSR)

    def tearDown(self):
        self.tmp.cleanup()

    def scrie_stare(self, st):
        self.cale_stare.write_text(json.dumps(st), encoding="utf-8")

    def stare(self):
        return json.loads(self.cale_stare.read_text(encoding="utf-8"))

    def modifica(self, **schimbari):
        st = self.stare()
        st.update(schimbari)
        self.scrie_stare(st)

    def ruleaza(self, *argumente, intrare=""):
        env = dict(os.environ, FAKE_ADB_STATE=str(self.cale_stare), TVTOOL_REZULTATE=str(self.rezultate),
                   ADB=str(FAKE_ADB), TVTOOL_TV=SERIAL, PYTHONIOENCODING="utf-8")
        argv = list(argumente)
        if argv and argv[0] == "debloat":
            argv += ["--pauza", "0"]
        p = subprocess.run([sys.executable, str(TVTOOL), *argv], input=intrare, capture_output=True,
                           text=True, encoding="utf-8", env=env, timeout=60)
        return p.returncode, p.stdout + p.stderr

    def comenzi_shell(self):
        return [a[-1] for a in self.stare()["log"] if "shell" in a]

    def dezactivate(self):
        return {p for p, i in self.stare()["packages"].items() if not i["enabled"]}


class TestListe(unittest.TestCase):
    def test_listele_sunt_valide_si_fara_pachete_protejate(self):
        protejate = {p for p, _ in tvtool.citeste_lista(tvtool.LISTE_DIR / tvtool.FISIER_PROTEJATE)}
        vazute = set()
        for nivel, fisier in tvtool.NIVELURI.items():
            for p, descriere in tvtool.citeste_lista(tvtool.LISTE_DIR / fisier):
                self.assertNotIn(p, vazute, f"{p} apare de două ori")
                vazute.add(p)
                self.assertTrue(descriere, f"{p} nu are descriere")
                if p != tvtool.LAUNCHER_GOOGLE:
                    self.assertFalse(tvtool.e_protejat(p, protejate), f"{p} (nivel {nivel}) e protejat")

    def test_esentialele_sunt_protejate(self):
        protejate = {p for p, _ in tvtool.citeste_lista(tvtool.LISTE_DIR / tvtool.FISIER_PROTEJATE)}
        for p in ("org.droidtv.playtv", "org.droidtv.eum", "org.droidtv.nettvbrowser", "com.mediatek.tvinput",
                  "com.google.android.gms", "com.android.vending", "com.android.systemui", "org.droidtv.ambilight"):
            self.assertTrue(tvtool.e_protejat(p, protejate), p)

    def test_ordinea_nivelului_3(self):
        nivel3 = [p for p, _ in tvtool.citeste_lista(tvtool.LISTE_DIR / tvtool.NIVELURI[3])]
        self.assertEqual(nivel3[0], tvtool.LAUNCHER_GOOGLE)

    def test_versiune_firmware_nu_confunda_ip(self):
        self.assertEqual(tvtool.versiuni_firmware("[dhcp.wlan0.ipaddress]: [192.168.100.150]\n"), [])
        self.assertEqual(tvtool.versiuni_firmware("[x.swversion]: [TPM171E_R.107.001.143.000]\n"), ["107.001.143.000"])
        self.assertEqual(tvtool.versiuni_firmware("[ver]: [003.000.173.001]\n[ip]: [192.168.100.150]"),
                         ["003.000.173.001"])

    def test_cai_adb_pe_mac(self):
        cai = tvtool.cai_adb_obisnuite("darwin")
        self.assertIn("/opt/homebrew/bin/adb", cai)
        self.assertIn("/usr/local/bin/adb", cai)
        self.assertTrue(any(c.endswith("Library/Android/sdk/platform-tools/adb") for c in cai))

    def test_componente_format_detaliat(self):
        text = ("1 activities found:\n  Activity #0:\n    ActivityInfo:\n      name=com.x.Home\n"
                "      packageName=com.x\n      enabled=true\n")
        self.assertEqual(tvtool.componente(text), ["com.x/com.x.Home"])


class TestConectare(BazaTest):
    def test_conectare_reusita_salveaza_ip(self):
        self.modifica(connected=False)
        rc, out = self.ruleaza("conectare", "192.168.1.50")
        self.assertEqual(rc, 0, out)
        self.assertIn("Conectat la 192.168.1.50:5555", out)
        self.assertEqual((self.rezultate / "ultimul-tv.txt").read_text().strip(), SERIAL)

    def test_reconectare_automata_dupa_offline(self):
        self.modifica(state="offline")
        rc, out = self.ruleaza("animatii")
        self.assertEqual(rc, 0, out)
        comenzi = [a[0] for a in self.stare()["log"]]
        self.assertLess(comenzi.index("disconnect"), comenzi.index("connect"))

    def test_conectare_neautorizata(self):
        self.modifica(state="unauthorized")
        rc, out = self.ruleaza("conectare", "192.168.1.50")
        self.assertEqual(rc, 2)
        self.assertIn("nu a autorizat", out)


class TestDiagnostic(BazaTest):
    def test_televizor_sanatos(self):
        rc, out = self.ruleaza("diagnostic", "--test-scriere")
        self.assertEqual(rc, 0, out)
        self.assertIn("Platformă TPM171E confirmată", out)
        self.assertIn("ultima versiune", out)
        self.assertIn("RAM disponibil: 605 MB", out)
        self.assertNotIn("PROBLEMĂ", out)
        self.assertIn("Viteză de scriere", out)
        self.assertIn("Nerealist pentru eMMC", out)  # ADB-ul simulat scrie instantaneu
        rapoarte = list(self.rezultate.glob("diagnostic-*.txt"))
        self.assertEqual(len(rapoarte), 1)
        self.assertIn("DATE BRUTE", rapoarte[0].read_text(encoding="utf-8"))
        # doar citire: nicio comandă care modifică starea, în afară de fișierul temporar de test
        for c in self.comenzi_shell():
            self.assertNotRegex(c, r"pm (disable|enable|uninstall)|settings put|force-stop|trim-caches")

    def test_emmc_uzat(self):
        self.modifica(latency_ms=420, log_errors=3, mem_avail_kb=150000, emmc={
            "path": "/sys/block/mmcblk0/device", "life_time": "0x0a 0x0a",
            "pre_eol_info": "0x02", "name": "016G72"})
        rc, out = self.ruleaza("diagnostic")
        self.assertEqual(rc, 0, out)
        self.assertIn("Latența de scriere", out)
        self.assertIn("90–100% din durata de viață consumată", out)
        self.assertIn("3 mesaje de eroare de stocare", out)
        self.assertIn("RAM disponibil: doar 146 MB", out)
        self.assertIn("VERDICT: indicii clare de memorie internă (eMMC) uzată", out)

    def test_dd_fara_fsync_foloseste_sync(self):
        self.modifica(dd_no_fsync=True)
        rc, out = self.ruleaza("diagnostic", "--test-scriere")
        self.assertEqual(rc, 0, out)
        self.assertIn("Viteză de scriere", out)
        self.assertTrue(any("&& sync" in c for c in self.comenzi_shell()))

    def test_platforma_necunoscuta(self):
        st = self.stare()
        st["props"]["ro.product.device"] = "ALTUL"
        self.scrie_stare(st)
        rc, out = self.ruleaza("diagnostic")
        self.assertIn("Platformă neașteptată", out)


class TestDebloat(BazaTest):
    def test_nivel1_dezactiveaza_doar_ce_aprobi(self):
        # 10 pachete în listă; 5 există pe TV. Răspunsuri: d, n, d, d, d
        rc, out = self.ruleaza("debloat", "--nivel", "1", intrare="d\nn\nd\nd\nd\n")
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.dezactivate(), {"com.google.android.feedback", "org.droidtv.candeebug",
                                              "org.droidtv.gel", "tv.inscape.tvclient.inscapeacr"})
        self.assertIn("nu există pe acest televizor", out)
        jurnal = (self.rezultate / "jurnal-modificari.txt").read_text(encoding="utf-8")
        self.assertEqual(jurnal.count("\tDEZACTIVAT\t"), 4)
        self.assertTrue(list(self.rezultate.glob("backup-*/pachete-toate.txt")))

    def test_stop(self):
        rc, out = self.ruleaza("debloat", "--nivel", "1", intrare="d\ns\n")
        self.assertEqual(self.dezactivate(), {"com.google.android.feedback"})
        self.assertIn("M-am oprit", out)

    def test_enter_inseamna_nu(self):
        rc, out = self.ruleaza("debloat", "--nivel", "1", intrare="\n\n\n\n\n")
        self.assertEqual(self.dezactivate(), set())

    def test_tvinput_sarit_fara_optiune(self):
        rc, out = self.ruleaza("debloat", "--nivel", "2", intrare="d\n" * 30)
        self.assertNotIn("org.droidtv.usagelogger", self.dezactivate())
        self.assertIn("--permite-tvinput", out)
        self.assertIn("com.ted.android.tv", self.dezactivate())

    def test_tvinput_permis_dupa_verificare(self):
        rc, out = self.ruleaza("debloat", "--nivel", "2", "--permite-tvinput", intrare="d\n" * 30)
        self.assertIn("org.droidtv.usagelogger", self.dezactivate())
        self.assertIn("verificat: nu furnizează intrări TV", out)

    def test_tvinput_refuzat_daca_furnizeaza_intrari(self):
        self.modifica(tvinput_providers=["com.mediatek.tvinput", "org.droidtv.usagelogger"])
        rc, out = self.ruleaza("debloat", "--nivel", "2", "--permite-tvinput", intrare="d\n" * 30)
        self.assertNotIn("org.droidtv.usagelogger", self.dezactivate())
        self.assertIn("furnizează o intrare TV", out)

    def test_tvinput_refuzat_daca_nu_pot_verifica(self):
        self.modifica(query_services_broken=True)
        rc, out = self.ruleaza("debloat", "--nivel", "2", "--permite-tvinput", intrare="d\n" * 30)
        self.assertNotIn("org.droidtv.usagelogger", self.dezactivate())
        self.assertIn("nu pot verifica", out)

    def test_nivel3_refuzat_fara_launcher_nou(self):
        rc, out = self.ruleaza("debloat", "--nivel", "3", intrare="d\n" * 5)
        self.assertEqual(self.dezactivate(), set())
        self.assertIn("butonul Home încă duce la", out)
        self.assertIn("întâi trebuie dezactivat launcherul Google", out)

    def test_launcher_apoi_nivel3(self):
        st = self.stare()
        st["packages"]["com.spocky.projengmenu"] = pachet(system=False)
        st["home_candidates"].append(PROJECTIVY)
        self.scrie_stare(st)
        rc, out = self.ruleaza("launcher", intrare="d\n")
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.stare()["home"], PROJECTIVY)
        rc, out = self.ruleaza("debloat", "--nivel", "3", intrare="d\nd\n")
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.dezactivate(), {"com.google.android.tvlauncher", "com.google.android.tvrecommendations"})
        disable = [c for c in self.comenzi_shell() if c.startswith("pm disable-user")]
        self.assertTrue(disable[0].endswith("com.google.android.tvlauncher"))

    def test_pachet_protejat_adaugat_in_lista_e_refuzat(self):
        lista = tvtool.LISTE_DIR / tvtool.NIVELURI[1]
        original = lista.read_text(encoding="utf-8")
        try:
            lista.write_text(original + "org.droidtv.playtv  # adăugat greșit\n", encoding="utf-8")
            rc, out = self.ruleaza("debloat", "--nivel", "1", intrare="d\n" * 20)
        finally:
            lista.write_text(original, encoding="utf-8")
        self.assertNotIn("org.droidtv.playtv", self.dezactivate())
        self.assertIn("PROTEJAT", out)

    def test_platforma_gresita_cere_confirmare(self):
        st = self.stare()
        st["props"]["ro.product.device"] = "ALTUL"
        self.scrie_stare(st)
        rc, out = self.ruleaza("debloat", "--nivel", "1", intrare="n\n")
        self.assertEqual(rc, 1)
        self.assertEqual(self.dezactivate(), set())


class TestLauncher(BazaTest):
    def test_fara_launcher_alternativ(self):
        rc, out = self.ruleaza("launcher")
        self.assertEqual(rc, 1)
        self.assertIn("Projectivy Launcher", out)
        self.assertEqual(self.stare()["home"], GOOGLE_HOME)


class TestRestaurare(BazaTest):
    def test_restaurare_din_jurnal_in_ordine_inversa(self):
        self.ruleaza("debloat", "--nivel", "1", intrare="d\n" * 10)
        self.assertTrue(self.dezactivate())
        rc, out = self.ruleaza("restaurare", intrare="d\n")
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.dezactivate(), set())
        enable = [c for c in self.comenzi_shell() if c.startswith("pm enable")]
        self.assertTrue(enable[0].endswith("tv.inscape.tvclient.inscapeacr"))
        rc, out = self.ruleaza("restaurare")
        self.assertIn("Nu am ce reactiva", out)

    def test_restaurare_toate_listele(self):
        st = self.stare()
        for p in ("com.ted.android.tv", "org.droidtv.gel", "com.google.android.tvlauncher"):
            st["packages"][p]["enabled"] = False
        self.scrie_stare(st)
        rc, out = self.ruleaza("restaurare", "--toate-listele", intrare="d\n")
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.dezactivate(), set())

    def test_restaurare_un_pachet(self):
        self.ruleaza("debloat", "--nivel", "1", intrare="d\n" * 10)
        rc, out = self.ruleaza("restaurare", "--pachet", "org.droidtv.gel", intrare="d\n")
        self.assertNotIn("org.droidtv.gel", self.dezactivate())
        self.assertIn("org.droidtv.candeebug", self.dezactivate())


class TestAlte(BazaTest):
    def test_animatii(self):
        rc, out = self.ruleaza("animatii")
        self.assertEqual(set(self.stare()["settings"].values()), {"0.5"})
        rc, out = self.ruleaza("animatii", "--reset")
        self.assertEqual(set(self.stare()["settings"].values()), {"1"})

    def test_curatare_opreste_aplicatia_din_fundal(self):
        self.modifica(cpuinfo="Load: 3\n  78% 2201/de.zdf.android.mediathek: 70% user + 8% kernel\n"
                              "  6% 812/system_server: 4% user + 2% kernel\n"
                              "54% TOTAL: 45% user + 9% kernel + 0% iowait\n")
        rc, out = self.ruleaza("curatare", intrare="d\n")
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.stare()["force_stopped"], ["de.zdf.android.mediathek"])
        self.assertIn("Spațiu eliberat: 500 MB", out)

    def test_fara_adb(self):
        env = dict(os.environ, ADB="/nu/exista", PATH="/nu/exista", TVTOOL_REZULTATE=str(self.rezultate))
        p = subprocess.run([sys.executable, str(TVTOOL), "diagnostic"], capture_output=True, text=True,
                           encoding="utf-8", env=env)
        self.assertEqual(p.returncode, 3)
        self.assertIn("platform-tools", p.stdout)

    def test_cale_adb_explicita_inexistenta(self):
        env = dict(os.environ, TVTOOL_REZULTATE=str(self.rezultate))
        p = subprocess.run([sys.executable, str(TVTOOL), "diagnostic", "--adb", "/nu/exista/adb"],
                           capture_output=True, text=True, encoding="utf-8", env=env)
        self.assertEqual(p.returncode, 3)
        self.assertIn("Nu găsesc adb la calea dată", p.stdout)


if __name__ == "__main__":
    unittest.main()
