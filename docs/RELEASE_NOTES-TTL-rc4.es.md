# TTL fix + soporte Droidspaces para Moto E5 Play Go (`pettyl`) — RC4

**Prerelease** con imágenes `boot.img` de 16 MiB para el Motorola Moto E5 Play Go (`pettyl` / `XT1920-19`, kernel Linux 3.18.71, ARM 32-bit, Android 10 / LineageOS 17.1).

La RC4 mantiene todo lo de la RC3 (TTL fix de VirtualAP con `CONFIG_NETFILTER_XT_TARGET_HL=y`, versión de kernel visible en Ajustes, Magisk v30.7 integrado, parche `xt_qtaguid` adaptado a 3.18 y `CONFIG_ANDROID_PARANOID_NETWORK` desactivado) y corrige los dos fallos detectados al usar Droidspaces v7.6.0 en el teléfono físico:

1. **Kernel panic al detener un contenedor** (`VFS: Busy inodes after unmount of tmpfs` → `shmem_free_inode` ← `devpts_del_ref`).
2. **TUN/TAP no disponible**: el kernel tenía `CONFIG_TUN=y`, pero faltaba el nodo de dispositivo `/dev/net/tun` en el ramdisk.

La RC4 está compilada y verificada en GitHub Actions. La RC3 había sido probada en un teléfono físico el 30/12/2026; la RC4 corrige los fallos observados en esa prueba y queda pendiente de confirmación en hardware.

---

## 1. Por qué existe la RC4: panic al detener el contenedor

### Síntoma

En la RC3, Droidspaces v7.6.0 arrancaba contenedores en modo **Privilegiado** con normalidad, pero al **detener** un contenedor el teléfono sufría un kernel panic. En `dmesg-ramoops` aparecieron **dos episodios idénticos**, ambos en el proceso `[ds-monitor]`:

```text
<4>[ 9860.998795,2] VFS: Busy inodes after unmount of tmpfs. Self-destruct in 5 seconds.  Have a nice day...
<1>[ 9860.998846,2] Unable to handle kernel NULL pointer dereference at virtual address 00000028
<0>[ 9860.998875,2] Internal error: Oops: 17 [#1] PREEMPT SMP ARM
<4>[ 9860.998895,2] CPU: 2 PID: 21241 Comm: [ds-monitor] Tainted: GF       W  O   3.18.71-KenKernel #1
<4>[ 9860.998915,2] PC is at shmem_free_inode+0x8/0x38
<4>[ 9860.998923,2] LR is at shmem_evict_inode+0x118/0x13c
...
<4>[ 9860.998960,2] Flags: nZCv  IRQs on  FIQs on  Mode SVC_32  ISA ARM  Segment none
```

La pila de llamadas completa del primer fallo:

```text
[<c01f9a14>] (shmem_free_inode) from [<c01fc8b4>] (shmem_evict_inode+0x118/0x13c)
[<c01fc8b4>] (shmem_evict_inode) from [<c0249ecc>] (evict+0x9c/0x14c)
[<c0249ecc>] (evict) from [<c0299b54>] (devpts_del_ref+0x14/0x24)
[<c0299b54>] (devpts_del_ref) from [<c0524c98>] (release_tty+0x54/0xb4)
[<c0524c98>] (release_tty) from [<c05258f4>] (tty_release+0x470/0x4bc)
[<c05258f4>] (tty_release) from [<c0233b5c>] (__fput+0xd4/0x1b0)
[<c0233b5c>] (__fput) from [<c013f08c>] (task_work_run+0xb4/0xcc)
<0>[ 9861.004292,2] Kernel panic - not syncing: Fatal exception
```

El segundo episodio, en el mismo archivo de ramoops (`[ 1590.367791,1]`), repitió exactamente la misma secuencia `shmem_free_inode` ← `shmem_evict_inode` ← `evict` ← `devpts_del_ref` ← `release_tty` ← `tty_release` ← `__fput` y terminó en `Kernel panic - not syncing: Fatal exception`.

### Causa raíz

