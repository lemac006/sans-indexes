#!/usr/bin/env python3
"""tvtool — diagnostic și optimizare pentru televizoarele Philips Android TV de pe platforma
TPM171E (de exemplu 55PUS6482/12, Android TV 8.0, firmware TPM171E_107.001.143.000).

Rulează pe calculatorul tău (Windows, macOS sau Linux) și comunică cu televizorul prin ADB
în rețeaua locală. Nu modifică firmware-ul. Dezactivează pachete numai cu `pm disable-user`,
care se anulează cu `tvtool.py restaurare` sau cu resetarea completă „Reinstalare TV”.

Necesită: Python 3.8+ și Android platform-tools (adb).
"""

from __future__ import annotations

import argparse
import datetime as dt
import os
import re
import shutil
import statistics
import subprocess
import sys
import time
from pathlib import Path

VERSIUNE = "1.0"
ROOT = Path(__file__).resolve().parent
LISTE_DIR = ROOT / "liste"
NIVELURI = {1: "nivel1-sigur.txt", 2: "nivel2-optional.txt", 3: "nivel3-launcher.txt"}
FISIER_PROTEJATE = "protejate.txt"

# Platforma pe care au fost testate listele (citit de pe 6 televizoare TPM171E).
PLATFORMA_DEVICE = "PH7M_EU_5596"
PLATFORMA_SDK = "26"
ULTIMUL_FIRMWARE = "107.001.143"

LAUNCHER_GOOGLE = "com.google.android.tvlauncher"
RECOMANDARI = {
    "com.google.android.tvrecommendations",
    "com.google.android.leanbacklauncher.recommendations",
}
NU_SUNT_LAUNCHERE = {
    LAUNCHER_GOOGLE,
    "com.google.android.leanbacklauncher",
    "android",
    "com.android.tv.settings",
    "com.android.settings",
}
PREFIXE_PROTEJATE = ("android.", "com.android.", "com.mediatek.", "org.droidtv.ambi", "org.droidtv.hue")
PERMISIUNE_TV_INPUT = "android.permission.TV_INPUT_HARDWARE"
ANIMATII = ("window_animation_scale", "transition_animation_scale", "animator_duration_scale")
CAI_EMMC = (
    "/sys/block/mmcblk0/device",
    "/sys/class/mmc_host/mmc0/mmc0:0001",
    "/sys/bus/mmc/devices/mmc0:0001",
)

RE_PACHET = re.compile(r"[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z0-9_]+)+")
RE_COMPONENTA = re.compile(r"([A-Za-z][\w.]*)/([\w.$]+)")
RE_EROARE_STOCARE = re.compile(
    r"mmc\d*:.*(error|timeout|fail)|I/O error|EXT4-fs (error|warning)|blk_update_request|Buffer I/O",
    re.IGNORECASE,
)

MESAJ_ADB_LIPSA = """\
Nu găsesc programul adb.
  1. Descarcă „SDK Platform-Tools” de la https://developer.android.com/tools/releases/platform-tools
  2. Dezarhivează-l lângă acest script, astfel încât să existe folderul „platform-tools”.
  (Sau pune adb în PATH, sau dă calea cu --adb. Pe Mac cu Homebrew: brew install --cask android-platform-tools)"""

MESAJ_MAC_RETEA_LOCALA = """\
  - Pe Mac (macOS 15 sau mai nou), Terminalul are nevoie de permisiunea pentru rețeaua locală:
    Setări sistem > Confidențialitate și securitate > Rețea locală > activează Terminal."""

MESAJ_NEAUTORIZAT = """\
Televizorul nu a autorizat încă acest calculator.
  1. Uită-te la televizor: dacă apare „Permiteți depanarea USB?”, bifează „Permite întotdeauna” și apasă OK.
  2. Dacă fereastra nu apare: în Opțiuni dezvoltator alege „Revocă autorizațiile de depanare USB”,
     oprește și pornește „Depanare USB”, apoi scoate televizorul din priză 1 minut (nu doar standby).
  3. Rulează din nou comanda."""

MESAJ_FARA_CONEXIUNE = """\
Nu mă pot conecta la televizor.
  - Verifică IP-ul: Setări > Rețea > Vizualizare setări rețea (calculatorul și TV-ul în aceeași rețea).
  - Activează „Depanare USB” în Opțiuni dezvoltator (pe acest TV deschide și portul de rețea 5555).
  - Portul se deschide doar după o repornire reală: Setări Android > Despre > Repornire, sau scos din priză."""


# --------------------------------------------------------------------------- utilitare


def acum() -> str:
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def marcaj_timp() -> str:
    return dt.datetime.now().strftime("%Y%m%d-%H%M%S")


def dosar_rezultate() -> Path:
    d = Path(os.environ.get("TVTOOL_REZULTATE", str(ROOT / "rezultate")))
    d.mkdir(parents=True, exist_ok=True)
    return d


def intreaba(text: str, optiuni: str = "dn", implicit: str = "n") -> str:
    """Întreabă utilizatorul; Enter sau sfârșitul intrării înseamnă răspunsul implicit."""
    while True:
        try:
            raspuns = input(text).strip().lower()
        except EOFError:
            print()
            return implicit
        if not raspuns:
            return implicit
        if raspuns[0] in optiuni:
            return raspuns[0]
        print(f"    Răspunde cu una dintre literele: {', '.join(optiuni)}")


def citeste_lista(cale: Path) -> list[tuple[str, str]]:
    """Citește o listă „pachet  # descriere”; liniile goale și cele cu # la început sunt ignorate."""
    rezultat = []
    for nr, linie in enumerate(cale.read_text(encoding="utf-8").splitlines(), 1):
        continut, _, comentariu = linie.partition("#")
        pachet = continut.strip()
        if not pachet:
            continue
        if not RE_PACHET.fullmatch(pachet):
            raise SystemExit(f"{cale.name}, linia {nr}: „{pachet}” nu arată ca un nume de pachet Android.")
        rezultat.append((pachet, comentariu.strip()))
    return rezultat


