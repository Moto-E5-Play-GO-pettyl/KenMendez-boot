#!/usr/bin/env python3
"""Inspecciona y reempaqueta imagenes boot Android v0 de pettyl.

Formato stock de Motorola Moto E5 Play Go (pettyl, Android 8.1):
  pagina de cabecera (2048 B)
  kernel   (zImage, alineado a page_size)
  ramdisk  (gzip, alineado a page_size)
  second   (vacio, second_size = 0)
  dt       (QCDT, dt_size en el campo offset 40 / "unused" del header v0)
  resto    (bloque de firma Motorola + relleno 0xFF hasta 16 MiB)

El reempaquetado conserva la cabecera stock (solo cambia kernel_size y, cuando
se inyecta el nodo TUN, ramdisk_size), la cmdline, el DTB y el ramdisk; con
--add-tun-node anade /dev/net/tun al ramdisk de las imagenes TTL (init.rc y
ueventd.rc). Sustituye unicamente el kernel y rellena el resto con 0xFF (sin la
firma Motorola original, invalida al cambiar el kernel).
"""

import argparse
import gzip
import hashlib
import json
import struct
import sys
from pathlib import Path

MAGIC = b"ANDROID!"
HDR = struct.Struct("<10I")  # offsets 8..48: kernel/ramdisk/second/tags/page/dt/os
CPIO_MAGIC = b"070701"
CPIO_HDR_LEN = 110

# Bloque anadido al final de init.rc. El nodo se crea en post-fs-data, cuando
# /dev ya esta montado y la politica SELinux esta disponible. restorecon usa
# file_contexts de la ROM; 0666 permite abrir TUN dentro de los contenedores.
TUN_INIT_BLOCK = (
    "# RC4: /dev/net/tun para Droidspaces (TUN/TAP) y VPNs\n"
    "on post-fs-data\n"
    "    mkdir /dev/net 0755 root root\n"
    "    mknod /dev/net/tun c 10 200\n"
    "    chmod 0666 /dev/net/tun\n"
    "    chown root root /dev/net/tun\n"
    "    restorecon /dev/net/tun\n"
).encode("ascii")
TUN_UEVENTD_ANCHOR = ("%-26s%-7s%-11s%s\n" % (
    "/dev/tun", "0660", "system", "vpn")).encode("ascii")
TUN_UEVENTD_RULE = ("%-26s%-7s%-11s%s\n" % (
    "/dev/net/tun", "0666", "root", "root")).encode("ascii")


def align_up(value, page):
    return (value + page - 1) // page * page


def parse_boot(data):
    if len(data) < 2048 or data[:8] != MAGIC:
        raise ValueError("no es una imagen boot ANDROID! valida")
    (kernel_size, kernel_addr, ramdisk_size, ramdisk_addr,
     second_size, second_addr, tags_addr, page_size,
     dt_size, os_version) = HDR.unpack_from(data, 8)
    if page_size != 2048:
        raise ValueError("page_size inesperado: %d" % page_size)
    if second_size != 0:
        raise ValueError("second_size inesperado: %d" % second_size)

    kernel_off = page_size
    ramdisk_off = kernel_off + align_up(kernel_size, page_size)
    second_off = ramdisk_off + align_up(ramdisk_size, page_size)
    dt_off = second_off + align_up(second_size, page_size)
    dt_end = dt_off + dt_size
    if dt_end > len(data):
        raise ValueError("la imagen es mas corta que sus secciones declaradas")

    header_page = data[:page_size]
    cmdline = header_page[64:576].split(b"\0", 1)[0].decode("ascii", "replace")

    return {
        "header_page": header_page,
        "kernel_size": kernel_size,
        "kernel_addr": kernel_addr,
        "ramdisk_size": ramdisk_size,
        "ramdisk_addr": ramdisk_addr,
        "second_size": second_size,
        "second_addr": second_addr,
        "tags_addr": tags_addr,
        "page_size": page_size,
        "dt_size": dt_size,
        "os_version": os_version,
        "cmdline": cmdline,
        "kernel_off": kernel_off,
        "ramdisk_off": ramdisk_off,
        "second_off": second_off,
        "dt_off": dt_off,
        "dt_end": dt_end,
        "kernel": data[kernel_off:kernel_off + kernel_size],
        "ramdisk": data[ramdisk_off:ramdisk_off + ramdisk_size],
        "dt": data[dt_off:dt_off + dt_size],
        "trailing": data[dt_end:],
    }


