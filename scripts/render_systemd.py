#!/usr/bin/env python3
"""Render BILRESA systemd templates to a staging directory; never install or start services."""
import argparse
import ipaddress
import os
from pathlib import Path
import pwd
import grp
import re
import sys


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--sonos-ip', required=True, help='IP address of the Sonos S1 speaker')
    ap.add_argument('--user', default=pwd.getpwuid(os.getuid()).pw_name)
    ap.add_argument('--output-dir', required=True, type=Path, help='New staging directory outside repository')
    args = ap.parse_args()
    try:
        addr = ipaddress.ip_address(args.sonos_ip)
        if addr.version != 4 or not addr.is_private or addr.is_loopback or addr.is_link_local:
            raise ValueError('use a private IPv4 LAN address')
        account = pwd.getpwnam(args.user)
        group = grp.getgrgid(account.pw_gid).gr_name
    except (ValueError, KeyError) as exc:
        ap.error(str(exc))
    home = Path(account.pw_dir)
    if not home.is_absolute() or any(c in str(home) for c in (' ', '\n', '\r')):
        ap.error('user home directory must be absolute and contain no whitespace')
    socket_path = home / '.local/run/bilresa-sonos.sock'
    if len(os.fsencode(str(socket_path))) >= 108:
        ap.error('Unix socket path too long')
    repo = Path(__file__).resolve().parent.parent
    templates = repo / 'systemd'
    if not (templates / 'bilresa-matter.service.in').is_file():
        ap.error(f'missing templates in {templates}')
    out = args.output_dir.expanduser().resolve()
    if out == repo or repo in out.parents:
        ap.error('output directory must be outside the repository')
    if out.exists():
        ap.error(f'output directory already exists: {out}')
    replacements = {'@USER@': account.pw_name, '@GROUP@': group, '@HOME@': str(home)}
    files = {}
    for name in ('bilresa-matter.service', 'bilresa-sonos-s1.service'):
        text = (templates / (name + '.in')).read_text(encoding='utf-8')
        for key, value in replacements.items():
            text = text.replace(key, value)
        if re.search(r'@(USER|GROUP|HOME)@', text):
            ap.error(f'unresolved placeholder in {name}')
        files[name] = text
    files['bilresa-sonos-s1.env'] = (f'SONOS_IP={addr}\n'
                                    f'BILRESA_SONOS_SOCKET={socket_path}\n')
    out.mkdir(parents=True)
    for name, text in files.items():
        dest = out / name
        dest.write_text(text, encoding='utf-8')
        dest.chmod(0o600 if name.endswith('.env') else 0o644)
    print('Rendered configuration in:', out)
    print('No system services were installed, changed or started.')
    print('Review units and env file; do not commit the rendered directory.')
    print('The units reference /etc/bilresa-sonos-s1.env, which must be installed separately.')

if __name__ == '__main__':
    main()
