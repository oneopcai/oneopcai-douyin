#!/usr/bin/env python3
import argparse
import os
from pathlib import Path
import platform
import re
import shutil
import stat
import subprocess
import sys


AUTH_DIR = "DOUYIN_OPEN_CLI_AUTH_DIR"
WINDOWS_ACL = r"""
$ErrorActionPreference = 'Stop'
$accountId = [Security.Principal.WindowsIdentity]::GetCurrent().User
foreach ($path in @($env:DOUYIN_WRAPPER_ROOT, $env:DOUYIN_WRAPPER_PROFILE)) {
    $directory = New-Item -ItemType Directory -Path $path -Force
    if (($directory.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
        throw "Authentication directory cannot be a junction or symbolic link: $path"
    }
    $acl = [Security.AccessControl.DirectorySecurity]::new()
    $acl.SetAccessRuleProtection($true, $false)
    $acl.AddAccessRule([Security.AccessControl.FileSystemAccessRule]::new(
        $accountId, 'FullControl', 'ContainerInherit,ObjectInherit', 'None', 'Allow'
    ))
    $directory.SetAccessControl($acl)
}
"""


def platform_paths(system):
    home = Path.home()
    if system == "Windows":
        app_data = Path(os.environ.get("LOCALAPPDATA") or home / "AppData" / "Local")
        return app_data / "DouyinOpenCliProfiles", app_data / "douyin-open-cli" / "bin" / "douyin-open-cli.exe"

    executable = home / ".local" / "bin" / "douyin-open-cli"
    if system == "Darwin":
        return home / "Library" / "Application Support" / "DouyinOpenCliProfiles", executable
    if system == "Linux":
        data_home = Path(os.environ.get("XDG_DATA_HOME", ""))
        if not data_home.is_absolute():
            data_home = home / ".local" / "share"
        return data_home / "douyin-open-cli" / "profiles", executable
    raise ValueError(f"Unsupported operating system: {system}")


def private_posix_directory(directory):
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    handle = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        info = os.fstat(handle)
        if info.st_uid != os.getuid():
            raise PermissionError(f"Authentication directory belongs to another user: {directory}")
        if stat.S_IMODE(info.st_mode) != 0o700:
            os.fchmod(handle, 0o700)
    finally:
        os.close(handle)


def create_profile(root, alias, system):
    profile = root / alias
    if system == "Windows":
        windows = Path(os.environ.get("SystemRoot", r"C:\Windows"))
        powershell = windows / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
        acl_env = dict(os.environ, DOUYIN_WRAPPER_ROOT=str(root), DOUYIN_WRAPPER_PROFILE=str(profile))
        subprocess.run(
            [str(powershell), "-NoProfile", "-NonInteractive", "-Command", WINDOWS_ACL],
            env=acl_env,
            check=True,
        )
    else:
        private_posix_directory(root)
        private_posix_directory(profile)
    return profile


def main():
    parser = argparse.ArgumentParser(description="Run the official Douyin CLI for an account alias.")
    parser.add_argument("account", help="default or an account-specific alias")
    parser.add_argument("cli_args", nargs=argparse.REMAINDER, help="arguments for douyin-open-cli")
    args = parser.parse_args()
    if not args.cli_args:
        parser.error("specify a Douyin CLI command")
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,31}", args.account) or re.fullmatch(
        r"con|prn|aux|nul|com[0-9]|lpt[0-9]", args.account
    ):
        parser.error("use a lowercase alias of 1 to 32 letters, digits or hyphens; Windows device names are reserved")

    system = platform.system()
    try:
        root, installed_cli = platform_paths(system)
        cli = str(installed_cli) if installed_cli.is_file() and os.access(installed_cli, os.X_OK) else shutil.which(installed_cli.name)
        if not cli:
            raise FileNotFoundError("Install the official douyin-open-cli or add its executable to PATH.")
        if not root.is_absolute():
            raise ValueError("The profile root must be an absolute path.")

        env = os.environ.copy()
        env.pop(AUTH_DIR, None)
        if args.account != "default":
            env[AUTH_DIR] = str(create_profile(root, args.account, system))
        status = subprocess.run([cli, *args.cli_args], env=env).returncode
        return status if status >= 0 else 128 - status
    except subprocess.CalledProcessError:
        print("Could not secure the Windows authentication directory.", file=sys.stderr)
        return 1
    except (OSError, ValueError) as error:
        print(f"douyin-account: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