La RC3 no tenía activada la opción **`CONFIG_DEVPTS_MULTIPLE_INSTANCES`**. En el código de `fs/devpts/inode.c` de Linux 3.18.71 esto tiene tres consecuencias:

- `devpts_mount()` usa la rama legacy `mount_single()` (la variante `#else`), que **ignora las opciones de montaje**, incluido `newinstance`.
- No se compila `mknod_ptmx()`, así que el montaje de `devpts` **no crea `/dev/pts/ptmx`**.
- `pts_sb_from_inode()` siempre devuelve el superbloque global de `devpts`, no el del montaje del contenedor.

Droidspaces v7.6.0 (`src/dev/devpts.c`, función `setup_devpts()`) monta `devpts` con `newinstance` y, en modo seguro (sin acceso al hardware), intenta enlazar `/dev/ptmx` con `/dev/pts/ptmx`:

1. Desenlaza `/dev/ptmx` de su tmpfs privado `/dev`.
2. Intenta montar `/dev/pts/ptmx` mediante bind mount: falla porque el archivo no existe.
3. Intenta un symlink a `pts/ptmx` y comprueba que el destino exista: falla por lo mismo.
4. Como última vía, crea `/dev/ptmx` con `mknod` (`c 5 2`) **dentro del tmpfs `/dev` del contenedor**.

El resultado es que `/dev/ptmx` es un inodo de **tmpfs**, no de `devpts`. Al detener el contenedor, Droidspaces desmonta y destruye el tmpfs `/dev`, pero queda un TTY abierto que conserva una referencia a ese inodo (`Busy inodes after unmount of tmpfs`). Cuando el proceso `[ds-monitor]` cierra el descriptor, `tty_release()` → `release_tty()` → `devpts_del_ref()` hace `iput(ptmx_inode)` y se intenta evictar el inodo tmpfs. Para entonces el superbloque tmpfs ya fue liberado (`shmem_put_super`), `s_fs_info` es `NULL` y `shmem_free_inode()` dereferencia la dirección `0x28`: panic.

No fue causado por el parche `xt_qtaguid`, por `veth`/NAT/IPv6, por los cgroups, por Magisk ni por el acceso al hardware del contenedor (en la prueba estaba desactivado). La propia traza señala a `release_tty`/`devpts_del_ref` y a un inodo tmpfs que sobrevive al desmontaje de `/dev`.

### Fix

Se activa **`CONFIG_DEVPTS_MULTIPLE_INSTANCES=y`** en `tools/droidspaces.fragment`, aplicado a los dos kernels (`stock-ttl` y `KenKernel`). El workflow exige la opción en la configuración resuelta por Kconfig y en la extraída del `zImage`.

Con la opción activada:

- `devpts_mount()` reconoce `newinstance`, crea un superbloque privado para el contenedor y llama a `mknod_ptmx()`, que crea `/dev/pts/ptmx` con los permisos `ptmxmode` indicados por Droidspaces.
- Droidspaces puede hacer el bind mount (o el symlink) de `/dev/pts/ptmx` sobre `/dev/ptmx`; `/dev/ptmx` deja de ser un inodo del tmpfs `/dev`.
- Al cerrar el TTY, `devpts_del_ref()` libera la referencia del `devpts` privado y su superbloque se desactiva de forma normal. Ya no queda ningún inodo tmpfs retenido tras desmontar `/dev`.

No se parchea `mm/shmem.c`: el problema no es de shmem, sino de usar un inodo tmpfs como `/dev/ptmx`; la solución correcta es habilitar el soporte estándar de múltiples instancias de `devpts`, pensado precisamente para contenedores.

---

## 2. TUN/TAP: `/dev/net/tun` añadido al ramdisk

El kernel de la RC3 ya tenía `CONFIG_TUN=y`, pero `droidspaces check` marcaba **TUN/TAP** como no disponible porque no existía el nodo `/dev/net/tun`. `ueventd.rc` solo traía `/dev/tun 0660 system vpn` y no había ninguna regla para `/dev/net/tun`.

La RC4 modifica el ramdisk de las **cuatro imágenes TTL** (con y sin Magisk), sin tocar el kernel, la cmdline ni el DTB:

- `tools/repack_boot.py --add-tun-node` descomprime el ramdisk del stock, parsea su cpio newc y añade:
  - Al final de `init.rc`, un bloque `on post-fs-data`:

    ```text
    # RC4: /dev/net/tun para Droidspaces (TUN/TAP) y VPNs
    on post-fs-data
        mkdir /dev/net 0755 root root
        mknod /dev/net/tun c 10 200
        chmod 0666 /dev/net/tun
        chown root root /dev/net/tun
        restorecon /dev/net/tun
    ```

  - En `ueventd.rc`, una regla `/dev/net/tun 0666 root root` junto a la regla existente de `/dev/tun`, que se conserva.
- El número mayor/menor es `10:200`, el que registra `drivers/net/tun.c` para el dispositivo misc `net/tun`.
- El nodo se crea en `post-fs-data`, cuando `/dev` ya está montado y la política SELinux está disponible; `restorecon` le aplica la etiqueta de `file_contexts` de la ROM.
- **`boot-stock-original.img` permanece intacto**: es una copia exacta de `boot.img` (SHA-256 `a776a545069435fe1564395d643e5a252e4d11c0f40ee2428869b12b39ea182a`) y el workflow comprueba que no contiene `/dev/net/tun`.
- El workflow ejecuta `verify-tun` sobre las cuatro imágenes TTL y sobre sus variantes con Magisk; `patch_magisk.py verify` también comprueba que Magisk conserva el nodo.

Resultado esperado: la comprobación **TUN/TAP** de Droidspaces pasa a verde y las VPN o programas que abren `/dev/net/tun` dentro del contenedor pueden funcionar (siempre que la distro y SELinux lo permitan).

---

## 3. Configuración de kernel ampliada al máximo posible en 3.18

Además de `CONFIG_DEVPTS_MULTIPLE_INSTANCES=y`, la RC4 completa en `tools/droidspaces.fragment` todas las opciones de la guía oficial de Droidspaces v7.6.0 que existen en Linux 3.18 y no chocan con el soporte de Android:

- **Firewall completo para UFW/Fail2Ban**: `NETFILTER_XT_MATCH_COMMENT`, `STATE`, `CONNTRACK`, `MULTIPORT`, `HL`, `RECENT`, `LIMIT`, `HASHLIMIT`, `PKTTYPE`, `MARK`, `TARGET_MARK`, `IP_NF_TARGET_REJECT`, `IP6_NF_TARGET_REJECT`, `NETFILTER_XT_TARGET_LOG`, `IP_SET`, `IP_SET_HASH_IP`, `IP_SET_HASH_NET`, `NETFILTER_XT_SET`, `NETFILTER_NETLINK_QUEUE`, `NETFILTER_NETLINK_LOG` y `NETFILTER_XT_TARGET_NFLOG`.
- **`# CONFIG_NETFILTER_XT_MATCH_OWNER is not set`** de forma explícita: `CONFIG_NETFILTER_XT_MATCH_QTAGUID=y` (estadísticas de tráfico de Android) depende de que `OWNER` esté desactivado. QTAGUID registra el match `owner` para iptables, por lo que `--uid-owner` sigue disponible en la práctica.
- **`CONFIG_IP_NF_TARGET_ULOG` no existe en 3.18**: `NFLOG` es el reemplazo moderno y queda activado.

El workflow ejecuta `tools/check_kernel_config.py` sobre las configuraciones resueltas de ambos kernels antes de compilar y sobre las configuraciones extraídas de los `zImage` al terminar. Exige todas las opciones del fragmento, las opciones base de Droidspaces y que `CONFIG_NETFILTER_XT_MATCH_OWNER` no esté activo.

### Lo que 3.18 no puede tener

Estas opciones de Droidspaces no existen en 3.18 o dependen de cgroup v2, y **no se simulan ni se añaden como si existieran**:

