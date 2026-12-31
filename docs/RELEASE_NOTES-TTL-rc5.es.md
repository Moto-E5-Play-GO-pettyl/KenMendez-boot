# TTL fix + soporte Droidspaces para Moto E5 Play Go (`pettyl`) — RC5

**Prerelease** con imágenes `boot.img` de 16 MiB para el Motorola Moto E5 Play Go (`pettyl` / `XT1920-19`, kernel Linux 3.18.71, ARM 32-bit, Android 10 / LineageOS 17.1).

La RC5 mantiene íntegra la RC4 (TTL fix de VirtualAP con `CONFIG_NETFILTER_XT_TARGET_HL=y`, versión de kernel visible en Ajustes, Magisk v30.7 integrado, parche `xt_qtaguid` adaptado a 3.18, `CONFIG_DEVPTS_MULTIPLE_INSTANCES=y`, configuración completa de Droidspaces y `CONFIG_ANDROID_PARANOID_NETWORK` desactivado) y **corrige el único fallo que quedaba en la RC4: TUN/TAP seguía en rojo en `droidspaces check`**.

La RC4 sí corrigió el panic al detener contenedores: el usuario lo confirmó en el teléfono físico el 30/12/2026. Sin embargo, la comprobación de Droidspaces v7.6.0 en ese mismo teléfono con la RC4 dio **30 de 36 en verde** y mostró **TUN/TAP ✗**. La RC5 sustituye la creación incorrecta del nodo por el enlace simbólico canónico de AOSP.

La RC5 está compilada y verificada en GitHub Actions. El arreglo de TUN/TAP queda pendiente de confirmación en el teléfono físico.

---

## 1. Qué falló en la RC4 con TUN/TAP

La RC4 añadió al final de `init.rc` del ramdisk TTL este bloque:

```text
# RC4: /dev/net/tun para Droidspaces (TUN/TAP) y VPNs
on post-fs-data
    mkdir /dev/net 0755 root root
    mknod /dev/net/tun c 10 200
    chmod 0666 /dev/net/tun
    chown root root /dev/net/tun
    restorecon /dev/net/tun
```

y una regla `/dev/net/tun 0666 root root` en `ueventd.rc`. El kernel sí tenía `CONFIG_TUN=y` desde la RC3; el problema estaba en el ramdisk:

1. **`mknod` no es un comando válido de `init` en Android 8.1/10.** `system/core/init` no incluye ese builtin; `init` registra un error de comando desconocido y no ejecuta la línea. Por eso nunca se creaba `/dev/net/tun`.
2. **El dispositivo real que crea ueventd es `/dev/tun`, no `/dev/net/tun`.** El driver `drivers/net/tun.c` registra el dispositivo misc `net/tun` (`10:200`), y la regla stock de `ueventd.rc` es `/dev/tun 0660 system vpn`. La regla nueva de la RC4 para `/dev/net/tun` no llega a aplicarse porque no hay ningún uevento con esa ruta.
3. El `verify-tun` de la RC4 solo comprobaba que el texto del bloque y de la regla estuvieran dentro del cpio del ramdisk; no podía detectar que `init` no ejecutaría `mknod`.

Droidspaces comprueba TUN/TAP con `access("/dev/net/tun", F_OK) == 0`. Al no existir esa ruta, marcaba **TUN/TAP ✗** aunque `CONFIG_TUN=y` estuviera activo.

## 2. Fix de la RC5: enlace simbólico canónico de AOSP

La RC5 usa el mismo bloque que AOSP incluye en `rootdir/init.rc` para enlazar el dispositivo Android `/dev/tun` con la ruta estándar de Linux `/dev/net/tun`:

```text
# RC5: /dev/net/tun como symlink a /dev/tun para Droidspaces (TUN/TAP) y VPNs
on post-fs-data
    mkdir /dev/net 0755 root root
    symlink ../tun /dev/net/tun
```

