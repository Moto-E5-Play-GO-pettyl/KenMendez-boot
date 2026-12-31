#!/usr/bin/env python3
"""Integra Magisk v30.7 (sin conexion) en una boot.img de pettyl (Android v0).

El proceso reproduce los pasos de scripts/boot_patch.sh de Magisk v30.7:
  - unpack con magiskboot (kernel zImage, ramdisk cpio descomprimido, extra=QCDT)
  - parcheo del ramdisk con los binarios ARM del APK oficial (magiskinit,
    magisk.xz, stub.xz, init-ld.xz, .backup/.magisk)
  - repack con magiskboot y relleno final 0xFF hasta el tamano original
    (16 MiB en pettyl)

No modifica el kernel ni el DTB/QCDT. Usa KEEPVERITY=true y
KEEPFORCEENCRYPT=true por defecto, por lo que tampoco modifica fstab.
"""

import argparse
import gzip
import hashlib
import lzma
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import repack_boot  # noqa: E402

MAGISK_VERSION = "30.7"
MAGISK_VER_CODE = "30700"
MAGISK_APK_SHA256 = "e0d32d2123532860f97123d927b1bb86c4e08e6fd8a48bfc6b5bee0afae9ebd5"

# Archivo dentro del APK -> nombre usado por boot_patch.sh
PAYLOAD_MAP = {
    "magiskboot": "lib/armeabi-v7a/libmagiskboot.so",
    "magiskinit": "lib/armeabi-v7a/libmagiskinit.so",
    "magisk": "lib/armeabi-v7a/libmagisk.so",
    "init-ld": "lib/armeabi-v7a/libinit-ld.so",
    "stub.apk": "assets/stub.apk",
}

CPIO_MAGIC = b"070701"


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha1_bytes(data):
    return hashlib.sha1(data).hexdigest()


def load_payload(apk_path, expected_sha256):
    apk = Path(apk_path).read_bytes()
    actual = sha256_bytes(apk)
    if expected_sha256 and actual != expected_sha256:
        raise RuntimeError(
            "SHA-256 del APK de Magisk no coincide: esperado %s, obtenido %s"
            % (expected_sha256, actual)
        )
    with zipfile.ZipFile(apk_path) as zf:
        names = set(zf.namelist())
        missing = [src for src in PAYLOAD_MAP.values() if src not in names]
        if missing:
            raise RuntimeError("Faltan archivos en el APK: %s" % ", ".join(missing))
        util = zf.read("assets/util_functions.sh").decode("utf-8", "replace")
        if ("MAGISK_VER='%s'" % MAGISK_VERSION) not in util or (
            "MAGISK_VER_CODE=%s" % MAGISK_VER_CODE
        ) not in util:
            raise RuntimeError("El APK no corresponde a Magisk v%s" % MAGISK_VERSION)
        payload = {name: zf.read(src) for name, src in PAYLOAD_MAP.items()}
    return payload, actual


def write_payload(payload, dest):
    dest.mkdir(parents=True, exist_ok=True)
    for name, data in payload.items():
        path = dest / name
        path.write_bytes(data)
        if name != "stub.apk":
            os.chmod(path, 0o755)
    return {name: dest / name for name in payload}