- `CONFIG_CGROUP_PIDS` (llegó en 4.3): no hay `--pids-limit`.
- `CONFIG_FW_LOADER_COMPRESS` (llegó en 5.19): `FW_LOADER` y `FW_LOADER_USER_HELPER` sí están.
- `CONFIG_NF_NAT_REDIRECT`: el equivalente en 3.18 es `CONFIG_NETFILTER_XT_TARGET_REDIRECT=y`, ya activo.
- `CONFIG_NF_CONNTRACK_NETLINK`: en 3.18 es `CONFIG_NF_CT_NETLINK=y`, ya activo.
- `CONFIG_NETFILTER_XT_TARGET_MASQUERADE`: se usan `CONFIG_IP_NF_TARGET_MASQUERADE=y` e `CONFIG_IP6_NF_TARGET_MASQUERADE=y`, activos.
- `CONFIG_IP_NF_TARGET_ULOG`: no existe; se usa `NFLOG`.
- `CONFIG_NETFILTER_XT_MATCH_OWNER`: desactivado a propósito por el conflicto con `QTAGUID`.

### Resultado de `droidspaces check`

Con la RC4, de las **36 comprobaciones** de Droidspaces v7.6.0 deben quedar **31 en verde** (incluidos los 10 requisitos `[MUST HAVE]`) y **5 pendientes inevitables en Linux 3.18**:

| Comprobación pendiente | Motivo |
| --- | --- |
| Cgroup v2 support | Necesita Linux 4.5 o superior; 3.18 solo tiene cgroup v1. |
| Cgroup namespace | Necesita Linux 4.6 o superior. |
| New mount API | Necesita Linux 5.2 o superior (`fsopen()` y compañía). |
| Owner-mapped bind mounts | Necesita Linux 5.12 o superior. |
| Process limit support | Necesita `CONFIG_CGROUP_PIDS`, que no existe en 3.18. |

TUN/TAP ya no debe aparecer como fallo. Los contenedores no privilegiados y `systemd` 258+ siguen sin estar disponibles en cgroup v1; para el resto, usa **OpenRC** (Alpine, Artix, Gentoo) o `systemd` ≤ 257. El port experimental a Linux 4.9/4.19 para habilitar cgroup v2 está en `Moto-E5-Play-GO-pettyl/pettyl-kernel-experimental`, fuera de esta release.

---

## 4. Imágenes incluidas

Todas las imágenes TTL de la RC4 (con y sin Magisk) incluyen el TTL fix, el soporte Droidspaces, `CONFIG_DEVPTS_MULTIPLE_INSTANCES=y` y el nodo `/dev/net/tun`:

- **`boot-stock-ttl-magisk30.7.img`** — kernel `3.18.71-stock-ttl` (config stock + `HL=y` + opciones Droidspaces) con **Magisk v30.7 integrado**. Recomendada para TTL fix + root + Droidspaces.
- **`boot-kenkernel-ttl-magisk30.7.img`** — kernel `3.18.71-KenKernel` v1.0.3 (`HL=y` + opciones Droidspaces) con **Magisk v30.7 integrado**.
- **`boot-stock-ttl.img`** — kernel `3.18.71-stock-ttl`, sin root integrado.
- **`boot-kenkernel-ttl.img`** — kernel `3.18.71-KenKernel` v1.0.3, sin root integrado.
- **`boot-stock-original.img`** — `boot.img` stock original para restaurar; sin cambios.

Las versiones de kernel no cambian: `3.18.71-stock-ttl` y `3.18.71-KenKernel` (sin `+`), con timestamp `Sat Dec 26 12:00:00 UTC 2026` y compiladas con AOSP GCC 4.8 (`arm-eabi-`).

Respecto al stock, en las imágenes TTL sin Magisk:

- El **kernel**, la **cmdline** y el **DTB/QCDT** se conservan; el kernel se sustituye por el compilado.
- El **ramdisk** parte del stock y solo añade el bloque de `/dev/net/tun` en `init.rc` y la regla en `ueventd.rc`.
- En la cabecera solo cambian `kernel_size` y `ramdisk_size`.
- El área de firma Motorola se reemplaza por relleno `0xFF` hasta 16 MiB.