- `mkdir` y `symlink` sí son builtins válidos de `init` en Android 8.1 y 10.
- El enlace apunta a `../tun`; desde `/dev/net/tun`, el destino resuelve a `/dev/tun`, que es el nodo `char 10:200` que ueventd crea con la regla stock `/dev/tun 0660 system vpn`.
- No se toca la regla stock de `/dev/tun` ni se añade una regla ociosa para `/dev/net/tun` en `ueventd.rc`.
- El bloque se añade en `on post-fs-data`, cuando `/dev` ya está montado y `/dev/net` se puede crear.
- Se aplica a las **cuatro imágenes TTL** (con y sin Magisk), sin tocar kernel, cmdline ni DTB/QCDT.

Cambios en `tools/repack_boot.py`:

- `TUN_INIT_BLOCK` inyecta el bloque con `symlink ../tun /dev/net/tun`; ya no inyecta `mknod` ni modifica `ueventd.rc`.
- `verify-tun` exige el bloque con el symlink, rechaza explícitamente cualquier resto de `mknod /dev/net/tun c 10 200` y comprueba que `ueventd.rc` conserva la regla stock `/dev/tun`.
- `inspect` mantiene el campo `"ramdisk_tun_node": true` para indicar que el ramdisk tiene el enlace TUN verificado.
- `tools/patch_magisk.py verify` sigue comprobando que Magisk v30.7 conserva el bloque en las imágenes con Magisk.
- `boot-stock-original.img` sigue siendo una copia exacta del stock (`SHA-256 a776a545069435fe1564395d643e5a252e4d11c0f40ee2428869b12b39ea182a`) y el workflow verifica que no contiene `/dev/net/tun`.

## 3. Resultado esperado en `droidspaces check`

Con la RC5, de las **36 comprobaciones** de Droidspaces v7.6.0 deben quedar **31 en verde** (incluidos los 10 `[MUST HAVE]` y **TUN/TAP**) y **5 pendientes inevitables en Linux 3.18**:

| Comprobación pendiente | Motivo |
| --- | --- |
| Cgroup v2 support | Necesita Linux 4.5 o superior; 3.18 solo tiene cgroup v1. |
| Cgroup namespace | Necesita Linux 4.6 o superior. |
| New mount API | Necesita Linux 5.2 o superior (`fsopen()` y compañía). |
| Owner-mapped bind mounts | Necesita Linux 5.12 o superior. |
| Process limit support | Necesita `CONFIG_CGROUP_PIDS`, que no existe en 3.18. |

Resultado real observado con la RC4 en el teléfono físico: 30/36 en verde, con TUN/TAP en rojo; el resto coincidía con lo esperado. La RC5 corrige esa única diferencia. Los contenedores no privilegiados y `systemd` 258+ siguen sin estar disponibles en cgroup v1; para el resto, usa **OpenRC** (Alpine, Artix, Gentoo) o `systemd` ≤ 257. El port experimental a Linux 4.9/4.19 para habilitar cgroup v2 está en `Moto-E5-Play-GO-pettyl/pettyl-kernel-experimental`, fuera de esta release.

## 4. Imágenes incluidas

Todas las imágenes TTL de la RC5 (con y sin Magisk) incluyen el TTL fix, el soporte Droidspaces, `CONFIG_DEVPTS_MULTIPLE_INSTANCES=y` y el enlace `/dev/net/tun`:

- **`boot-stock-ttl-magisk30.7.img`** — kernel `3.18.71-stock-ttl` (config stock + `HL=y` + opciones Droidspaces) con **Magisk v30.7 integrado**. Recomendada para TTL fix + root + Droidspaces.
- **`boot-kenkernel-ttl-magisk30.7.img`** — kernel `3.18.71-KenKernel` v1.0.3 (`HL=y` + opciones Droidspaces) con **Magisk v30.7 integrado**.
- **`boot-stock-ttl.img`** — kernel `3.18.71-stock-ttl`, sin root integrado.
- **`boot-kenkernel-ttl.img`** — kernel `3.18.71-KenKernel` v1.0.3, sin root integrado.
- **`boot-stock-original.img`** — `boot.img` stock original para restaurar; sin cambios.

