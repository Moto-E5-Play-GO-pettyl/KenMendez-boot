# TTL fix para VirtualAP en Moto E5 Play Go (`pettyl`) — RC1

**Prerelease preliminar** con dos `boot.img` para la ROM stock `OPGS28.54-53-8-20` (kernel Linux 3.18.71, Android 8.1). Se compiló y verificó en GitHub Actions; **aún no se ha probado en un teléfono físico**.

## Imágenes incluidas

- **`boot-stock-ttl.img`** — kernel `3.18.71-stock-ttl`: configuración del kernel stock + `CONFIG_NETFILTER_XT_TARGET_HL=y` integrado (built-in). Es la opción recomendada para probar primero por tener el cambio mínimo.
- **`boot-kenkernel-ttl.img`** — kernel `3.18.71-KenKernel` v1.0.3, que ya incluye `CONFIG_NETFILTER_XT_TARGET_HL=y`, además de los extras de KenKernel (`/sys/kernel/kenkernel`, perfiles Wi-Fi, compatibilidad WLAN stock).
- **`boot-stock-original.img`** — `boot.img` stock original para restaurar.

Ambas imágenes conservan **byte a byte la cabecera (salvo `kernel_size`), la cmdline, el ramdisk y el DTB** del `boot.img` stock (`SHA256 a776a545…`). Solo se sustituye el kernel, compilado con AOSP GCC 4.8 (`arm-eabi-`). La firma Motorola original del final de la partición se reemplaza por relleno `0xFF` hasta 16 MiB (el bootloader debe estar desbloqueado).

Con `HL=y` el kernel habilita los targets `TTL` (IPv4) y `HL` (IPv6) en la tabla `mangle`; en Linux 3.18 no hay eBPF/TC, por lo que VirtualAP usa su fallback de iptables.

## Archivos

- `boot-stock-ttl.img`, `boot-kenkernel-ttl.img`, `boot-stock-original.img`
- `SHA256SUMS`
- `stock-original.config`, `stock-ttl.config`, `pettyl_stock_ttl_defconfig`, `kenkernel.config`
- `config-diff-stock-vs-stock-ttl.txt`, `config-diff-stock-vs-kenkernel.txt`
- `boot-stock-ttl.layout.json`, `boot-kenkernel-ttl.layout.json`
- `build-info.txt`
- `README-TTL.es.md` (guía completa de verificación, flasheo y restauración)

## Flasheo rápido (bootloader desbloqueado)

Con el teléfono en fastboot (`Volumen abajo + Encendido`):

```sh
fastboot devices
fastboot flash boot boot-stock-ttl.img
fastboot reboot
```

Sin PC: copia la imagen a un USB OTG, arranca en OrangeFox/TWRP, haz backup de `boot` e instala la imagen en la partición `boot` (Install → Install Image). Para volver atrás: `fastboot flash boot boot-stock-original.img` o instala `boot-stock-original.img` desde recovery.

## Verificación

```sh
adb shell uname -r
# 3.18.71-stock-ttl  o  3.18.71-KenKernel

adb shell su -c 'zcat /proc/config.gz | grep CONFIG_NETFILTER_XT_TARGET_HL'
# CONFIG_NETFILTER_XT_TARGET_HL=y

adb shell su -c 'iptables -t mangle -A POSTROUTING -j TTL --ttl-set 64 && iptables -t mangle -D POSTROUTING -j TTL --ttl-set 64'
adb shell su -c 'ip6tables -t mangle -A POSTROUTING -j HL --hl-set 64 && ip6tables -t mangle -D POSTROUTING -j HL --hl-set 64'
```

Comprueba siempre `sha256sum -c SHA256SUMS` antes de flashear.

## Notas técnicas y limitaciones

- **Kernel `stock-ttl`**: la defconfig parte de la configuración embebida del kernel stock; los únicos cambios son `CONFIG_NETFILTER_XT_TARGET_HL=y`, `CONFIG_LOCALVERSION="-stock-ttl"`, `LOCALVERSION_AUTO` desactivado y `CONFIG_KENKERNEL_LIVE` desactivado. Se compila desde el árbol público `oreo-8.1.0-release-pettyl` (tag `v1.0.3-KenKernel`) porque el código público de Motorola no incluye el destino privado del enlace `fs/f2fs`; el árbol aporta el F2FS legacy, los arreglos de compilación y la compatibilidad de CRC limitada al módulo `wlan`/`pronto_wlan` necesaria para el Wi-Fi stock.
- **Kernel KenKernel**: tag `v1.0.3-KenKernel` (commit `e0ad0df6f1250ea41825da5ee843f6142d0ddb1a`), sin cambios de código; su defconfig ya tenía `HL=y`.
- No se ha probado el arranque en hardware real. Riesgos: bootloop, Wi-Fi inestable u otros fallos de drivers. Guarda `boot-stock-original.img` y un backup de tu partición `boot`.
- El TTL fix de VirtualAP requiere además root y que la app aplique su regla; el kernel solo proporciona los targets `TTL`/`HL`.
