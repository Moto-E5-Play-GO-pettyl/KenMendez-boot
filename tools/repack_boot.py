#!/usr/bin/env python3
"""Inspecciona y reempaqueta imagenes boot Android v0 de pettyl.

Formato stock de Motorola Moto E5 Play Go (pettyl, Android 8.1):
  pagina de cabecera (2048 B)
  kernel   (zImage, alineado a page_size)
  ramdisk  (gzip, alineado a page_size)
  second   (vacio, second_size = 0)
  dt       (QCDT, dt_size en el campo offset 40 / "unused" del header v0)
  resto    (bloque de firma Motorola + relleno 0xFF hasta 16 MiB)

El reempaquetado conserva la cabecera stock (solo cambia kernel_size), la
cmdline, el ramdisk y el DTB byte a byte; sustituye unicamente el kernel y
rellena el resto con 0xFF (sin la firma Motorola original, invalida al cambiar
el kernel).
"""

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

MAGIC = b"ANDROID!"
HDR = struct.Struct("<10I")  # offsets 8..48: kernel/ramdisk/second/tags/page/dt/os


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

    page = stock["page_size"]
    new_header = bytearray(stock["header_page"])
    struct.pack_into("<I", new_header, 8, len(kernel))

    out = bytearray()
    out += new_header
    out += kernel
    out += b"\0" * (align_up(len(kernel), page) - len(kernel))
    out += stock["ramdisk"]
    out += b"\0" * (align_up(len(stock["ramdisk"]), page) - len(stock["ramdisk"]))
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
    if new["ramdisk"] != stock["ramdisk"]:
        raise AssertionError("el ramdisk cambio")
    if new["dt"] != stock["dt"]:
        raise AssertionError("el dt cambio")
    for field in ("kernel_addr", "ramdisk_size", "ramdisk_addr", "second_size",
                  "second_addr", "tags_addr", "page_size", "dt_size", "os_version"):
        if new[field] != stock[field]:
            raise AssertionError("campo de cabecera alterado: %s" % field)
    # La unica diferencia en la pagina de cabecera es kernel_size (bytes 8..12).
    if new["header_page"][:8] != stock["header_page"][:8]:
        raise AssertionError("magic alterado")
    if new["header_page"][12:] != stock["header_page"][12:]:
        raise AssertionError("cabecera alterada fuera de kernel_size")
    if new["cmdline"] != stock["cmdline"]:
        raise AssertionError("cmdline alterada")
    if new["dt_end"] > len(out):
        raise AssertionError("layout invalido")

    Path(args.output).write_bytes(out)
    print("OK: %s" % args.output)
    print("  tamano: %d bytes (stock %d, relleno 0x%02x: %d bytes)" %
          (len(out), len(stock_data), 0xFF if args.fill_ff else 0x00,
           len(out) - new["dt_end"]))
    print("  kernel: %d bytes sha256 %s" % (len(kernel), sha256(kernel)))
    print("  ramdisk: %d bytes sha256 %s (identico al stock)" %
          (new["ramdisk_size"], sha256(new["ramdisk"])))
    print("  dt: %d bytes sha256 %s (identico al stock)" %
          (new["dt_size"], sha256(new["dt"])))
    print("  cmdline: %s" % new["cmdline"])
    print("  sha256 imagen: %s" % sha256(out))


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
    p.set_defaults(func=cmd_repack)

    args = parser.parse_args()
    try:
        args.func(args)
    except (ValueError, AssertionError, OSError) as exc:
        print("ERROR: %s" % exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