En las variantes con Magisk, Magisk v30.7 modifica el ramdisk (incluido el nodo TUN ya presente) y actualiza `ramdisk_size` y el `id` de la cabecera; kernel, cmdline y DTB/QCDT siguen idénticos a la imagen TTL de referencia. No parchees de nuevo la boot image desde la app de Magisk.

---

## 5. Cómo probar la RC4 en el teléfono

1. Flashea una imagen de la RC4, preferiblemente `boot-stock-ttl-magisk30.7.img`:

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

   adb shell su -c 'ls -lZ /dev/net/tun'
   # Debe existir: crw-rw-rw- ... /dev/net/tun
   ```

3. Comprueba Droidspaces:

   ```sh
   adb shell su -c '/data/local/Droidspaces/bin/droidspaces check'
   ```

   Debe mostrar **TUN/TAP en verde**; los únicos pendientes deben ser las 5 comprobaciones de la tabla anterior (cgroup v2, cgroup namespace, new mount API, owner-mapped bind mounts y process limit).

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

---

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
- `RELEASE_NOTES-TTL-rc4.es.md` (estas notas)
- `droidspaces.fragment` (fragmento Kconfig aplicado)
- `0001-xt_qtaguid-avoid-dev_get_stats.patch` (parche `xt_qtaguid` adaptado a 3.18)

Verifica siempre las descargas con `sha256sum -c SHA256SUMS`.

---

## 7. Notas técnicas

- **Kernel `stock-ttl`**: la defconfig parte de la configuración embebida del kernel stock; los cambios son `CONFIG_NETFILTER_XT_TARGET_HL=y`, `CONFIG_LOCALVERSION="-stock-ttl"`, `LOCALVERSION_AUTO` desactivado, `# CONFIG_KENKERNEL_LIVE is not set` y las opciones de `droidspaces.fragment` (incluida `CONFIG_DEVPTS_MULTIPLE_INSTANCES=y`).
- **Kernel `KenKernel`**: tag `v1.0.3-KenKernel` (commit `e0ad0df6f1250ea41825da5ee843f6142d0ddb1a`); su defconfig recibe el mismo `droidspaces.fragment`. El parche `xt_qtaguid` se aplica en el árbol antes de compilar ambos kernels.
- **Parche `xt_qtaguid` de la RC3**: se mantiene; evita el panic de `/proc/net/xt_qtaguid/iface_stat_fmt` al destruir interfaces `veth`. El parche de cgroup v2 de Droidspaces no aplica en 3.18.
- **`CONFIG_ANDROID_PARANOID_NETWORK` desactivado**: se mantiene la decisión de la RC3 por exigencia de Droidspaces; quita el filtro de sockets de Android por `aid_inet`/`aid_net_raw`/`aid_net_admin`. Android sigue aplicando SELinux, permisos de paquetes y `netd`. Ver la nota de seguridad en `DROIDSPACES.es.md`.
- **Repack y Magisk**: `tools/repack_boot.py` inyecta `/dev/net/tun` en el ramdisk y verifica cabecera, kernel, cmdline, DTB y nodo; `tools/patch_magisk.py` integra Magisk v30.7 con `KEEPVERITY=true`, `KEEPFORCEENCRYPT=true`, `RECOVERYMODE=false` y `VENDORBOOT=false`, y comprueba que el nodo TUN sigue presente.
- **Módulo Wi-Fi stock**: se mantiene la ruta de compatibilidad de CRC del árbol de KenKernel para `wlan`/`pronto_wlan`, compilada también en `stock-ttl`.
- **Releases inmutables**: las releases `v1.0.0-ttl-rc1`, `v1.0.0-ttl-rc2` y `v1.0.0-ttl-rc3` no se modifican. La RC4 es una release nueva.
- **Estado de pruebas**: RC1/RC2 validaron el TTL fix en hardware; RC3 validó arranque y Droidspaces Privilegiado en hardware y destapó el panic de `devpts`/tmpfs y la falta de `/dev/net/tun`; RC4 corrige ambos y está verificada en CI, pendiente de confirmación en el teléfono físico. Guarda siempre `boot-stock-original.img` y una copia de la partición `boot` antes de flashear.
