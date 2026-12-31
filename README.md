# KenMendez-boot

![Estado: probado en dispositivo](https://img.shields.io/badge/estado-probado%20en%20dispositivo-brightgreen)
![Kernel: Linux 3.18.71](https://img.shields.io/badge/kernel-Linux%203.18.71-blue)
![Android: 10 / LineageOS 17.1](https://img.shields.io/badge/Android-10%20%2F%20LineageOS%2017.1-green)
![Dispositivo: pettyl / XT1920-19](https://img.shields.io/badge/dispositivo-pettyl%20%2F%20XT1920--19-orange)

Imágenes `boot` listas para flashear y soporte de kernel para el **Motorola Moto E5 Play Go** (`pettyl` / `XT1920-19`, MSM8917, Linux **3.18.71** ARM32, Android 10 / LineageOS 17.1).

Este repositorio reúne las imágenes verificadas que añaden al kernel **TTL fix para VirtualAP**, **soporte para Droidspaces v7.6.0** y **Magisk v30.7** integrado, conservando la base del kernel stock y su empaquetado de 16 MiB.

> **Estado de pruebas (30/12/2026):** en un teléfono físico las imágenes arrancan, el **TTL fix de VirtualAP** funciona mediante `iptables`/`ip6tables` en la tabla `mangle` y **Droidspaces v7.6.0 funciona con contenedores en modo Privilegiado** (RC1/RC2 validaron el TTL fix; la RC3 validó Droidspaces). La RC3 destapó un **kernel panic al detener contenedores** y la falta de `/dev/net/tun`; **la RC4 corrigió el panic** (el usuario confirmó en el teléfono que ya puede detener contenedores sin reinicio), pero su `mknod` en `init.rc` no creaba el nodo y `droidspaces check` seguía marcando **TUN/TAP ✗** (30/36 en verde). **La RC5 corrige TUN/TAP** con el symlink canónico de AOSP (`/dev/net/tun` → `../tun`) y se publica verificada en CI, pendiente de confirmación en hardware.

---

## ¿Qué aporta este kernel?

| Función | Estado | Detalle |
| --- | --- | --- |
| **TTL fix de VirtualAP** | ✅ Funciona | `CONFIG_NETFILTER_XT_TARGET_HL=y` integrado en el kernel: habilita los targets `TTL` (IPv4) y `HL` (IPv6) en `mangle`, necesarios en Linux 3.18 porque no hay eBPF/TC. |
| **Droidspaces v7.6.0** | ✅ Funciona (Privilegiado) | Namespaces, cgroups v1, red NAT/bridge/veth/macvlan, OverlayFS, devtmpfs, FUSE, **TUN/TAP con `/dev/net/tun` (symlink a `/dev/tun`)**, `CONFIG_DEVPTS_MULTIPLE_INSTANCES=y` (fix del panic al parar contenedores, confirmado en hardware con la RC4) y parche `xt_qtaguid` para evitar panics con interfaces `veth`. 31/36 comprobaciones verdes esperadas en la RC5; las 5 restantes no existen en 3.18. |
| **Magisk v30.7** | ✅ Integrado | Root preintegrado en el ramdisk de las imágenes `*-magisk30.7.img`; no hay que volver a parchear la boot image desde la app. |
| **Versión visible en Ajustes** | ✅ Sí | El kernel usa timestamp fijo `Sat Dec 26 12:00:00 UTC 2026` y las versiones `3.18.71-stock-ttl` / `3.18.71-KenKernel`, sin sufijo `+`. |
| **Base stock conservada** | ✅ Sí | Kernel, cmdline y DTB/QCDT del stock se conservan (el kernel se sustituye por el compilado); el ramdisk del stock se conserva y solo añade el symlink `/dev/net/tun` en `init.rc` (y Magisk donde aplica). En la cabecera solo cambian `kernel_size` y `ramdisk_size` (más `id` con Magisk). |

En **Linux 3.18 no existe eBPF/TC**, así que el TTL fix de VirtualAP usa el fallback de `iptables`/`ip6tables` en `mangle`. Si el kernel no trae `CONFIG_NETFILTER_XT_TARGET_HL=y`, ese fallback no puede aplicarse. Aquí va compilado dentro del kernel (`=y`), no como módulo.

---

## Releases disponibles

La release más reciente es **[v1.0.0-ttl-rc5](https://github.com/Moto-E5-Play-GO-pettyl/KenMendez-boot/releases/tag/v1.0.0-ttl-rc5)** (prerelease), con **22 assets** y `SHA256SUMS` para verificar las descargas. Mantiene el **kernel panic al detener contenedores** corregido desde la RC4 (`CONFIG_DEVPTS_MULTIPLE_INSTANCES=y`, confirmado en hardware) y **corrige TUN/TAP en la RC5**: `/dev/net/tun` es un symlink canónico de AOSP a `/dev/tun`, porque `mknod` no es un builtin válido de `init` y la RC4 no llegaba a crear el nodo.

| Imagen | Kernel | Root | Recomendación |
| --- | --- | --- | --- |
| `boot-stock-ttl-magisk30.7.img` | `3.18.71-stock-ttl` + TTL fix + Droidspaces RC5 | **Magisk v30.7 integrado** | **Recomendada** para tener TTL fix + root + Droidspaces en una sola imagen. |
| `boot-kenkernel-ttl-magisk30.7.img` | `3.18.71-KenKernel` v1.0.3 + TTL fix + Droidspaces RC5 | **Magisk v30.7 integrado** | Igual que la anterior, con los extras de KenKernel. |
| `boot-stock-ttl.img` | `3.18.71-stock-ttl` + TTL fix + Droidspaces RC5 | No | Si ya tienes root por otro medio. |
| `boot-kenkernel-ttl.img` | `3.18.71-KenKernel` v1.0.3 + TTL fix + Droidspaces RC5 | No | KenKernel sin root integrado. |
| `boot-stock-original.img` | Stock original sin modificar | No | Restauración de emergencia. |

La release incluye además `SHA256SUMS`, los archivos `*.layout.json` (con `"ramdisk_tun_node": true` en las cuatro imágenes TTL), las configuraciones (`stock-original.config`, `stock-ttl.config`, `kenkernel.config`), los diffs de configuración, `build-info.txt`, `droidspaces.fragment`, el parche `xt_qtaguid`, `RELEASE_NOTES-TTL-rc5.es.md` y las guías en español.

Las releases históricas `v1.0.0-ttl-rc1`, `v1.0.0-ttl-rc2`, `v1.0.0-ttl-rc3` y `v1.0.0-ttl-rc4` se conservan intactas. Todas son **prerelease**: requieren bootloader desbloqueado y conviene guardar una copia de la partición `boot`.

---

## Flasheo rápido

> ⚠️ **Antes de flashear:** bootloader desbloqueado, copia de seguridad de `boot` y una imagen de restauración a mano. Flashear un kernel personalizado puede causar bootloop.

### Con PC (fastboot)

1. Copia tu `boot` actual o usa `boot-stock-original.img` como respaldo.
2. Apaga el teléfono y entra en fastboot con **Volumen abajo + Encendido**.
3. Conéctalo al PC y comprueba el dispositivo:

   ```sh
   fastboot devices
   ```

4. Flashea la imagen recomendada:

   ```sh
   fastboot flash boot boot-stock-ttl-magisk30.7.img
   fastboot reboot
   ```

### Sin PC (OTG + recovery)

1. Copia la imagen elegida y `boot-stock-original.img` a un USB OTG.
2. Arranca en OrangeFox/TWRP, haz **Backup → Boot** al OTG y flashea la imagen con **Install → Install Image → Boot**.

### Restaurar el stock

```sh
fastboot flash boot boot-stock-original.img
fastboot reboot
```

También puedes instalar `boot-stock-original.img` desde recovery en la partición `boot`.

---

## Verificación tras el arranque

```sh
adb shell uname -r
# 3.18.71-stock-ttl  o  3.18.71-KenKernel

adb shell cat /proc/version
# Debe incluir: #1 SMP PREEMPT Sat Dec 26 12:00:00 UTC 2026

adb shell su -c 'zcat /proc/config.gz | grep CONFIG_NETFILTER_XT_TARGET_HL'
# CONFIG_NETFILTER_XT_TARGET_HL=y

adb shell su -c 'zcat /proc/config.gz | grep -E "CONFIG_(DEVPTS_MULTIPLE_INSTANCES|TUN|PID_NS|UTS_NS|IPC_NS|SYSVIPC|USER_NS|VETH|MACVLAN|NF_TABLES|IP6_NF_NAT|OVERLAY_FS|DEVTMPFS|ANDROID_PARANOID_NETWORK)"'
# Opciones Droidspaces en =y (incluidas DEVPTS_MULTIPLE_INSTANCES y TUN) y "# CONFIG_ANDROID_PARANOID_NETWORK is not set"

adb shell su -c 'ls -lZ /dev/net/tun /dev/tun'
# /dev/net/tun debe ser un symlink a ../tun
# /dev/tun debe ser el dispositivo de caracteres 10, 200 creado por ueventd

adb shell su -c '/data/local/Droidspaces/bin/droidspaces check'
# 31/36 en verde esperados en la RC5, incluido TUN/TAP; quedan 5 pendientes inevitables en 3.18
```

En **Ajustes → Acerca del teléfono → Versión del kernel** debe aparecer la versión y no «No disponible».

Verifica siempre la descarga antes de flashear:

```sh
sha256sum -c SHA256SUMS
```

---

## Uso con VirtualAP y Droidspaces

### VirtualAP

- Repositorio: **[Moto-E5-Play-GO-pettyl/VirtualAP](https://github.com/Moto-E5-Play-GO-pettyl/VirtualAP)**
- Con el TTL fix activado en la app, VirtualAP usa los targets `TTL`/`HL` de `iptables`/`ip6tables` en `mangle` sobre este kernel 3.18.
- Concede root a VirtualAP desde Magisk.

### Droidspaces

- Repositorio oficial: **[ravindu644/Droidspaces-OSS](https://github.com/ravindu644/Droidspaces-OSS)**
- Versión recomendada: **v7.6.0** (`Droidspaces-universal-v7.6.0.apk`).
- Instala la app, concede root en Magisk, pulsa **Get Started → Next → Check Root Access**, deja que instale el backend y el módulo de arranque, y reinicia.
- Crea el contenedor en modo **Privileged** (por ejemplo Alpine con OpenRC) y usa red **NAT**. En la RC5 puedes **parar y arrancar el contenedor 2–3 veces** para comprobar que ya no aparece el panic de `devpts`/tmpfs de la RC3 (fix confirmado en hardware con la RC4).
- Guía detallada en español: **[docs/DROIDSPACES.es.md](docs/DROIDSPACES.es.md)**.

#### Limitaciones esperadas en Linux 3.18

Son limitaciones del kernel 3.18, no fallos de la imagen:

- **Sin `--pids-limit`**: `CONFIG_CGROUP_PIDS` no existe en 3.18.
- **Sin cgroup v2, sin cgroup namespace, sin nueva API de montaje ni bind mounts con mapeo de propietario**: por eso `droidspaces check` deja 5 comprobaciones pendientes (*Cgroup v2 support*, *Cgroup namespace*, *New mount API*, *Owner-mapped bind mounts* y *Process limit support*). Son opcionales y no se pueden habilitar en 3.18; el resto (31/36 esperadas en la RC5, incluido **TUN/TAP**) queda en verde.
- **Sin contenedores unprivilegiados**: Droidspaces exige cgroup v2 en el host; en este kernel solo funciona el modo **Privilegiado**.
- **`systemd` 258 o posterior no arranca** en cgroup v1. Usa **OpenRC** (Alpine, Artix, Gentoo) o `systemd` ≤ 257.
- **`CONFIG_ANDROID_PARANOID_NETWORK` desactivado**: es necesario para que los servicios de los contenedores tengan red. Esto quita el filtro de sockets por grupos `aid_inet`/`aid_net_raw`/`aid_net_admin`; Android sigue aplicando SELinux, permisos de paquetes y `netd`. Más detalles en **[docs/DROIDSPACES.es.md](docs/DROIDSPACES.es.md)**.

---

## Contenido del repositorio

| Ruta | Descripción |
| --- | --- |
| `boot.img` | `boot.img` stock original de 16 MiB (SHA-256 `a776a545069435fe1564395d643e5a252e4d11c0f40ee2428869b12b39ea182a`). |
| `.github/workflows/build.yml` | Workflow manual que compila KenKernel y stock+TTL con GCC 4.8, aplica Droidspaces, reempaqueta inyectando el symlink `/dev/net/tun`, integra Magisk y publica la prerelease. |
| `tools/repack_boot.py` | Inspección, extracción del kernel, reempaquetado verificado y añadido del symlink `/dev/net/tun` al ramdisk (`--add-tun-node`, `verify-tun`). |
| `tools/patch_magisk.py` | Integración y verificación de Magisk v30.7 en las imágenes (comprueba también que conserva `/dev/net/tun`). |
| `tools/droidspaces.fragment` | Opciones de kernel de Droidspaces para Linux 3.18, incluida `CONFIG_DEVPTS_MULTIPLE_INSTANCES=y` (fix del panic de la RC3) y el firewall completo. |
| `tools/patches/0001-xt_qtaguid-avoid-dev_get_stats.patch` | Adaptación del parche `xt_qtaguid` de Droidspaces a 3.18. |
| `tools/apply_kconfig_fragment.py`, `tools/check_kernel_config.py`, `tools/check_kernel_version.py` | Fusión y validación de configuración y versión del kernel. |
| `docs/README-TTL.es.md` | Guía completa: verificación, flasheo, Magisk, Droidspaces y restauración. |
| `docs/DROIDSPACES.es.md` | Guía práctica de Droidspaces en `pettyl` y limitaciones de 3.18. |
| `docs/RELEASE_NOTES-TTL-rc5.es.md` | Notas técnicas de la RC5: corrección de TUN/TAP con el symlink de AOSP, causa del fallo de la RC4 y límites de 3.18. |
| `docs/RELEASE_NOTES-TTL-rc4.es.md` | Notas técnicas históricas de la RC4: panic de la RC3, fix `DEVPTS_MULTIPLE_INSTANCES` y primer intento de `/dev/net/tun`. |
| `docs/RELEASE_NOTES-TTL-rc3.es.md` | Notas técnicas históricas de la RC3. |

---

## Repositorios relacionados

- **[KenKernel](https://github.com/Moto-E5-Play-GO-pettyl/KenKernel)** — kernel Linux 3.18.71 personalizado para `pettyl` (base de la variante KenKernel).
- **[VirtualAP](https://github.com/Moto-E5-Play-GO-pettyl/VirtualAP)** — hotspot/router con TTL fix y túneles VPN para Android rooteado.
- **[pettyl-kernel-experimental](https://github.com/Moto-E5-Play-GO-pettyl/pettyl-kernel-experimental)** — port experimental de Linux 4.9.337 (y después 4.19) para habilitar cgroup v2 y Droidspaces completo. No es estable; para producción usa este repositorio.
- **[Organización Moto-E5-Play-GO-pettyl](https://github.com/Moto-E5-Play-GO-pettyl)** — resto de repositorios del dispositivo.

---

## Compilación reproducible

El workflow `.github/workflows/build.yml` se ejecuta solo de forma manual (`workflow_dispatch`). Compila con **AOSP GCC 4.8 (`arm-eabi-`)** y el timestamp fijo `Sat Dec 26 12:00:00 UTC 2026`, valida la configuración antes y después de compilar (incluida `CONFIG_DEVPTS_MULTIPLE_INSTANCES=y`), reempaqueta las `boot.img` de 16 MiB con relleno `0xFF` inyectando el symlink `/dev/net/tun` en el ramdisk TTL, integra Magisk v30.7, verifica las imágenes y publica la prerelease con `SHA256SUMS`.

Las releases ya publicadas (`v1.0.0-ttl-rc1`, `v1.0.0-ttl-rc2`, `v1.0.0-ttl-rc3` y `v1.0.0-ttl-rc4`) **no se modifican**; la RC5 es una release nueva. El árbol de KenKernel en el tag `v1.0.3-KenKernel` incluye la compatibilidad de CRC para el módulo Wi-Fi stock `wlan`/`pronto_wlan` y los arreglos de F2FS necesarios para compilar y cargar los módulos de Motorola.

---

## Créditos y agradecimientos

- **KenKernel** y árbol stock de Motorola para `pettyl`.
- **[VirtualAP](https://github.com/Moto-E5-Play-GO-pettyl/VirtualAP)** y su TTL fix para kernels 3.18.
- **[Droidspaces](https://github.com/ravindu644/Droidspaces-OSS)** por la guía de configuración para kernels non-GKI y el parche `xt_qtaguid`.
- **[Magisk](https://github.com/topjohnwu/Magisk)** v30.7.

---

*Última actualización: 30/12/2026.*
