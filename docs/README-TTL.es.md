# TTL fix + soporte Droidspaces para Motorola Moto E5 Play Go (`pettyl` / `XT1920-19`) — RC5

Release **preliminar (RC5)** con imágenes `boot` de 16 MiB para el kernel Linux 3.18.71 (ARM 32-bit, Android 10 / LineageOS 17.1):

| Imagen | Kernel incluido | Root | Uso recomendado |
| --- | --- | --- | --- |
| `boot-stock-ttl.img` | `3.18.71-stock-ttl` (config stock + `HL=y` + opciones Droidspaces RC5 + symlink `/dev/net/tun`) | No | Cambio mínimo sobre el kernel stock; ideal si ya tienes root por otro medio |
| `boot-stock-ttl-magisk30.7.img` | `3.18.71-stock-ttl` (con opciones Droidspaces RC5 + symlink `/dev/net/tun`) | **Sí, Magisk v30.7 integrado** | **Recomendada** para TTL fix + root + Droidspaces en una sola imagen |
| `boot-kenkernel-ttl-magisk30.7.img` | `3.18.71-KenKernel` (KenKernel v1.0.3 + `HL=y` + opciones Droidspaces RC5 + symlink `/dev/net/tun`) | **Sí, Magisk v30.7 integrado** | TTL fix + root + Droidspaces + extras de KenKernel |
| `boot-kenkernel-ttl.img` | `3.18.71-KenKernel` (con opciones Droidspaces RC5 + symlink `/dev/net/tun`) | No | Kernel personalizado completo sin root integrado |
| `boot-stock-original.img` | Stock original sin modificar | No | Restauración de emergencia |

> **Estado de pruebas**
> - La **RC3** fue flasheada y probada en un **Motorola Moto E5 Play Go físico** el 30/12/2026: el kernel arranca correctamente y **Droidspaces v7.6.0 funciona con contenedores en modo Privilegiado**. Esa prueba también destapó dos problemas: un **kernel panic al detener el contenedor** y la falta de `/dev/net/tun` para TUN/TAP.
> - La **RC4** corrigió el panic (`CONFIG_DEVPTS_MULTIPLE_INSTANCES=y`); el usuario confirmó en el teléfono físico que **ya puede detener contenedores sin reinicio**. Sin embargo, `droidspaces check` con la RC4 dio **30/36 en verde** y seguía marcando **TUN/TAP ✗**: el bloque de la RC4 usaba `mknod`, que no es un builtin válido de `init` en Android, así que `/dev/net/tun` no se creaba.
> - La **RC5** corrige TUN/TAP con el symlink canónico de AOSP (`mkdir /dev/net` y `symlink ../tun /dev/net/tun`), sin tocar el kernel ni la configuración; está compilada y verificada en CI y queda pendiente de confirmar TUN/TAP en el teléfono físico. El **TTL fix de VirtualAP** ya quedó validado en hardware real con las RC1 y RC2, y sigue integrado con `CONFIG_NETFILTER_XT_TARGET_HL=y`.
> - Requieren **bootloader desbloqueado** (para flashear un kernel sin firma de Motorola). El desbloqueo borra los datos del teléfono.
> - Flashear un kernel personalizado o una imagen con Magisk puede causar **bootloop** o romper componentes del fabricante (Wi-Fi, cámara, etc.). Conserva `boot-stock-original.img` y una copia de tu partición `boot` antes de flashear.
> - La ROM, los datos de usuario y la partición `system` no se tocan; solo se reemplaza la partición `boot`.
> - La RC5 mantiene `CONFIG_ANDROID_PARANOID_NETWORK` desactivado siguiendo la guía de Droidspaces; lee la nota de seguridad en `RELEASE_NOTES-TTL-rc5.es.md` y en `DROIDSPACES.es.md`.

## Novedades de la RC5