def e_protejat(pachet: str, protejate: set[str]) -> bool:
    return pachet == "android" or pachet in protejate or pachet.startswith(PREFIXE_PROTEJATE)


def numar_kb(meminfo: str, cheie: str) -> int | None:
    m = re.search(rf"^{cheie}:\s+(\d+)\s*kB", meminfo, re.MULTILINE)
    return int(m.group(1)) if m else None


def parseaza_df(text: str) -> tuple[int, int] | None:
    """Întoarce (total_kb, liber_kb) pentru /data din ieșirea `df -k`."""
    for linie in text.splitlines():
        campuri = linie.split()
        if len(campuri) >= 6 and campuri[-1] == "/data":
            try:
                return int(campuri[1]), int(campuri[3])
            except ValueError:
                return None
    return None


def versiuni_firmware(text: str) -> list[str]:
    """Numere de firmware Philips (ex. 107.001.143.000), fără să le confunde cu adrese IP."""
    gasite = set(re.findall(r"TPM\w*?[._](\d{3}\.\d{3}\.\d{3}\.\d{3})", text))
    if not gasite:
        gasite = {
            v for v in re.findall(r"(?<![\d.])(\d{3}\.\d{3}\.\d{3}\.\d{3})(?![\d.])", text)
            if any(grup.startswith("0") for grup in v.split("."))
        }
    return sorted(gasite)


def componente(text: str) -> list[str]:
    """Extrage componentele „pachet/Activitate” din ieșirea `cmd package query-*/resolve-*`."""
    gasite: list[str] = []
    ultimul_nume = None
    for linie in text.splitlines():
        s = linie.strip()
        m = RE_COMPONENTA.fullmatch(s)
        if m:
            gasite.append(s)
            continue
        # format detaliat (fără --brief): „name=...” urmat de „packageName=...”
        m = re.match(r"name=(\S+)$", s)
        if m:
            ultimul_nume = m.group(1)
            continue
        m = re.match(r"packageName=(\S+)$", s)
        if m and ultimul_nume:
            gasite.append(f"{m.group(1)}/{ultimul_nume}")
            ultimul_nume = None
    return list(dict.fromkeys(gasite))


# --------------------------------------------------------------------------- ADB


class Adb:
    def __init__(self, exe: str, serial: str | None = None):
        self.exe = exe
        self.serial = serial

    def run(self, *argumente: str, timeout: int = 60, cu_serial: bool = True) -> tuple[int, str]:
        cmd = [self.exe]
        if cu_serial and self.serial:
            cmd += ["-s", self.serial]
        cmd += list(argumente)
        try:
            p = subprocess.run(
                cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout
            )
        except subprocess.TimeoutExpired:
            return 124, f"(timp depășit după {timeout} s)"
        except OSError as e:
            return 127, f"(nu pot porni adb: {e})"
        return p.returncode, (p.stdout + p.stderr).replace("\r\n", "\n")

    def sh(self, comanda: str, timeout: int = 60) -> tuple[int, str]:
        return self.run("shell", comanda, timeout=timeout)

    def prop(self, nume: str) -> str:
        return self.sh(f"getprop {nume}")[1].strip()

    def pachete(self, filtru: str = "") -> set[str]:
        _, out = self.sh(f"pm list packages {filtru}".strip())
        return {l[len("package:"):].strip() for l in out.splitlines() if l.startswith("package:")}

    def stare(self) -> str:
        rc, out = self.run("get-state", timeout=15)
        text = out.strip().lower()
        if rc == 0 and text.endswith("device"):
            return "device"
        if "unauthorized" in text:
            return "unauthorized"
        if "offline" in text:
            return "offline"
        return "absent"


def cai_adb_obisnuite(platforma: str = sys.platform) -> list[str]:
    """Locuri unde adb ajunge des fără să fie în PATH (Homebrew, Android Studio)."""
    if platforma == "darwin":
        return [
            "/opt/homebrew/bin/adb",  # Homebrew pe Apple Silicon
            "/usr/local/bin/adb",     # Homebrew pe Intel
            str(Path.home() / "Library/Android/sdk/platform-tools/adb"),
        ]
    if platforma.startswith("win"):
        local = os.environ.get("LOCALAPPDATA", "")
        return [str(Path(local) / "Android/Sdk/platform-tools/adb.exe")] if local else []
    return [str(Path.home() / "Android/Sdk/platform-tools/adb")]


def gaseste_adb(cale: str | None) -> str:
    if cale:
        if Path(cale).is_file():
            return cale
        print(f"Nu găsesc adb la calea dată: {cale}")
        raise SystemExit(3)
    candidati = [c for c in (os.environ.get("ADB"),) if c]
    exe = "adb.exe" if os.name == "nt" else "adb"
    candidati.append(str(ROOT / "platform-tools" / exe))
    for c in candidati:
        if Path(c).is_file():
            return c
    din_path = shutil.which("adb")
    if din_path:
        return din_path
    for c in cai_adb_obisnuite():
        if Path(c).is_file():
            return c
    print(MESAJ_ADB_LIPSA)
    raise SystemExit(3)


def mesaj_fara_conexiune() -> str:
    return MESAJ_FARA_CONEXIUNE + ("\n" + MESAJ_MAC_RETEA_LOCALA if sys.platform == "darwin" else "")


def normalizeaza_tv(tv: str) -> str:
    return tv if ":" in tv else f"{tv}:5555"


def fisier_ultimul_tv() -> Path:
    return dosar_rezultate() / "ultimul-tv.txt"


def reconecteaza(adb: Adb) -> str:
    """După o repornire a TV-ului, ADB rămâne des „offline”; deconectarea înainte de conectare rezolvă."""
    adb.run("disconnect", adb.serial, cu_serial=False, timeout=15)
    return adb.run("connect", adb.serial, cu_serial=False, timeout=20)[1]


