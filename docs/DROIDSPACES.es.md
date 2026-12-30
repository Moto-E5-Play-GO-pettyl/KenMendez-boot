# Droidspaces en el Moto E5 Play Go (`pettyl`) con el kernel de la RC3

Guía práctica para usar [Droidspaces](https://github.com/ravindu644/Droidspaces-OSS) v7.6.0 con las imágenes de la RC3 (`v1.0.0-ttl-rc3`), que ya incluyen el TTL fix y las opciones de kernel que necesita Droidspaces sobre Linux 3.18.71.

## 1. Qué esperar en este teléfono

| Apartado | Estado en `pettyl` con la RC3 |
| --- | --- |
| Requisitos obligatorios de `droidspaces check` (root, kernel ≥ 3.10, namespaces PID/MNT/UTS/IPC, `pivot_root`, procfs, sysfs, seccomp) | ✅ Pasan todos (confirmado en dispositivo real) |
| Contenedores privilegiados (root real en el contenedor) | ✅ Sí, confirmado en dispositivo real |
| Red NAT, none y host | ✅ Sí, confirmado en dispositivo real (se añadieron `VETH`, `NET_NS` ya estaba, bridge/NAT, IPv6 NAT y `MACVLAN`) |
| Modo gateway con bridge | Soportado (`BRIDGE` y `BRIDGE_NETFILTER` activos) |
| Modo macvlan | Sí (`MACVLAN=y`) |
| Memoria, swap, CPU y pinning a núcleos | Sí (`MEMCG`, `MEMCG_SWAP_ENABLED`, `CFS_BANDWIDTH`, `CPUSETS`, `CGROUP_CPUACCT`) |
| Límite de procesos (`--pids-limit`) | **No**: `CONFIG_CGROUP_PIDS` no existe en 3.18 |
| OverlayFS / modo volatile | Sí (`OVERLAY_FS=y`) |
| Acceso a hardware (devtmpfs) | Sí (`DEVTMPFS=y`) |
| Allow Sandboxing (Docker rootless, Flatpak, bwrap, etc.) | Sí (`USER_NS=y`) |
| Cgroup v2, cgroup namespace, nueva API de montaje | **No** en 3.18: son opcionales y aparecen en amarillo en `check` |
| Contenedores no privilegiados (unprivileged) | **No**: Droidspaces exige cgroup v2 en el host |
| `systemd` 258 o posterior | **No** arranca en cgroup v1; usa `systemd` ≤ 257 o una distro con OpenRC |
| Almacenamiento en imagen sparse (`rootfs.img` ext4 con loop) | Sí (`BLK_DEV_LOOP`, `EXT4_FS`) |
| FUSE y TUN dentro del contenedor | Sí (`FUSE_FS`, `TUN`) |

En `droidspaces check` verás en amarillo, y es normal:

- **Cgroup v2 support**
- **Cgroup namespace**
- **New mount API**
- **Process limit support**

Son funciones opcionales; no impiden arrancar contenedores. Todo lo demás de `[MUST HAVE]` y `[RECOMMENDED]`/`[OPTIONAL]` debería salir en verde.

## 2. Instalar y preparar Droidspaces

1. Flashea una imagen de la RC3 con Magisk integrado (recomendada: `boot-stock-ttl-magisk30.7.img`) y arranca el teléfono.
2. Comprueba en el teléfono que el kernel es el correcto:
   ```sh
   adb shell uname -r
   # 3.18.71-stock-ttl  o  3.18.71-KenKernel
   ```
3. Descarga e instala la app oficial **Droidspaces v7.6.0**:
   - Release: `https://github.com/ravindu644/Droidspaces-OSS/releases/tag/v7.6.0`
   - APK: `Droidspaces-universal-v7.6.0.apk` (7,58 MB, `minSdk 26`, incluye backend `armhf` y BusyBox).
4. Abre la app y pulsa **Get Started → Next**.
5. Pulsa **Check Root Access** y permite root en Magisk cuando lo pida.
6. La app instala el backend en `/data/local/Droidspaces/bin` y el módulo de arranque en `/data/adb/modules/droidspaces`. Espera a que termine.
7. Debe indicar que el backend se instaló correctamente. Si se queja de que faltan namespaces o el kernel no es compatible, ejecuta `droidspaces check` y revisa que la imagen flasheada sea realmente la RC3.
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

Los logs del contenedor están en `/data/local/Droidspaces/Logs/<nombre>/log` y el del demonio en `/data/local/Droidspaces/Logs/droidspacesd.log`.

## 4. Notas importantes y limitaciones

- **Sin `--pids-limit`**: `CONFIG_CGROUP_PIDS` no existe en Linux 3.18. La app desactiva ese ajuste.
- **Solo cgroup v1**: no hay cgroup v2. Por eso `systemd` 258+ no arranca y los contenedores unprivilegiados no están disponibles. Para systemd usa versiones ≤ 257; para OpenRC, Alpine/Artix/Gentoo.
- **Red con `ANDROID_PARANOID_NETWORK` desactivado**: las imágenes RC3 quitan `CONFIG_ANDROID_PARANOID_NETWORK` siguiendo la guía de Droidspaces. Eso hace que el kernel no limite los sockets por los grupos `aid_inet`/`aid_net_raw`/`aid_net_admin`. Es lo que permite que cualquier servicio dentro del contenedor tenga red, pero quita una capa extra de aislamiento en Android. Android sigue aplicando SELinux, permisos de paquetes y el firewall de `netd`. Si prefieres conservar esa opción activa, el coste es que servicios no-root de los contenedores (por ejemplo `systemd-networkd` o `systemd-resolved`) pueden quedarse sin red.
- **`USER_NS` activado**: se añadió `CONFIG_USER_NS=y` para habilitar **Allow Sandboxing** dentro de contenedores privilegiados. Los contenedores no privilegiados siguen necesitando cgroup v2 y no están disponibles.
- **Estadísticas de interfaz de qtaguid**: el parche de `xt_qtaguid` hace que `/proc/net/xt_qtaguid/iface_stat_fmt` devuelva ceros para evitar un kernel panic al crear/destruir interfaces `veth`. Los contadores por UID no cambian, pero alguna estadística de interfaz de Android podría mostrar valores a cero.
- **Módulo Wi-Fi stock**: el árbol de KenKernel incluye la compatibilidad de CRC para el módulo `wlan`/`pronto_wlan` de Motorola, y esa compatibilidad se compila tanto en `stock-ttl` como en `KenKernel`; los cambios de configuración de la RC3 no impiden cargarlo.
- **Probado en hardware real (30/12/2026)**: la RC3 se flasheó en un Moto E5 Play Go físico; el kernel arranca y Droidspaces v7.6.0 funciona con contenedores en modo Privilegiado y red NAT. Si algo falla con una distro concreta, guarda el log del contenedor y la salida de `droidspaces check` para diagnosticarlo.

## 5. Solución rápida de problemas

| Síntoma | Causa probable | Qué hacer |
| --- | --- | --- |
| `droidspaces check` marca en rojo PID/UTS/IPC namespace | Se flasheó una imagen antigua (RC2 o inferior) o falló el arranque | Verifica `uname -r` y que la imagen sea de `v1.0.0-ttl-rc3` |
| La app no pasa **Check Root Access** | Magisk no concedió root o falta la app de Magisk | Abre Magisk v30.7, concede root a Droidspaces y reintenta |
| El contenedor no arranca y el log habla de cgroup | Distro con systemd 258+ o ajustes de cgroup | Usa Alpine/OpenRC o Debian/Ubuntu con systemd ≤ 257; deja **Force Cgroup V1** como esté por defecto |
| No hay red dentro del contenedor | DNS del contenedor, modo de red o rootfs antiguo | Prueba `ping 1.1.1.1`; revisa `/etc/resolv.conf`; reinstala el contenedor desde el repositorio oficial de la app |
| El teléfono no arranca tras flashear | Regresión del kernel o de la imagen | Restaura `boot-stock-original.img` por fastboot o recovery |
| Wi-Fi no conecta | Módulo Wi-Fi no cargado | Revisa `dmesg | grep -i pronto`; si es necesario vuelve a la RC2 o restaura el stock y reporta el log |

## 6. Restaurar

- Fastboot: `fastboot flash boot boot-stock-original.img && fastboot reboot`.
- Recovery: instala `boot-stock-original.img` en la partición `boot`.
- Las releases `v1.0.0-ttl-rc1` y `v1.0.0-ttl-rc2` siguen disponibles sin cambios.