def parse_cpio(data):
    """Parsea cpio newc y conserva el crudo de cada entrada sin modificar."""
    entries = []
    pos = 0
    trailer_end = None
    while pos + CPIO_HDR_LEN <= len(data):
        if data[pos:pos + 6] != CPIO_MAGIC:
            if data[pos:pos + 6].strip(b"\x00") == b"":
                break
            raise ValueError("magic cpio invalido en offset %d" % pos)
        fields = [
            int(data[pos + 6 + i * 8:pos + 6 + (i + 1) * 8], 16)
            for i in range(13)
        ]
        filesize = fields[6]
        namesize = fields[11]
        name_start = pos + CPIO_HDR_LEN
        name_raw = data[name_start:name_start + namesize]
        if len(name_raw) != namesize or not name_raw.endswith(b"\x00"):
            raise ValueError("nombre cpio invalido en offset %d" % pos)
        name = name_raw[:-1].decode("utf-8", "replace")
        data_start = (name_start + namesize + 3) & ~3
        data_end = data_start + filesize
        if data_end > len(data):
            raise ValueError("entrada cpio truncada: %s" % name)
        raw_end = (data_end + 3) & ~3
        if raw_end > len(data):
            raise ValueError("relleno cpio truncado: %s" % name)
        entries.append({
            "name": name,
            "fields": fields,
            "name_raw": name_raw,
            "data": data[data_start:data_end],
            "raw": data[pos:raw_end],
            "modified": False,
        })
        pos = raw_end
        if name == "TRAILER!!!":
            trailer_end = pos
            break
    if trailer_end is None:
        raise ValueError("cpio sin TRAILER!!!")
    return entries, data[trailer_end:]


def serialize_cpio(entries, trailing):
    out = bytearray()
    for entry in entries:
        if not entry["modified"]:
            out += entry["raw"]
            continue
        fields = list(entry["fields"])
        data = entry["data"]
        fields[6] = len(data)
        hdr = CPIO_MAGIC + b"".join(b"%08X" % value for value in fields)
        out += hdr
        out += entry["name_raw"]
        out += b"\x00" * ((-(CPIO_HDR_LEN + len(entry["name_raw"]))) % 4)
        out += data
        out += b"\x00" * ((-len(data)) % 4)
    out += trailing
    return bytes(out)


def cpio_entry(entries, name):
    matches = [entry for entry in entries if entry["name"] == name]
    if not matches:
        raise ValueError("falta %s en el ramdisk" % name)
    if len(matches) > 1:
        raise ValueError("entrada cpio duplicada: %s" % name)
    return matches[0]


def verify_tun_node(ramdisk):
    if ramdisk[:2] != b"\x1f\x8b":
        raise ValueError("el ramdisk no es gzip")
    cpio_data = gzip.decompress(ramdisk)
    entries, _ = parse_cpio(cpio_data)
    init_data = cpio_entry(entries, "init.rc")["data"]
    ueventd_data = cpio_entry(entries, "ueventd.rc")["data"]
    if TUN_INIT_BLOCK not in init_data:
        raise ValueError("init.rc no contiene el bloque de /dev/net/tun")
    if TUN_UEVENTD_RULE not in ueventd_data:
        raise ValueError("ueventd.rc no contiene la regla de /dev/net/tun")
    if b"mknod /dev/net/tun c 10 200" not in init_data:
        raise ValueError("init.rc no crea /dev/net/tun c 10 200")


def has_tun_node(ramdisk):
    try:
        verify_tun_node(ramdisk)
        return True
    except (ValueError, OSError, EOFError):
        return False


