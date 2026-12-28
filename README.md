# BILRESA to Sonos S1 via IKEA DIRIGERA and Matter

Control a **Sonos S1** speaker using an **IKEA BILRESA** remote and **DIRIGERA** hub, with a **Raspberry Pi 1 Model B Rev 2** acting as a local bridge.

> **Project status:** Working on the author's Raspberry Pi, with the Matter service and Python/SoCo bridge running. A patched Matter Lighting App has been rebuilt from a clean SDK checkout for ARMv6 hard-float. The rebuilt executable has not been independently tested as a replacement for the deployed application. Installation on other systems is not yet validated end-to-end.

## How it works

```text
IKEA BILRESA remote
        |
        v
IKEA DIRIGERA hub
        |  Matter control of a virtual light
        v
Raspberry Pi 1 (ARMv6)
  +-----------------------------+
  | Patched Matter Lighting App |
  |           |                 |
  |     local Unix socket       |
  |           v                 |
  | Python bridge using SoCo    |
  +-----------------------------+
        |
        | Local network / Sonos control
        v
      Sonos S1
```

The Matter device appears to DIRIGERA as a light. The patched lighting app translates selected light-control commands into local bridge events, and the Python bridge controls Sonos S1 using [SoCo](https://github.com/SoCo/SoCo). This is a workaround, **not** native Sonos S1 integration in DIRIGERA.

## Tested behavior

On the author's installation, the bridge logs have shown:

- Single-click mapped to **play/pause**.
- Double-click mapped to **next track**.
- Rotary input mapped to **volume adjustment**.

Exact behavior depends on the BILRESA profile, DIRIGERA mapping and the included Matter/Python code. Test the mappings on your own setup. The observed logs do not by themselves prove every physical audio action occurred.

## Hardware and software

- IKEA BILRESA remote and DIRIGERA hub.
- Sonos S1 speaker reachable on the same local network.
- Raspberry Pi 1 Model B Rev 2 (ARMv6 hard-float), running a compatible 32-bit Linux distribution.
- Python 3 and SoCo for the Sonos bridge.
- Matter SDK at commit `5f09245a407676355d40b956fbe2a728a9904782`.
- A Linux build host with a suitable ARM hard-float sysroot, Clang 21, GN, Ninja and a bootstrapped Matter/Pigweed environment.

The author's Raspberry Pi uses Raspbian GNU/Linux 13 (trixie), glibc 2.41 and OpenSSL 3.5.10. Other runtime versions may require adjustments.

## Windows Development Environment (WSL2)

This project was developed on Windows using Ubuntu under
Windows Subsystem for Linux 2 (WSL2).

WSL2 provides the Linux environment required to build
the Matter application for Raspberry Pi ARMv6.

### Setup guide

[Windows WSL2 Setup Guide](docs/WINDOWS_WSL2_SETUP.md)

The guide explains how to:

- Install WSL2 and Ubuntu on Windows.
- Install the required development tools.
- Configure Git and clone the repository.
- Prepare the environment for ARMv6 cross-compilation.
- Verify the development environment.

**Note:** Building the Matter application additionally
requires Clang 21, a Raspberry Pi sysroot, and the
project-specific Matter patches.


## Repository layout

```text
bridge/sonos_bridge.py                 Production bridge exported from the Pi
matter/patches/armv6.patch            ARMv6 compiler patch
matter/patches/bilresa-sonos.patch    Sonos-specific Matter changes
matter/build/args.gn.example          GN settings, uses RPI_SYSROOT
scripts/build.sh                      Build and verification script
systemd/                              Example service definitions
docs/INSTALLATION.md                  Setup and validation guide
```

## Quick start

1. Read [Installation](docs/INSTALLATION.md) and review the Python bridge and service files before running them.
2. Prepare a **separate clean Matter SDK checkout** at the pinned commit, initialize submodules, and activate/bootstrap Pigweed.
3. Set `MATTER_SDK` and `RPI_SYSROOT`, prioritize Ubuntu Clang 21, and run `scripts/build.sh`.
4. Verify ARMv6 / VFPv2 / hard-float and the target system's dynamic libraries.
5. Configure the bridge and services for your own Sonos speaker and directories. Pair the virtual Matter light in DIRIGERA and assign BILRESA controls.

**Do not replace a working Matter executable or reuse another device's Matter KVS/commissioning state.** See the installation guide for a staged rollout.

## Build verification

The author's automated script completed a build and produced an ELF32 ARM EABI5 hard-float executable with `Tag_CPU_arch: v6` and `Tag_FP_arch: VFPv2`. Its executable `.text` section matched the deployed production binary in a separate comparison, but other binary sections differed. Functional equivalence of the rebuilt binary is **not established**.

## Security and privacy

- Never publish `chip_kvs`, Matter fabrics, commissioning credentials, private keys, tokens or `.env` files.
- Review `bridge/sonos_bridge.py`, `systemd/` and `args.gn.example` for machine-specific IP addresses, usernames and paths before publication.
- Keep Matter/SoCo control on a trusted local network. Do not expose the local bridge socket or Matter service to the public internet.
- A simple secret-keyword grep is not a complete security review.

## Limitations

- This implementation is tied to a specific Matter SDK commit and ARMv6 toolchain setup.
- `scripts/build.sh` expects an already activated and prepared Pigweed environment; it does not install toolchains or bootstrap the SDK itself.
- The script modifies the **specified SDK checkout** by applying the patches. Use a disposable worktree or checkout.
- Hardware installation and physical button behavior have not been independently verified on a second system.

## License and attribution

This project is licensed under the Apache License, Version 2.0.
See [LICENSE](LICENSE).

Third-party components retain their respective licenses.
This project is unofficial and is not affiliated with IKEA or Sonos.
