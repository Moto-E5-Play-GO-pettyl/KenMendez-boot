#!/usr/bin/env python3
"""Valida la cadena de version del kernel en Image para Android 10/LineageOS.

Android 10 (DeviceInfoUtils.formatKernelVersion) muestra "No disponible" si
uname.version no encaja con:
    (#\d+) (?:.*?)? ((Sun|Mon|Tue|Wed|Thu|Fri|Sat).+)

Uso: check_kernel_version.py <Image> <release_esperado> <timestamp_esperado> [build_user_host]
"""

import re
import sys
from pathlib import Path

ANDROID_KERNEL_RE = re.compile(
    r"(#\d+) (?:.*?)? ((Sun|Mon|Tue|Wed|Thu|Fri|Sat).+)"
)


def main():
    if len(sys.argv) not in (4, 5):
        print(__doc__, file=sys.stderr)
        return 2
    image = Path(sys.argv[1])
    expected_release = sys.argv[2]
    expected_timestamp = sys.argv[3]
    expected_build = sys.argv[4] if len(sys.argv) == 5 else "kenkernel@github-actions"
    data = image.read_bytes()

    banners = []
    for match in re.finditer(rb"Linux version [^\x00\n\r]+", data):
        line = match.group(0).decode("ascii", "replace")
        if line not in banners:
            banners.append(line)
    if not banners:
        print("ERROR: no se encontro 'Linux version ...' en %s" % image, file=sys.stderr)
        return 1

    expected_prefix = "Linux version %s (" % expected_release
    candidates = [line for line in banners if line.startswith(expected_prefix)]
    if not candidates:
        print("ERROR: no hay banner con prefijo %r. Banners:" % expected_prefix, file=sys.stderr)
        for line in banners:
            print("  " + line, file=sys.stderr)
        return 1
    if len(candidates) != 1:
        print("ERROR: multiples banners para %s: %r" % (expected_release, candidates), file=sys.stderr)
        return 1
    line = candidates[0]
    if ("(%s)" % expected_build) not in line:
        print("ERROR: banner sin (%s): %s" % (expected_build, line), file=sys.stderr)
        return 1
    if "+" in line[len("Linux version "):].split(" ", 1)[0]:
        print("ERROR: la version contiene sufijo '+': %s" % line, file=sys.stderr)
        return 1
    suffix = "#1 SMP PREEMPT " + expected_timestamp
    if not line.endswith(suffix):
        print("ERROR: banner no termina en %r: %s" % (suffix, line), file=sys.stderr)
        return 1
    # Extraer la parte que el kernel expone como uname.version (empieza en #1)
    uts_version = line[line.index("#1 "):]
    m = ANDROID_KERNEL_RE.search(uts_version)
    if not m:
        print("ERROR: uname.version no encaja con el regex de Android 10: %s" % uts_version,
              file=sys.stderr)
        return 1
    if m.group(2) != expected_timestamp:
        print("ERROR: grupo de fecha Android inesperado: %r" % m.group(2), file=sys.stderr)
        return 1
    print("OK version kernel: %s" % line)
    print("  uname.version: %s" % uts_version)
    print("  Android formatKernelVersion grupo 2: %s" % m.group(2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
