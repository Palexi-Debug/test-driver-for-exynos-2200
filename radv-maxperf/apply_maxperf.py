#!/usr/bin/env python3
"""Wendet die Max-Perf-Aenderungen auf den RADV-Xclipse-Quellcode (Commit cc87fdf) an.
Bricht ab, wenn eine Stelle nicht gefunden wird (damit nie ein stiller Build ohne Aenderung entsteht)."""
import sys, pathlib

root = pathlib.Path(sys.argv[1])

def patch(rel, old, new, count=1):
    p = root / rel
    s = p.read_text()
    if s.count(old) != count:
        sys.exit(f"FEHLER: {rel}: erwartet {count}x, gefunden {s.count(old)}x:\n  {old}")
    p.write_text(s.replace(old, new))
    print("OK", rel)

# 1) Submit-Pacing der Xclipse 920 standardmaessig AUS (Property/Env koennen es weiter ueberschreiben).
patch("src/amd/vulkan/winsys/amdgpu/radv_amdgpu_cs.c",
      '(__system_property_get("debug.radv_xclipse_pace", v) > 0 ? atoi(v) : 1);',
      '(__system_property_get("debug.radv_xclipse_pace", v) > 0 ? atoi(v) : 0);')
patch("src/amd/vulkan/winsys/amdgpu/radv_amdgpu_cs.c",
      "      pace = e ? atoi(e) : 1;\n",
      "      pace = e ? atoi(e) : 0;\n")

# 2) Paketname, damit der Treiber in der App von der Originalversion zu unterscheiden ist.
patch("android/package.py",
      "'name': 'RADV Xclipse (Mesa %s%s)' % (mesa_version, suffix),",
      "'name': 'RADV Xclipse MaxPerf (Mesa %s%s)' % (mesa_version, suffix),")
