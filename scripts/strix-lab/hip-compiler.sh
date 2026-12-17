#!/usr/bin/env bash
# Clang 20 crashes compiling Inkling2 and emits missing GDN symbols.
set -eu
case " $* " in
 *inkling2_mini_serve_hip.hip*|*hip_gdn_launcher.hip*) shift ;;
 *) exec "$@" ;;
esac
exec "${LAB_CLANG:-$HOME/rocm/rocm/llvm/bin/clang++}" --rocm-path=/usr --rocm-device-lib-path="$HOME/rocm/rocm/amdgcn/bitcode" "$@"