def inject_tun_node(ramdisk):
    """Anade /dev/net/tun a init.rc y ueventd.rc del ramdisk gzip/cpio."""
    if ramdisk[:2] != b"\x1f\x8b":
        raise ValueError("el ramdisk no es gzip")
    cpio_data = gzip.decompress(ramdisk)
    entries, trailing = parse_cpio(cpio_data)
    init_entry = cpio_entry(entries, "init.rc")
    ueventd_entry = cpio_entry(entries, "ueventd.rc")
    init_data = init_entry["data"]
    ueventd_data = ueventd_entry["data"]
    init_present = b"/dev/net/tun" in init_data
    ueventd_present = b"/dev/net/tun" in ueventd_data
    if init_present or ueventd_present:
        if not (init_present and ueventd_present):
            raise ValueError("estado parcial de /dev/net/tun en el ramdisk")
        verify_tun_node(ramdisk)
        return ramdisk

    init_entry["data"] = init_data.rstrip(b"\n") + b"\n\n" + TUN_INIT_BLOCK
    init_entry["modified"] = True
    if TUN_UEVENTD_ANCHOR not in ueventd_data:
        raise ValueError("no se encontro la regla /dev/tun en ueventd.rc")
    ueventd_entry["data"] = ueventd_data.replace(
        TUN_UEVENTD_ANCHOR, TUN_UEVENTD_ANCHOR + TUN_UEVENTD_RULE, 1
    )
    ueventd_entry["modified"] = True

    new_cpio = serialize_cpio(entries, trailing)
    new_entries, new_trailing = parse_cpio(new_cpio)
    if [entry["name"] for entry in new_entries] != [entry["name"] for entry in entries]:
        raise AssertionError("las entradas cpio cambiaron al inyectar /dev/net/tun")
    if new_trailing != trailing:
        raise AssertionError("el relleno cpio cambio al inyectar /dev/net/tun")
    new_ramdisk = gzip.compress(new_cpio, compresslevel=9, mtime=0)
    verify_tun_node(new_ramdisk)
    return new_ramdisk


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def cmd_inspect(args):
    data = Path(args.image).read_bytes()
    info = parse_boot(data)
    summary = {
        "file": str(args.image),
        "file_size": len(data),
        "file_sha256": sha256(data),
        "header_page_sha256": sha256(info["header_page"]),
        "kernel_size": info["kernel_size"],
        "kernel_addr": "0x%08x" % info["kernel_addr"],
        "kernel_sha256": sha256(info["kernel"]),
        "ramdisk_size": info["ramdisk_size"],
        "ramdisk_addr": "0x%08x" % info["ramdisk_addr"],
        "ramdisk_sha256": sha256(info["ramdisk"]),
        "ramdisk_tun_node": has_tun_node(info["ramdisk"]),
        "second_size": info["second_size"],
        "second_addr": "0x%08x" % info["second_addr"],
        "tags_addr": "0x%08x" % info["tags_addr"],
        "page_size": info["page_size"],
        "dt_size": info["dt_size"],
        "os_version": "0x%08x" % info["os_version"],
        "cmdline": info["cmdline"],
        "kernel_off": info["kernel_off"],
        "ramdisk_off": info["ramdisk_off"],
        "dt_off": info["dt_off"],
        "dt_end": info["dt_end"],
        "trailing_size": len(info["trailing"]),
        "dt_sha256": sha256(info["dt"]),
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False))


def cmd_extract_kernel(args):
    info = parse_boot(Path(args.image).read_bytes())
    Path(args.output).write_bytes(info["kernel"])
    print("kernel extraido: %d bytes -> %s (sha256 %s)" %
          (info["kernel_size"], args.output, sha256(info["kernel"])))


