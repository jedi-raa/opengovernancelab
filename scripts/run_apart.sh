#!/usr/bin/env bash
# Runs a command on a stranger's code, apart from everything else on this machine (docs/design/2026-12-28-code-from-outside.md).
#
#   bash scripts/run_apart.sh FOLDER COMMAND [ARGUMENTS]
#
# FOLDER is a copy made for this, named /tmp/outside-SOMETHING, with no .git in it:
#   mkdir /tmp/outside-N && git archive COMMIT | tar -x -C /tmp/outside-N
#
# The command sees FOLDER as /srv and may write there. It has:
#   - no network, only the machine's own address, so a test may start a server of its own and nothing can be sent out
#   - a user without rights, who cannot read root's files (keys, sign-ins, the sessions' notes) or change the repository
#   - an environment with nothing in it but PATH, HOME, LANG and TMPDIR, and what OGL_APART_ENV names ("NAME NAME")
#   - a disk it can only read, outside /srv, and folders of its own for what is passing: /tmp, /var/tmp, /run, /dev/shm. They start empty and are
#     gone afterwards. The machine's own /run, with the doors to other programs, and /mnt are not there
#   - no sight of the other programs; what it started ends when it ends
# It can still read what every user of this machine may read, and what it prints is seen by the one who ran it.
# The user keeps FOLDER afterwards. It is still the stranger's: do not run anything from it outside this script.
#
# It needs Linux and root. Where the walls cannot be put up it stops and runs nothing. What the command needs is installed first, from main.
set -euo pipefail

[ $# -ge 2 ] || { sed -n '2,21p' "$0" >&2; exit 2; }
folder=$(realpath -e -- "$1"); shift
[ -d "$folder" ] || { echo "run_apart: $folder is not a folder" >&2; exit 2; }
[ ! -e "$folder/.git" ] || { echo "run_apart: $folder is a repository. Use a copy without .git: the owner of every file in it is changed." >&2; exit 2; }
[[ "$folder" =~ ^/tmp/outside-[A-Za-z0-9._-]+$ ]] || { echo "run_apart: name the copy /tmp/outside-SOMETHING. The owner of every file in it is changed." >&2; exit 2; }
[ "$(id -u)" = 0 ] || { echo "run_apart: needs root, to become a user with fewer rights" >&2; exit 2; }
chown -R -h 65534:65534 -- "$folder"

keep=()
for name in ${OGL_APART_ENV:-}; do keep+=("$name=${!name}"); done

exec unshare --net --mount --pid --ipc --fork --kill-child --mount-proc bash -euc '
  folder=$1; path=$2; shift 2
  mount -n --bind "$folder" /srv
  for own in /tmp /var/tmp /run /dev/shm; do mount -n -t tmpfs -o mode=1777,nosuid,nodev tmpfs "$own"; done
  for away in /mnt /media; do [ ! -d "$away" ] || mount -n -t tmpfs -o mode=755,ro tmpfs "$away"; done
  # Everything else is made read-only, mount by mount. One that will not be stops the script here, before the command.
  while read -r _ _ _ _ at _; do
    case "$at" in /srv|/tmp|/tmp/*|/var/tmp|/var/tmp/*|/run|/run/*|/dev/shm|/mnt|/mnt/*|/media|/media/*|/proc|/proc/*|/dev/pts) continue ;; esac
    mount -n -o remount,bind,ro "$(printf %b "$at")"
  done < <(cat /proc/self/mountinfo)
  # The machine talking to itself: the flag "up" on the device lo.
  python3 -I -c "
import fcntl, socket, struct
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
fcntl.ioctl(s, 0x8914, struct.pack(\"16sh14x\", b\"lo\", 0x41))"
  cd /srv
  exec setpriv --reuid 65534 --regid 65534 --clear-groups --no-new-privs --bounding-set=-all --inh-caps=-all \
    env -i PATH="$path" HOME=/tmp TMPDIR=/tmp LANG=C.UTF-8 PYTHONDONTWRITEBYTECODE=1 "$@"
' run_apart "$folder" "$PATH" ${keep[@]+"${keep[@]}"} "$@"