def alege_dispozitiv(exe: str, tv: str | None) -> Adb:
    if not tv:
        tv = os.environ.get("TVTOOL_TV")
    if not tv and fisier_ultimul_tv().is_file():
        tv = fisier_ultimul_tv().read_text(encoding="utf-8").strip() or None

    if tv:
        adb = Adb(exe, normalizeaza_tv(tv))
        if adb.stare() in ("absent", "offline"):
            reconecteaza(adb)
    else:
        _, out = Adb(exe).run("devices", cu_serial=False, timeout=15)
        linii = [l.split() for l in out.splitlines()[1:] if l.strip() and not l.startswith("*")]
        conectate = [c[0] for c in linii if len(c) >= 2 and c[1] == "device"]
        if len(conectate) != 1:
            print("Nu știu la ce televizor să mă conectez. Rulează întâi:  tvtool.py conectare <IP-ul televizorului>")
            raise SystemExit(2)
        adb = Adb(exe, conectate[0])

    stare = adb.stare()
    if stare == "unauthorized":
        print(MESAJ_NEAUTORIZAT)
        raise SystemExit(2)
    if stare != "device":
        print(mesaj_fara_conexiune())
        raise SystemExit(2)
    return adb


def verifica_platforma(adb: Adb) -> bool:
    device = adb.prop("ro.product.device")
    sdk = adb.prop("ro.build.version.sdk")
    if device == PLATFORMA_DEVICE and sdk == PLATFORMA_SDK:
        print(f"Platformă confirmată: {device}, Android SDK {sdk} (TPM171E, aceeași cu cea pe care au fost testate listele).")
        return True
    print(f"ATENȚIE: televizorul raportează device={device or '?'}, SDK={sdk or '?'}.")
    print(f"Listele au fost testate pe {PLATFORMA_DEVICE} / SDK {PLATFORMA_SDK}. Pe alt firmware pot exista diferențe.")
    return intreaba("Continui oricum? [d]a / [n]u: ") == "d"


# --------------------------------------------------------------------------- jurnal și copii de siguranță


def fisier_jurnal() -> Path:
    return dosar_rezultate() / "jurnal-modificari.txt"


def scrie_jurnal(actiune: str, tinta: str, detalii: str = "") -> None:
    with fisier_jurnal().open("a", encoding="utf-8") as f:
        f.write(f"{acum()}\t{actiune}\t{tinta}\t{detalii}\n")


def dezactivate_de_script() -> list[str]:
    """Pachetele dezactivate de tvtool și nereactivate încă, în ordinea dezactivării."""
    if not fisier_jurnal().is_file():
        return []
    ordine: list[str] = []
    for linie in fisier_jurnal().read_text(encoding="utf-8").splitlines():
        campuri = linie.split("\t")
        if len(campuri) < 3:
            continue
        actiune, pachet = campuri[1], campuri[2]
        if actiune == "DEZACTIVAT":
            if pachet in ordine:
                ordine.remove(pachet)
            ordine.append(pachet)
        elif actiune == "REACTIVAT" and pachet in ordine:
            ordine.remove(pachet)
    return ordine


def copie_de_siguranta(adb: Adb) -> Path:
    d = dosar_rezultate() / f"backup-{marcaj_timp()}"
    d.mkdir(parents=True, exist_ok=True)
    for nume, comanda in (
        ("pachete-toate.txt", "pm list packages"),
        ("pachete-dezactivate.txt", "pm list packages -d"),
        ("pachete-sistem.txt", "pm list packages -s"),
        ("pachete-instalate-de-tine.txt", "pm list packages -3"),
        ("getprop.txt", "getprop"),
    ):
        (d / nume).write_text(adb.sh(comanda)[1], encoding="utf-8")
    animatii = "".join(f"{k}={adb.sh(f'settings get global {k}')[1].strip()}\n" for k in ANIMATII)
    (d / "animatii.txt").write_text(animatii, encoding="utf-8")
    return d


# --------------------------------------------------------------------------- launcher


def home_curent(adb: Adb) -> str | None:
    rc, out = adb.sh(
        "cmd package resolve-activity --brief -a android.intent.action.MAIN -c android.intent.category.HOME"
    )
    if rc != 0:
        return None
    gasite = componente(out)
    return gasite[-1] if gasite else None


def launchere_alternative(adb: Adb) -> list[str]:
    _, out = adb.sh(
        "cmd package query-activities --brief -a android.intent.action.MAIN -c android.intent.category.HOME"
    )
    rezultat = []
    for comp in componente(out):
        pachet = comp.split("/")[0]
        if pachet in NU_SUNT_LAUNCHERE or pachet.startswith("org.droidtv."):
            continue
        rezultat.append(comp)
    return rezultat


def home_a_fost_inlocuit(adb: Adb) -> tuple[bool, str]:
    comp = home_curent(adb)
    if not comp:
        return False, "nu pot afla ce deschide butonul Home. Rulează întâi:  tvtool.py launcher"
    pachet = comp.split("/")[0]
    if pachet in NU_SUNT_LAUNCHERE or pachet.startswith("org.droidtv."):
        return False, (
            f"butonul Home încă duce la {comp}. Instalează Projectivy Launcher sau FLauncher din Play Store "
            "și rulează:  tvtool.py launcher"
        )
    return True, f"butonul Home duce la {comp}, deci pot dezactiva launcherul Google."


def furnizori_intrari_tv(adb: Adb) -> set[str] | None:
    """Pachetele care furnizează intrări TV (tuner, HDMI). None dacă nu se poate afla."""
    rc, out = adb.sh("cmd package query-services --brief -a android.media.tv.TvInputService")
    if rc != 0:
        return None
    pachete = set(re.findall(r"packageName=([\w.]+)", out))
    pachete |= {c.split("/")[0] for c in componente(out)}
    return pachete or None


# --------------------------------------------------------------------------- comenzi