- **TUN/TAP corregido (`/dev/net/tun`)**: la RC4 intentó crear el nodo con `mknod /dev/net/tun c 10 200` en `init.rc`, pero `mknod` no es un builtin válido de `init` en Android 8.1/10 y la línea se ignoraba; además, ueventd crea el dispositivo real como `/dev/tun` (`10:200`, regla stock `/dev/tun 0660 system vpn`). La RC5 añade a `init.rc` el bloque canónico de AOSP:

  ```text
  on post-fs-data
      mkdir /dev/net 0755 root root
      symlink ../tun /dev/net/tun
  ```

  Ya no usa `mknod` ni añade una regla ociosa a `ueventd.rc`; `ueventd.rc` queda igual que en el stock. Está en las cuatro imágenes TTL (con y sin Magisk); `boot-stock-original.img` sigue intacto. `verify-tun` comprueba el symlink y rechaza el antiguo `mknod`.
- **Fix del kernel panic al detener contenedores (introducido en la RC4 y confirmado en hardware)**: la RC3 no tenía `CONFIG_DEVPTS_MULTIPLE_INSTANCES`; en 3.18 eso hacía que `devpts` ignorara `newinstance`, no existiera `/dev/pts/ptmx` y Droidspaces creara `/dev/ptmx` como inodo del tmpfs `/dev`. Al parar el contenedor se liberaba el tmpfs con el inodo aún retenido y terminaba en `shmem_free_inode` ← `devpts_del_ref` ← `release_tty` ← `tty_release`. La RC4 activó `CONFIG_DEVPTS_MULTIPLE_INSTANCES=y` en ambos kernels y el usuario confirmó en el teléfono que ya puede detener contenedores sin reinicio; la causa raíz y la traza completas están en [`RELEASE_NOTES-TTL-rc4.es.md`](RELEASE_NOTES-TTL-rc4.es.md).
- **Configuración de Droidspaces completa para 3.18**: además de `DEVPTS_MULTIPLE_INSTANCES=y`, se añaden todas las opciones de firewall UFW/Fail2Ban que existen en 3.18 (matches `COMMENT`, `STATE`, `CONNTRACK`, `MULTIPORT`, `HL`, `RECENT`, `LIMIT`, `HASHLIMIT`, `PKTTYPE`, `MARK`, `TARGET_MARK`, targets `REJECT` IPv4/IPv6, `LOG`, `NFLOG`, `IP_SET` con `hash:ip` y `hash:net`, `NETFILTER_XT_SET`, `NETFILTER_NETLINK_QUEUE` y `NETFILTER_NETLINK_LOG`) y se fija explícitamente `# CONFIG_NETFILTER_XT_MATCH_OWNER is not set` por el conflicto con `QTAGUID`.
- **Resultado de `droidspaces check`**: la RC5 debe dar **31 de 36 comprobaciones en verde** (incluido **TUN/TAP** y los 10 `[MUST HAVE]`); quedan 5 pendientes inevitables en 3.18: **Cgroup v2 support**, **Cgroup namespace**, **New mount API**, **Owner-mapped bind mounts** y **Process limit support**. La RC4 dio 30/36 en el teléfono físico, con TUN/TAP en rojo; la RC5 corrige esa única diferencia.
- **Se mantiene todo lo de la RC4/RC3**: TTL fix de VirtualAP (`CONFIG_NETFILTER_XT_TARGET_HL=y`), versión del kernel visible en Ajustes, sin sufijo `+`, parche `xt_qtaguid` adaptado a 3.18, `CONFIG_ANDROID_PARANOID_NETWORK` desactivado y Magisk v30.7 integrado en las imágenes `*-magisk30.7.img`.

Guía práctica de Droidspaces en este teléfono: [`DROIDSPACES.es.md`](DROIDSPACES.es.md). Detalles completos de la release: [`RELEASE_NOTES-TTL-rc5.es.md`](RELEASE_NOTES-TTL-rc5.es.md).

## Cambios de la RC3 (histórico)