Las versiones de kernel no cambian: `3.18.71-stock-ttl` y `3.18.71-KenKernel` (sin `+`), con timestamp `Sat Dec 26 12:00:00 UTC 2026` y compiladas con AOSP GCC 4.8 (`arm-eabi-`). La configuración del kernel es la misma que en la RC4.

Respecto al stock, en las imágenes TTL sin Magisk:

- El **kernel**, la **cmdline** y el **DTB/QCDT** se conservan; el kernel se sustituye por el compilado.
- El **ramdisk** parte del stock y solo añade el bloque de `init.rc` con `mkdir /dev/net` y `symlink ../tun /dev/net/tun`; `ueventd.rc` queda igual que en el stock.
- En la cabecera solo cambian `kernel_size` y `ramdisk_size`.
- El área de firma Motorola se reemplaza por relleno `0xFF` hasta 16 MiB.

En las variantes con Magisk, Magisk v30.7 modifica el ramdisk (incluido el bloque TUN ya presente) y actualiza `ramdisk_size` y el `id` de la cabecera; kernel, cmdline y DTB/QCDT siguen idénticos a la imagen TTL de referencia. No parchees de nuevo la boot image desde la app de Magisk.

## 5. Cómo probar la RC5 en el teléfono

1. Flashea una imagen de la RC5, preferiblemente `boot-stock-ttl-magisk30.7.img`:

   ```sh
   fastboot devices
   fastboot flash boot boot-stock-ttl-magisk30.7.img
   fastboot reboot
   ```

   Sin PC: copia la imagen a un USB OTG, arranca en OrangeFox/TWRP, haz backup de `boot` e instálala en la partición `boot`.

2. Comprueba kernel, versión y opciones:

   ```sh
   adb shell uname -r
   # 3.18.71-stock-ttl  o  3.18.71-KenKernel

   adb shell cat /proc/version
   # Debe incluir: #1 SMP PREEMPT Sat Dec 26 12:00:00 UTC 2026

   adb shell su -c 'zcat /proc/config.gz | grep -E "CONFIG_(DEVPTS_MULTIPLE_INSTANCES|TUN)="'
   # CONFIG_DEVPTS_MULTIPLE_INSTANCES=y
   # CONFIG_TUN=y

   adb shell su -c 'ls -lZ /dev/net/tun /dev/tun'
   # /dev/net/tun debe ser un symlink a ../tun
   # /dev/tun debe ser un dispositivo de caracteres 10, 200
   ```

3. Comprueba el parser de `init` y Droidspaces:

   ```sh
   adb shell su -c 'dmesg | grep -iE "unknown command|mknod|/dev/net/tun"'
   # No debe aparecer "unknown command" por el bloque TUN

   adb shell su -c '/data/local/Droidspaces/bin/droidspaces check'
   ```

   Debe mostrar **TUN/TAP en verde**; los únicos pendientes deben ser las 5 comprobaciones de la tabla anterior. En total, **31/36 en verde**.

4. Arranca un contenedor (por ejemplo Alpine con OpenRC, modo **Privilegiado** y red **NAT**) y **detenlo 2 o 3 veces seguidas**. El teléfono no debe reiniciarse ni sufrir panic. Comprueba después:

   ```sh
   adb shell su -c 'dmesg | grep -E "Busy inodes|shmem_free_inode|devpts_del_ref|Kernel panic"'
   # No debe devolver nada
   ```

5. Prueba TUN/TAP dentro del contenedor, por ejemplo con una VPN o:

   ```sh
   ls -l /dev/net/tun
   ```

   Si el contenedor usa una distro con SELinux/permisos propios, revisa que su política permita abrir el dispositivo.

Para volver atrás: `fastboot flash boot boot-stock-original.img` o instala esa misma imagen desde recovery.

## 6. Archivos de la release