def cmd_conectare(exe: str, args: argparse.Namespace) -> int:
    serial = normalizeaza_tv(args.ip)
    adb = Adb(exe, serial)
    print(reconecteaza(adb).strip())
    stare = adb.stare()
    if stare == "unauthorized":
        print(MESAJ_NEAUTORIZAT)
        return 2
    if stare != "device":
        print(mesaj_fara_conexiune())
        return 2
    fisier_ultimul_tv().write_text(serial + "\n", encoding="utf-8")
    model = adb.prop("ro.product.model")
    versiune = adb.prop("ro.build.version.release")
    print(f"Conectat la {serial}: {model or 'televizor'} cu Android {versiune or '?'}.")
    print("Comenzile următoare vor folosi automat acest televizor. Pasul următor:  tvtool.py diagnostic")
    return 0


def cmd_diagnostic(adb: Adb, args: argparse.Namespace) -> int:
    brut: list[str] = []
    concluzii: list[tuple[str, str, bool]] = []  # (nivel, text, e_hardware)

    def sectiune(titlu: str, comanda: str, timeout: int = 60) -> tuple[int, str]:
        rc, out = adb.sh(comanda, timeout=timeout)
        brut.append(f"===== {titlu} =====\n$ adb shell {comanda}   (cod ieșire {rc})\n{out.rstrip()}\n")
        return rc, out

    def nota(nivel: str, text: str, hardware: bool = False) -> None:
        concluzii.append((nivel, text, hardware))
        print(f"[{nivel}] {text}")

    print("Rulez diagnosticul. Doar citesc, nu modific nimic pe televizor.\n")

    # 1. Identitate și versiune
    chei = (
        "ro.product.manufacturer", "ro.product.model", "ro.product.device", "ro.build.version.release",
        "ro.build.version.sdk", "ro.build.version.incremental", "ro.build.version.security_patch",
        "ro.build.fingerprint", "ro.product.cpu.abi", "ro.board.platform",
    )
    proprietati = {k: adb.prop(k) for k in chei}
    brut.append("===== Identitate =====\n" + "".join(f"{k} = {v}\n" for k, v in proprietati.items()))
    if proprietati["ro.product.device"] == PLATFORMA_DEVICE and proprietati["ro.build.version.sdk"] == PLATFORMA_SDK:
        nota("OK", f"Platformă TPM171E confirmată ({PLATFORMA_DEVICE}, Android 8.0).")
    else:
        nota("ATENȚIE", f"Platformă neașteptată: {proprietati['ro.product.device'] or '?'}, SDK "
                        f"{proprietati['ro.build.version.sdk'] or '?'}. Listele de pachete au fost testate pe {PLATFORMA_DEVICE}.")
    nota("INFO", f"Android {proprietati['ro.build.version.release'] or '?'}, patch de securitate "
                 f"{proprietati['ro.build.version.security_patch'] or '?'}, arhitectură {proprietati['ro.product.cpu.abi'] or '?'}.")

    _, toate_prop = sectiune("Toate proprietățile (getprop)", "getprop")
    versiuni = versiuni_firmware(toate_prop)
    if any(v.startswith(ULTIMUL_FIRMWARE) for v in versiuni):
        nota("OK", f"Firmware-ul este ultima versiune ({ULTIMUL_FIRMWARE}.000).")
    elif versiuni:
        nota("ATENȚIE", f"Versiuni găsite: {', '.join(versiuni)}. Ultima este TPM171E_{ULTIMUL_FIRMWARE}.000 — "
                        "verifică în Setări > Actualizare software și actualizează prin USB dacă e mai veche.")
    else:
        nota("INFO", f"Nu am găsit numărul de firmware. Verifică-l în Setări > Actualizare software > "
                     f"Informații software curent (ultima versiune: TPM171E_{ULTIMUL_FIRMWARE}.000).")

    # 2. Memorie RAM
    _, meminfo = sectiune("Memorie (/proc/meminfo)", "cat /proc/meminfo")
    total = numar_kb(meminfo, "MemTotal")
    disponibil = numar_kb(meminfo, "MemAvailable")
    if total:
        nota("INFO", f"RAM total văzut de sistem: {total // 1024} MB.")
    if disponibil is not None:
        mb = disponibil // 1024
        if mb < 250:
            nota("PROBLEMĂ", f"RAM disponibil: doar {mb} MB. Android închide și repornește aplicații continuu — "
                             "aici debloat-ul și un launcher mai ușor ajută cel mai mult.")
        elif mb < 500:
            nota("ATENȚIE", f"RAM disponibil: {mb} MB (puțin; ideal peste 500 MB).")
        else:
            nota("OK", f"RAM disponibil: {mb} MB.")
    sectiune("Memorie pe procese (dumpsys meminfo)", "dumpsys meminfo", timeout=120)

    # 3. Spațiu de stocare
    _, df = sectiune("Spațiu /data (df -k)", "df -k /data")
    spatiu = parseaza_df(df)
    liber_mb = None
    if spatiu:
        total_kb, liber_kb = spatiu
        liber_mb = liber_kb // 1024
        procent = 100 * liber_kb / total_kb if total_kb else 0
        text = f"Spațiu liber: {liber_mb / 1024:.1f} GB din {total_kb / 1024 / 1024:.1f} GB ({procent:.0f}%)."
        if procent < 10:
            nota("PROBLEMĂ", text + " Sub 10% liber încetinește puternic memoria eMMC — rulează `tvtool.py curatare`.")
        elif procent < 20:
            nota("ATENȚIE", text)
        else:
            nota("OK", text)

    # 4. Latența de scriere (măsurată de Android)
    latente = []
    for i in range(3):
        _, ds = sectiune(f"dumpsys diskstats (măsurarea {i + 1})", "dumpsys diskstats")
        m = re.search(r"Latency:\s*(\d+)\s*ms", ds)
        if m:
            latente.append(int(m.group(1)))
    if latente:
        mediana = statistics.median(latente)
        text = f"Latența de scriere a memoriei interne: {', '.join(map(str, latente))} ms (mediana {mediana:g} ms)."
        if mediana >= 150:
            nota("PROBLEMĂ", text + " Foarte mare: memoria eMMC pare uzată/lentă.", hardware=True)
        elif mediana >= 30:
            nota("ATENȚIE", text + " Peste normal (o memorie sănătoasă are de obicei sub 30 ms).", hardware=True)
        else:
            nota("OK", text)
    else:
        nota("INFO", "Android nu a raportat latența de scriere (dumpsys diskstats).")

    # 5. Uzura eMMC (registrele standard; deseori inaccesibile fără root)
    uzura_citita = False
    for baza in CAI_EMMC:
        _, life = adb.sh(f"cat {baza}/life_time 2>/dev/null")
        valori = [int(v, 16) for v in re.findall(r"0x([0-9a-fA-F]+)", life)]
        if not valori:
            continue
        uzura_citita = True
        _, eol = adb.sh(f"cat {baza}/pre_eol_info 2>/dev/null")
        _, nume = adb.sh(f"cat {baza}/name 2>/dev/null")
        brut.append(f"===== Uzura eMMC ({baza}) =====\nlife_time = {life.strip()}\npre_eol_info = {eol.strip()}\nname = {nume.strip()}\n")
        cea_mai_mare = max(valori)
        if cea_mai_mare >= 11:
            descriere = "durata de viață estimată a fost DEPĂȘITĂ"
        else:
            descriere = f"{(cea_mai_mare - 1) * 10}–{cea_mai_mare * 10}% din durata de viață consumată"
        m_eol = re.search(r"0x([0-9a-fA-F]+)", eol)
        val_eol = int(m_eol.group(1), 16) if m_eol else 0
        text = f"Uzura eMMC ({nume.strip() or 'cip necunoscut'}): {descriere}; pre_eol_info={val_eol or '?'}."
        if cea_mai_mare >= 9 or val_eol >= 2:
            nota("PROBLEMĂ", text + " Memoria se apropie de sfârșitul vieții.", hardware=True)
        elif cea_mai_mare >= 7:
            nota("ATENȚIE", text, hardware=True)
        else:
            nota("OK", text + " (Atenție: o valoare bună nu garantează sănătatea memoriei.)")
        break
    if not uzura_citita:
        nota("INFO", "Registrele de uzură eMMC nu sunt accesibile fără root (normal pe acest TV). "
                     "Contează latența de mai sus și testul de scriere (--test-scriere).")

    # 6. Test de scriere (opțional)
    if args.test_scriere:
        if liber_mb is not None and liber_mb < 600:
            nota("INFO", "Sar testul de scriere: sub 600 MB liberi.")
        else:
            print("Test de scriere: scriu 128 MB în /data/local/tmp și îi șterg imediat...")
            fisier = "/data/local/tmp/tvtool-test"
            t0 = time.monotonic()
            rc, out = adb.sh(f"dd if=/dev/zero of={fisier} bs=1048576 count=128 conv=fsync 2>&1", timeout=600)
            durata = time.monotonic() - t0
            if rc != 0 and "conv" in out.lower():
                t0 = time.monotonic()
                rc, out = adb.sh(f"dd if=/dev/zero of={fisier} bs=1048576 count=128 2>&1 && sync", timeout=600)
                durata = time.monotonic() - t0
            adb.sh(f"rm -f {fisier}")
            brut.append(f"===== Test de scriere =====\n(cod {rc}, {durata:.1f} s)\n{out.rstrip()}\n")
            if rc == 0 and durata > 0:
                viteza = 128 / durata
                text = f"Viteză de scriere: {viteza:.1f} MB/s."
                if viteza > 300:
                    nota("INFO", text + " Nerealist pentru eMMC (datele au rămas în cache); ignoră testul.")
                elif viteza < 8:
                    nota("PROBLEMĂ", text + " Foarte mică pentru eMMC: memorie uzată.", hardware=True)
                elif viteza < 20:
                    nota("ATENȚIE", text + " Sub ce ar trebui să facă un eMMC sănătos.", hardware=True)
                else:
                    nota("OK", text)
            else:
                nota("INFO", "Testul de scriere nu a reușit; vezi detaliile în raport.")

    # 7. Erori de stocare în jurnale
    erori: list[str] = []
    for titlu, comanda in (("logcat", "logcat -d -t 20000"), ("dmesg", "dmesg")):
        rc, out = adb.sh(comanda, timeout=120)
        potriviri = [l for l in out.splitlines() if RE_EROARE_STOCARE.search(l)]
        stare = f"{len(potriviri)} linii suspecte" if rc == 0 else f"inaccesibil (cod {rc})"
        brut.append(f"===== Erori de stocare în {titlu}: {stare} =====\n" + "\n".join(potriviri[-50:]) + "\n")
        erori += potriviri
    if erori:
        nota("PROBLEMĂ", f"{len(erori)} mesaje de eroare de stocare în jurnalele sistemului (vezi raportul). "
                         "Semn de memorie eMMC defectă.", hardware=True)
    else:
        nota("OK", "Nicio eroare de stocare în jurnalele accesibile.")

    # 8. Procesor
    _, cpu = sectiune("Procesor (dumpsys cpuinfo)", "dumpsys cpuinfo")
    sectiune("Procese (top)", "top -n 1 -m 20", timeout=30)
    m_total = re.search(r"([\d.]+)%\s+TOTAL", cpu)
    m_iowait = re.search(r"TOTAL:.*?([\d.]+)%\s+iowait", cpu)
    consumatori = re.findall(r"^\s*([\d.]+)%\s+\d+/([^:\s]+):", cpu, re.MULTILINE)
    if m_total:
        incarcare = float(m_total.group(1))
        primii = ", ".join(f"{nume} {p}%" for p, nume in consumatori[:3])
        if incarcare >= 40:
            nota("ATENȚIE", f"Procesorul e ocupat {incarcare:g}% fără să faci nimic. Cei mai mari consumatori: {primii}. "
                            "Rulează `tvtool.py curatare`.")
        else:
            nota("OK", f"Încărcarea procesorului: {incarcare:g}% ({primii}).")
    if m_iowait and float(m_iowait.group(1)) >= 10:
        nota("ATENȚIE", f"Procesorul așteaptă după memoria internă {m_iowait.group(1)}% din timp (iowait).", hardware=True)
    sectiune("Timp de la pornire (uptime)", "uptime")

    # 9. Pachete și animații
    toate = adb.pachete()
    dezactivate = adb.pachete("-d")
    ale_tale = adb.pachete("-3")
    nota("INFO", f"{len(toate)} pachete instalate ({len(ale_tale)} instalate de tine), {len(dezactivate)} dezactivate.")
    animatii = {k: adb.sh(f"settings get global {k}")[1].strip() for k in ANIMATII}
    nota("INFO", "Animații: " + ", ".join(f"{k.split('_')[0]}={v}" for k, v in animatii.items()))

    # Verdict
    probleme_hw = [t for n, t, hw in concluzii if hw and n == "PROBLEMĂ"]
    atentii_hw = [t for n, t, hw in concluzii if hw and n == "ATENȚIE"]
    probleme_sw = [t for n, t, hw in concluzii if not hw and n in ("PROBLEMĂ", "ATENȚIE")]
    print()
    if probleme_hw:
        verdict = ("VERDICT: indicii clare de memorie internă (eMMC) uzată. Debloat-ul poate ajuta puțin, dar nu repară "
                   "hardware-ul. Soluția recomandată: un box extern pe HDMI (vezi README, „Varianta C”).")
    elif atentii_hw:
        verdict = ("VERDICT: memoria internă pare mai lentă decât normal. Încearcă debloat-ul (nivel 1, apoi launcher), "
                   "dar dacă nu simți diferența într-o săptămână, treci la un box extern.")
    elif probleme_sw:
        verdict = ("VERDICT: problemele găsite sunt de software (RAM/spațiu/procesor). Debloat-ul, launcherul nou și "
                   "curățarea au șanse reale să ajute.")
    else:
        verdict = ("VERDICT: nu am găsit o cauză clară. Fă și „testul offline” din README ca să separi "
                   "hardware-ul de aplicații.")
    print(verdict)

    cale = dosar_rezultate() / f"diagnostic-{marcaj_timp()}.txt"
    antet = [
        f"tvtool {VERSIUNE} — raport de diagnostic",
        f"Data: {acum()}",
        f"Televizor: {adb.serial}",
        "",
        "CONCLUZII",
        *[f"[{n}] {t}" for n, t, _ in concluzii],
        "",
        verdict,
        "",
        "DATE BRUTE",
        "",
    ]
    cale.write_text("\n".join(antet) + "\n".join(brut), encoding="utf-8")
    print(f"\nRaportul complet a fost salvat în: {cale}")
    return 0


