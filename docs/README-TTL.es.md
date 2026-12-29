# TTL fix para VirtualAP en Motorola Moto E5 Play Go (`pettyl` / `XT1920-19`)

Release **preliminar (RC1)** con dos imágenes `boot` para la ROM stock `OPGS28.54-53-8-20` (Android 8.1, kernel Linux 3.18.71):

| Imagen | Kernel | Uso recomendado |
| --- | --- | --- |
| `boot-stock-ttl.img` | `3.18.71-stock-ttl` (config stock + `CONFIG_NETFILTER_XT_TARGET_HL=y`) | **Recomendada para empezar**: cambio mínimo sobre el kernel stock |
| `boot-kenkernel-ttl.img` | `3.18.71-KenKernel` (KenKernel v1.0.3 + `HL=y`) | Kernel personalizado completo (incluye controles `/sys/kernel/kenkernel` y perfiles Wi-Fi) |
| `boot-stock-original.img` | Stock original sin modificar | Restauración de emergencia |

> **Advertencia importante**
> - Estas imágenes **no se han probado en un teléfono físico**; se compilaron y verificaron en GitHub Actions.
> - Requieren **bootloader desbloqueado** (para flashear un kernel sin firma de Motorola). El desbloqueo borra los datos del teléfono.
> - Flashear un kernel personalizado puede causar **bootloop** o romper componentes del fabricante (Wi-Fi, cámara, etc.). Conserva `boot-stock-original.img` y una copia de tu partición `boot` antes de flashear.
> - La ROM, los datos de usuario y la partición `system` no se tocan; solo se reemplaza la partición `boot`.

## Qué cambia exactamente

Ambas imágenes se empaquetaron a partir del `boot.img` stock de `pettyl` (`SHA256 a776a545069435fe1564395d643e5a252e4d11c0f40ee2428869b12b39ea182a`):

- **Cabecera, cmdline, ramdisk y DTB (QCDT) del stock se conservan byte a byte**; lo único que cambia en la cabecera es `kernel_size`.
- El kernel se sustituye por el `zImage` compilado con **AOSP GCC 4.8 (`arm-eabi-`)**, el mismo compilador del kernel stock.
- El área final de firma Motorola del stock (inválida al cambiar el kernel) se reemplaza por relleno `0xFF` hasta los mismos 16 MiB de la partición.
- El kernel resultante lleva **`CONFIG_NETFILTER_XT_TARGET_HL=y` integrado (built-in)**, lo que habilita los targets `TTL` (IPv4) y `HL` (IPv6) en la tabla `mangle` para el fallback de iptables de VirtualAP. En Linux 3.18 no hay eBPF/TC (`CONFIG_BPF_SYSCALL`, `CONFIG_NET_SCH_INGRESS` y `CONFIG_NET_CLS_BPF` no están activados), así que esta es la vía necesaria.

### Kernel `stock-ttl`

- La defconfig se generó a partir de la **configuración embebida del kernel stock** (`IKCONFIG`) y solo se cambiaron estas claves:
  - `CONFIG_NETFILTER_XT_TARGET_HL=y` (cambio funcional: target `TTL`/`HL`).
  - `CONFIG_LOCALVERSION="-stock-ttl"` y `# CONFIG_LOCALVERSION_AUTO is not set` (solo identificación reproducible; con `CONFIG_MODVERSIONS=y` el prefijo de versión no afecta a la carga de módulos).
  - `# CONFIG_KENKERNEL_LIVE is not set` (se excluye el módulo de controles de KenKernel).
- Se compila desde el árbol público `oreo-8.1.0-release-pettyl` de Motorola (vía el tag `v1.0.3-KenKernel` de `Ken-perez/KenKernel`). Ese árbol incluye arreglos necesarios para poder compilar y cargar los módulos stock:
  - F2FS legacy sincronizado con la variante Motorola/LineageOS (el enlace `fs/f2fs` del árbol público de Motorola apunta a un directorio privado ausente).
  - Compatibilidad de CRC en `kernel/module.c` **solo para el módulo `wlan`/`pronto_wlan`** (los CRC del kernel privado de Motorola no coinciden con el código público; sin esta ruta el Wi-Fi stock no cargaría).
  - Arreglos de compilación para GCC 4.8/Python 3.
- Diff completo incluido en `config-diff-stock-vs-stock-ttl.txt`.

### Kernel `KenKernel`

- Es `KenKernel v1.0.3` (tag `v1.0.3-KenKernel`, commit `e0ad0df6f1250ea41825da5ee843f6142d0ddb1a`), que ya trae `CONFIG_NETFILTER_XT_TARGET_HL=y`.
- Incluye perfiles Wi-Fi en `/sys/kernel/kenkernel/wifi_profile`, cambio de SELinux en caliente y la compatibilidad de WLAN stock.
- Diff completo de configuración frente al stock en `config-diff-stock-vs-kenkernel.txt`.

## Verificar las descargas

Linux/macOS:

```sh
sha256sum -c SHA256SUMS
```

Windows PowerShell:

```powershell
Get-FileHash .\boot-stock-ttl.img -Algorithm SHA256
Get-FileHash .\boot-kenkernel-ttl.img -Algorithm SHA256
```

Compara con `SHA256SUMS`. Los archivos `*.layout.json` muestran los campos y hashes de cada sección de la imagen reempaquetada.

## Flasheo por fastboot (PC)