def run(cmd, cwd, env=None, check=True):
    print("+ " + " ".join(str(c) for c in cmd), flush=True)
    res = subprocess.run(
        [str(c) for c in cmd],
        cwd=str(cwd),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    if res.stdout.strip():
        print(res.stdout.rstrip(), flush=True)
    if res.stderr.strip():
        print(res.stderr.rstrip(), file=sys.stderr, flush=True)
    if check and res.returncode != 0:
        raise RuntimeError(
            "Fallo el comando (rc=%d): %s" % (res.returncode, " ".join(str(c) for c in cmd))
        )
    return res


def parse_cpio(data):
    """Parsea cpio newc (070701) y devuelve dict nombre -> metadata + datos."""
    entries = {}
    pos = 0
    while pos + 110 <= len(data):
        if data[pos:pos + 6] != CPIO_MAGIC:
            # Magisk puede dejar relleno cero tras el TRAILER
            if data[pos:pos + 6].strip(b"\x00") == b"":
                break
            raise RuntimeError("magic cpio invalido en offset %d" % pos)
        fields = [
            int(data[pos + 6 + i * 8:pos + 6 + (i + 1) * 8], 16)
            for i in range(13)
        ]
        mode = fields[1]
        filesize = fields[6]
        namesize = fields[11]
        name_start = pos + 110
        name = data[name_start:name_start + namesize - 1].decode("utf-8", "replace")
        pos = name_start + namesize
        pos = (pos + 3) & ~3
        if name == "TRAILER!!!":
            break
        file_data = data[pos:pos + filesize]
        if len(file_data) != filesize:
            raise RuntimeError("entrada cpio truncada: %s" % name)
        pos += filesize
        pos = (pos + 3) & ~3
        entries[name] = {
            "mode": mode,
            "uid": fields[2],
            "gid": fields[3],
            "data": file_data,
        }
    return entries


def check_reference_layout(ref_bytes, img_bytes):
    ref = repack_boot.parse_boot(ref_bytes)
    img = repack_boot.parse_boot(img_bytes)
    if len(img_bytes) != len(ref_bytes):
        raise RuntimeError(
            "Tamano de imagen distinto: %d vs referencia %d" % (len(img_bytes), len(ref_bytes))
        )
    if img["kernel"] != ref["kernel"]:
        raise RuntimeError("El kernel cambio al integrar Magisk")
    if img["dt"] != ref["dt"]:
        raise RuntimeError("El DTB/QCDT cambio al integrar Magisk")
    if img["ramdisk"] == ref["ramdisk"]:
        raise RuntimeError("El ramdisk no cambio: Magisk no se aplico")
    for field in (
        "kernel_size", "kernel_addr", "ramdisk_addr", "second_size",
        "second_addr", "tags_addr", "page_size", "dt_size", "os_version", "cmdline",
    ):
        if img[field] != ref[field]:
            raise RuntimeError("Campo de cabecera alterado: %s" % field)
    # En la pagina de cabecera solo pueden cambiar ramdisk_size (16..20) y el
    # checksum/id SHA-1 de AOSP (576..608).
    allowed = set(range(16, 20)) | set(range(576, 608))
    for off, (a, b) in enumerate(zip(ref["header_page"], img["header_page"])):
        if a != b and off not in allowed:
            raise RuntimeError("Byte de cabecera alterado en offset %d" % off)
    trailing = img_bytes[img["dt_end"]:]
    if trailing != b"\xFF" * len(trailing):
        raise RuntimeError("El relleno final no es todo 0xFF")
    return ref, img


def verify_magisk_ramdisk(ref_bytes, img_bytes, payload, qemu=None, magiskboot=None):
    ref, img = check_reference_layout(ref_bytes, img_bytes)
    ramdisk = img["ramdisk"]
    if ramdisk[:2] != b"\x1f\x8b":
        raise RuntimeError("El ramdisk resultante no es gzip")
    cpio_data = gzip.decompress(ramdisk)
    entries = parse_cpio(cpio_data)

    # Si la imagen TTL de referencia lleva /dev/net/tun, Magisk debe conservarlo.
    if repack_boot.has_tun_node(ref["ramdisk"]):
        repack_boot.verify_tun_node(img["ramdisk"])

    def req(name):
        if name not in entries:
            raise RuntimeError("Falta %s en el ramdisk" % name)
        return entries[name]["data"]

    init_data = req("init")
    if init_data != payload["magiskinit"]:
        raise RuntimeError("init no coincide con magiskinit de Magisk v%s" % MAGISK_VERSION)
    if entries["init"]["mode"] & 0o777 != 0o750:
        raise RuntimeError("Permisos de init inesperados: %o" % entries["init"]["mode"])

    xz_map = {
        "overlay.d/sbin/magisk.xz": "magisk",
        "overlay.d/sbin/stub.xz": "stub.apk",
        "overlay.d/sbin/init-ld.xz": "init-ld",
    }
    for entry_name, payload_name in xz_map.items():
        packed = req(entry_name)
        try:
            unpacked = lzma.decompress(packed)
        except lzma.LZMAError as exc:
            raise RuntimeError("%s no es xz valido: %s" % (entry_name, exc))
        if unpacked != payload[payload_name]:
            raise RuntimeError("%s no coincide con %s del APK" % (entry_name, payload_name))

    config = req(".backup/.magisk").decode("utf-8", "replace")
    cfg = {}
    for line in config.splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            cfg[k.strip()] = v.strip()
    expected = {
        "KEEPVERITY": "true",
        "KEEPFORCEENCRYPT": "true",
        "RECOVERYMODE": "false",
        "VENDORBOOT": "false",
        "SHA1": sha1_bytes(ref_bytes),
    }
    for key, value in expected.items():
        if cfg.get(key) != value:
            raise RuntimeError(
                "config .backup/.magisk: %s=%r (esperado %r)" % (key, cfg.get(key), value)
            )
    req(".backup/.rmlist")

    if qemu and magiskboot:
        with tempfile.TemporaryDirectory(prefix="magisk-verify-") as td:
            td = Path(td)
            cpio_path = td / "ramdisk.cpio"
            cpio_path.write_bytes(cpio_data)
            res = run(
                [qemu, magiskboot, "cpio", str(cpio_path), "test"],
                cwd=td,
                check=False,
            )
            # magiskboot devuelve 1 cuando detecta un ramdisk parcheado por Magisk
            if res.returncode != 1:
                raise RuntimeError(
                    "magiskboot cpio test devolvio %d (se esperaba 1 = Magisk patched)"
                    % res.returncode
                )
    return ref, img, entries, cfg


def cmd_patch(args):
    src = Path(args.image)
    dst = Path(args.output)
    ref_bytes = src.read_bytes()
    ref_info = repack_boot.parse_boot(ref_bytes)
    payload, apk_sha = load_payload(args.apk, args.apk_sha256)

    with tempfile.TemporaryDirectory(prefix="magisk-patch-") as td:
        work = Path(td)
        boot_name = "boot.img"
        shutil.copyfile(src, work / boot_name)
        payload_dir = work / "payload"
        payload_paths = write_payload(payload, payload_dir)
        mb = payload_paths["magiskboot"]

        env = os.environ.copy()
        env["KEEPVERITY"] = args.keep_verity
        env["KEEPFORCEENCRYPT"] = args.keep_forceencrypt

        # 1. Unpack
        run([args.qemu, mb, "unpack", boot_name], cwd=work, env=env)
        ramdisk_cpio = work / "ramdisk.cpio"
        if not ramdisk_cpio.is_file():
            raise RuntimeError("magiskboot unpack no genero ramdisk.cpio")
        extra = work / "extra"
        if extra.is_file() and extra.read_bytes() != ref_info["dt"]:
            raise RuntimeError("El archivo extra extraido no coincide con el QCDT original")

        # 2. Estado del ramdisk: 0 = stock, 1 = ya parcheado por Magisk
        status = run(
            [args.qemu, mb, "cpio", "ramdisk.cpio", "test"], cwd=work, env=env, check=False
        )
        if status.returncode != 0:
            raise RuntimeError(
                "El ramdisk no es stock (magiskboot cpio test=%d)" % status.returncode
            )
        shutil.copyfile(ramdisk_cpio, work / "ramdisk.cpio.orig")

        # 3. SHA1 de la imagen original para .backup/.magisk
        sha_res = run([args.qemu, mb, "sha1", boot_name], cwd=work, env=env)
        candidates = [
            line.strip() for line in sha_res.stdout.splitlines()
            if re.fullmatch(r"[0-9a-f]{40}", line.strip())
        ]
        if not candidates:
            raise RuntimeError("magiskboot sha1 no devolvio un SHA-1 valido")
        sha1 = candidates[-1]
        expected_sha1 = sha1_bytes(ref_bytes)
        if sha1 != expected_sha1:
            raise RuntimeError(
                "SHA-1 de magiskboot (%s) != hashlib (%s)" % (sha1, expected_sha1)
            )

        # 4. Config y payload comprimido
        config_lines = [
            "KEEPVERITY=%s" % args.keep_verity,
            "KEEPFORCEENCRYPT=%s" % args.keep_forceencrypt,
            "RECOVERYMODE=false",
            "VENDORBOOT=false",
        ]
        if args.preinit_device:
            config_lines.append("PREINITDEVICE=%s" % args.preinit_device)
        config_lines.append("SHA1=%s" % sha1)
        (work / "config").write_text("\n".join(config_lines) + "\n", encoding="utf-8")

        for name, out_name in (
            ("magisk", "magisk.xz"),
            ("stub.apk", "stub.xz"),
            ("init-ld", "init-ld.xz"),
        ):
            shutil.copyfile(payload_paths[name], work / name)
            run([args.qemu, mb, "compress=xz", name, out_name], cwd=work, env=env)
            if not (work / out_name).is_file():
                raise RuntimeError("magiskboot no genero %s" % out_name)

        # 5. Parchear ramdisk (misma secuencia que boot_patch.sh v30.7)
        cpio_cmds = [
            "add 0750 init magiskinit",
            "mkdir 0750 overlay.d",
            "mkdir 0750 overlay.d/sbin",
            "add 0644 overlay.d/sbin/magisk.xz magisk.xz",
            "add 0644 overlay.d/sbin/stub.xz stub.xz",
            "add 0644 overlay.d/sbin/init-ld.xz init-ld.xz",
            "patch",
            "backup ramdisk.cpio.orig",
            "mkdir 000 .backup",
            "add 000 .backup/.magisk config",
        ]
        # Copiar magiskinit con el nombre que espera el comando cpio
        shutil.copyfile(payload_paths["magiskinit"], work / "magiskinit")
        os.chmod(work / "magiskinit", 0o755)
        run([args.qemu, mb, "cpio", "ramdisk.cpio"] + cpio_cmds, cwd=work, env=env)

        # Limpieza como en boot_patch.sh: sin parches binarios, conservar kernel original
        for name in (
            "ramdisk.cpio.orig", "config", "magisk.xz", "stub.xz", "init-ld.xz",
            "kernel", "magisk", "stub.apk", "init-ld", "magiskinit",
        ):
            try:
                (work / name).unlink()
            except FileNotFoundError:
                pass

        # 6. Repack
        run([args.qemu, mb, "repack", boot_name, "new-boot.img"], cwd=work, env=env)
        new_path = work / "new-boot.img"
        if not new_path.is_file():
            raise RuntimeError("magiskboot repack no genero new-boot.img")
        new_bytes = new_path.read_bytes()

        # 7. Relleno final 0xFF hasta el tamano original y verificacion completa
        new_info = repack_boot.parse_boot(new_bytes)
        if len(new_bytes) > len(ref_bytes):
            raise RuntimeError(
                "La imagen parcheada (%d) supera a la original (%d)"
                % (len(new_bytes), len(ref_bytes))
            )
        if new_info["dt_end"] > len(ref_bytes):
            raise RuntimeError("El layout parcheado no cabe en la particion original")
        final_bytes = (
            new_bytes[:new_info["dt_end"]]
            + b"\xFF" * (len(ref_bytes) - new_info["dt_end"])
        )
        verify_magisk_ramdisk(
            ref_bytes, final_bytes, payload, qemu=args.qemu, magiskboot=mb
        )
        dst.write_bytes(final_bytes)

    final_info = repack_boot.parse_boot(final_bytes)
    print("OK: %s" % dst)
    print("  Magisk: v%s (APK SHA256 %s)" % (MAGISK_VERSION, apk_sha))
    print("  tamano: %d bytes" % len(final_bytes))
    print("  kernel sha256 (identico a %s): %s" % (src.name, sha256_bytes(final_info["kernel"])))
    print("  ramdisk size: %d -> %d" % (ref_info["ramdisk_size"], final_info["ramdisk_size"]))
    print("  dt/QCDT sha256 (identico): %s" % sha256_bytes(final_info["dt"]))
    print("  imagen sha256: %s" % sha256_bytes(final_bytes))


def cmd_verify(args):
    ref_bytes = Path(args.reference).read_bytes()
    img_bytes = Path(args.image).read_bytes()
    payload, apk_sha = load_payload(args.apk, args.apk_sha256)
    with tempfile.TemporaryDirectory(prefix="magisk-verify-") as td:
        td = Path(td)
        mb = None
        if args.qemu:
            mb = td / "magiskboot"
            mb.write_bytes(payload["magiskboot"])
            os.chmod(mb, 0o755)
        _, _, entries, cfg = verify_magisk_ramdisk(
            ref_bytes,
            img_bytes,
            payload,
            qemu=args.qemu,
            magiskboot=mb,
        )
    print("OK verificacion Magisk v%s: %s" % (MAGISK_VERSION, args.image))
    print("  APK SHA256: %s" % apk_sha)
    print("  entradas cpio: %d" % len(entries))
    print("  config: %s" % ", ".join("%s=%s" % (k, cfg[k]) for k in sorted(cfg)))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)

    pp = sub.add_parser("patch", help="integra Magisk en una boot.img stock/TTL")
    pp.add_argument("--image", required=True)
    pp.add_argument("--output", required=True)
    pp.add_argument("--apk", required=True)
    pp.add_argument("--apk-sha256", default=MAGISK_APK_SHA256)
    pp.add_argument("--qemu", default="qemu-arm-static")
    pp.add_argument(
        "--keep-verity", choices=["true", "false"], default="true"
    )
    pp.add_argument(
        "--keep-forceencrypt", choices=["true", "false"], default="true"
    )
    pp.add_argument("--preinit-device", default="")
    pp.set_defaults(func=cmd_patch)

    pv = sub.add_parser("verify", help="verifica una boot.img parcheada con Magisk")
    pv.add_argument("--image", required=True)
    pv.add_argument("--reference", required=True)
    pv.add_argument("--apk", required=True)
    pv.add_argument("--apk-sha256", default=MAGISK_APK_SHA256)
    pv.add_argument("--qemu", default="qemu-arm-static")
    pv.set_defaults(func=cmd_verify)

    args = p.parse_args()
    try:
        args.func(args)
    except (RuntimeError, ValueError, OSError, zipfile.BadZipFile) as exc:
        print("ERROR: %s" % exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