- **Kernel compatible con Droidspaces v7.6.0**: se añadieron a `stock-ttl` y `KenKernel` las opciones de la guía oficial para kernels non-GKI que existen en Linux 3.18 (`SYSVIPC`, `POSIX_MQUEUE`, `PID_NS`, `UTS_NS`, `IPC_NS`, `USER_NS`, `CGROUP_DEVICE`, `CGROUP_NET_PRIO`, `CFS_BANDWIDTH`, `CPUSETS`, `DEVTMPFS`, `OVERLAY_FS`, `VETH`, `MACVLAN`, `NF_TABLES`, `NETFILTER_XT_MATCH_ADDRTYPE`, `IP6_NF_NAT`, `IP6_NF_TARGET_MASQUERADE`, `NF_NAT_IPV6` y soporte opcional de firewall), y se desactivó `CONFIG_ANDROID_PARANOID_NETWORK`.
- **Parche `xt_qtaguid` adaptado a 3.18**: evita un kernel panic al leer `/proc/net/xt_qtaguid/iface_stat_fmt` cuando Droidspaces crea y destruye interfaces `veth`. El parche de cgroup v2 que también publica Droidspaces no aplica porque 3.18 no tiene cgroup v2.
- **Se mantiene todo lo de la RC2**: TTL fix de VirtualAP (`CONFIG_NETFILTER_XT_TARGET_HL=y`), versión del kernel visible en Ajustes, sin sufijo `+`, y Magisk v30.7 integrado en las imágenes `*-magisk30.7.img`.
- **Limitaciones esperadas en 3.18**: no hay `CONFIG_CGROUP_PIDS` (sin `--pids-limit`), ni `FW_LOADER_COMPRESS`, ni cgroup v2/cgroup namespace/nueva API de montaje, ni bind mounts con mapeo de propietario; por tanto no hay contenedores unprivilegiados ni `systemd` 258+, y `droidspaces check` deja pendientes Cgroup v2, Cgroup namespace, New mount API, Owner-mapped bind mounts y Process limit support. Usa Alpine/Artix/Gentoo con OpenRC o Debian/Ubuntu con systemd ≤ 257.

## Cambios de la RC2 (histórico)

- **Versión del kernel visible en Ajustes**: ambos kernels se compilan con `KBUILD_BUILD_TIMESTAMP="Sat Dec 26 12:00:00 UTC 2026"` para que `/proc/version` incluya el día de la semana que espera Android 10/LineageOS y Ajustes muestre la versión.
- **Sin sufijo `+`**: `stock-ttl` muestra `3.18.71-stock-ttl` y KenKernel `3.18.71-KenKernel`.
- **Magisk v30.7 integrado en el ramdisk**: las imágenes `boot-*-magisk30.7.img` llevan el root oficial preintegrado.

## Qué cambia exactamente respecto al stock

Todas las imágenes se empaquetaron a partir del `boot.img` stock de `pettyl` (`SHA256 a776a545069435fe1564395d643e5a252e4d11c0f40ee2428869b12b39ea182a`):

- **Kernel, cmdline y DTB (QCDT) del stock se conservan** en las imágenes TTL sin Magisk (el kernel se sustituye por el `zImage` compilado). En la cabecera cambian `kernel_size` y `ramdisk_size`.
- **El ramdisk de las imágenes TTL parte del stock** y solo añade el symlink `/dev/net/tun`: un bloque `on post-fs-data` en `init.rc` (`mkdir /dev/net 0755 root root` y `symlink ../tun /dev/net/tun`), mientras que `ueventd.rc` conserva sin cambios la regla stock `/dev/tun 0660 system vpn`. No se usa `mknod` porque `init` no lo soporta.
- En las imágenes con Magisk, Magisk v30.7 modifica el ramdisk (manteniendo `/dev/net/tun`) y actualiza en la cabecera `ramdisk_size` y el `id` (checksum); kernel, cmdline, direcciones y DTB/QCDT quedan idénticos a las imágenes TTL de referencia.
- El kernel se sustituye por el `zImage` compilado con **AOSP GCC 4.8 (`arm-eabi-`)**, el mismo compilador del kernel stock.
- El área final de firma Motorola del stock (inválida al cambiar el kernel/ramdisk) se reemplaza por relleno `0xFF` hasta los mismos 16 MiB de la partición.
- El kernel resultante lleva **`CONFIG_NETFILTER_XT_TARGET_HL=y` integrado (built-in)**, lo que habilita los targets `TTL` (IPv4) y `HL` (IPv6) en la tabla `mangle` para el fallback de iptables de VirtualAP. En Linux 3.18 no hay eBPF/TC (`CONFIG_BPF_SYSCALL`, `CONFIG_NET_SCH_INGRESS` y `CONFIG_NET_CLS_BPF` no están activados), así que esta es la vía necesaria.
- Sobre esa base se añade el fragmento **`droidspaces.fragment`** (opciones de Droidspaces para 3.18, con `CONFIG_DEVPTS_MULTIPLE_INSTANCES=y` y el firewall completo) y se aplica el parche **`0001-xt_qtaguid-avoid-dev_get_stats.patch`** al árbol antes de compilar.

