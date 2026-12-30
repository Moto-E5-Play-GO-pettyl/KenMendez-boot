# TTL fix + soporte Droidspaces para Moto E5 Play Go (`pettyl`) — RC3

**Prerelease** con imágenes `boot.img` de 16 MiB para el Motorola Moto E5 Play Go (`pettyl` / `XT1920-19`, kernel Linux 3.18.71, ARM 32-bit, Android 10 / LineageOS 17.1). Se compila y verifica en GitHub Actions y se **probó en un teléfono físico el 30/12/2026**: el kernel arranca y Droidspaces v7.6.0 funciona con contenedores en modo Privilegiado. El TTL fix de VirtualAP ya había sido validado en hardware real con las RC1 y RC2.

La RC3 mantiene todo lo de la RC2 (TTL fix de VirtualAP con `CONFIG_NETFILTER_XT_TARGET_HL=y`, versión de kernel visible en Ajustes y Magisk v30.7 integrado) y añade lo necesario para que **Droidspaces v7.6.0** funcione en el kernel 3.18.71.

## Novedades de la RC3

### 1. Kernel preparado para Droidspaces v7.6.0

Se aplicó la lista de opciones de `Documentation/Kernel-Configuration.md` de [Droidspaces-OSS](https://github.com/ravindu644/Droidspaces-OSS) para kernels non-GKI (3.18 a 4.19), limitada a las opciones que existen realmente en Linux 3.18.71. El fragmento completo está en `droidspaces.fragment` dentro de los assets y en `tools/droidspaces.fragment` del repositorio.

Opciones nuevas en **ambos** kernels (`stock-ttl` y `KenKernel`):

- **IPC y namespaces**: `CONFIG_SYSVIPC=y`, `CONFIG_POSIX_MQUEUE=y`, `CONFIG_PID_NS=y`, `CONFIG_UTS_NS=y`, `CONFIG_IPC_NS=y`, `CONFIG_USER_NS=y`.
- **Cgroups**: `CONFIG_CGROUP_DEVICE=y`, `CONFIG_CGROUP_NET_PRIO=y`, `CONFIG_CFS_BANDWIDTH=y`, `CONFIG_CPUSETS=y`.
- **Hardware y modo volatile**: `CONFIG_DEVTMPFS=y`, `CONFIG_OVERLAY_FS=y`.
- **Red y NAT**: `CONFIG_VETH=y`, `CONFIG_MACVLAN=y`, `CONFIG_NF_TABLES=y`, `CONFIG_NETFILTER_XT_MATCH_ADDRTYPE=y`, `CONFIG_IP6_NF_NAT=y`, `CONFIG_IP6_NF_TARGET_MASQUERADE=y`, `CONFIG_NF_NAT_IPV6=y`.
- **Firewall opcional (UFW/Fail2Ban)**: `CONFIG_NETFILTER_XT_MATCH_RECENT=y`, `CONFIG_IP_SET=y`, `CONFIG_IP_SET_HASH_IP=y`, `CONFIG_IP_SET_HASH_NET=y`, `CONFIG_NETFILTER_XT_SET=y`.
- **Red de Android**: `# CONFIG_ANDROID_PARANOID_NETWORK is not set`.

Ya venían activas en la config stock y el workflow comprueba que siguen activas: `SYSCTL`, `NAMESPACES`, `NET_NS`, `SECCOMP`, `SECCOMP_FILTER`, `CGROUPS`, `CGROUP_SCHED`, `FAIR_GROUP_SCHED`, `CGROUP_FREEZER`, `MEMCG`, `MEMCG_SWAP`, `MEMCG_SWAP_ENABLED`, `CGROUP_CPUACCT`, `TMPFS_POSIX_ACL`, `TMPFS_XATTR`, `FW_LOADER`, `FW_LOADER_USER_HELPER`, `BRIDGE`, `BRIDGE_NETFILTER`, `NETFILTER_ADVANCED`, `NF_CONNTRACK`, `IP_NF_IPTABLES`, `IP_NF_FILTER`, `NF_NAT`, `IP_NF_TARGET_MASQUERADE`, `NETFILTER_XT_TARGET_TCPMSS`, `IP_ADVANCED_ROUTER`, `IP_MULTIPLE_TABLES`, `NF_CONNTRACK_IPV4`, `NF_NAT_IPV4`, `IP_NF_NAT`, `NETFILTER_XT_TARGET_REDIRECT`, `IPV6`, `IPV6_MULTIPLE_TABLES`, `IP6_NF_IPTABLES`, `IP6_NF_FILTER`, `IP6_NF_MANGLE`, `NF_CONNTRACK_IPV6`, `NF_CT_NETLINK`, `BLK_DEV_LOOP`, `EXT4_FS`, `FUSE_FS`, `TUN`, `SWAP`.

### 2. Parche `xt_qtaguid` adaptado a 3.18

Se aplica el parche non-GKI de Droidspaces que evita un panic del kernel al leer `/proc/net/xt_qtaguid/iface_stat_fmt` cuando hay interfaces inactivas o que desaparecen (por ejemplo, los `veth` que Droidspaces crea y borra al iniciar y parar contenedores con NAT). El parche oficial apunta a un árbol más nuevo, así que se adaptó su contexto a `net/netfilter/xt_qtaguid.c` de 3.18.71; el cambio es el mismo: `iface_stat_fmt_proc_show()` deja de llamar a `dev_get_stats()` y devuelve las estadísticas de interfaz a cero. Los contadores por UID de qtaguid no se tocan.

El otro parche non-GKI de Droidspaces (`02.fix_restore cgroup file prefix handling .patch`) **no se aplica**: modifica `kernel/cgroup/cgroup.c` (cgroup v2, kernels 4.5 o superiores). Linux 3.18 solo tiene cgroup v1, Droidspaces ya maneja los nombres sin prefijo que monta Android y su backend no usa cgroup v2 en este kernel.

### 3. Lo que 3.18 no tiene (limitaciones esperadas)

Estas opciones de la guía de Droidspaces no existen en 3.18.71 o dependen de cgroup v2:

- **`CONFIG_CGROUP_PIDS`** no existe (llegó en 4.3): `--pids-limit` no está disponible.
- **`CONFIG_FW_LOADER_COMPRESS`** no existe (llegó en 5.19); `FW_LOADER` y `FW_LOADER_USER_HELPER` sí están.
- **`CONFIG_NF_NAT_REDIRECT`** no existe en 3.18; el equivalente es `CONFIG_NETFILTER_XT_TARGET_REDIRECT=y`, que ya está activo.
- **`CONFIG_NF_CONNTRACK_NETLINK`** no existe con ese nombre en 3.18; es `CONFIG_NF_CT_NETLINK=y`, ya activo.
- **`CONFIG_NETFILTER_XT_TARGET_MASQUERADE`** no existe en 3.18; se usa `CONFIG_IP_NF_TARGET_MASQUERADE=y` (IPv4) y `CONFIG_IP6_NF_TARGET_MASQUERADE=y` (IPv6), activos.
- **`CONFIG_NETFILTER_XT_MATCH_OWNER`** no se activa a propósito: `CONFIG_NETFILTER_XT_MATCH_QTAGUID=y` (estadísticas de tráfico de Android) depende de que `OWNER` esté desactivado.
- **Sin cgroup v2, sin cgroup namespace y sin nueva API de montaje** (son de 4.5, 4.6 y 5.2): los contenedores usan cgroup v1. `systemd` 258 o posterior no arranca en cgroup v1; `systemd` 257 o anterior sí es posible en 3.18. Lo más seguro es una distro con **OpenRC** (Alpine, Artix, Gentoo) o Debian/Ubuntu con systemd 257 o anterior.
- **Contenedores no privilegiados (unprivileged) no disponibles**: Droidspaces exige cgroup v2 en el host. `CONFIG_USER_NS=y` sí permite activar **Allow Sandboxing** dentro de un contenedor privilegiado (Docker rootless/Podman, Flatpak, Bubblewrap, navegadores).

En `droidspaces check` es normal que aparezcan en amarillo (son opcionales, no bloquean): **Cgroup v2 support**, **Cgroup namespace**, **New mount API** y **Process limit support**. Todo lo de `[MUST HAVE]` y el resto de `[RECOMMENDED]`/`[OPTIONAL]` (memoria, swap, CPU, pinning, OverlayFS, devtmpfs, bridge, veth, macvlan, NAT IPv6, user namespaces) debería pasar.

### 4. Nota de seguridad: `CONFIG_ANDROID_PARANOID_NETWORK` desactivado

Droidspaces documenta que esta opción debe estar en `n` para que los contenedores tengan red. En kernels Android 3.18, `ANDROID_PARANOID_NETWORK` restringe la creación de sockets a los grupos `aid_inet` (3003), `aid_net_raw` (3004) y `aid_net_admin` (3005). Al desactivarla se quita esa capa extra de control: el kernel deja de impedir por grupos que una app sin permiso de Internet abra sockets. Android sigue aplicando SELinux, permisos de paquetes y el firewall de `netd`, pero conviene que lo sepas antes de flashear.

Si prefieres conservar esa capa, la alternativa es dejar `CONFIG_ANDROID_PARANOID_NETWORK=y` y añadir esos grupos a todos los usuarios y servicios del contenedor; la app de Droidspaces ya los añade a `root` y al usuario del gestor de paquetes en sus rootfs oficiales, pero servicios no-root (por ejemplo `systemd-networkd`, `systemd-resolved` o `dhclient` en una distro con systemd) pueden quedarse sin red. La RC3 sigue la guía oficial de Droidspaces y la deja desactivada.

## Imágenes incluidas

Todas las imágenes TTL de la RC3 (con y sin Magisk) incluyen el TTL fix y el soporte Droidspaces:

- **`boot-stock-ttl-magisk30.7.img`** — kernel `3.18.71-stock-ttl` (config stock + `HL=y` + opciones Droidspaces) con **Magisk v30.7 integrado**. Recomendada si quieres TTL fix + root + Droidspaces.
- **`boot-kenkernel-ttl-magisk30.7.img`** — kernel `3.18.71-KenKernel` v1.0.3 (`HL=y` + opciones Droidspaces) con **Magisk v30.7 integrado**.
- **`boot-stock-ttl.img`** — kernel `3.18.71-stock-ttl`, sin root integrado.
- **`boot-kenkernel-ttl.img`** — kernel `3.18.71-KenKernel` v1.0.3, sin root integrado.
- **`boot-stock-original.img`** — `boot.img` stock original para restaurar.

Las versiones que muestra el kernel no cambian respecto a la RC2: `3.18.71-stock-ttl` y `3.18.71-KenKernel` (sin `+`), con timestamp `Sat Dec 26 12:00:00 UTC 2026`. Las imágenes sin Magisk conservan byte a byte la cabecera (salvo `kernel_size`), la cmdline, el ramdisk y el DTB del `boot.img` stock; las de Magisk parten de la imagen TTL y solo cambian el ramdisk y los campos de cabecera asociados. Todas usan relleno `0xFF` hasta 16 MiB y requieren bootloader desbloqueado.

## Cómo probar Droidspaces en el teléfono

1. Flashea una imagen de la RC3, preferiblemente `boot-stock-ttl-magisk30.7.img` (ver más abajo).
2. Arranca y comprueba que `/proc/version` y Ajustes muestran la versión correcta.
3. Instala la app oficial **Droidspaces v7.6.0** desde
   `https://github.com/ravindu644/Droidspaces-OSS/releases/tag/v7.6.0`
   (`Droidspaces-universal-v7.6.0.apk`, 7,58 MB, `minSdk 26`, incluye backend `armhf` y BusyBox para este teléfono).
4. Abre la app, concede root en Magisk, pulsa **Get Started → Next → Check Root Access** y deja que instale el backend y el módulo de arranque. Reinicia cuando lo pida.
5. En **Settings → Requirements → Check Requirements** (o por ADB con `su -c /data/local/Droidspaces/bin/droidspaces check`) revisa el resultado. Lo esperado está descrito arriba.
6. Crea un contenedor de prueba desde **Containers → +**, por ejemplo **Alpine** (OpenRC) o **Debian** con systemd 257 o anterior, deja **Privileged** y **NAT** por defecto, y pulsa **Start**. La guía en español está en `DROIDSPACES.es.md`.

## Flasheo rápido (bootloader desbloqueado)

Con el teléfono en fastboot (`Volumen abajo + Encendido`):

```sh
fastboot devices
fastboot flash boot boot-stock-ttl-magisk30.7.img
fastboot reboot
```

Sin PC: copia la imagen a un USB OTG, arranca en OrangeFox/TWRP, haz backup de `boot` e instálala en la partición `boot`. Para volver atrás: `fastboot flash boot boot-stock-original.img` o instala `boot-stock-original.img` desde recovery.

## Verificación tras el arranque

```sh
adb shell uname -r
# 3.18.71-stock-ttl  o  3.18.71-KenKernel

adb shell cat /proc/version
# ... #1 SMP PREEMPT Sat Dec 26 12:00:00 UTC 2026

adb shell su -c 'zcat /proc/config.gz | grep -E "CONFIG_(PID_NS|UTS_NS|IPC_NS|SYSVIPC|USER_NS|VETH|MACVLAN|IP6_NF_NAT|OVERLAY_FS|DEVTMPFS|ANDROID_PARANOID_NETWORK)"'
# Deben verse las opciones en =y y "# CONFIG_ANDROID_PARANOID_NETWORK is not set"

adb shell su -c '/data/local/Droidspaces/bin/droidspaces check'
```

Comprueba siempre `sha256sum -c SHA256SUMS` antes de flashear.

## Archivos de la release

- `boot-stock-ttl.img`, `boot-kenkernel-ttl.img`
- `boot-stock-ttl-magisk30.7.img`, `boot-kenkernel-ttl-magisk30.7.img`
- `boot-stock-original.img`
- `SHA256SUMS`
- `stock-original.config`, `stock-ttl.config`, `pettyl_stock_ttl_defconfig`, `kenkernel.config`
- `config-diff-stock-vs-stock-ttl.txt`, `config-diff-stock-vs-kenkernel.txt`
- `boot-stock-ttl.layout.json`, `boot-kenkernel-ttl.layout.json`, `boot-stock-ttl-magisk30.7.layout.json`, `boot-kenkernel-ttl-magisk30.7.layout.json`
- `build-info.txt`
- `README-TTL.es.md` (guía completa de verificación, flasheo, instalación de Magisk y restauración)
- `DROIDSPACES.es.md` (guía de Droidspaces para este kernel)
- `RELEASE_NOTES-TTL-rc3.es.md` (estas notas)
- `droidspaces.fragment` (fragmento Kconfig aplicado)
- `0001-xt_qtaguid-avoid-dev_get_stats.patch` (parche xt_qtaguid adaptado a 3.18)

## Notas técnicas

- **Kernel `stock-ttl`**: la defconfig parte de la configuración embebida del kernel stock; los cambios son `CONFIG_NETFILTER_XT_TARGET_HL=y`, `CONFIG_LOCALVERSION="-stock-ttl"`, `LOCALVERSION_AUTO` desactivado, `# CONFIG_KENKERNEL_LIVE is not set` y las opciones de `droidspaces.fragment`. Se compila con AOSP GCC 4.8 (`arm-eabi-`).
- **Kernel KenKernel**: tag `v1.0.3-KenKernel` (commit `e0ad0df6f1250ea41825da5ee843f6142d0ddb1a`); su defconfig recibe el mismo `droidspaces.fragment`. El parche `xt_qtaguid` se aplica en el árbol antes de compilar ambos kernels.
- El workflow valida la configuración resuelta por Kconfig **antes de compilar** y vuelve a comprobar la configuración extraída del `zImage` al terminar, con `tools/check_kernel_config.py`.
- El módulo Wi-Fi stock de Motorola (`wlan`/`pronto_wlan`) se carga con la ruta de compatibilidad de CRC que ya trae el árbol de KenKernel, presente también en `stock-ttl`; por eso los cambios de configuración de la RC3 no bloquean su carga. Cualquier otro módulo externo, si existiera, seguiría sujeto a la comprobación estricta de CRC de `CONFIG_MODVERSIONS`.
- Las releases `v1.0.0-ttl-rc1` y `v1.0.0-ttl-rc2` se mantienen intactas.
- **Probado en hardware real (30/12/2026)**: la RC3 arranca en un Moto E5 Play Go físico, el TTL fix de VirtualAP funciona y Droidspaces v7.6.0 funciona en modo Privilegiado. Aun así, guarda siempre `boot-stock-original.img` y un backup de la partición `boot` antes de flashear.
