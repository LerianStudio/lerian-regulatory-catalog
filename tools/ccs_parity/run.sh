#!/usr/bin/env bash
# Copyright (c) 2026 Lerian Studio Ltd.
# Use of this source code is governed by the Elastic License 2.0
# that can be found in the LICENSE file.
# Runs the byte proof of the CCS family (see README.md).
#
#   REPORTER_CHECKOUT=~/reporter BRCCS_CHECKOUT=~/br-ccs tools/ccs_parity/run.sh        # the proof
#   REPORTER_CHECKOUT=~/reporter tools/ccs_parity/run.sh test                           # vet and unit tests of the tool
#
# The module has no replace directive: the checkouts are joined to it by a go.work
# written under the work directory (CCS_PARITY_WORK, outside the repository).
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
mode="${1:-run}"
[ "$#" -gt 0 ] && shift

reporter="${REPORTER_CHECKOUT:-}"
reporter="${reporter/#\~/$HOME}"
if [ ! -f "$reporter/pkg/reporter/pongo/renderer.go" ]; then
  echo "REPORTER_CHECKOUT must point at a checkout of the Reporter" >&2
  exit 2
fi

work="${CCS_PARITY_WORK:-$HOME/.cache/ccs-parity}"
mkdir -p "$work/ws"
goversion="$(awk '/^go /{print $2; exit}' "$reporter/go.mod")"
printf 'go %s\n\nuse (\n\t%s\n\t%s\n)\n' "$goversion" "$here" "$reporter" > "$work/ws/go.work"
export GOWORK="$work/ws/go.work"

cd "$here"
case "$mode" in
  test)
    go vet ./...
    go test -count=1 ./...
    ;;
  run)
    brccs="${BRCCS_CHECKOUT:-}"
    brccs="${brccs/#\~/$HOME}"
    if [ ! -f "$brccs/reporter-templates/ccs0002.tpl" ]; then
      echo "BRCCS_CHECKOUT must point at a checkout of br-ccs (it is only read)" >&2
      exit 2
    fi
    # The side of today runs under TZ=UTC, as the Reporter's worker does when its pod sets no TZ.
    TZ=UTC BRCCS_CHECKOUT="$brccs" go run . -work "$work" "$@"
    ;;
  *)
    echo "usage: run.sh [run|test] [flags]" >&2
    exit 2
    ;;
esac