### Kernel `stock-ttl`

- La defconfig se genera a partir de la **configuración embebida del kernel stock** (`IKCONFIG`) y se le aplican:
  - `CONFIG_NETFILTER_XT_TARGET_HL=y` (target `TTL`/`HL`).
  - `CONFIG_LOCALVERSION="-stock-ttl"` y `# CONFIG_LOCALVERSION_AUTO is not set` (identificación reproducible).
  - `# CONFIG_KENKERNEL_LIVE is not set` (se excluye el módulo de controles de KenKernel).
  - Todas las opciones de `droidspaces.fragment`, incluidas `CONFIG_DEVPTS_MULTIPLE_INSTANCES=y`, el firewall completo y `# CONFIG_ANDROID_PARANOID_NETWORK is not set` / `# CONFIG_NETFILTER_XT_MATCH_OWNER is not set`.
- Se compila desde el árbol público `oreo-8.1.0-release-pettyl` de Motorola (vía el tag `v1.0.3-KenKernel` del repositorio `Moto-E5-Play-GO-pettyl/KenKernel`). Ese árbol incluye arreglos necesarios para poder compilar y cargar los módulos stock:
  - F2FS legacy sincronizado con la variante Motorola/LineageOS (el enlace `fs/f2fs` del árbol público de Motorola apunta a un directorio privado ausente).
  - Compatibilidad de CRC en `kernel/module.c` **solo para el módulo `wlan`/`pronto_wlan`** (los CRC del kernel privado de Motorola no coinciden con el código público; sin esta ruta el Wi-Fi stock no cargaría). Esta ruta se compila en ambos kernels.
  - Arreglos de compilación para GCC 4.8/Python 3.

### Kernel `KenKernel`

- Es `KenKernel v1.0.3` (tag `v1.0.3-KenKernel`, commit `e0ad0df6f1250ea41825da5ee843f6142d0ddb1a`), que ya trae `CONFIG_NETFILTER_XT_TARGET_HL=y`.
- Su defconfig recibe el mismo `droidspaces.fragment`.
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
5. Flashea la imagen elegida. Para TTL fix + root + Droidspaces (recomendada):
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

La imagen ya lleva Magisk v30.7 parcheado en el ramdisk; **no vuelvas a parchear la boot image desde la app**.

1. Descarga la app oficial **Magisk v30.7** desde el release oficial:
   `https://github.com/topjohnwu/Magisk/releases/tag/v30.7` (`Magisk-v30.7.apk`, SHA-256 `e0d32d2123532860f97123d927b1bb86c4e08e6fd8a48bfc6b5bee0afae9ebd5`).
2. Instálala en el teléfono (permite instalar apps de origen desconocido si hace falta).
3. Ábrela: debe reconocer **Magisk v30.7 instalado** y permitir gestionar permisos de root y módulos. Si muestra aviso de stub o de configuración adicional, instala la app oficial y reinicia; no uses "Instalar/Parchear" sobre la boot image.
4. Concede root a VirtualAP y a Droidspaces cuando lo pida.

## Instalar Droidspaces

1. Instala la app oficial **Droidspaces v7.6.0** desde
   `https://github.com/ravindu644/Droidspaces-OSS/releases/tag/v7.6.0`
   (`Droidspaces-universal-v7.6.0.apk`).
2. Abre la app, concede root en Magisk, pulsa **Get Started → Next → Check Root Access** y deja que instale el backend y el módulo de arranque. Reinicia cuando lo pida.
3. Comprueba los requisitos en **Settings → Requirements → Check Requirements** o con:
   ```sh
   adb shell su -c '/data/local/Droidspaces/bin/droidspaces check'
   ```
4. Sigue la guía [`DROIDSPACES.es.md`](DROIDSPACES.es.md) para crear el primer contenedor y ver las limitaciones de 3.18.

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

