#!/usr/bin/env python3
import argparse
import base64
import binascii
import json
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


def valid_alias(alias):
    return re.fullmatch(r"[a-z0-9][a-z0-9-]{0,31}", alias) and not re.fullmatch(
        r"con|prn|aux|nul|com[0-9]|lpt[0-9]", alias
    )


def official_cli(installed):
    if installed.is_file() and os.access(installed, os.X_OK):
        return str(installed.resolve())
    found = shutil.which(installed.name)
    if not found:
        raise FileNotFoundError("Install the official douyin-open-cli or add its executable to PATH.")
    return str(Path(found).resolve())


def wants_login(cli_args):
    """Only `auth login` writes credentials, so only it may create a new profile directory."""
    return cli_args[:2] == ["auth", "login"]


def account_environment(root, alias, system, cli_args):
    env = os.environ.copy()
    if alias is not None:
        env.pop(AUTH_DIR, None)
        if alias != "default":
            profile = root / alias
            if real_directory(profile) or wants_login(cli_args):
                profile = create_profile(root, alias, system)
            # Otherwise the directory is left uncreated: a mistyped alias on a read-only
            # command must not leave a permanent ghost directory. The official CLI treats
            # the missing path as "not logged in".
            env[AUTH_DIR] = str(profile)
    return env


def real_directory(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    return stat.S_ISDIR(info.st_mode) and not (
        getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
    )


def list_accounts(cli, root, system):
    aliases = ["default"]
    if real_directory(root):
        aliases.extend(sorted(
            entry.name for entry in root.iterdir()
            if entry.name != "default" and valid_alias(entry.name) and real_directory(entry)
        ))
    elif os.path.lexists(root):
        raise ValueError("The profile root must be a real directory.")

    rows = []
    for alias in aliases:
        result = subprocess.run(
            [cli, "auth", "status"], env=account_environment(root, alias, system, ["auth", "status"]),
            capture_output=True, encoding="utf-8", errors="replace",
        )
        status = "unavailable"
        logged_in = None
        if result.returncode == 0:
            try:
                response = json.loads(result.stdout)
                data = response.get("data") if isinstance(response, dict) else None
                if (
                    isinstance(data, dict)
                    and response.get("ok", True) is not False
                    and isinstance(data.get("logged_in"), bool)
                ):
                    logged_in = data["logged_in"]
                    status = data.get("credential_status") or ("valid" if logged_in else "missing")
                    if not isinstance(status, str) or not re.fullmatch(r"[a-z0-9_]{1,32}", status):
                        status = "unavailable"
            except json.JSONDecodeError:
                pass
        # A directory with no credentials is not an account (empty or leftover folders
        # must not show up as phantom aliases). `default` is always listed; expired or
        # unavailable accounts stay visible so problems are not hidden.
        if alias != "default" and logged_in is False and status == "missing":
            continue
        rows.append({"alias": alias, "logged_in": logged_in, "credential_status": status})
    print(json.dumps({"accounts": rows}, indent=2))
    return int(any(row["credential_status"] == "unavailable" for row in rows))


def main():
    parser = argparse.ArgumentParser(description="Run the official Douyin CLI for an account alias.")
    parser.add_argument("account", help="default or an account-specific alias")
    parser.add_argument("cli_args", nargs=argparse.REMAINDER, help="arguments for douyin-open-cli")

    argv = sys.argv[1:]
    shell_mode = argv[:1] in (["--shell"], ["--shell-argv64"])
    alias = None
    if argv[:1] == ["--shell-argv64"]:
        try:
            cli_args = json.loads(base64.b64decode(argv[1], validate=True).decode("utf-8"))
        except (IndexError, binascii.Error, UnicodeError, json.JSONDecodeError):
            parser.error("invalid shell argument payload")
        if not isinstance(cli_args, list) or any(not isinstance(arg, str) for arg in cli_args):
            parser.error("invalid shell argument payload")
    elif shell_mode:
        cli_args = argv[1:]
    else:
        args = parser.parse_args(argv)
        alias, cli_args = args.account, args.cli_args

    if shell_mode and cli_args[:1] == ["--account"]:
        if len(cli_args) < 3:
            parser.error("--account requires an alias followed by a Douyin CLI command")
        alias, cli_args = cli_args[1], cli_args[2:]
    if alias is not None and not valid_alias(alias):
        parser.error("use a lowercase alias of 1 to 32 letters, digits or hyphens; Windows device names are reserved")
    if alias is not None and not cli_args:
        parser.error("specify a Douyin CLI command")

    system = platform.system()
    try:
        root, installed_cli = platform_paths(system)
        cli = official_cli(installed_cli)
        if not root.is_absolute():
            raise ValueError("The profile root must be an absolute path.")

        if shell_mode and alias is None and cli_args == ["accounts", "list"]:
            return list_accounts(cli, root, system)
        status = subprocess.run([cli, *cli_args], env=account_environment(root, alias, system, cli_args)).returncode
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
