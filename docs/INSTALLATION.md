# Installation and validation

This guide documents the author's known-working architecture and a cautious setup procedure. **It is not yet a verified one-command installer.** Paths and service examples must be adapted to the target Raspberry Pi.

## 1. Prerequisites

### Devices

- IKEA DIRIGERA hub and BILRESA remote, configured in the IKEA Home smart app.
- Sonos S1 speaker on the same reachable local network as the Raspberry Pi.
- Raspberry Pi 1 Model B Rev 2 with ARMv6-compatible 32-bit Linux.
- A separate Linux development host (the author's host is Ubuntu under WSL2).

### Build host

- Git and initialized Matter SDK submodules.
- Python 3.12 for the author's known-working Matter/Pigweed bootstrap.
- GN and Ninja from an activated Matter/Pigweed environment.
- Ubuntu Clang 21 and LLD.
- ARM hard-float sysroot with GCC 14 libstdc++ headers and target libraries (including OpenSSL 3 and GLib/GIO).

**Important:** A sysroot must match the target's ABI and provide appropriate libraries. Do not mix x86-64 headers into the ARM sysroot.

## 2. Prepare a clean Matter SDK checkout

On the Linux build host, clone the [Matter SDK](https://github.com/project-chip/connectedhomeip) into a **separate directory**, check out the pinned commit and initialize its submodules:

```bash
git clone https://github.com/project-chip/connectedhomeip.git
cd connectedhomeip
git checkout --detach 5f09245a407676355d40b956fbe2a728a9904782
git submodule update --init --recursive
```

Check that `git status --short` is empty and `git submodule status --recursive` has no entries prefixed by `-`, `+` or `U`. In the author's WSL worktree, some submodules initially had missing working-tree files and required repair; this is not an expected normal installation step.

## 3. Prepare Pigweed and the compiler

Follow the SDK's bootstrap instructions for this pinned revision. On the author's host, bootstrap required Python 3.12 and a Pigweed environment. After bootstrap, activate the environment from the SDK checkout:

```bash
cd connectedhomeip
source scripts/activate.sh
```

Confirm the generated file exists:

```bash
test -f build_overrides/pigweed_environment.gni && echo 'Pigweed GN config OK'
```

The build script also expects `_PW_ACTUAL_ENVIRONMENT_ROOT` to identify a Pigweed environment containing `build_overrides/pigweed_environment.gni`. If either file is absent, finish the SDK bootstrap before building. **Do not copy a machine-specific generated configuration from another checkout as a substitute for setup.**

Prioritize Clang 21 and verify the active tools:

```bash
export PATH="/usr/lib/llvm-21/bin:$PATH"
clang++ --version
command -v gn
command -v ninja
```

## 4. Build the patched Lighting App

From the `bilresa-sonos-s1` repository, point the script at the **separate** SDK checkout and an existing ARM sysroot. Set these to the actual directories on your build host:

```bash
export MATTER_SDK="$HOME/connectedhomeip"
export RPI_SYSROOT="$HOME/rpi-sysroot"
./scripts/build.sh
```

The script:

1. Checks the pinned SDK commit, required headers, tools and Pigweed setup.
2. Applies `matter/patches/armv6.patch` and `matter/patches/bilresa-sonos.patch`, or recognizes both already applied.
3. Copies `matter/build/args.gn.example` into the SDK build directory.
4. Runs GN with `--root=examples/lighting-app/linux`.
5. Runs Ninja for `chip-lighting-app`.
6. Checks ELF/ARM attributes.

The output is:

```text
$MATTER_SDK/out/linux-armv6-sonos/chip-lighting-app
```

**Warning:** The script changes the selected SDK checkout. Do not point it at a working tree with unrelated modifications. It is restartable after both patches have been applied, but it is not a general-purpose patch rollback tool.

## 5. Verify the binary and target compatibility

On the build host:

```bash
file "$MATTER_SDK/out/linux-armv6-sonos/chip-lighting-app"
readelf -h "$MATTER_SDK/out/linux-armv6-sonos/chip-lighting-app"
readelf -A "$MATTER_SDK/out/linux-armv6-sonos/chip-lighting-app"
readelf -d "$MATTER_SDK/out/linux-armv6-sonos/chip-lighting-app" | grep NEEDED
```

Expected architecture: ELF32 ARM, EABI5 hard-float, ARMv6, VFPv2. On the target Pi, check that all dynamic dependencies and required symbol versions are available. The author's tested binary required up to `GLIBC_2.38`; this is not a guarantee for all builds.

## 6. Prepare the Sonos bridge on the Pi

Inspect `bridge/sonos_bridge.py` before installation. Identify its configuration for the Sonos speaker, Unix socket, logging and dry-run behavior. **The repository has not yet been audited for a portable configuration interface**, so do not assume specific environment-variable names or command-line flags.

Install Python 3 and the SoCo package using a virtual environment appropriate to your Pi's OS. Confirm that SoCo can discover/control your intended S1 speaker on the local network before enabling any automation.

Review `systemd/bilresa-sonos-s1.service` and `systemd/bilresa-matter.service` and adjust `User`, `Group`, `WorkingDirectory`, `ExecStart`, Python paths, socket paths and dependencies to your own installation. Do not blindly copy the author's absolute paths.

## 7. Matter pairing and BILRESA assignment

1. Start the Sonos bridge and confirm it is listening on the configured local socket.
2. Start **one** patched Matter Lighting App instance with a dedicated, writable KVS directory.
3. Follow the app's commissioning output and the DIRIGERA pairing flow to add it as a virtual light.
4. Assign the desired BILRESA profile to that light in DIRIGERA.
5. Test single-click, double-click and rotation one action at a time while observing bridge logs and actual Sonos behavior.

The exact commissioning flow and BILRESA mapping may differ by firmware and hub configuration. Preserve the KVS directory after pairing; deleting it can remove the device's Matter identity/fabric state.

## 8. Safe upgrade of an existing working installation

**Do not run a second Matter instance in parallel using the production ports or KVS.** A different KVS alone does not guarantee isolation.

Before any replacement:

- Record the existing service units and binary checksum.
- Back up Matter KVS securely **outside** the public Git repository.
- Verify the new binary's architecture and runtime libraries.
- Schedule a maintenance window and prepare an explicit rollback to the original binary and service configuration.
- Stop the existing Matter service before a controlled replacement, and test connectivity and Sonos behavior before declaring success.

The rebuilt binary has not yet undergone this production replacement test. There is no reason to perform it merely to publish the source repository.

## 9. Diagnostics

On the Raspberry Pi, after service installation:

```bash
systemctl status bilresa-sonos-s1 bilresa-matter
journalctl -u bilresa-sonos-s1 -n 50 --no-pager
journalctl -u bilresa-matter -n 50 --no-pager
```

For a failed build, first check:

- SDK commit and submodule state.
- Pigweed activation and `pigweed_environment.gni`.
- Clang 21 rather than Pigweed Clang 24.
- `RPI_SYSROOT` and GCC 14 ARM-specific C++ headers.
- `system_libdir = "lib/arm-linux-gnueabihf"` for target OpenSSL pkg-config metadata.

## 10. Before publishing to GitHub

Do not include KVS/commissioning files, keys, credentials, private logs, device-specific IP addresses or personal home paths. Review the actual Python bridge, patches and systemd units manually. Choose a license and check third-party notices before publication.

## 11. Generating systemd services

The repository includes portable systemd templates:

- `systemd/bilresa-matter.service.in`
- `systemd/bilresa-sonos-s1.service.in`
- `systemd/bilresa.env.example`

Use `scripts/render_systemd.py` to generate installation-specific
service files.

Example command:

`python3 scripts/render_systemd.py --sonos-ip 192.0.2.10 --output-dir ~/bilresa-systemd-rendered`

Replace the example IP address with your Sonos S1 IP address.

The generator creates:

- `bilresa-matter.service`
- `bilresa-sonos-s1.service`
- `bilresa-sonos-s1.env`

The Matter application reads `BILRESA_SONOS_SOCKET` from
the environment.

The Python bridge receives the same socket path through
its `--socket` argument.

The generated environment file must be installed as:

`/etc/bilresa-sonos-s1.env`

Review all generated files before installation.

The generator does not install, enable or start services.

Do not overwrite an existing working Matter installation
without preparing a backup and rollback procedure.