def cmd_debloat(adb: Adb, args: argparse.Namespace) -> int:
    if not verifica_platforma(adb):
        return 1
    protejate = {p for p, _ in citeste_lista(LISTE_DIR / FISIER_PROTEJATE)}
    lista = citeste_lista(LISTE_DIR / NIVELURI[args.nivel])
    print(f"\nNivelul {args.nivel}: {len(lista)} pachete în {NIVELURI[args.nivel]}.")
    print("Te întreb pentru fiecare. Enter = nu. Totul se poate anula cu:  tvtool.py restaurare\n")

    copie = copie_de_siguranta(adb)
    print(f"Am salvat starea actuală în: {copie}\n")

    instalate = adb.pachete()
    dezactivate = adb.pachete("-d")
    furnizori: set[str] | None = None
    furnizori_cititi = False
    facute: list[str] = []

    for i, (pachet, descriere) in enumerate(lista, 1):
        print(f"[{i}/{len(lista)}] {pachet}" + (f" — {descriere}" if descriere else ""))
        if pachet not in instalate:
            print("    nu există pe acest televizor, trec mai departe.")
            continue
        if pachet in dezactivate:
            print("    e deja dezactivat.")
            continue
        if pachet != LAUNCHER_GOOGLE and e_protejat(pachet, protejate):
            print("    PROTEJAT: nu îl dezactivez (e esențial pentru TV). Scoate-l din listă.")
            continue
        if pachet in RECOMANDARI and LAUNCHER_GOOGLE not in dezactivate:
            print(f"    sar: întâi trebuie dezactivat launcherul Google ({LAUNCHER_GOOGLE}).")
            continue
        if pachet == LAUNCHER_GOOGLE:
            ok, mesaj = home_a_fost_inlocuit(adb)
            print(f"    {'' if ok else 'sar: '}{mesaj}")
            if not ok:
                continue
        _, detalii = adb.sh(f"dumpsys package {pachet}")
        if PERMISIUNE_TV_INPUT in detalii:
            if not furnizori_cititi:
                furnizori = furnizori_intrari_tv(adb)
                furnizori_cititi = True
            if furnizori is None:
                print("    sar: are acces la intrările TV și nu pot verifica cine furnizează tunerul/HDMI.")
                continue
            lista_furnizori = ", ".join(sorted(furnizori))
            if pachet in furnizori:
                print("    PROTEJAT: furnizează o intrare TV (tuner/HDMI).")
                continue
            if not args.permite_tvinput:
                print(f"    sar: cere acces la intrările TV. Nu furnizează nicio intrare (furnizori: {lista_furnizori}),")
                print("    dar îl dezactivez doar dacă rulezi cu --permite-tvinput.")
                continue
            print(f"    verificat: nu furnizează intrări TV (furnizori: {lista_furnizori}).")

        raspuns = intreaba("    Dezactivez? [d]a / [n]u / [s]top: ", "dns", "n")
        if raspuns == "s":
            print("    M-am oprit la cererea ta.")
            break
        if raspuns != "d":
            continue
        _, out = adb.sh(f"pm disable-user --user 0 {pachet}")
        if "disabled-user" in out:
            print("    dezactivat.")
            scrie_jurnal("DEZACTIVAT", pachet, descriere)
            facute.append(pachet)
            dezactivate.add(pachet)
        else:
            print(f"    EROARE: {out.strip()}")

    if not facute:
        print("\nNu am dezactivat nimic.")
        return 0

    print(f"\nAștept {args.pauza} secunde ca Android să scrie modificările pe disc. NU opri televizorul acum...")
    time.sleep(args.pauza)
    confirmate = adb.pachete("-d")
    nesalvate = [p for p in facute if p not in confirmate]
    if nesalvate:
        print(f"ATENȚIE: nu apar încă drept dezactivate: {', '.join(nesalvate)}. Mai așteaptă și rulează din nou.")
    print(f"\nAm dezactivat {len(facute)} pachete. Acum:")
    print("  1. Repornește televizorul din meniu: Setări Android > Despre > Repornire (nu doar standby).")
    print("  2. Verifică: butonul Home, butonul Sources (HDMI), canalele TV, Ambilight, Netflix/YouTube, volumul.")
    print("  3. Dacă ceva nu merge:  tvtool.py restaurare   (sau doar unul:  tvtool.py restaurare --pachet NUME)")
    if args.nivel == 1:
        print("  Următorul pas, opțional:  tvtool.py debloat --nivel 2")
    return 0


