# Droidspaces en el Moto E5 Play Go (`pettyl`) con el kernel de la RC5

Guía práctica para usar [Droidspaces](https://github.com/ravindu644/Droidspaces-OSS) v7.6.0 con las imágenes de la RC5 (`v1.0.0-ttl-rc5`), que incluyen el TTL fix, las opciones de kernel que necesita Droidspaces sobre Linux 3.18.71, el fix del panic al parar contenedores (`CONFIG_DEVPTS_MULTIPLE_INSTANCES=y`, confirmado en hardware con la RC4) y `/dev/net/tun` como symlink a `/dev/tun` para TUN/TAP.

## 1. Qué esperar en este teléfono

| Apartado | Estado en `pettyl` con la RC5 |
| --- | --- |
| Requisitos obligatorios de `droidspaces check` (root, kernel ≥ 3.10, namespaces PID/MNT/UTS/IPC, `pivot_root`, procfs, sysfs, seccomp) | ✅ Pasan todos (los 10 `[MUST HAVE]`, confirmado en la RC3 en dispositivo real) |
| PTY / devpts aislado y parada de contenedores | ✅ Sí con `CONFIG_DEVPTS_MULTIPLE_INSTANCES=y`: corrige el panic `shmem_free_inode`/`devpts_del_ref` que sufría la RC3 al detener un contenedor |
| Contenedores privilegiados (root real en el contenedor) | ✅ Sí, confirmado en dispositivo real con la RC3 |
| Red NAT, none y host | ✅ Sí, confirmado en la RC3 en dispositivo real (`VETH`, `NET_NS`, bridge/NAT, IPv6 NAT y `MACVLAN`) |
| Modo gateway con bridge | Soportado (`BRIDGE` y `BRIDGE_NETFILTER` activos) |
| Modo macvlan | Sí (`MACVLAN=y`) |
| Memoria, swap, CPU y pinning a núcleos | Sí (`MEMCG`, `MEMCG_SWAP_ENABLED`, `CFS_BANDWIDTH`, `CPUSETS`, `CGROUP_CPUACCT`) |
| Límite de procesos (`--pids-limit`) | **No**: `CONFIG_CGROUP_PIDS` no existe en 3.18 |
| OverlayFS / modo volatile | Sí (`OVERLAY_FS=y`) |
| Acceso a hardware (devtmpfs) | Sí (`DEVTMPFS=y`) |
| Allow Sandboxing (Docker rootless, Flatpak, bwrap, etc.) | Sí (`USER_NS=y`) |
| Cgroup v2, cgroup namespace, nueva API de montaje, bind mounts con mapeo de propietario | **No** en 3.18: son opcionales y quedan pendientes en `check` |
| Contenedores no privilegiados (unprivileged) | **No**: Droidspaces exige cgroup v2 en el host |
| `systemd` 258 o posterior | **No** arranca en cgroup v1; usa `systemd` ≤ 257 o una distro con OpenRC |
| Almacenamiento en imagen sparse (`rootfs.img` ext4 con loop) | Sí (`BLK_DEV_LOOP`, `EXT4_FS`) |
| FUSE y TUN/TAP dentro del contenedor | Sí (`FUSE_FS`, `TUN=y` y `/dev/net/tun` como symlink a `/dev/tun` creado por `init.rc`) |

En `droidspaces check` quedan **5 comprobaciones pendientes** y es normal en Linux 3.18:

- **Cgroup v2 support** (Linux 4.5+)
- **Cgroup namespace** (Linux 4.6+)
- **New mount API** (Linux 5.2+)
- **Owner-mapped bind mounts** (Linux 5.12+)
- **Process limit support** (`CONFIG_CGROUP_PIDS`, Linux 4.3+)

Son funciones opcionales; no impiden arrancar contenedores. **TUN/TAP debe aparecer en verde en la RC5**, y el resto (31/36 comprobaciones, incluidos los 10 `[MUST HAVE]`) también. La RC4 se probó en el teléfono físico y confirmó el fix del panic, pero dio 30/36 con TUN/TAP en rojo porque su `mknod` en `init.rc` no es un builtin válido de Android; la RC5 corrige eso con el symlink canónico de AOSP y está verificada en CI, pendiente de confirmar TUN/TAP en hardware.

## 2. Instalar y preparar Droidspaces

1. Flashea una imagen de la RC5 con Magisk integrado (recomendada: `boot-stock-ttl-magisk30.7.img`) y arranca el teléfono.
2. Comprueba en el teléfono que el kernel y el symlink TUN son los correctos:
   ```sh
   adb shell uname -r
   # 3.18.71-stock-ttl  o  3.18.71-KenKernel
   adb shell su -c 'ls -lZ /dev/net/tun /dev/tun'
   # /dev/net/tun debe ser un symlink a ../tun
   # /dev/tun debe ser el dispositivo de caracteres 10, 200
   ```
3. Descarga e instala la app oficial **Droidspaces v7.6.0**:
   - Release: `https://github.com/ravindu644/Droidspaces-OSS/releases/tag/v7.6.0`
   - APK: `Droidspaces-universal-v7.6.0.apk` (7,58 MB, `minSdk 26`, incluye backend `armhf` y BusyBox).
4. Abre la app y pulsa **Get Started → Next**.
5. Pulsa **Check Root Access** y permite root en Magisk cuando lo pida.
6. La app instala el backend en `/data/local/Droidspaces/bin` y el módulo de arranque en `/data/adb/modules/droidspaces`. Espera a que termine.
7. Debe indicar que el backend se instaló correctamente. Si se queja de que faltan namespaces o el kernel no es compatible, ejecuta `droidspaces check` y revisa que la imagen flasheada sea realmente la RC5.
8. **Reinicia** cuando la app lo pida. Tras el reinicio, la pestaña **Home** debe mostrar **Backend: Installed** con el chip **DAEMON**, la versión del kernel y el estado de SELinux.

Comprobación por línea de comandos (opcional):

```sh
adb shell su -c '/data/local/Droidspaces/bin/droidspaces check'
```

Si el binario no está en el `PATH`, usa la ruta completa. El comando muestra el mismo informe que **Settings → Requirements → Check Requirements**.

## 3. Crear y arrancar un contenedor

1. Abre **Containers → +**.
2. Elige una distro del repositorio. Para la primera prueba se recomienda **Alpine** (OpenRC, ligera y sin systemd). Debian/Ubuntu con `systemd` 257 o anterior también es posible; evita Fedora/Arch recientes con `systemd` 258 o superior.
3. En el asistente:
   - **Container Setup**: pon un nombre, por ejemplo `alpine`.
   - **Container Type**: deja **Privileged**.
   - **Configuration**: red **NAT** (por defecto) es la opción más sencilla. No actives **Unprivileged** (no está disponible en este kernel).
   - **Storage**: deja **Use Sparse Image** activado.
   - **Installation Summary → Install Container**.
4. Cuando termine la instalación, pulsa **Start** en la tarjeta del contenedor y, cuando aparezca **RUNNING**, pulsa **Terminal** para entrar.
5. Prueba la red dentro del contenedor:
   ```sh
   ip addr
   ip route
   ping -c 2 1.1.1.1
   ping -c 2 google.com
   ```
   Si `ping 1.1.1.1` funciona pero los nombres no resuelven, revisa `/etc/resolv.conf`; si usas datos móviles, el operador puede bloquear DNS públicos.
6. Comprueba TUN/TAP y el fix del panic de la RC3:
   - Dentro del contenedor, `/dev/net/tun` debe existir (`ls -l /dev/net/tun`).
   - Pulsa **Stop** y **Start** en la tarjeta del contenedor 2 o 3 veces. El teléfono no debe reiniciarse.
   - En Android, después de detenerlo, `dmesg` no debe contener `Busy inodes`, `shmem_free_inode`, `devpts_del_ref` ni `Kernel panic`:
     ```sh
     adb shell su -c 'dmesg | grep -E "Busy inodes|shmem_free_inode|devpts_del_ref|Kernel panic"'
     ```

Los logs del contenedor están en `/data/local/Droidspaces/Logs/<nombre>/log` y el del demonio en `/data/local/Droidspaces/Logs/droidspacesd.log`.

## 4. Notas importantes y limitaciones

- **Sin `--pids-limit`**: `CONFIG_CGROUP_PIDS` no existe en Linux 3.18. La app desactiva ese ajuste.
- **Solo cgroup v1**: no hay cgroup v2. Por eso `systemd` 258+ no arranca y los contenedores unprivilegiados no están disponibles. Para systemd usa versiones ≤ 257; para OpenRC, Alpine/Artix/Gentoo.
- **Fix del panic de la RC3 (`devpts`)**: la RC4 activa `CONFIG_DEVPTS_MULTIPLE_INSTANCES=y`. Sin esa opción, 3.18 ignoraba `newinstance`, no creaba `/dev/pts/ptmx` y Droidspaces terminaba creando `/dev/ptmx` en el tmpfs `/dev`; al detener el contenedor se liberaba el tmpfs con el inodo aún retenido y el kernel entraba en pánico en `shmem_free_inode`/`devpts_del_ref`. Con la opción activada, `/dev/ptmx` apunta al `devpts` privado del contenedor y la parada es limpia. La traza y la explicación completas están en `RELEASE_NOTES-TTL-rc4.es.md`.
- **TUN/TAP operativo**: el kernel ya tenía `CONFIG_TUN=y`, pero la RC3 no creaba `/dev/net/tun`. La RC4 intentó crearlo con `mknod` en `init.rc`, que Android no soporta, y por eso `droidspaces check` seguía en rojo. La RC5 añade el bloque canónico de AOSP en `on post-fs-data` (`mkdir /dev/net 0755 root root` y `symlink ../tun /dev/net/tun`); ueventd crea el dispositivo real `/dev/tun` (`10:200`) con su regla stock `/dev/tun 0660 system vpn`, y `ueventd.rc` no se modifica. Debe aparecer en verde en `droidspaces check` y permitir abrir `/dev/net/tun` dentro del contenedor.
- **Red con `ANDROID_PARANOID_NETWORK` desactivado**: las imágenes RC4/RC5 quitan `CONFIG_ANDROID_PARANOID_NETWORK` siguiendo la guía de Droidspaces. Eso hace que el kernel no limite los sockets por los grupos `aid_inet`/`aid_net_raw`/`aid_net_admin`. Es lo que permite que cualquier servicio dentro del contenedor tenga red, pero quita una capa extra de aislamiento en Android. Android sigue aplicando SELinux, permisos de paquetes y el firewall de `netd`. Si prefieres conservar esa opción activa, el coste es que servicios no-root de los contenedores (por ejemplo `systemd-networkd` o `systemd-resolved`) pueden quedarse sin red.
- **`USER_NS` activado**: se añadió `CONFIG_USER_NS=y` para habilitar **Allow Sandboxing** dentro de contenedores privilegiados. Los contenedores no privilegiados siguen necesitando cgroup v2 y no están disponibles.
- **Estadísticas de interfaz de qtaguid**: el parche de `xt_qtaguid` hace que `/proc/net/xt_qtaguid/iface_stat_fmt` devuelva ceros para evitar un kernel panic al crear/destruir interfaces `veth`. Los contadores por UID no cambian, pero alguna estadística de interfaz de Android podría mostrar valores a cero.
- **Módulo Wi-Fi stock**: el árbol de KenKernel incluye la compatibilidad de CRC para el módulo `wlan`/`pronto_wlan` de Motorola, y esa compatibilidad se compila tanto en `stock-ttl` como en `KenKernel`; los cambios de configuración de la RC4/RC5 no impiden cargarlo.
- **Estado de pruebas**: la RC3 se flasheó y probó en un Moto E5 Play Go físico (30/12/2026): el kernel arranca y Droidspaces v7.6.0 funciona con contenedores en modo Privilegiado y red NAT; esa prueba destapó el panic al detener el contenedor y la falta de `/dev/net/tun`. La RC4 se probó en hardware: el usuario confirmó que ya puede detener contenedores sin reinicio, pero `droidspaces check` dio 30/36 con TUN/TAP en rojo por el `mknod` inválido. La RC5 corrige TUN/TAP con el symlink de AOSP y está verificada en CI, pendiente de confirmación en el teléfono físico. Si algo falla con una distro concreta, guarda el log del contenedor y la salida de `droidspaces check` para diagnosticarlo.

## 5. Solución rápida de problemas

| Síntoma | Causa probable | Qué hacer |
| --- | --- | --- |
| `droidspaces check` marca en rojo PID/UTS/IPC namespace | Se flasheó una imagen antigua (RC2 o inferior) o falló el arranque | Verifica `uname -r` y que la imagen sea de `v1.0.0-ttl-rc5` |
| La RC3 reiniciaba el teléfono al **detener** un contenedor (`Busy inodes`/`shmem_free_inode`) | Faltaba `CONFIG_DEVPTS_MULTIPLE_INSTANCES=y` en la RC3 | Flashea la RC4 o RC5 y comprueba `zcat /proc/config.gz | grep DEVPTS_MULTIPLE_INSTANCES` |
| `droidspaces check` marca TUN/TAP en rojo | Imagen RC4 (usaba `mknod` inválido) o anterior sin `/dev/net/tun` | Flashea la RC5 y comprueba `ls -l /dev/net/tun /dev/tun` con root; debe ser un symlink a `../tun` |
| La app no pasa **Check Root Access** | Magisk no concedió root o falta la app de Magisk | Abre Magisk v30.7, concede root a Droidspaces y reintenta |
| El contenedor no arranca y el log habla de cgroup | Distro con systemd 258+ o ajustes de cgroup | Usa Alpine/OpenRC o Debian/Ubuntu con systemd ≤ 257; deja **Force Cgroup V1** como esté por defecto |
| No hay red dentro del contenedor | DNS del contenedor, modo de red o rootfs antiguo | Prueba `ping 1.1.1.1`; revisa `/etc/resolv.conf`; reinstala el contenedor desde el repositorio oficial de la app |
| El teléfono no arranca tras flashear | Regresión del kernel o de la imagen | Restaura `boot-stock-original.img` por fastboot o recovery |
| Wi-Fi no conecta | Módulo Wi-Fi no cargado | Revisa `dmesg | grep -i pronto`; si es necesario vuelve a la RC2 o restaura el stock y reporta el log |

## 6. Restaurar

- Fastboot: `fastboot flash boot boot-stock-original.img && fastboot reboot`.
- Recovery: instala `boot-stock-original.img` en la partición `boot`.
- Las releases `v1.0.0-ttl-rc1`, `v1.0.0-ttl-rc2`, `v1.0.0-ttl-rc3` y `v1.0.0-ttl-rc4` siguen disponibles sin cambios; la RC5 es la versión recomendada.
