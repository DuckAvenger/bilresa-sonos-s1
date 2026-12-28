# Windows WSL2 Development Environment Setup

## Overview

This project was developed on a Windows PC using Windows Subsystem for Linux 2 (WSL2) with Ubuntu.

WSL2 provides a Linux development environment without requiring a separate Linux computer.

The development environment is used to:

- Download and manage source code.
- Build the Matter SDK.
- Cross-compile applications for Raspberry Pi ARMv6.
- Apply project-specific patches.
- Transfer compiled binaries to Raspberry Pi.

The Windows computer performs the compilation. The Raspberry Pi runs the resulting application.

## 1. System requirements

- Windows 11 or a supported Windows 10 version.
- Administrator access.
- Hardware virtualization enabled.
- At least 8 GB RAM recommended.
- At least 30 GB free disk space recommended.
- Internet connection.

The RAM and disk figures are recommendations for working with the Matter SDK, not WSL2 minimum requirements.

## 2. Install WSL2

Open **PowerShell as Administrator**.

Execute:

```powershell
wsl --install -d Ubuntu
```

Restart Windows if requested.

The installation enables the required Windows features and installs Ubuntu.

Official documentation: [Microsoft WSL installation guide](https://learn.microsoft.com/en-us/windows/wsl/install).

## 3. Configure Ubuntu

Launch Ubuntu from the Windows Start menu.

During the first launch, Ubuntu asks you to create:

- A Linux username.
- A Linux password.

These credentials are independent of your Windows account.

## 4. Verify WSL2

Open PowerShell:

```powershell
wsl --list --verbose
```

Expected example:

```text
NAME      STATE      VERSION
Ubuntu    Running    2
```

If Ubuntu is using WSL1, convert it:

```powershell
wsl --set-version Ubuntu 2
```

Set WSL2 as the default for future distributions:

```powershell
wsl --set-default-version 2
```

## 5. Update Ubuntu

Open the Ubuntu terminal.

Execute:

```bash
sudo apt update
sudo apt upgrade -y
```

## 6. Install development tools

Install the basic development packages:

```bash
sudo apt install -y \
  git \
  build-essential \
  cmake \
  ninja-build \
  python3 \
  python3-venv \
  python3-pip \
  pkg-config \
  curl \
  wget \
  unzip \
  zip \
  rsync \
  file \
  binutils
```

For the ARMv6 Matter build, Clang 21 was used successfully.

Its installation and the additional Matter build dependencies are covered by the project-specific build instructions.

## 7. Create a development directory

Keep development files inside the Linux filesystem.

```bash
mkdir -p ~/projects
cd ~/projects
```

This provides better Linux build performance than compiling directly from `/mnt/c/`.

Microsoft also recommends storing Linux development projects inside the WSL filesystem.

## 8. Clone the project

```bash
git clone https://github.com/DuckAvenger/bilresa-sonos-s1.git
```

Enter the repository:

```bash
cd bilresa-sonos-s1
```

The repository contents determine whether the Python installation procedure or the separate Matter/ARMv6 build procedure should be followed.

## 9. Access Linux files from Windows

From Ubuntu:

```bash
explorer.exe .
```

This opens the current Linux directory in Windows File Explorer.

Files can also be accessed through:

```text
\\wsl$\Ubuntu\
```

Avoid moving an active Matter build directory into the Windows filesystem.

## 10. Verify the development environment

Execute:

```bash
uname -a
```

```bash
git --version
```

```bash
cmake --version
```

```bash
ninja --version
```

```bash
python3 --version
```

The environment is now ready for the project-specific build dependencies.

## 11. Raspberry Pi ARMv6 considerations

The target device used during development was a Raspberry Pi 1 Model B Rev 2.

Its processor requires ARMv6-compatible binaries.

The working Matter build used:

- Matter SDK commit `5f09245a407676355d40b956fbe2a728a9904782`
- Clang 21
- Raspberry Pi ARM sysroot
- ARM hard-float ABI
- VFPv2
- Project-specific Matter patches

These components are configured separately after WSL2 installation.

**Important:** Installing WSL2 and the basic development packages does not, by itself, provide a complete ARMv6 cross-compilation environment.

## References

- [Microsoft: Install WSL](https://learn.microsoft.com/en-us/windows/wsl/install)
- [Microsoft: Basic WSL commands](https://learn.microsoft.com/en-us/windows/wsl/basic-commands)
- [Microsoft: Working across file systems](https://learn.microsoft.com/en-us/windows/wsl/filesystems)