adb shell su -c 'zcat /proc/config.gz | grep -E "CONFIG_(DEVPTS_MULTIPLE_INSTANCES|TUN|PID_NS|UTS_NS|IPC_NS|SYSVIPC|POSIX_MQUEUE|USER_NS|VETH|MACVLAN|NF_TABLES|IP6_NF_NAT|OVERLAY_FS|DEVTMPFS|CFS_BANDWIDTH|CPUSETS|ANDROID_PARANOID_NETWORK)"'
# Deben verse las opciones Droidspaces en =y (incluidas DEVPTS_MULTIPLE_INSTANCES y TUN)
# y "# CONFIG_ANDROID_PARANOID_NETWORK is not set"

adb shell su -c 'ls -lZ /dev/net/tun /dev/tun'
# /dev/net/tun debe ser un symlink a ../tun
# /dev/tun debe ser el dispositivo de caracteres 10, 200 creado por ueventd

adb shell su -c '/data/local/Droidspaces/bin/droidspaces check'
# 31/36 en verde esperados en la RC5 (TUN/TAP incluido); quedan 5 pendientes inevitables en 3.18
```

En Ajustes → Acerca del teléfono → Versión del kernel debe aparecer la versión (`3.18.71-stock-ttl` o `3.18.71-KenKernel`) en lugar de "No disponible".

Para las imágenes con Magisk:

```sh
adb shell su -c id
# uid=0(root) ... si Magisk concede root
```

Para confirmar el fix del panic de la RC3 (ya validado en hardware con la RC4), arranca un contenedor de Droidspaces y **detenlo 2 o 3 veces**. Después comprueba que no hay rastros del fallo:

```sh
adb shell su -c 'dmesg | grep -E "Busy inodes|shmem_free_inode|devpts_del_ref|Kernel panic"'
# No debe devolver nada
```

## Archivos de la release

- `boot-stock-ttl.img`, `boot-kenkernel-ttl.img`
- `boot-stock-ttl-magisk30.7.img`, `boot-kenkernel-ttl-magisk30.7.img`
- `boot-stock-original.img`
- `SHA256SUMS`
- `stock-original.config`, `stock-ttl.config`, `pettyl_stock_ttl_defconfig`, `kenkernel.config`
- `config-diff-stock-vs-stock-ttl.txt`, `config-diff-stock-vs-kenkernel.txt`
- `boot-stock-ttl.layout.json`, `boot-kenkernel-ttl.layout.json`, `boot-stock-ttl-magisk30.7.layout.json`, `boot-kenkernel-ttl-magisk30.7.layout.json` (incluyen `"ramdisk_tun_node": true`)
- `build-info.txt`
- `README-TTL.es.md` (esta guía)
- `DROIDSPACES.es.md` (guía de Droidspaces para este kernel)
- `RELEASE_NOTES-TTL-rc5.es.md` (notas de la RC5: corrección de TUN/TAP con symlink, causa del fallo de la RC4 y límites de 3.18)
- `droidspaces.fragment`, `0001-xt_qtaguid-avoid-dev_get_stats.patch`

## Compilación reproducible

El workflow `.github/workflows/build.yml` (disparo manual con `workflow_dispatch`) hace todo el proceso:

1. Verifica el `boot.img` stock y clona `Moto-E5-Play-GO-pettyl/KenKernel` en el tag `v1.0.3-KenKernel`.
2. Aplica el parche `xt_qtaguid` adaptado a 3.18.
3. Genera las defconfigs de `stock-ttl` y `KenKernel`, fusiona `tools/droidspaces.fragment` (incluida `CONFIG_DEVPTS_MULTIPLE_INSTANCES=y`) y valida la configuración resuelta por Kconfig antes de compilar con `tools/check_kernel_config.py`.
4. Compila ambos kernels con AOSP GCC 4.8 y el timestamp `Sat Dec 26 12:00:00 UTC 2026`, y vuelve a validar la configuración extraída del `zImage`.
5. Reempaqueta las `boot.img` inyectando el symlink `/dev/net/tun` en el ramdisk TTL (`--add-tun-node`), verifica el symlink con `verify-tun` (y rechaza `mknod`), integra Magisk v30.7, verifica las imágenes (incluido que Magisk conserva el symlink), publica la prerelease y sube los assets con `SHA256SUMS`.
