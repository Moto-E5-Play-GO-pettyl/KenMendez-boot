# TTL fix para VirtualAP en Moto E5 Play Go (`pettyl`) — RC2

**Prerelease** con imágenes `boot.img` para la ROM stock `OPGS28.54-53-8-20` (kernel Linux 3.18.71, Android 8.1). Se compiló y verificó en GitHub Actions; las imágenes aún no se han probado en un teléfono físico. La RC1 del TTL fix sí fue probada por el usuario y funcionó.

## Novedades de la RC2

- **Versión del kernel visible en Ajustes**: los kernels se compilan con `KBUILD_BUILD_TIMESTAMP="Sat Dec 26 12:00:00 UTC 2026"` para que `/proc/version` incluya el día de la semana que espera Android 10/LineageOS. Se acabó el “Versión del kernel: No disponible”.
- **Sin sufijo `+` en `stock-ttl`**: ahora la versión es `3.18.71-stock-ttl` (antes `3.18.71-stock-ttl+`).
- **Root Magisk v30.7 preintegrado**: nuevas imágenes TTL con Magisk v30.7 oficial en el ramdisk.

## Imágenes incluidas

- **`boot-stock-ttl-magisk30.7.img`** — kernel `3.18.71-stock-ttl` + `CONFIG_NETFILTER_XT_TARGET_HL=y` + **Magisk v30.7 integrado**. Recomendada para TTL fix + root.
- **`boot-kenkernel-ttl-magisk30.7.img`** — kernel `3.18.71-KenKernel` v1.0.3 + `HL=y` + **Magisk v30.7 integrado**.
- **`boot-stock-ttl.img`** — kernel `3.18.71-stock-ttl` (config stock + `HL=y`), sin root integrado.
- **`boot-kenkernel-ttl.img`** — kernel `3.18.71-KenKernel` v1.0.3, sin root integrado.
- **`boot-stock-original.img`** — `boot.img` stock original para restaurar.

Las imágenes sin Magisk conservan byte a byte la cabecera (salvo `kernel_size`), la cmdline, el ramdisk y el DTB del `boot.img` stock. Las imágenes con Magisk parten de las imágenes TTL de esta release: conservan kernel, cmdline y DTB/QCDT idénticos, y solo cambian el ramdisk y la cabecera en `ramdisk_size` e `id` (checksum). Todas usan relleno `0xFF` hasta 16 MiB y requieren bootloader desbloqueado.

## Magisk v30.7

- APK oficial verificado: `Magisk-v30.7.apk` de `https://github.com/topjohnwu/Magisk/releases/tag/v30.7`
  SHA-256: `e0d32d2123532860f97123d927b1bb86c4e08e6fd8a48bfc6b5bee0afae9ebd5`
- El parcheo sigue los pasos de `scripts/boot_patch.sh` de Magisk v30.7 con `KEEPVERITY=true` y `KEEPFORCEENCRYPT=true` (no toca `fstab` ni el cifrado de `/data`).
- Tras flashear una imagen con Magisk, instala la app oficial **Magisk v30.7** en el teléfono y ábrela; debe reconocer Magisk ya instalado. **No vuelvas a parchear la boot image desde la app.**
- El workflow verifica que `init` es `magiskinit`, que los binarios `.xz` del ramdisk coinciden con los del APK oficial, que `.backup/.magisk` contiene la configuración y el `SHA1` esperados, y que `magiskboot cpio test` detecta el ramdisk como parcheado por Magisk.

## Archivos

- `boot-stock-ttl.img`, `boot-kenkernel-ttl.img`
- `boot-stock-ttl-magisk30.7.img`, `boot-kenkernel-ttl-magisk30.7.img`
- `boot-stock-original.img`
- `SHA256SUMS`
- `stock-original.config`, `stock-ttl.config`, `pettyl_stock_ttl_defconfig`, `kenkernel.config`
- `config-diff-stock-vs-stock-ttl.txt`, `config-diff-stock-vs-kenkernel.txt`
- `boot-stock-ttl.layout.json`, `boot-kenkernel-ttl.layout.json`, `boot-stock-ttl-magisk30.7.layout.json`, `boot-kenkernel-ttl-magisk30.7.layout.json`
- `build-info.txt`
- `README-TTL.es.md` (guía completa de verificación, flasheo, instalación de Magisk y restauración)

## Flasheo rápido (bootloader desbloqueado)

Con el teléfono en fastboot (`Volumen abajo + Encendido`):

```sh
fastboot devices
fastboot flash boot boot-stock-ttl-magisk30.7.img
fastboot reboot
```

Sin PC: copia la imagen a un USB OTG, arranca en OrangeFox/TWRP, haz backup de `boot` e instala la imagen en la partición `boot` (Install → Install Image). Para volver atrás: `fastboot flash boot boot-stock-original.img` o instala `boot-stock-original.img` desde recovery.

## Verificación

```sh
adb shell uname -r
# 3.18.71-stock-ttl  o  3.18.71-KenKernel (sin '+')

adb shell cat /proc/version
# ... #1 SMP PREEMPT Sat Dec 26 12:00:00 UTC 2026

adb shell su -c id
# uid=0(root) ... (en imágenes con Magisk, tras conceder root)
```

En Ajustes la versión del kernel debe mostrarse correctamente. Comprueba siempre `sha256sum -c SHA256SUMS` antes de flashear.

## Notas técnicas y limitaciones

- **Kernel `stock-ttl`**: la defconfig parte de la configuración embebida del kernel stock; los únicos cambios son `CONFIG_NETFILTER_XT_TARGET_HL=y`, `CONFIG_LOCALVERSION="-stock-ttl"`, `LOCALVERSION_AUTO` desactivado y `CONFIG_KENKERNEL_LIVE` desactivado. Se compila con AOSP GCC 4.8 (`arm-eabi-`).
- **Kernel KenKernel**: tag `v1.0.3-KenKernel` (commit `e0ad0df6f1250ea41825da5ee843f6142d0ddb1a`), sin cambios de código; ya trae `HL=y`.
- No se ha probado el arranque en hardware real. Riesgos: bootloop, Wi-Fi inestable u otros fallos de drivers. Guarda `boot-stock-original.img` y un backup de tu partición `boot`.
- El TTL fix de VirtualAP requiere root y que la app aplique su regla; el kernel solo proporciona los targets `TTL`/`HL`.
- La RC1 (`v1.0.0-ttl-rc1`) se mantiene intacta como referencia.
