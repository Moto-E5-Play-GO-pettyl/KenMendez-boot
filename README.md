# Moto-boot

Repositorio de imágenes `boot` para el **Motorola Moto E5 Play Go** (`pettyl` / `XT1920-19`, kernel Linux 3.18.71, ARM 32-bit, Android 10 / LineageOS 17.1).

## Contenido

- `boot.img`: imagen `boot` stock original (16 MiB, SHA-256 `a776a545069435fe1564395d643e5a252e4d11c0f40ee2428869b12b39ea182a`).
- `.github/workflows/build.yml`: compila KenKernel (tag `v1.0.3-KenKernel`) y un kernel stock + `CONFIG_NETFILTER_XT_TARGET_HL=y`, aplica el soporte de Droidspaces (fragmento Kconfig y parche `xt_qtaguid` adaptados a Linux 3.18), reempaqueta ambas `boot.img` conservando cabecera/cmdline/ramdisk/DTB del stock, integra Magisk v30.7 y publica la prerelease `v1.0.0-ttl-rc3`.
- `tools/repack_boot.py`: inspección, extracción del kernel y reempaquetado verificado de la `boot.img` de `pettyl`.
- `tools/patch_magisk.py`: integración y verificación de Magisk v30.7 en las boot images.
- `tools/droidspaces.fragment`: opciones de kernel que necesita Droidspaces v7.6.0 en Linux 3.18.
- `tools/patches/0001-xt_qtaguid-avoid-dev_get_stats.patch`: parche `xt_qtaguid` adaptado a 3.18.
- `tools/apply_kconfig_fragment.py` y `tools/check_kernel_config.py`: fusión y validación de la configuración del kernel.
- `docs/README-TTL.es.md`: guía de verificación, flasheo (fastboot / OTG), Magisk y restauración.
- `docs/DROIDSPACES.es.md`: guía de Droidspaces en `pettyl` y limitaciones de 3.18.
- `docs/RELEASE_NOTES-TTL-rc3.es.md`: notas de la prerelease.

## Prerelease

Las imágenes y su guía están en la release **`v1.0.0-ttl-rc3`** (marcada como prerelease):

- `boot-stock-ttl-magisk30.7.img`: kernel `3.18.71-stock-ttl` + TTL fix + Droidspaces + Magisk v30.7 integrado (recomendada).
- `boot-kenkernel-ttl-magisk30.7.img`: KenKernel v1.0.3 + TTL fix + Droidspaces + Magisk v30.7 integrado.
- `boot-stock-ttl.img` y `boot-kenkernel-ttl.img`: las mismas variantes sin root integrado.
- `boot-stock-original.img`: stock original para restaurar.

El objetivo del TTL fix es habilitar los targets `TTL`/`HL` de `iptables`/`ip6tables` en `mangle` para el TTL fix de VirtualAP en kernels 3.18 sin eBPF/TC. La RC3 añade además el soporte de Droidspaces v7.6.0 (namespaces, red NAT, cgroups v1, OverlayFS, devtmpfs y parche `xt_qtaguid`).

Las releases `v1.0.0-ttl-rc1` y `v1.0.0-ttl-rc2` se mantienen intactas.

> Las imágenes no se han probado en un teléfono físico; requieren bootloader desbloqueado y su flasheo puede causar bootloop. Conserva una copia de la partición `boot`. Consulta `docs/README-TTL.es.md`.