def cmd_launcher(adb: Adb, args: argparse.Namespace) -> int:
    curent = home_curent(adb)
    print(f"Butonul Home duce acum la: {curent or 'nu pot afla'}")
    alternative = launchere_alternative(adb)
    if not alternative:
        print("\nNu găsesc niciun launcher alternativ instalat.")
        print("Pe televizor, deschide Magazin Play și instalează „Projectivy Launcher” (recomandat) sau „FLauncher”,")
        print("apoi rulează din nou:  tvtool.py launcher")
        return 1
    if len(alternative) == 1:
        alegere = alternative[0]
        if intreaba(f"Setez {alegere} ca ecran principal? [d]a / [n]u: ") != "d":
            return 0
    else:
        print("Launchere găsite:")
        for i, comp in enumerate(alternative, 1):
            print(f"  {i}. {comp}")
        try:
            index = int(input("Numărul launcherului dorit (Enter = renunț): ").strip() or 0)
        except (ValueError, EOFError):
            index = 0
        if not 1 <= index <= len(alternative):
            print("Am renunțat.")
            return 0
        alegere = alternative[index - 1]

    rc, out = adb.sh(f"cmd package set-home-activity {alegere}")
    print(out.strip())
    if rc != 0 or re.search(r"error|exception|unknown", out, re.IGNORECASE):
        print("\nTelevizorul nu a acceptat schimbarea. Alternativă: în setările Projectivy Launcher activează "
              "„Override Home button” (folosește serviciul de accesibilitate). Launcherul Google rămâne activ.")
        return 1
    scrie_jurnal("HOME", alegere, f"inainte: {curent}")
    nou = home_curent(adb)
    if nou and nou.split("/")[0] == alegere.split("/")[0]:
        print(f"\nGata: butonul Home duce acum la {nou}.")
        print("Apasă Home pe telecomandă ca să verifici. Dacă vezi launcherul nou, poți elibera ~100 MB RAM cu:")
        print("  tvtool.py debloat --nivel 3")
        print("Notă: la pornire, televizorul poate deschide tot Live TV sau ultima sursă; asta ține de firmware.")
        return 0
    print(f"\nComanda a rulat, dar Home duce încă la {nou or 'necunoscut'}. Nu dezactiva launcherul Google; folosește "
          "opțiunea „Override Home button” din Projectivy.")
    return 1