1. Copia tu `boot` actual como respaldo (con root en el teléfono):
   ```sh
   su -c 'dd if=/dev/block/bootdevice/by-name/boot of=/sdcard/boot-backup-original.img'
   ```
   También puedes usar `boot-stock-original.img` de esta release.
2. Verifica que el bootloader está desbloqueado y activa Opciones de desarrollador → Desbloqueo OEM si aún no lo hiciste.
3. Apaga el teléfono y enciéndelo manteniendo **Volumen abajo + Encendido** para entrar en el bootloader/fastboot.
4. Conecta el teléfono al PC y comprueba:
   ```sh
   fastboot devices
   ```
5. Flashea la imagen elegida:
   ```sh
   fastboot flash boot boot-stock-ttl.img
   # o:
   # fastboot flash boot boot-kenkernel-ttl.img
   ```
6. Reinicia:
   ```sh
   fastboot reboot
   ```

## Flasheo sin PC (OTG + recovery)

1. Copia `boot-stock-ttl.img` (o `boot-kenkernel-ttl.img`) y `boot-stock-original.img` a un USB OTG.
2. Arranca en OrangeFox/TWRP (ya instalado en el teléfono).
3. Haz primero una copia de seguridad de la partición `boot` (Backup → Boot) en el OTG.
4. Instala la imagen: **Install → Install Image → selecciona `boot-*.img` → partición Boot → desliza para flashear**.
5. Reinicia al sistema.

## Restaurar el stock

- Fastboot: `fastboot flash boot boot-stock-original.img` y `fastboot reboot`.
- Recovery: instala `boot-stock-original.img` en la partición `boot` como en el paso anterior.

## Verificar tras el arranque

```sh
adb shell uname -r
# Debe mostrar 3.18.71-stock-ttl o 3.18.71-KenKernel

adb shell su -c 'zcat /proc/config.gz | grep CONFIG_NETFILTER_XT_TARGET_HL'
# Debe mostrar CONFIG_NETFILTER_XT_TARGET_HL=y

adb shell su -c 'cat /proc/net/ip_tables_targets | grep -i "^TTL$"'
adb shell su -c 'cat /proc/net/ip6_tables_targets | grep -i "^HL$"'
```

Prueba rápida de los targets (se añade y se borra la regla):

```sh
adb shell su -c 'iptables -t mangle -A POSTROUTING -j TTL --ttl-set 64 && iptables -t mangle -D POSTROUTING -j TTL --ttl-set 64'
adb shell su -c 'ip6tables -t mangle -A POSTROUTING -j HL --hl-set 64 && ip6tables -t mangle -D POSTROUTING -j HL --hl-set 64'
```

Con el target disponible, VirtualAP (con root) debe detectar el soporte por iptables en el fallback y aplicar su TTL fix. Si VirtualAP no lo aplica, revisa sus permisos de root y su registro; el kernel solo aporta el soporte de los targets `TTL`/`HL`.

## Archivos de la release

| Archivo | Contenido |
| --- | --- |
| `boot-stock-ttl.img` | Boot image con kernel stock + `HL=y` |
| `boot-kenkernel-ttl.img` | Boot image con KenKernel v1.0.3 + `HL=y` |
| `boot-stock-original.img` | Boot image stock original (16 MiB) para restaurar |
| `SHA256SUMS` | SHA-256 de todos los archivos de la release |
| `boot-stock-ttl.layout.json`, `boot-kenkernel-ttl.layout.json` | Campos, offsets y hashes de las secciones de cada boot image |
| `stock-original.config` | Configuración embebida del kernel stock original |
| `stock-ttl.config`, `pettyl_stock_ttl_defconfig` | Configuración usada por el kernel `stock-ttl` |
| `kenkernel.config` | Configuración del kernel KenKernel compilado |
| `config-diff-stock-vs-stock-ttl.txt`, `config-diff-stock-vs-kenkernel.txt` | Diffs de configuración frente al kernel stock |
| `build-info.txt` | Commit, tag, toolchain y resumen de compilación |
| `README-TTL.es.md` | Esta guía |

## Compilación reproducible

El workflow `.github/workflows/build.yml` de este repositorio:

1. Verifica el SHA-256 del `boot.img` stock.
2. Clona `Ken-perez/KenKernel` en el tag `v1.0.3-KenKernel` y descarga AOSP GCC 4.8 (`arm-eabi-`) verificando su SHA-256.
3. Compila KenKernel con `kenkernel_pettyl_defconfig` y comprueba `CONFIG_NETFILTER_XT_TARGET_HL=y`, `xt_HL.o`, `CONFIG_KENKERNEL_LIVE=y` y la versión `3.18.71-KenKernel` en `Image`.
4. Extrae la configuración stock del propio `zImage` stock, genera la defconfig `stock + HL` y compila el kernel `3.18.71-stock-ttl`, comprobando `CONFIG_NETFILTER_XT_TARGET_HL=y`, `xt_HL.o`, `CONFIG_MODVERSIONS=y`, `IKCONFIG=y`, `KENKERNEL_LIVE` desactivado y la versión en `Image`.
5. Reempaqueta ambas `boot.img` con `tools/repack_boot.py`, que verifica byte a byte que el ramdisk, el DTB, la cmdline y los campos de cabecera (salvo `kernel_size`) son idénticos al stock.
6. Genera `SHA256SUMS`, los diffs de configuración y publica la prerelease `v1.0.0-ttl-rc1`.
