#!/usr/bin/env python3
"""Fusiona un fragmento de opciones Kconfig en una defconfig de Linux.

Uso: apply_kconfig_fragment.py <defconfig> <fragmento>

Las claves presentes en la defconfig se reemplazan en su sitio (eliminando
duplicados) y las que faltan se anaden al final. El resultado se pasa luego
por Kconfig en la compilacion, que resuelve dependencias y valores por defecto.
"""
import pathlib
import re
import sys

SET_RE = re.compile(r'^(CONFIG_[A-Za-z0-9_]+)=(.*)$')
UNSET_RE = re.compile(r'^# (CONFIG_[A-Za-z0-9_]+) is not set$')


def parse_fragment(text):
    items = {}
    order = []
    for raw in text.splitlines():
        line = raw.strip()
        if SET_RE.match(line):
            key = line.split('=', 1)[0]
            value = line
        elif UNSET_RE.match(line):
            key = UNSET_RE.match(line).group(1)
            value = '# %s is not set' % key
        else:
            continue
        if key not in items:
            order.append(key)
        items[key] = value
    return [(key, items[key]) for key in order]


def main():
    if len(sys.argv) != 3:
        sys.exit('Uso: %s <defconfig> <fragmento>' % sys.argv[0])
    defconfig = pathlib.Path(sys.argv[1])
    fragment = pathlib.Path(sys.argv[2])
    if not defconfig.is_file():
        sys.exit('No existe la defconfig: %s' % defconfig)
    if not fragment.is_file():
        sys.exit('No existe el fragmento: %s' % fragment)

    lines = defconfig.read_text(encoding='utf-8').splitlines()
    items = parse_fragment(fragment.read_text(encoding='utf-8'))
    if not items:
        sys.exit('El fragmento no contiene opciones Kconfig validas')

    for key, value in items:
        matches = [
            i for i, line in enumerate(lines)
            if line.strip().startswith(key + '=') or line.strip() == '# %s is not set' % key
        ]
        if matches:
            lines[matches[0]] = value
            for i in reversed(matches[1:]):
                del lines[i]
        else:
            lines.append(value)

    defconfig.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print('[merge] %d opciones fusionadas en %s' % (len(items), defconfig))
    for _, value in items:
        print('  ' + value)


if __name__ == '__main__':
    main()