def cmd_animatii(adb: Adb, args: argparse.Namespace) -> int:
    valoare = "1" if args.reset else ("0" if args.oprit else "0.5")
    for cheie in ANIMATII:
        vechi = adb.sh(f"settings get global {cheie}")[1].strip()
        rc, out = adb.sh(f"settings put global {cheie} {valoare}")
        stare = "" if rc == 0 else f"   EROARE: {out.strip()}"
        print(f"  {cheie}: {vechi} -> {valoare}{stare}")
        scrie_jurnal("ANIMATIE", cheie, f"{vechi} -> {valoare}")
    if args.oprit:
        print("Pe unele televizoare, animațiile oprite complet strică părți din launcher. "
              "Dacă vezi probleme:  tvtool.py animatii   (0.5x)")
    print("Efectul se vede imediat; dacă nu, repornește televizorul.")
    return 0


def cmd_curatare(adb: Adb, args: argparse.Namespace) -> int:
    print("Golesc cache-urile aplicațiilor (datele, conturile și setările rămân neatinse)...")
    inainte = parseaza_df(adb.sh("df -k /data")[1])
    rc, out = adb.sh("pm trim-caches 999999999999", timeout=300)
    dupa = parseaza_df(adb.sh("df -k /data")[1])
    if rc != 0:
        print(f"  EROARE: {out.strip()}")
    elif inainte and dupa:
        print(f"  Spațiu eliberat: {max(0, dupa[1] - inainte[1]) // 1024} MB "
              f"(liber acum: {dupa[1] / 1024 / 1024:.1f} GB).")
    else:
        print("  Gata.")

    print("\nCaut aplicații care consumă procesor în fundal...")
    _, cpu = adb.sh("dumpsys cpuinfo")
    ale_tale = adb.pachete("-3")
    gasite = []
    for procent, proces in re.findall(r"^\s*([\d.]+)%\s+\d+/([^:\s]+):", cpu, re.MULTILINE):
        pachet = proces.split(":")[0]
        if pachet in ale_tale and float(procent) >= 5 and pachet not in gasite:
            gasite.append(pachet)
            if intreaba(f"  {pachet} folosește {procent}% din procesor. Îl opresc (force-stop)? [d]a / [n]u: ") == "d":
                adb.sh(f"am force-stop {pachet}")
                print("    oprit.")
    if not gasite:
        print("  Nicio aplicație instalată de tine nu consumă procesor acum.")
    print("\nSfat: ieși din aplicații cu Back, nu cu Home. O aplicație lăsată pe pauză poate ține procesorul "
          "ocupat (caz documentat pe un Philips de aceeași generație: 78% CPU).")
    print("Ghidul TV poate ocupa câțiva GB: Setări > Aplicații > Ghid TV > Golire cache.")
    return 0


