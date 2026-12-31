#!/usr/bin/env python3
"""Comprueba que la config resultante del kernel tenga lo que necesita Droidspaces.

Uso: check_kernel_config.py <config-extraida> <fragmento-droidspaces>

Verifica:
  1. Cada opcion del fragmento tiene el valor esperado (y / n / m / texto).
  2. Las opciones base de Droidspaces que ya venian activas en la config stock
     siguen activas, incluida DEVPTS_MULTIPLE_INSTANCES (fix del panic RC4).
  3. Las opciones que necesita el TTL fix y qtaguid siguen activas.
"""
import pathlib
import re
import sys

SET_RE = re.compile(r'^(CONFIG_[A-Za-z0-9_]+)=(.*)$')
UNSET_RE = re.compile(r'^# (CONFIG_[A-Za-z0-9_]+) is not set$')

BASE_REQUIRED = {
    'CONFIG_SYSCTL': 'y',
    'CONFIG_NAMESPACES': 'y',
    'CONFIG_NET_NS': 'y',
    'CONFIG_SECCOMP': 'y',
    'CONFIG_SECCOMP_FILTER': 'y',
    'CONFIG_CGROUPS': 'y',
    'CONFIG_CGROUP_SCHED': 'y',
    'CONFIG_FAIR_GROUP_SCHED': 'y',
    'CONFIG_CGROUP_FREEZER': 'y',
    'CONFIG_MEMCG': 'y',
    'CONFIG_MEMCG_SWAP': 'y',
    'CONFIG_MEMCG_SWAP_ENABLED': 'y',
    'CONFIG_CGROUP_CPUACCT': 'y',
    'CONFIG_TMPFS_POSIX_ACL': 'y',
    'CONFIG_TMPFS_XATTR': 'y',
    'CONFIG_DEVPTS_MULTIPLE_INSTANCES': 'y',
    'CONFIG_FW_LOADER': 'y',
    'CONFIG_FW_LOADER_USER_HELPER': 'y',
    'CONFIG_BRIDGE': 'y',
    'CONFIG_BRIDGE_NETFILTER': 'y',
    'CONFIG_NETFILTER': 'y',
    'CONFIG_NETFILTER_ADVANCED': 'y',
    'CONFIG_NF_CONNTRACK': 'y',
    'CONFIG_IP_NF_IPTABLES': 'y',
    'CONFIG_IP_NF_FILTER': 'y',
    'CONFIG_NF_NAT': 'y',
    'CONFIG_IP_NF_TARGET_MASQUERADE': 'y',
    'CONFIG_NETFILTER_XT_TARGET_TCPMSS': 'y',
    'CONFIG_IP_ADVANCED_ROUTER': 'y',
    'CONFIG_IP_MULTIPLE_TABLES': 'y',
    'CONFIG_NF_CONNTRACK_IPV4': 'y',
    'CONFIG_NF_NAT_IPV4': 'y',
    'CONFIG_IP_NF_NAT': 'y',
    'CONFIG_NETFILTER_XT_TARGET_REDIRECT': 'y',
    'CONFIG_IPV6': 'y',
    'CONFIG_IPV6_MULTIPLE_TABLES': 'y',
    'CONFIG_IP6_NF_IPTABLES': 'y',
    'CONFIG_IP6_NF_FILTER': 'y',
    'CONFIG_IP6_NF_MANGLE': 'y',
    'CONFIG_NF_CONNTRACK_IPV6': 'y',
    'CONFIG_NF_CT_NETLINK': 'y',
    'CONFIG_BLK_DEV_LOOP': 'y',
    'CONFIG_EXT4_FS': 'y',
    'CONFIG_FUSE_FS': 'y',
    'CONFIG_TUN': 'y',
    'CONFIG_SWAP': 'y',
    'CONFIG_NETFILTER_XT_MATCH_QTAGUID': 'y',
    'CONFIG_NETFILTER_XT_TARGET_HL': 'y',
}


def parse_config(text):
    values = {}
    for raw in text.splitlines():
        line = raw.strip()
        m = SET_RE.match(line)
        if m:
            values[m.group(1)] = m.group(2)
            continue
        m = UNSET_RE.match(line)
        if m:
            values[m.group(1)] = 'n'
    return values


def parse_fragment(text):
    expected = {}
    for raw in text.splitlines():
        line = raw.strip()
        m = SET_RE.match(line)
        if m:
            expected[m.group(1)] = m.group(2)
            continue
        m = UNSET_RE.match(line)
        if m:
            expected[m.group(1)] = 'n'
    return expected


def main():
    if len(sys.argv) != 3:
        sys.exit('Uso: %s <config-extraida> <fragmento-droidspaces>' % sys.argv[0])
    config_path = pathlib.Path(sys.argv[1])
    fragment_path = pathlib.Path(sys.argv[2])
    values = parse_config(config_path.read_text(encoding='utf-8'))
    expected = parse_fragment(fragment_path.read_text(encoding='utf-8'))
    expected.update(BASE_REQUIRED)

    errors = []
    for key in sorted(expected):
        want = expected[key]
        have = values.get(key, '<ausente>')
        if have != want:
            errors.append('%s: esperado %s, obtenido %s' % (key, want, have))

    if values.get('CONFIG_NETFILTER_XT_MATCH_OWNER') == 'y':
        errors.append('CONFIG_NETFILTER_XT_MATCH_OWNER=y no deberia estar activo (choca con QTAGUID)')

    if errors:
        print('[check-config] ERROR en %s:' % config_path)
        for err in errors:
            print('  - ' + err)
        sys.exit(1)

    print('[check-config] OK: %d opciones verificadas en %s' % (len(expected), config_path))


if __name__ == '__main__':
    main()
