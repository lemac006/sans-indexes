#!/usr/bin/env python3
"""ADB simulat pentru testele tvtool. Imită un Philips TPM171E (Android TV 8.0).

Starea televizorului se ține într-un fișier JSON indicat de variabila FAKE_ADB_STATE;
fiecare apel este adăugat în cheia "log", ca testele să poată verifica ce comenzi s-au trimis.
"""

from __future__ import annotations

import json
import os
import re
import sys


def shell(st: dict, c: str) -> tuple[str, int]:
    pk = st["packages"]
    m = re.fullmatch(r"getprop (\S+)", c)
    if m:
        return st["props"].get(m.group(1), "") + "\n", 0
    if c == "getprop":
        return "".join(f"[{k}]: [{v}]\n" for k, v in st["props"].items()), 0
    if c == "cat /proc/meminfo":
        return (f"MemTotal:        {st['mem_total_kb']} kB\nMemFree:          50000 kB\n"
                f"MemAvailable:     {st['mem_avail_kb']} kB\n"), 0
    if c == "df -k /data":
        t, a = st["df_total_kb"], st["df_avail_kb"]
        return (f"Filesystem      1K-blocks    Used Available Use% Mounted on\n"
                f"/dev/block/dm-0 {t} {t - a} {a} {100 * (t - a) // t}% /data\n"), 0
    if c == "dumpsys diskstats":
        return f"Latency: {st['latency_ms']}ms [512B Data Write]\nData-Free: 1K / 2K total = 50% free\n", 0
    m = re.fullmatch(r"cat (\S+)/(life_time|pre_eol_info|name) 2>/dev/null", c)
    if m:
        emmc = st.get("emmc")
        if emmc and m.group(1) == emmc["path"]:
            return emmc[m.group(2)] + "\n", 0
        return "", 1
    if c.startswith("logcat -d"):
        linii = ["I ActivityManager: Start proc"] * 5
        linii += ["E kernel: mmc0: Timeout waiting for hardware interrupt error"] * st.get("log_errors", 0)
        return "\n".join(linii) + "\n", 0
    if c == "dmesg":
        return "dmesg: klogctl: Permission denied\n", 1
    if c == "dumpsys cpuinfo":
        return st["cpuinfo"], 0
    if c.startswith("top ") or c in ("uptime", "dumpsys meminfo"):
        return "...\n", 0
    m = re.fullmatch(r"pm list packages ?(-[dsu3])?", c)
    if m:
        f = m.group(1)
        sel = [p for p, i in pk.items()
               if f is None or (f == "-d" and not i["enabled"]) or (f == "-s" and i.get("system", True))
               or (f == "-3" and not i.get("system", True))]
        return "".join(f"package:{p}\n" for p in sorted(sel)), 0
    m = re.fullmatch(r"pm disable-user --user 0 (\S+)", c)
    if m:
        if m.group(1) not in pk:
            return f"Error: Unknown package: {m.group(1)}\n", 1
        pk[m.group(1)]["enabled"] = False
        return f"Package {m.group(1)} new state: disabled-user\n", 0
    m = re.fullmatch(r"pm enable (\S+)", c)
    if m:
        if m.group(1) not in pk:
            return f"Error: Unknown package: {m.group(1)}\n", 1
        pk[m.group(1)]["enabled"] = True
        return f"Package {m.group(1)} new state: enabled\n", 0
    m = re.fullmatch(r"dumpsys package (\S+)", c)
    if m:
        info = pk.get(m.group(1), {})
        perms = "      android.permission.TV_INPUT_HARDWARE\n" if info.get("tvinput_perm") else ""
        return f"Packages:\n  Package [{m.group(1)}]\n    requested permissions:\n{perms}", 0
    if c == "cmd package query-services --brief -a android.media.tv.TvInputService":
        if st.get("query_services_broken"):
            return "Unknown command: query-services\n", 255
        return (f"{len(st['tvinput_providers'])} services found:\n"
                + "".join(f"  priority=0 preferredOrder=0\n  {p}/.InputService\n" for p in st["tvinput_providers"])), 0
    home_activi = [h for h in st["home_candidates"] if pk.get(h.split("/")[0], {}).get("enabled", True)]
    if c == "cmd package query-activities --brief -a android.intent.action.MAIN -c android.intent.category.HOME":
        return f"{len(home_activi)} activities found:\n" + "".join(f"  priority=0\n  {h}\n" for h in home_activi), 0
    if c == "cmd package resolve-activity --brief -a android.intent.action.MAIN -c android.intent.category.HOME":
        if st["home"] in home_activi:
            return f"priority=0 preferredOrder=0 isDefault=true\n{st['home']}\n", 0
        return "priority=0 preferredOrder=0\nandroid/com.android.internal.app.ResolverActivity\n", 0
    m = re.fullmatch(r"cmd package set-home-activity (\S+)", c)
    if m:
        if m.group(1) not in st["home_candidates"]:
            return "Error: component not found\n", 1
        st["home"] = m.group(1)
        return "Success\n", 0
    m = re.fullmatch(r"settings get global (\S+)", c)
    if m:
        return st["settings"].get(m.group(1), "null") + "\n", 0
    m = re.fullmatch(r"settings put global (\S+) (\S+)", c)
    if m:
        st["settings"][m.group(1)] = m.group(2)
        return "", 0
    if c.startswith("dd "):
        if "conv=fsync" in c and st.get("dd_no_fsync"):
            return "dd: unknown conv=fsync\n", 1
        return "128+0 records in\n128+0 records out\n134217728 bytes transferred\n", 0
    if c.startswith("rm -f "):
        return "", 0
    if c.startswith("pm trim-caches"):
        st["df_avail_kb"] += 512000
        return "", 0
    m = re.fullmatch(r"am force-stop (\S+)", c)
    if m:
        st.setdefault("force_stopped", []).append(m.group(1))
        return "", 0
    return f"/system/bin/sh: {c.split()[0]}: not found\n", 127


def main(argv: list[str]) -> int:
    cale = os.environ["FAKE_ADB_STATE"]
    with open(cale, encoding="utf-8") as f:
        st = json.load(f)
    st.setdefault("log", []).append(argv)
    args = list(argv)
    serial = None
    if args[:1] == ["-s"]:
        serial, args = args[1], args[2:]
    comanda = args[0]
    out, rc = "", 0
    if comanda == "connect":
        st["connected"] = True
        if st["state"] == "offline":
            st["state"] = "device"
        out = f"connected to {args[1]}\n"
    elif comanda == "disconnect":
        st["connected"] = False
        out = f"disconnected {args[1]}\n"
    elif comanda == "devices":
        out = "List of devices attached\n" + (f"{st['serial']}\t{st['state']}\n" if st.get("connected") else "")
    elif comanda == "get-state":
        if not st.get("connected") or serial not in (None, st["serial"]):
            out, rc = f"error: device '{serial}' not found\n", 1
        elif st["state"] == "unauthorized":
            out, rc = "error: device unauthorized.\n", 1
        elif st["state"] == "offline":
            out, rc = "error: device offline\n", 1
        else:
            out = "device\n"
    elif comanda == "shell":
        out, rc = shell(st, args[1])
    else:
        out, rc = f"unknown command {comanda}\n", 1
    with open(cale, "w", encoding="utf-8") as f:
        json.dump(st, f, indent=1)
    sys.stdout.write(out)
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
