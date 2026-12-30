# TTL fix para VirtualAP en Motorola Moto E5 Play Go (`pettyl` / `XT1920-19`)

Release **preliminar (RC2)** con imágenes `boot` para la ROM stock `OPGS28.54-53-8-20` (Android 8.1, kernel Linux 3.18.71):

| Imagen | Kernel incluido | Root | Uso recomendado |
| --- | --- | --- | --- |
| `boot-stock-ttl.img` | `3.18.71-stock-ttl` (config stock + `CONFIG_NETFILTER_XT_TARGET_HL=y`) | No | Cambio mínimo sobre el kernel stock; ideal si ya tienes root por otro medio |
| `boot-stock-ttl-magisk30.7.img` | `3.18.71-stock-ttl` | **Sí, Magisk v30.7 integrado** | **Recomendada** si quieres TTL fix + root en una sola imagen |
| `boot-kenkernel-ttl-magisk30.7.img` | `3.18.71-KenKernel` (KenKernel v1.0.3 + `HL=y`) | **Sí, Magisk v30.7 integrado** | TTL fix + root + extras de KenKernel |
| `boot-kenkernel-ttl.img` | `3.18.71-KenKernel` | No | Kernel personalizado completo sin root integrado |
| `boot-stock-original.img` | Stock original sin modificar | No | Restauración de emergencia |

> **Advertencia importante**
> - Estas imágenes **no se han probado en un teléfono físico**; se compilaron y verificaron en GitHub Actions. La RC1 del TTL fix sí fue probada por el usuario y funcionó.
> - Requieren **bootloader desbloqueado** (para flashear un kernel sin firma de Motorola). El desbloqueo borra los datos del teléfono.
> - Flashear un kernel personalizado o una imagen con Magisk puede causar **bootloop** o romper componentes del fabricante (Wi-Fi, cámara, etc.). Conserva `boot-stock-original.img` y una copia de tu partición `boot` antes de flashear.
> - La ROM, los datos de usuario y la partición `system` no se tocan; solo se reemplaza la partición `boot`.

## Cambios en la RC2

### 1. Versión del kernel visible en Ajustes

En la RC1, Ajustes mostraba **“Versión del kernel: No disponible”** aunque el kernel funcionaba. El motivo era el formato de la fecha de compilación: al usar `2026-12-26 12:00:00 UTC`, el kernel embebía una cadena que Android 10/LineageOS no reconoce en su expresión regular de `uname.version` (espera un día de la semana, por ejemplo `Sat Dec 26 ...`).

En la RC2 ambos kernels se compilan con:

```text
KBUILD_BUILD_TIMESTAMP="Sat Dec 26 12:00:00 UTC 2026"
```

Resultado esperado en `/proc/version`:

```text
Linux version 3.18.71-stock-ttl (kenkernel@github-actions) (gcc version 4.8 (GCC) ) #1 SMP PREEMPT Sat Dec 26 12:00:00 UTC 2026
Linux version 3.18.71-KenKernel (kenkernel@github-actions) (gcc version 4.8 (GCC) ) #1 SMP PREEMPT Sat Dec 26 12:00:00 UTC 2026
```

Además, en `stock-ttl` se eliminó el sufijo `+` (`3.18.71-stock-ttl+` → `3.18.71-stock-ttl`). El workflow valida con `tools/check_kernel_version.py` que la cadena finaliza con `#1 SMP PREEMPT Sat Dec 26 12:00:00 UTC 2026` y que encaja con el regex que usa Android 10 para mostrar la versión.

### 2. Imágenes TTL con root Magisk v30.7 integrado

Las imágenes `boot-*-magisk30.7.img` parten de las imágenes TTL de esta misma release y llevan **Magisk v30.7 oficial preintegrado en el ramdisk**:

