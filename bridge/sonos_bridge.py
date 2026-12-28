#!/usr/bin/env python3
"""Local Matter -> Sonos S1 bridge. No network listener; AF_UNIX datagrams only."""
import argparse
import logging
import os
import selectors
import signal
import socket
import stat
import time
from pathlib import Path

LOG = logging.getLogger('bilresa-sonos')
DEFAULT_SOCKET = str(Path.home() / '.local/run/bilresa-sonos.sock')

class VolumeAccumulator:
    def __init__(self, units_per_percent=8, max_change=5):
        self.units_per_percent = units_per_percent
        self.max_change = max_change
        self.remainder = 0
        self.pending = 0
        self.last_received = 0.0

    def add(self, delta, now):
        self.remainder += delta
        steps = int(self.remainder / self.units_per_percent)  # truncates toward zero
        self.remainder -= steps * self.units_per_percent
        self.pending += steps
        self.last_received = now

    def take(self):
        if not self.pending:
            return 0
        amount = max(-self.max_change, min(self.max_change, self.pending))
        self.pending -= amount
        return amount

class SonosBridge:
    def __init__(self, ip, dry_run=False):
        self.dry_run = dry_run
        self.ip = ip
        self.device = None
        if not dry_run:
            from soco import SoCo
            self.device = SoCo(ip)

    def volume(self, amount):
        if not amount:
            return
        if self.dry_run:
            LOG.info('DRY RUN volume %+d', amount)
            return
        try:
            current = int(self.device.volume)
            target = max(0, min(100, current + amount))
            if current != target:
                self.device.volume = target
            LOG.info('Volume %d -> %d', current, target)
        except Exception:
            LOG.exception('Sonos volume failed')

    def toggle(self):
        if self.dry_run:
            LOG.info('DRY RUN single click: PLAY/PAUSE toggle')
            return
        try:
            state = self.device.get_current_transport_info().get('current_transport_state', '')
            if state == 'PLAYING':
                self.device.pause()
                LOG.info('Single click: PAUSE')
            else:
                self.device.play()
                LOG.info('Single click: PLAY')
        except Exception:
            LOG.exception('Sonos play/pause toggle failed')

    def next_track(self):
        if self.dry_run:
            LOG.info('DRY RUN double click: NEXT TRACK')
            return
        try:
            self.device.next()
            LOG.info('Double click: NEXT TRACK')
        except Exception:
            LOG.exception('Sonos next track failed (queue/stream may not support skipping)')

    def playback(self, on):
        if self.dry_run:
            LOG.info('DRY RUN playback %s', 'PLAY' if on else 'PAUSE')
            return
        try:
            # ON means play; OFF means pause, not a blind toggle.
            if on:
                self.device.play()
            else:
                self.device.pause()
            LOG.info('Playback %s', 'PLAY' if on else 'PAUSE')
        except Exception:
            LOG.exception('Sonos playback failed')


def serve(args):
    path = Path(args.socket)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if path.parent.stat().st_mode & 0o077:
        raise RuntimeError(f'Unsafe directory permissions: {path.parent}; chmod 700 required')
    if path.exists() or path.is_symlink():
        if not stat.S_ISSOCK(path.lstat().st_mode):
            raise RuntimeError(f'Refusing to remove non-socket: {path}')
        # Do not unlink a live service's socket.
        probe = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
        try:
            probe.connect(str(path))
        except OSError as exc:
            if exc.errno not in (111, 2):  # ECONNREFUSED, ENOENT
                raise
            path.unlink()
        else:
            raise RuntimeError('Socket is already in use')
        finally:
            probe.close()
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
    sock.bind(str(path))
    os.chmod(path, 0o600)
    sock.setblocking(False)
    sel = selectors.DefaultSelector()
    sel.register(sock, selectors.EVENT_READ)
    bridge = SonosBridge(args.sonos_ip, args.dry_run)
    accumulator = VolumeAccumulator(args.units_per_percent, args.max_change)
    running = True
    pending_click_at = None
    def stop(_signum, _frame):
        nonlocal running
        running = False
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    LOG.info('Listening at %s; Sonos=%s; dry-run=%s', path, args.sonos_ip, args.dry_run)
    try:
        while running:
            now = time.monotonic()
            timeout = 0.1
            if accumulator.pending:
                timeout = max(0.0, min(timeout, args.debounce - (now - accumulator.last_received)))
            if pending_click_at is not None:
                timeout = max(0.0, min(timeout, args.double_click_window - (now - pending_click_at)))
            for key, _ in sel.select(timeout):
                while True:
                    try:
                        data = key.fileobj.recv(128)
                    except BlockingIOError:
                        break
                    try:
                        text = data.decode('ascii').strip()
                        verb, raw = text.split(' ', 1)
                        if verb == 'NEXT' and raw == '1':
                            bridge.next_track()
                        elif verb == 'LEVEL':
                            delta = int(raw)
                            if -254 <= delta <= 254 and delta != 0:
                                accumulator.add(delta, time.monotonic())
                                LOG.debug('LEVEL %+d', delta)
                        elif verb == 'ONOFF' and raw in ('0', '1'):
                            if args.double_click_next:
                                stamp = time.monotonic()
                                if pending_click_at is not None and stamp - pending_click_at <= args.double_click_window:
                                    pending_click_at = None
                                    bridge.next_track()
                                else:
                                    if pending_click_at is not None:
                                        bridge.toggle()
                                    pending_click_at = stamp
                            else:
                                bridge.playback(raw == '1')
                        else:
                            LOG.warning('Invalid message: %r', text)
                    except (UnicodeDecodeError, ValueError):
                        LOG.warning('Invalid datagram: %r', data)
            now = time.monotonic()
            if accumulator.pending and now - accumulator.last_received >= args.debounce:
                bridge.volume(accumulator.take())
            if pending_click_at is not None and now - pending_click_at >= args.double_click_window:
                pending_click_at = None
                bridge.toggle()
    finally:
        sel.close()
        sock.close()
        if path.exists() and stat.S_ISSOCK(path.lstat().st_mode):
            path.unlink()


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--sonos-ip', required=True)
    p.add_argument('--socket', default=DEFAULT_SOCKET)
    p.add_argument('--dry-run', action='store_true')
    p.add_argument('--double-click-next', action='store_true', help='Treat two ONOFF transitions as double-click to skip')
    p.add_argument('--double-click-window', type=float, default=0.45)
    p.add_argument('--debounce', type=float, default=0.2)
    p.add_argument('--units-per-percent', type=int, default=8)
    p.add_argument('--max-change', type=int, default=5)
    a = p.parse_args()
    if not (0.05 <= a.debounce <= 2 and 0.2 <= a.double_click_window <= 1.0 and 1 <= a.units_per_percent <= 254 and 1 <= a.max_change <= 20):
        p.error('Invalid debounce/volume settings')
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
    serve(a)

if __name__ == '__main__':
    main()