def cmd_restaurare(adb: Adb, args: argparse.Namespace) -> int:
    if args.pachet:
        tinte = [args.pachet]
    elif args.toate_listele:
        dezactivate = adb.pachete("-d")
        tinte = []
        for nivel in (3, 2, 1):
            for pachet, _ in reversed(citeste_lista(LISTE_DIR / NIVELURI[nivel])):
                if pachet in dezactivate and pachet not in tinte:
                    tinte.append(pachet)
    else:
        tinte = list(reversed(dezactivate_de_script()))
    if not tinte:
        print("Nu am ce reactiva (jurnalul nu conține pachete dezactivate de tvtool).")
        print("Variante:  tvtool.py restaurare --toate-listele   sau   tvtool.py restaurare --pachet NUME")
        return 0
    print("Reactivez:")
    for p in tinte:
        print(f"  {p}")
    if intreaba("Continui? [d]a / [n]u: ") != "d":
        return 0
    erori = 0
    for pachet in tinte:
        _, out = adb.sh(f"pm enable {pachet}")
        if "new state: enabled" in out:
            print(f"  {pachet}: reactivat.")
            scrie_jurnal("REACTIVAT", pachet)
        else:
            erori += 1
            print(f"  {pachet}: EROARE: {out.strip()}")
    print("\nRepornește televizorul. Dacă Home îți arată o listă de launchere, alege-l pe cel dorit.")
    print("Animațiile se resetează separat:  tvtool.py animatii --reset")
    return 1 if erori else 0


# --------------------------------------------------------------------------- program principal


def construieste_parser() -> argparse.ArgumentParser:
    comun = argparse.ArgumentParser(add_help=False)
    comun.add_argument("--tv", help="IP-ul televizorului (implicit: ultimul folosit la „conectare”)")
    comun.add_argument("--adb", help="calea către programul adb")

    p = argparse.ArgumentParser(
        prog="tvtool.py",
        description="Diagnostic și optimizare pentru televizoarele Philips Android TV TPM171E (ex. 55PUS6482/12).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Ordinea recomandată:\n"
            "  tvtool.py conectare 192.168.1.50\n"
            "  tvtool.py diagnostic --test-scriere\n"
            "  tvtool.py debloat --nivel 1\n"
            "  tvtool.py animatii\n"
            "  tvtool.py launcher          (după ce instalezi Projectivy Launcher din Play Store)\n"
            "  tvtool.py debloat --nivel 3\n"
            "  tvtool.py restaurare        (anulează tot ce a făcut tvtool)\n"
        ),
    )
    p.add_argument("--version", action="version", version=f"tvtool {VERSIUNE}")
    sub = p.add_subparsers(dest="comanda", metavar="COMANDĂ")
    sub.required = True

    s = sub.add_parser("conectare", parents=[comun], help="conectează ADB la televizor")
    s.add_argument("ip", help="IP-ul televizorului, de ex. 192.168.1.50")

    s = sub.add_parser("diagnostic", parents=[comun], help="raport doar-citire: RAM, stocare, uzură, procesor")
    s.add_argument("--test-scriere", action="store_true", help="măsoară și viteza de scriere (scrie 128 MB temporar)")

    s = sub.add_parser("debloat", parents=[comun], help="dezactivează pe rând pachetele dintr-o listă")
    s.add_argument("--nivel", type=int, choices=(1, 2, 3), required=True,
                   help="1 = telemetrie (sigur), 2 = aplicații preinstalate, 3 = launcherul Google")
    s.add_argument("--permite-tvinput", action="store_true",
                   help="permite colectorii cu acces la intrările TV, după verificarea că nu furnizează intrări")
    s.add_argument("--pauza", type=int, default=15, help=argparse.SUPPRESS)

    sub.add_parser("launcher", parents=[comun], help="setează Projectivy/FLauncher ca ecran principal")

    s = sub.add_parser("animatii", parents=[comun], help="animații la 0.5x (implicit), oprite sau resetate")
    g = s.add_mutually_exclusive_group()
    g.add_argument("--oprit", action="store_true", help="oprește complet animațiile")
    g.add_argument("--reset", action="store_true", help="readuce animațiile la normal (1x)")

    sub.add_parser("curatare", parents=[comun], help="golește cache-urile și oprește aplicațiile care consumă procesor")

    s = sub.add_parser("restaurare", parents=[comun], help="reactivează ce a dezactivat tvtool")
    g = s.add_mutually_exclusive_group()
    g.add_argument("--pachet", help="reactivează doar acest pachet")
    g.add_argument("--toate-listele", action="store_true",
                   help="reactivează orice pachet din liste/ care e dezactivat, chiar dacă nu apare în jurnal")
    return p


def main(argv: list[str] | None = None) -> int:
    for flux in (sys.stdout, sys.stderr):
        try:
            flux.reconfigure(errors="replace")  # type: ignore[attr-defined]
        except AttributeError:
            pass
    args = construieste_parser().parse_args(argv)
    exe = gaseste_adb(args.adb)
    if args.comanda == "conectare":
        return cmd_conectare(exe, args)
    adb = alege_dispozitiv(exe, args.tv)
    comenzi = {
        "diagnostic": cmd_diagnostic,
        "debloat": cmd_debloat,
        "launcher": cmd_launcher,
        "animatii": cmd_animatii,
        "curatare": cmd_curatare,
        "restaurare": cmd_restaurare,
    }
    return comenzi[args.comanda](adb, args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\nÎntrerupt.")
        sys.exit(130)
