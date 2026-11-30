# Philips 55PUS6482/12: de ce e lent și ce se poate face

Raport de cercetare + unealtă de diagnostic și optimizare (`tvtool.py`). Cercetare făcută pe 30 noiembrie 2026,
pe surse publice: documentația Philips, manualul de service, forumuri (AVForums, XDA, hifi-forum.de,
tweakers.net, hdtv.com.pl, circuitsonline.net), blogul toengel.net (cel mai bun arhivar de firmware Philips)
și proiecte GitHub care au testat debloat-ul pe aceeași platformă.

---

## 1. Pe scurt

**Un sistem de operare nou, instalat pe televizor, nu este realist.** Nu există niciun ROM alternativ pentru
acest televizor. Driverele pentru panou, tuner, intrările HDMI și Ambilight sunt închise (MediaTek/TP Vision).
Orice încercare riscă placa de bază, care costă second-hand 100–130 €. Chiar și un sistem nou reușit ar
pierde tunerul, HDMI-ul și Ambilight-ul. Detalii în [secțiunea 6](#6-de-ce-nu-un-sistem-de-operare-nou).

**Ce funcționează, în ordine:**

| Pas | Ce faci | Cost | Rezultat așteptat |
|---|---|---|---|
| 0 | Verifici firmware-ul și ce resetare ai făcut de fapt | 0 lei, 10 min | Posibil să nu fi făcut niciodată resetarea completă (vezi mai jos) |
| 1 | Testul offline + `tvtool.py diagnostic` | 0 lei, 30–45 min | Afli dacă e problemă de software (se repară) sau de memorie uzată (nu se repară) |
| 2 | Debloat + launcher ușor + animații 0.5x, cu `tvtool.py` | 0 lei, o seară | Meniuri mai rapide; Netflix/YouTube rămân grele (2 GB RAM) |
| 3 | **Box Google TV pe HDMI** (ex. Xiaomi TV Box S gen. 3) | ~330 lei | Sistem modern, rapid, cu actualizări. Televizorul devine doar ecran. Ambilight merge |

**Recomandarea mea:** fă pașii 0–2 (sunt gratuiți și reversibili), dar pregătește-te pentru pasul 3. Boxul extern
este, de fapt, „sistemul de operare nou” pe care îl vrei: Google TV 14, actualizat, rulând pe un procesor
modern. Nu atinge televizorul și îl poți muta oricând pe alt televizor.

> **Descoperire importantă despre resetare.** În meniul Philips, opțiunea **„Setări din fabrică” (Factory settings)
> resetează doar imaginea, sunetul și Ambilight-ul**. Nu șterge aplicațiile, actualizările sau datele. Resetarea
> completă se numește **„Reinstalare TV” (Reinstall TV)**. Dacă ai folosit prima variantă, nu ai resetat de fapt
> nimic din ce contează pentru viteză.
> Sursa: [articolul oficial TP Vision despre tipurile de resetare](https://tpvcrmplus.my.site.com/TPVB2B/s/article/The-different-ways-of-resetting-or-rebooting-the-Philips-Android-TV-explained-1700665128466).

---

## 2. Ce am aflat despre televizorul tău

| | |
|---|---|
| Platformă | TP Vision **TPM171E**, șasiu TPM17.1E LA (aceeași cu seriile 2017 6412, 7502, 8102, 9002 și 2018 7303–8503) |
| Procesor | MediaTek **MT5891** (MT5596), 4 × Cortex-A53 la 1,1 GHz, GPU Mali-T860 MP2 |
| Memorie RAM | ~2 GB DDR3 (≈1,9 GB vizibili de Android) |
| Stocare | **eMMC 16 GB** (Toshiba THGBMHG7C2LBAIL în manualul de service; pe unele plăci Samsung) |
| Android | 6.0 la lansare (2017) → 7.0 (ian. 2018) → **8.0 Oreo** (nov. 2018); spațiul aplicațiilor este pe 32 de biți |
| Ultimul firmware | **TPM171E_107.001.143.000, 7 decembrie 2021**, patch de securitate 2021-01-05. Philips nu a mai publicat nimic din decembrie 2022. Android 9 a fost promis în 2019 și nu a mai apărut niciodată |
| HDMI | **HDMI 1 și 2**: 4K la 60 Hz, HDCP 2.2. HDMI 3 și 4: maxim 4K la 30 Hz |
| HDR | HDR10 și HLG. Fără Dolby Vision și HDR10+ |

Surse: [fișa Philips](https://www.documents.philips.com/assets/20230224/f1889820bad9476f94b3afb3012032f9.pdf),
[manualul de service TPM17.1E LA](https://www.jabse.com/L1BoaWxpcHMvTENEIFRWL1RQTTE3LjFFIGV1L1RQTTE3LjFFIGV1LnBkZg),
[displayspecifications](https://www.displayspecifications.com/en/model/525cab8),
[istoricul software Philips (copie)](https://manuals.plus/m/45971c86f8c528f81f896347b0e90848cec775284862b9513841ee76d7266c81),
[toengel.net: firmware 107.1.143.0](https://toengel.net/philipsblog/2021/12/08/philips-neue-firmware-fuer-2017-2018-2019er-tvs-mit-android-tv-8-oreo-tpm171e-107-1-143-0/),
[toengel.net: Android 9 anunțat](https://toengel.net/philipsblog/2020/08/13/philips-kommt-direkt-android-tv-10-auf-2017er-und-2018er-philips-tvs-tpm171e/).

---

## 3. De ce e lent

1. **2 GB RAM pentru aplicații care au crescut nouă ani.** Play Services, YouTube și launcherul Google (~100 MB)
   sunt mult mai grele decât în 2017. După fiecare resetare, aceleași actualizări se descarcă din nou, deci
   resetarea nu ajută decât câteva zile. Un proprietar de Philips TPM171E a măsurat sub 40 MB RAM liber înainte
   de optimizare ([tfada.fr](https://tfada.fr/en/debloating-my-philips-android-tv/)).
2. **Memoria internă (eMMC) se uzează, iar o resetare nu repară hardware-ul.** Fiecare resetare scrie din nou
   gigaocteți pe ea. Cazuri documentate:
   - **Exact pe modelul tău (55PUS6482/12):** după actualizarea la Oreo a devenit inutilizabil, chiar după resetare.
     Service-ul a schimbat placa de bază, iar tehnicianul a spus că memoria „probabil a murit”
     ([hdtv.com.pl](https://hdtv.com.pl/threads/philips-55pus6482-12-problemy-po-aktualizacji-do-oreo.142109/)).
   - **49PUS6482/12:** eMMC la sfârșitul vieții, rezolvat prin schimbarea plăcii
     ([circuitsonline.net](https://www.circuitsonline.net/forum/view/162449)).
   - **65PUS6412 (același șasiu):** blocat la pornire din cauza eMMC
     ([badcaps.net](https://www.badcaps.net/forum/troubleshooting-hardware-devices-and-electronics-theory/troubleshooting-tvs-and-video-sources/73575-philips-65pus6412-12-flash-file)).
3. **Software abandonat.** Componenta WebView (folosită de multe aplicații) a rămas la Chrome 138, pentru că
   versiunea 139 cere Android 10 ([anunț Chromium](https://groups.google.com/a/chromium.org/g/chromium-dev/c/vEZz0721rUY)).
   Google Play Services cere minim Android 7.0 din vara lui 2026
   ([Google](https://developers.google.com/android/guides/releases)). Android 8 este următorul pe listă.
   YouTube încă se actualizează pe acest televizor (versiunea 8.04.300 din 26.11.2026 suportă Android 7+).
4. **Aplicații lăsate pe pauză.** Pe un Philips din aceeași generație, o aplicație lăsată cu Home în loc de Back
   ținea procesorul ocupat 78%, iar tot televizorul era la 54% fără să facă nimic
   ([cleanyourtv](https://github.com/Gathin23/cleanyourtv/tree/main/examples/philips-55pus7503)).
5. **Resetarea greșită** (vezi caseta de la secțiunea 1).

---

## 4. Ce au încercat alții și ce a mers

| Ce au încercat | Ce au raportat | Pentru tine? |
|---|---|---|
| **Sistem nou / ROM custom** | Nimeni nu a reușit. Toengel, cel mai cunoscut expert Philips, pe XDA în 2023: „nu există altă versiune, doar Android TV de la Philips; conectează un dispozitiv HDMI” ([XDA](https://xdaforums.com/t/android-tv-13-on-phillips-tv.4545133/)). Un proiect hobby pe exact acest șasiu spune că un port LineageOS/AOSP nu e fezabil și că un box extern e „opțiunea mai sensibilă” ([GitHub](https://github.com/saidsurucu/philips-tpm171e-root)) | **Nu** |
| **Actualizarea la Oreo (2019)** | „Mult mai rapid și mai receptiv decât pe Android 6”, dar „mai mâncăcios de RAM” ([AVForums](https://www.avforums.com/threads/philips-android-8-0-thread.2211502/)) | Verifică doar că ești pe 107.001.143 |
| **Reinstalarea completă a firmware-ului** (fișier „upgrade_loader” de la suportul Philips) | La un proprietar a rezolvat definitiv. La altul problema a revenit după 14 zile ([AVForums](https://www.avforums.com/threads/philips-55pus7503-12-keeps-switching-to-home-screen.2283622/)) | Opțional, dacă suportul Philips ți-l trimite |
| **Debloat + launcher nou (FLauncher/Projectivy)** | „Puțin mai rapid… ecranul principal apare mai repede, se trezește mai repede”, dar „cu 2 GB RAM, cum pornești Netflix, sistemul se chinuie iar” ([tfada.fr](https://tfada.fr/en/debloating-my-philips-android-tv/)). Pe un 55OLED807: „merge vizibil mai repede” ([crackme.zip](https://crackme.zip/on-todays-episode-of-de-en-shittification-android-tvs)). Projectivy are mici defecte pe unele Philips vechi ([XDA](https://xdaforums.com/t/app-android-tv-projectivy-launcher.4436549/page-60)) | **Da**, ca pas gratuit |
| **Animații la 0.5x** | „Îmbunătățirea pe care am simțit-o cu adevărat” (tfada.fr, pe un Philips TPM171E) | **Da** |
| **Box extern pe HDMI** | Cea mai frecventă și cea mai mulțumită variantă: „super rapid din nou”, „diferența e uimitoare”. Ambilight merge pe HDMI ([HN](https://news.ycombinator.com/item?id=41171806), [Android Police](https://www.androidpolice.com/android-smart-tv-second-generation-old-chromecast-solution/), [XDA](https://www.xda-developers.com/cheap-streaming-stick-beats-any-smart-tv-im-never-connecting-my-tv-to-wi-fi-again/)) | **Da, soluția definitivă** |

Toate rezultatele de debloat sunt impresii ale unor proprietari individuali, nu măsurători independente.

---

## 5. Planul pas cu pas

### Pasul 0: verificări rapide (10 minute, fără calculator)

1. **Versiunea firmware:** Setări > Actualizare software > Informații software curent. Trebuie să fie
   `TPM171E_107.001.143.000`. Dacă e mai veche, actualizează prin USB:
   - Descarcă fișierul de pe pagina de suport Philips a modelului, secțiunea Software. Pe philips.ro caută
     „55PUS6482/12” la Asistență. Varianta germană a paginii există sigur:
     [philips.de, 55PUS6482/12](https://www.philips.de/c-p/55PUS6482_12/6000-series-ultraflacher-4k-fernseher-powered-by-android-tvtm-mit-3-seitigem-ambilight-und-pixel-plus-ultra-hd/support).
     Lista tuturor versiunilor e și pe [toengel.net](https://toengel.net/philipsblog/firmware-download/).
   - Dezarhivează-l și copiază `autorun.upg` în rădăcina unui stick USB formatat FAT32, cu cel puțin 2 GB liberi.
   - Bagă stickul în televizor; actualizarea pornește singură. **Nu opri televizorul în timpul actualizării.**
     După aceea șterge `autorun.upg` de pe stick.
   ([ghid oficial Philips](https://www.philips.ie/c-f/XC000013816/how-to-update-the-software-of-philips-tv-via-usb))
2. **Ambilight pe HDMI:** conectează orice dispozitiv HDMI (laptop, consolă) în HDMI 1 și verifică faptul că
   Ambilight urmărește imaginea. Așa știi dinainte că un box extern va funcționa cu Ambilight.
3. **Ce resetare ai făcut?** Dacă a fost „Setări din fabrică”, atunci „Reinstalare TV” e încă de încercat.

### Pasul 1: testul offline (30 de minute) — separă software-ul de hardware

1. Fă **Reinstalare TV** (Setări > Setări generale > Reinstalare TV). Șterge tot, inclusiv lista de canale, pe care
   o vei căuta din nou.
2. La configurare, **sari peste Wi-Fi și peste contul Google**.
3. Folosește televizorul 15 minute: meniuri, schimbarea surselor, un film de pe stick USB.
   - **Rapid offline** → problema e de software (aplicațiile și actualizările lor). Pasul 3 are șanse bune.
   - **Lent chiar și offline** → problema e de hardware (memoria eMMC). Sari direct la pasul 4.

### Pasul 2: diagnosticul automat cu `tvtool` (15 minute)

Ai nevoie de un calculator (Mac, Windows sau Linux) conectat la **aceeași rețea** ca televizorul.

**Pregătire pe Mac (o singură dată):**
1. Deschide **Terminal**: apasă Cmd + Spațiu, scrie „Terminal” și apasă Enter.
2. **Python:** scrie `python3 --version` și apasă Enter.
   - Dacă apare un număr de versiune (3.8 sau mai mare), e gata.
   - Dacă macOS îți propune să instalezi „instrumentele pentru linia de comandă” (Command Line Tools), apasă
     **Instalează** și așteaptă câteva minute. Ele includ Python 3.
   - Alternativ, instalează Python de pe [python.org](https://www.python.org/downloads/macos/).
3. **Unealta:** pe GitHub, butonul **Code > Download ZIP**. Safari dezarhivează singur fișierul în Descărcări
   (Downloads), în folderul `sans-indexes-main`.
4. **adb:** descarcă „SDK Platform-Tools for Mac” de pe
   [developer.android.com](https://developer.android.com/tools/releases/platform-tools). Mută folderul
   `platform-tools` din arhivă **în folderul `philips-55pus6482`**. Dacă folosești Homebrew, merge și
   `brew install --cask android-platform-tools`.
5. În Terminal, intră în folder:
   ```
   cd ~/Downloads/sans-indexes-main/philips-55pus6482
   ```
6. Pe Mac scrie **`python3`** în loc de `python` în toate comenzile de mai jos.

Posibile ferestre pe Mac:
- **„Terminal dorește să găsească dispozitive în rețeaua locală”** (macOS 15 și mai nou): apasă **Permite**. Dacă ai
  refuzat și primești „No route to host”: Setări sistem > Confidențialitate și securitate > Rețea locală >
  activează Terminal.
- **„adb nu poate fi deschis”**: Setări sistem > Confidențialitate și securitate > **Deschide oricum**, apoi
  rulează comanda din nou.

**Pregătire pe Windows (o singură dată):**
1. Instalează **Python 3.8 sau mai nou**, din Microsoft Store („Python 3.12”) sau de pe
   [python.org](https://www.python.org/downloads/), bifând „Add Python to PATH”.
2. Descarcă acest folder: pe GitHub, butonul **Code > Download ZIP**, apoi dezarhivează folderul `philips-55pus6482`.
3. Descarcă [SDK Platform-Tools](https://developer.android.com/tools/releases/platform-tools) și dezarhivează-l
   **în folderul `philips-55pus6482`**, astfel încât să existe `philips-55pus6482/platform-tools/`.

**Pregătire pe televizor:**
1. Setări > Toate setările > Setări Android > Despre: apasă de **7 ori** pe „Versiune” (Build).
2. Înapoi în Setări Android > **Opțiuni dezvoltator**: activează **Depanare USB** (USB debugging). Pe acest model,
   opțiunea deschide automat și conexiunea prin rețea (portul 5555). Nu există un comutator separat.
3. **Repornește televizorul din meniu** (Setări Android > Despre > Repornire) sau scoate-l din priză un minut.
   Portul se deschide doar după o repornire reală, nu după standby.
4. Află IP-ul televizorului: Setări > Rețea > Vizualizare setări rețea.

**Rulare** (într-un terminal deschis în folderul `philips-55pus6482`; pe Mac scrie `python3`, iar pe Windows
poți scrie `tvtool` în loc de `python tvtool.py`):

```
python tvtool.py conectare 192.168.1.50
python tvtool.py diagnostic --test-scriere
```

La prima conectare, pe televizor apare „Permiteți depanarea USB?”. Bifează „Permite întotdeauna” și apasă OK.
Dacă fereastra nu apare: în Opțiuni dezvoltator alege „Revocă autorizațiile de depanare USB”, oprește și pornește
Depanarea USB, apoi scoate televizorul din priză un minut.

Diagnosticul **doar citește**. Raportul complet se salvează în `rezultate/`. Ce verifică:

| Verificare | Semn rău |
|---|---|
| Platformă și firmware | Altă platformă decât PH7M_EU_5596, firmware mai vechi de 107.001.143 |
| RAM disponibil | Sub 250 MB |
| Spațiu liber | Sub 10% |
| Latența de scriere (măsurată de Android de 3 ori) | Peste 150 ms. Sub 30 ms este normal |
| Uzura eMMC | Peste 80% consumat (de obicei nu se poate citi fără root) |
| Viteza de scriere (128 MB, șterși imediat) | Sub 8 MB/s |
| Erori de stocare în jurnale | Orice eroare `mmc`, `I/O error` sau `EXT4-fs error` |
| Procesor | Peste 40% ocupat fără să faci nimic, sau iowait peste 10% |

La final, unealta îți dă un **verdict**: hardware (→ pasul 4), software (→ pasul 3) sau neclar (→ testul offline).
Pragurile sunt euristice. O valoare bună a uzurii nu garantează o memorie sănătoasă: un 55PUS6501 a cedat
raportând doar 10–20% uzură ([circuitsonline.net](https://www.circuitsonline.net/forum/view/166814)).

### Pasul 3: optimizarea (o seară, gratuit, reversibil)

```
python tvtool.py debloat --nivel 1      # telemetrie și promoții: sigur
                                        #  → repornește TV-ul și verifică totul
python tvtool.py animatii               # animații la 0.5x
python tvtool.py debloat --nivel 2      # aplicații preinstalate: alegi tu fiecare
python tvtool.py launcher               # după ce instalezi „Projectivy Launcher” din Play Store
python tvtool.py debloat --nivel 3      # launcherul Google (~100 MB RAM), doar dacă Home duce deja la cel nou
python tvtool.py curatare               # golește cache-urile, oprește aplicațiile care consumă procesor
```

Pe televizor, în paralel:
- **Magazin Play > Setări > Actualizare automată aplicații: dezactivat.** Actualizează manual, din când în când,
  doar aplicațiile pe care le folosești (Netflix, YouTube).
- Pe ecranul principal Google, ascunde rândurile de recomandări pe care nu le folosești.
- Ieși din aplicații cu **Back**, nu cu Home.
- **La final, dezactivează Depanarea USB.** Altfel televizorul rămâne controlabil de oricine din rețeaua ta.

**Dacă ceva nu mai merge:** `python tvtool.py restaurare` reactivează tot ce a dezactivat unealta. Ca ultimă
soluție, **Reinstalare TV** șterge toate dezactivările, pentru că ele sunt salvate în partiția de date.

**Punct de control după o săptămână:** dacă meniurile, pornirea Netflix/YouTube sau schimbarea surselor sunt tot
insuportabile, treci la pasul 4.

### Pasul 4: boxul extern (soluția definitivă)

Prețurile sunt cele văzute în copiile magazinelor din 27–30 noiembrie 2026. **Verifică-le înainte să cumperi.**

| Dispozitiv | Ce are | Preț | Verdict |
|---|---|---|---|
| **Xiaomi TV Box S (gen. 3)** | Google TV 14, 2 GB RAM / 32 GB, AV1, Wi-Fi 6 | ~328 lei (pcgarage), 369 (Altex), 411+ (eMAG marketplace); a fost 289,99 la o promoție eMAG în dec. 2025 | **Recomandat** |
| Xiaomi TV Stick 4K (gen. 2) | Același procesor, doar 8 GB stocare | ~300–340 lei | Doar dacă trebuie ascuns |
| Google TV Streamer | 4 GB / 32 GB, Ethernet | ~750–860 lei | Mai mult RAM, dar actualizări rare și un succesor în pregătire. Așteaptă o reducere |
| Apple TV 4K (A19, 2026) | 128 GB, Wi-Fi 7, Ethernet | 349 € (preț RO neconfirmat) | Cel mai fluid, dar fără Orange TV Go |
| Fire TV (Amazon) | — | — | **Evită**: lipsesc aproape toate aplicațiile românești. Modelele noi Vega OS nu rulează deloc aplicații Android |
| Nvidia Shield TV Pro | Android TV 11, fără AV1 | ~1.500 lei | **Evită**: hardware din 2019, preț mare |
| Raspberry Pi + LibreELEC | — | — | **Evită** ca player principal: Netflix/Disney+/Voyo/Antena nu merg sau merg în calitate mică |

**Aplicațiile românești** sunt pe Google TV: Voyo (care chiar recomandă Xiaomi Mi Box S), DIGI TV (doar cu internet
Digi), SkyShowtime, Vodafone TV+. AntenaPlay și Orange TV Go sunt listate pentru Android TV, dar pe un box nu le-am
putut confirma. Pe Fire TV lipsesc. Surse: [Voyo](https://voyo.protv.ro/landing-page/dispozitive-compatibile),
[AntenaPlay](https://antenaplay.ro/ajutor-clienti/conditii-tehnice-necesare), [DIGI](https://www.digionline.ro/faq),
[SkyShowtime](https://www.skyshowtime.com/ro/devices).

**Configurarea pe Philips:**
1. Conectează boxul în **HDMI 1 sau 2** (singurele cu 4K la 60 Hz și HDCP 2.2).
2. Setări > Setări generale > **HDMI Ultra HD** > HDMI 1/2: **Optim**. Fără asta, 4K HDR s-ar putea să nu meargă.
3. Setări > Setări generale > **EasyLink**: activează EasyLink și „EasyLink remote control”. Activează HDMI-CEC și
   în box. Așa telecomanda boxului pornește televizorul și comută singură pe sursa lui.
4. **Temporizatorul de oprire: 0.** Altfel televizorul se oprește după 4 ore fără o apăsare pe telecomanda lui.
5. Alimentează boxul de la alimentatorul lui, nu din portul USB al televizorului.
6. Cumpără online, ca să ai 14 zile drept de retur. În acest interval verifică: CEC, Ambilight, 4K HDR și
   aplicațiile românești de care ai nevoie.

Televizorul nu are o opțiune „pornește direct pe HDMI” (aceasta a apărut abia pe modelele Philips din 2023). Cea mai
simplă variantă: pornești din telecomanda boxului, iar CEC aprinde televizorul pe intrarea corectă. Opțional, poți
deconecta televizorul de la internet. Așa face mai puțin în fundal, iar Ambilight merge în continuare pe HDMI.

---

## 6. De ce nu un sistem de operare nou

- **Nu există niciun ROM alternativ** pentru Philips 2016–2018: nici pe XDA, nici pe GitHub, nici pe forumurile
  rusești. Singura activitate publică este obținerea accesului root (prin exploatarea unei vulnerabilități), care nu
  îți dă un sistem nou.
- **Driverele sunt închise.** Tunerul, intrările HDMI, procesarea imaginii (cipurile Novatek) și Ambilight depind
  de module binare MediaTek/TP Vision. Un sistem compilat de la zero ar porni fără ele: fără canale TV, fără HDMI,
  fără Ambilight, cu imagine mai proastă.
- **Nu există scurtătura „GSI”.** Televizorul a fost lansat cu Android 6/7, înainte de Project Treble, deci
  imaginile Android generice nu pot rula pe el.
- **Riscuri:** o scriere eșuată în partițiile de pornire înseamnă placă de bază moartă. Placa (715G8579-M0G-B00-005Y)
  costă second-hand 100–130 € plus manopera
  ([exemplu eBay](https://www.ebay.at/itm/158026440772)). Cheile DRM (Widevine) sunt unice per aparat. Dacă se
  pierd, Netflix nu mai merge în HD niciodată.
- **Hardware-ul rămâne același.** 2 GB RAM și o memorie eMMC din 2017 ar încetini și un sistem nou.

Concluzie: dacă vrei un sistem de operare modern pe acest ecran, cel mai sigur și mai ieftin mod este să-l rulezi
pe un box extern. Ai Google TV 14 cu actualizări, pe un procesor din 2024, fără să riști nimic.

---

## 7. Despre `tvtool.py`

| Comandă | Ce face | Modifică ceva? |
|---|---|---|
| `conectare IP` | Conectează ADB la televizor și reține IP-ul | Nu |
| `diagnostic [--test-scriere]` | Raport complet, cu verdict | Nu. Doar un fișier temporar de 128 MB cu `--test-scriere`, șters imediat |
| `debloat --nivel 1/2/3` | Dezactivează pe rând pachetele din `liste/`, cu întrebare pentru fiecare | Da, reversibil |
| `launcher` | Setează Projectivy/FLauncher ca ecran principal | Da, reversibil |
| `animatii [--oprit / --reset]` | Animații la 0.5x / oprite / normale | Da, reversibil |
| `curatare` | Golește cache-urile; oprește, cu acordul tău, aplicațiile care consumă procesor | Doar cache |
| `restaurare [--pachet X / --toate-listele]` | Reactivează ce a dezactivat unealta | Da |

**Protecții:**
- Folosește doar `pm disable-user` (pachetul rămâne instalat), niciodată dezinstalare. Totul se anulează cu
  `restaurare` sau cu Reinstalare TV.
- **Te întreabă pentru fiecare pachet.** Enter înseamnă „nu”. Poți opri oricând cu `s`.
- **Listă de pachete protejate** (`liste/protejate.txt`), plus prefixele `android.`, `com.android.`,
  `com.mediatek.` și Ambilight/Hue. Pachetele acestea sunt refuzate chiar dacă ajung din greșeală într-o listă.
- **Intrările TV:** pachetele cu acces la intrările TV sunt sărite implicit. Cu `--permite-tvinput` sunt
  dezactivate doar după ce unealta verifică pe televizor că nu furnizează tunerul sau HDMI-ul.
- **Launcherul Google** e dezactivat doar dacă butonul Home duce deja la alt launcher instalat. Altfel ai rămâne
  fără ecran principal.
- Verifică platforma (PH7M_EU_5596, Android 8.0) și cere confirmare dacă diferă.
- Salvează o copie a stării (liste de pachete, setări) în `rezultate/backup-*` și un jurnal al fiecărei modificări
  în `rezultate/jurnal-modificari.txt`.
- La final așteaptă 15 secunde, pentru că Android scrie dezactivările pe disc cu întârziere.

**Listele de pachete** provin din testele publicate pentru **6 televizoare Philips de pe exact aceeași platformă și
același firmware** (65PUS8102, 55PUS7503, 50PUS7303, 49PUS7502, 55PUS7363, 55OLED903) din proiectul
[cleanyourtv](https://github.com/Gathin23/cleanyourtv), plus [tfada.fr](https://tfada.fr/en/debloating-my-philips-android-tv/)
și [tvdebloat.com](https://tvdebloat.com/data/sources/philips-50pus8517.txt) pentru pachetele care nu trebuie atinse.
Cazuri concrete evitate: dezactivarea `org.droidtv.eum` strică meniul Sources, iar `org.droidtv.nettvbrowser`
strică butonul roșu HbbTV.

**Teste:** `python3 -m unittest discover -s teste -v` (32 de teste, cu un ADB simulat care imită un Philips TPM171E).

---

## 8. Limitări: ce nu am putut verifica

- **Unealta nu a fost rulată pe un 55PUS6482 real.** A fost testată cu un televizor simulat. Listele de pachete vin
  de la 6 televizoare de pe aceeași platformă și același firmware, dar nu de la modelul tău.
- Etichetele exacte ale meniurilor în română pot diferi puțin de cele din acest ghid.
- Prețurile sunt din copii ale paginilor magazinelor (27–30 nov. 2026), nu verificate live.
- Pe acest televizor, registrele de uzură eMMC sunt de obicei inaccesibile fără root. Pragurile pentru latență și
  viteză sunt euristice.
- Combinația de taste pentru modul de recuperare Philips nu a putut fi confirmată pentru acest model.
- Dacă AntenaPlay și Orange TV Go merg pe boxurile Google TV nu am putut confirma.
