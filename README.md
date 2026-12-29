# Moto-boot

Repositorio de imágenes `boot` para el **Motorola Moto E5 Play Go** (`pettyl` / `XT1920-19`, ROM stock `OPGS28.54-53-8-20`, Linux 3.18.71).

## Contenido

- `boot.img`: imagen `boot` stock original (16 MiB, SHA-256 `a776a545069435fe1564395d643e5a252e4d11c0f40ee2428869b12b39ea182a`).
- `.github/workflows/build.yml`: compila KenKernel (tag `v1.0.3-KenKernel`) y un kernel stock + `CONFIG_NETFILTER_XT_TARGET_HL=y`, reempaqueta ambas `boot.img` conservando cabecera/cmdline/ramdisk/DTB del stock y publica la prerelease `v1.0.0-ttl-rc1`.
- `tools/repack_boot.py`: inspección, extracción del kernel y reempaquetado verificado de la `boot.img` de `pettyl`.
- `docs/README-TTL.es.md`: guía de verificación, flasheo (fastboot / OTG) y restauración.
- `docs/RELEASE_NOTES-TTL-rc1.es.md`: notas de la prerelease.

## Prerelease

Las imágenes y su guía están en la release **`v1.0.0-ttl-rc1`** (marcada como prerelease):

- `boot-stock-ttl.img`: kernel stock + `CONFIG_NETFILTER_XT_TARGET_HL=y` (recomendada para empezar).
- `boot-kenkernel-ttl.img`: KenKernel v1.0.3 + `HL=y`.
- `boot-stock-original.img`: stock original para restaurar.

El objetivo es habilitar los targets `TTL`/`HL` de `iptables`/`ip6tables` en `mangle` para el TTL fix de VirtualAP en kernels 3.18 sin eBPF/TC.

> Las imágenes no se han probado en un teléfono físico; requieren bootloader desbloqueado y su flasheo puede causar bootloop. Conserva una copia de la partición `boot`. Consulta `docs/README-TTL.es.md`.