def cmd_repack(args):
    stock_data = Path(args.stock).read_bytes()
    stock = parse_boot(stock_data)
    kernel = Path(args.kernel).read_bytes()
    if not kernel:
        raise ValueError("kernel vacio")
    if len(kernel) > stock["ramdisk_addr"] - stock["kernel_addr"]:
        raise ValueError("kernel demasiado grande para ramdisk_addr")

    ramdisk = stock["ramdisk"]
    if args.add_tun_node:
        ramdisk = inject_tun_node(ramdisk)
        verify_tun_node(ramdisk)

    page = stock["page_size"]
    new_header = bytearray(stock["header_page"])
    struct.pack_into("<I", new_header, 8, len(kernel))
    struct.pack_into("<I", new_header, 16, len(ramdisk))

    out = bytearray()
    out += new_header
    out += kernel
    out += b"\0" * (align_up(len(kernel), page) - len(kernel))
    out += ramdisk
    out += b"\0" * (align_up(len(ramdisk), page) - len(ramdisk))
    # second_size == 0
    out += stock["dt"]
    out += b"\0" * (align_up(len(stock["dt"]), page) - len(stock["dt"]))

    if args.pad_to == "stock":
        target = len(stock_data)
    elif args.pad_to == "none":
        target = len(out)
    else:
        target = int(args.pad_to, 0)
    if len(out) > target:
        raise ValueError("la imagen reempaquetada (%d) supera el tamano objetivo (%d)" %
                         (len(out), target))
    fill = bytes([0xFF]) if args.fill_ff else bytes([0x00])
    out += fill * (target - len(out))
    out = bytes(out)

    # Verificacion estricta de la imagen generada.
    new = parse_boot(out)
    if new["kernel"] != kernel:
        raise AssertionError("el kernel reempaquetado no coincide")
    if new["ramdisk"] != ramdisk:
        raise AssertionError("el ramdisk reempaquetado no coincide")
    if new["dt"] != stock["dt"]:
        raise AssertionError("el dt cambio")
    for field in ("kernel_addr", "ramdisk_addr", "second_size",
                  "second_addr", "tags_addr", "page_size", "dt_size", "os_version"):
        if new[field] != stock[field]:
            raise AssertionError("campo de cabecera alterado: %s" % field)
    if new["ramdisk_size"] != len(ramdisk):
        raise AssertionError("ramdisk_size alterado")
    # Las unicas diferencias permitidas en la pagina de cabecera son
    # kernel_size (8..12) y ramdisk_size (16..20).
    expected_header = bytearray(stock["header_page"])
    struct.pack_into("<I", expected_header, 8, len(kernel))
    struct.pack_into("<I", expected_header, 16, len(ramdisk))
    if new["header_page"] != bytes(expected_header):
        raise AssertionError("cabecera alterada fuera de kernel_size/ramdisk_size")
    if new["cmdline"] != stock["cmdline"]:
        raise AssertionError("cmdline alterada")
    if new["dt_end"] > len(out):
        raise AssertionError("layout invalido")
    if args.add_tun_node:
        verify_tun_node(new["ramdisk"])

    Path(args.output).write_bytes(out)
    print("OK: %s" % args.output)
    print("  tamano: %d bytes (stock %d, relleno 0x%02x: %d bytes)" %
          (len(out), len(stock_data), 0xFF if args.fill_ff else 0x00,
           len(out) - new["dt_end"]))
    print("  kernel: %d bytes sha256 %s" % (len(kernel), sha256(kernel)))
    print("  ramdisk: %d bytes sha256 %s (%s)" %
          (new["ramdisk_size"], sha256(new["ramdisk"]),
           "con /dev/net/tun verificado" if args.add_tun_node else "identico al stock"))
    print("  dt: %d bytes sha256 %s (identico al stock)" %
          (new["dt_size"], sha256(new["dt"])))
    print("  cmdline: %s" % new["cmdline"])
    print("  sha256 imagen: %s" % sha256(out))


def cmd_verify_tun(args):
    info = parse_boot(Path(args.image).read_bytes())
    if args.absent:
        if has_tun_node(info["ramdisk"]):
            raise ValueError("el ramdisk contiene /dev/net/tun y no deberia: %s" %
                             args.image)
        print("OK: /dev/net/tun ausente en %s (stock original)" % args.image)
        return
    verify_tun_node(info["ramdisk"])
    print("OK: /dev/net/tun presente y verificado en %s" % args.image)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("inspect", help="muestra campos y hashes de una boot.img")
    p.add_argument("image")
    p.set_defaults(func=cmd_inspect)

    p = sub.add_parser("extract-kernel", help="extrae la seccion kernel (zImage)")
    p.add_argument("image")
    p.add_argument("output")
    p.set_defaults(func=cmd_extract_kernel)

    p = sub.add_parser("repack", help="sustituye solo el kernel de la boot.img stock")
    p.add_argument("stock")
    p.add_argument("kernel")
    p.add_argument("output")
    p.add_argument("--pad-to", default="stock",
                   help="'stock' (tamano del boot.img original), 'none' o bytes")
    p.add_argument("--fill-ff", action=argparse.BooleanOptionalAction, default=True,
                   help="rellenar el area final con 0xFF (por defecto) o 0x00")
    p.add_argument("--add-tun-node", action="store_true",
                   help="anade /dev/net/tun (c 10 200) a init.rc y ueventd.rc del ramdisk")
    p.set_defaults(func=cmd_repack)

    p = sub.add_parser("verify-tun",
                       help="comprueba que el ramdisk contiene (o no) /dev/net/tun")
    p.add_argument("image")
    p.add_argument("--absent", action="store_true",
                   help="exige que /dev/net/tun no este presente")
    p.set_defaults(func=cmd_verify_tun)

    args = parser.parse_args()
    try:
        args.func(args)
    except (ValueError, AssertionError, OSError, EOFError) as exc:
        print("ERROR: %s" % exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