- Se descarga y verifica el APK oficial `Magisk-v30.7.apk` (SHA-256 `e0d32d2123532860f97123d927b1bb86c4e08e6fd8a48bfc6b5bee0afae9ebd5`) desde el release oficial de `topjohnwu/Magisk`.
- Se extraen del APK los binarios ARM `libmagiskboot.so`, `libmagiskinit.so`, `libmagisk.so`, `libinit-ld.so` y `assets/stub.apk`, y se ejecuta `magiskboot` en GitHub Actions mediante `qemu-arm-static`.
- Se replican los pasos de `scripts/boot_patch.sh` de Magisk v30.7:
  - `unpack` de la boot image TTL.
  - Parcheo del ramdisk: `init` → `magiskinit`, `overlay.d/sbin/magisk.xz`, `stub.xz`, `init-ld.xz`, backup en `.backup/` y configuración `.backup/.magisk`.
  - `repack` con `magiskboot`, conservando el kernel original (no se aplica ningún parche binario al kernel) y el DTB/QCDT.
  - Relleno final con `0xFF` hasta los 16 MiB de la partición.
- Configuración usada: `KEEPVERITY=true`, `KEEPFORCEENCRYPT=true`, `RECOVERYMODE=false`, `VENDORBOOT=false` y `SHA1` de la boot image TTL original. No se modifica `fstab` ni el cifrado de `/data`.
- En la cabecera solo cambian `ramdisk_size` y el checksum `id` de AOSP; el kernel, la cmdline, las direcciones de carga, el `dt_size` y el DTB/QCDT quedan idénticos a la imagen TTL de referencia.
- El script `tools/patch_magisk.py` verifica al final que `init` es `magiskinit`, que los `.xz` descomprimen a los binarios exactos del APK, que `.backup/.magisk` tiene la configuración y el `SHA1` esperados, que `magiskboot cpio test` detecta el ramdisk como parcheado por Magisk, y que kernel y DTB/QCDT no cambiaron.

## Qué cambia exactamente respecto al stock

Todas las imágenes se empaquetaron a partir del `boot.img` stock de `pettyl` (`SHA256 a776a545069435fe1564395d643e5a252e4d11c0f40ee2428869b12b39ea182a`):

- **Cabecera, cmdline, ramdisk y DTB (QCDT) del stock se conservan byte a byte** en las imágenes sin Magisk; lo único que cambia en la cabecera es `kernel_size`.
- En las imágenes con Magisk cambian el ramdisk y, en la cabecera, `ramdisk_size` y el `id` (checksum); kernel, cmdline, direcciones y DTB/QCDT quedan idénticos a las imágenes TTL de referencia.
- El kernel se sustituye por el `zImage` compilado con **AOSP GCC 4.8 (`arm-eabi-`)**, el mismo compilador del kernel stock.
- El área final de firma Motorola del stock (inválida al cambiar el kernel/ramdisk) se reemplaza por relleno `0xFF` hasta los mismos 16 MiB de la partición.
- El kernel resultante lleva **`CONFIG_NETFILTER_XT_TARGET_HL=y` integrado (built-in)**, lo que habilita los targets `TTL` (IPv4) y `HL` (IPv6) en la tabla `mangle` para el fallback de iptables de VirtualAP. En Linux 3.18 no hay eBPF/TC (`CONFIG_BPF_SYSCALL`, `CONFIG_NET_SCH_INGRESS` y `CONFIG_NET_CLS_BPF` no están activados), así que esta es la vía necesaria.

### Kernel `stock-ttl`

- La defconfig se genera a partir de la **configuración embebida del kernel stock** (`IKCONFIG`) y solo se cambiaron estas claves:
  - `CONFIG_NETFILTER_XT_TARGET_HL=y` (cambio funcional: target `TTL`/`HL`).
  - `CONFIG_LOCALVERSION="-stock-ttl"` y `# CONFIG_LOCALVERSION_AUTO is not set` (solo identificación reproducible; con `CONFIG_MODVERSIONS=y` el prefijo de versión no afecta a la carga de módulos).
  - `# CONFIG_KENKERNEL_LIVE is not set` (se excluye el módulo de controles de KenKernel).