- `boot-stock-ttl.img`, `boot-kenkernel-ttl.img`
- `boot-stock-ttl-magisk30.7.img`, `boot-kenkernel-ttl-magisk30.7.img`
- `boot-stock-original.img`
- `SHA256SUMS`
- `stock-original.config`, `stock-ttl.config`, `pettyl_stock_ttl_defconfig`, `kenkernel.config`
- `config-diff-stock-vs-stock-ttl.txt`, `config-diff-stock-vs-kenkernel.txt`
- `boot-stock-ttl.layout.json`, `boot-kenkernel-ttl.layout.json`, `boot-stock-ttl-magisk30.7.layout.json`, `boot-kenkernel-ttl-magisk30.7.layout.json` (incluyen `"ramdisk_tun_node": true`)
- `build-info.txt`
- `README-TTL.es.md` (guía completa)
- `DROIDSPACES.es.md` (guía de Droidspaces para este kernel)
- `RELEASE_NOTES-TTL-rc5.es.md` (estas notas)
- `droidspaces.fragment` (fragmento Kconfig aplicado)
- `0001-xt_qtaguid-avoid-dev_get_stats.patch` (parche `xt_qtaguid` adaptado a 3.18)

Verifica siempre las descargas con `sha256sum -c SHA256SUMS`.

## 7. Notas técnicas

- **Kernel `stock-ttl`**: la defconfig parte de la configuración embebida del kernel stock; los cambios son `CONFIG_NETFILTER_XT_TARGET_HL=y`, `CONFIG_LOCALVERSION="-stock-ttl"`, `LOCALVERSION_AUTO` desactivado, `# CONFIG_KENKERNEL_LIVE is not set` y las opciones de `droidspaces.fragment` (incluida `CONFIG_DEVPTS_MULTIPLE_INSTANCES=y`).
- **Kernel `KenKernel`**: tag `v1.0.3-KenKernel` (commit `e0ad0df6f1250ea41825da5ee843f6142d0ddb1a`); su defconfig recibe el mismo `droidspaces.fragment`. El parche `xt_qtaguid` se aplica en el árbol antes de compilar ambos kernels.
- **Parche `xt_qtaguid` de la RC3**: se mantiene; evita el panic de `/proc/net/xt_qtaguid/iface_stat_fmt` al destruir interfaces `veth`. El parche de cgroup v2 de Droidspaces no aplica en 3.18.
- **`CONFIG_ANDROID_PARANOID_NETWORK` desactivado**: se mantiene la decisión de la RC3 por exigencia de Droidspaces; quita el filtro de sockets de Android por `aid_inet`/`aid_net_raw`/`aid_net_admin`. Android sigue aplicando SELinux, permisos de paquetes y `netd`. Ver la nota de seguridad en `DROIDSPACES.es.md`.
- **Repack y Magisk**: `tools/repack_boot.py` inyecta el symlink `/dev/net/tun` en `init.rc` y verifica cabecera, kernel, cmdline, DTB y bloque; `tools/patch_magisk.py` integra Magisk v30.7 con `KEEPVERITY=true`, `KEEPFORCEENCRYPT=true`, `RECOVERYMODE=false` y `VENDORBOOT=false`, y comprueba que el bloque TUN sigue presente.
- **Módulo Wi-Fi stock**: se mantiene la ruta de compatibilidad de CRC del árbol de KenKernel para `wlan`/`pronto_wlan`, compilada también en `stock-ttl`.
- **Releases inmutables**: las releases `v1.0.0-ttl-rc1`, `v1.0.0-ttl-rc2`, `v1.0.0-ttl-rc3` y `v1.0.0-ttl-rc4` no se modifican. La RC5 es una release nueva que sustituye a la RC4 como versión recomendada.
- **Estado de pruebas**: RC1/RC2 validaron el TTL fix en hardware; RC3 validó arranque y Droidspaces Privilegiado en hardware y destapó el panic de `devpts`/tmpfs y la falta de `/dev/net/tun`; RC4 corrigió el panic (confirmado por el usuario en el teléfono el 30/12/2026) pero TUN/TAP siguió en rojo por usar `mknod` en `init.rc`; RC5 corrige TUN/TAP con el symlink de AOSP y está verificada en CI, pendiente de confirmación en el teléfono físico. Guarda siempre `boot-stock-original.img` y una copia de la partición `boot` antes de flashear.
