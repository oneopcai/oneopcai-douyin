# Source from Bash or Zsh.
if [ -n "${BASH_VERSION:-}" ]; then
    _douyin_shell_source="${BASH_SOURCE[0]}"
elif [ -n "${ZSH_VERSION:-}" ]; then
    _douyin_shell_source="${(%):-%x}"
else
    printf '%s\n' 'Load this extension from Bash or Zsh.' >&2
    return 1
fi

_douyin_shell_dir="$(CDPATH= cd -- "$(dirname -- "$_douyin_shell_source")" && pwd -P)" || return 1
unset _douyin_shell_source

function douyin-open-cli {
    command python3 "$_douyin_shell_dir/douyin-account.py" --shell "$@"
}