- Se compila desde el árbol público `oreo-8.1.0-release-pettyl` de Motorola (vía el tag `v1.0.3-KenKernel` de `Ken-perez/KenKernel`). Ese árbol incluye arreglos necesarios para poder compilar y cargar los módulos stock:
  - F2FS legacy sincronizado con la variante Motorola/LineageOS (el enlace `fs/f2fs` del árbol público de Motorola apunta a un directorio privado ausente).
  - Compatibilidad de CRC en `kernel/module.c` **solo para el módulo `wlan`/`pronto_wlan`** (los CRC del kernel privado de Motorola no coinciden con el código público; sin esta ruta el Wi-Fi stock no cargaría).
  - Arreglos de compilación para GCC 4.8/Python 3.

### Kernel `KenKernel`

- Es `KenKernel v1.0.3` (tag `v1.0.3-KenKernel`, commit `e0ad0df6f1250ea41825da5ee843f6142d0ddb1a`), que ya trae `CONFIG_NETFILTER_XT_TARGET_HL=y`.
- Incluye perfiles Wi-Fi en `/sys/kernel/kenkernel/wifi_profile`, cambio de SELinux en caliente y la compatibilidad de WLAN stock.

## Verificar las descargas

Linux/macOS:

```sh
sha256sum -c SHA256SUMS
```

Windows PowerShell:

```powershell
Get-FileHash .\boot-stock-ttl.img -Algorithm SHA256
Get-FileHash .\boot-stock-ttl-magisk30.7.img -Algorithm SHA256
```

Compara con `SHA256SUMS`. Los archivos `*.layout.json` muestran los campos y hashes de cada sección de la imagen reempaquetada.

## Flasheo por fastboot (PC)

1. Copia tu `boot` actual como respaldo (con root en el teléfono):
   ```sh
   su -c 'dd if=/dev/block/bootdevice/by-name/boot of=/sdcard/boot-backup-original.img'
   ```
   También puedes usar `boot-stock-original.img` de esta release.
2. Verifica que el bootloader esté desbloqueado y activa Opciones de desarrollador → Desbloqueo OEM si aún no lo hiciste.
3. Apaga el teléfono y enciéndelo manteniendo **Volumen abajo + Encendido** para entrar en el bootloader/fastboot.
4. Conecta el teléfono al PC y comprueba:
   ```sh
   fastboot devices
   ```
5. Flashea la imagen elegida. Para TTL + root recomendada:
   ```sh
   fastboot flash boot boot-stock-ttl-magisk30.7.img
   ```
   Otras opciones:
   ```sh
   fastboot flash boot boot-stock-ttl.img
   fastboot flash boot boot-kenkernel-ttl-magisk30.7.img
   fastboot flash boot boot-kenkernel-ttl.img
   ```
6. Reinicia:
   ```sh
   fastboot reboot
   ```

## Flasheo sin PC (OTG + recovery)

1. Copia la imagen elegida y `boot-stock-original.img` a un USB OTG.
2. Arranca en OrangeFox/TWRP (ya instalado en el teléfono).
3. Haz primero una copia de seguridad de la partición `boot` (Backup → Boot) en el OTG.
4. Instala la imagen: **Install → Install Image → selecciona `boot-*.img` → partición Boot → desliza para flashear**.
5. Reinicia al sistema.

## Instalar la app de Magisk (solo imágenes con Magisk integrado)

La imagen ya lleva Magisk v30.7 parcheado en el ramdisk; **no vuelvas a parchear la boot.image desde la app**.

1. Descarga la app oficial **Magisk v30.7** desde el release oficial:
   `https://github.com/topjohnwu/Magisk/releases/tag/v30.7` (`Magisk-v30.7.apk`, SHA-256 `e0d32d2123532860f97123d927b1bb86c4e08e6fd8a48bfc6b5bee0afae9ebd5`).
2. Instálala en el teléfono (permite instalar apps de origen desconocido si hace falta).
3. Ábrela: debe reconocer **Magisk v30.7 instalado** y permitir gestionar permisos de root y módulos. Si muestra aviso de stub o de configuración adicional, instala la app oficial y reinicia; no uses “Instalar/Parchear” sobre la boot image.
4. Concede root a VirtualAP cuando lo pida.

## Restaurar el stock

- Fastboot: `fastboot flash boot boot-stock-original.img` y `fastboot reboot`.
- Recovery: instala `boot-stock-original.img` en la partición `boot` como en el paso anterior.

## Verificar tras el arranque

```sh
adb shell uname -r
# Debe mostrar 3.18.71-stock-ttl o 3.18.71-KenKernel (sin '+' al final)

adb shell cat /proc/version
# Debe incluir: #1 SMP PREEMPT Sat Dec 26 12:00:00 UTC 2026

adb shell su -c 'zcat /proc/config.gz | grep CONFIG_NETFILTER_XT_TARGET_HL'
# Debe mostrar CONFIG_NETFILTER_XT_TARGET_HL=y
```

En Ajustes → Acerca del teléfono → Versión del kernel debe aparecer la versión (`3.18.71-stock-ttl` o `3.18.71-KenKernel`) en lugar de “No disponible”.

Para las imágenes con Magisk:

```sh
adb shell su -c id
# uid=0(root) ... si Magisk concede root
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
| `boot-stock-ttl-magisk30.7.img` | Boot image con kernel stock + `HL=y` y Magisk v30.7 integrado |
| `boot-kenkernel-ttl.img` | Boot image con KenKernel v1.0.3 + `HL=y` |
| `boot-kenkernel-ttl-magisk30.7.img` | Boot image con KenKernel v1.0.3 + `HL=y` y Magisk v30.7 integrado |
| `boot-stock-original.img` | Boot image stock original (16 MiB) para restaurar |
| `SHA256SUMS` | SHA-256 de todos los archivos de la release |
| `boot-*-ttl.layout.json`, `boot-*-magisk30.7.layout.json` | Campos, offsets y hashes de las secciones de cada boot image |
| `stock-original.config` | Configuración embebida del kernel stock original |
| `stock-ttl.config`, `pettyl_stock_ttl_defconfig` | Configuración usada por el kernel `stock-ttl` |
| `kenkernel.config` | Configuración del kernel KenKernel compilado |
| `config-diff-stock-vs-stock-ttl.txt`, `config-diff-stock-vs-kenkernel.txt` | Diffs de configuración frente al kernel stock |
| `build-info.txt` | Commit, tag, toolchain, fecha de compilación y resumen de Magisk |
| `README-TTL.es.md` | Esta guía |

## Compilación reproducible

El workflow `.github/workflows/build.yml` de este repositorio:

1. Verifica el SHA-256 del `boot.img` stock y descarga/verifica el APK oficial de Magisk v30.7.
2. Clona `Ken-perez/KenKernel` en el tag `v1.0.3-KenKernel` y descarga AOSP GCC 4.8 (`arm-eabi-`) verificando su SHA-256.
3. Compila KenKernel con `kenkernel_pettyl_defconfig` y comprueba `CONFIG_NETFILTER_XT_TARGET_HL=y`, `xt_HL.o`, `CONFIG_KENKERNEL_LIVE=y`, la versión `3.18.71-KenKernel` y que la cadena de versión encaja con Android 10.
4. Extrae la configuración stock del propio `zImage` stock, genera la defconfig `stock + HL` y compila el kernel `3.18.71-stock-ttl`, comprobando `CONFIG_NETFILTER_XT_TARGET_HL=y`, `xt_HL.o`, `CONFIG_MODVERSIONS=y`, `IKCONFIG=y`, `KENKERNEL_LIVE` desactivado, la versión sin `+` y el formato de fecha con día de la semana.
5. Reempaqueta ambas `boot.img` con `tools/repack_boot.py`, que verifica byte a byte que el ramdisk, el DTB, la cmdline y los campos de cabecera (salvo `kernel_size`) son idénticos al stock.
6. Integra Magisk v30.7 en ambas imágenes TTL con `tools/patch_magisk.py` (ejecutando `magiskboot` ARM con `qemu-arm-static`) y verifica el resultado con `tools/patch_magisk.py verify`.
7. Genera `SHA256SUMS`, los diffs de configuración y publica la prerelease `v1.0.0-ttl-rc2`.
