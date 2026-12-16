#!/usr/bin/env bash
# Sourced by HIP builds that require headers missing from Fedora's compiler.
prim=$PWD/.cache/rocprim-7.0.2
if [[ ! -d $prim ]];then
  git clone --depth 1 -b rocm-7.0.2 https://github.com/ROCm/rocPRIM.git "$prim"
fi
test "$(git -C "$prim" rev-parse HEAD)" = e8156373f17b6a2071d75a9ec9e8de29e98cabca
header=$prim/rocprim/include/rocprim/rocprim_version.hpp
sed -e "s/@rocprim_VERSION_NUMBER@/400001/g;s/@rocprim_VERSION_MAJOR@/4/g;s/@rocprim_VERSION_MINOR@/0/g;s/@rocprim_VERSION_PATCH@/1/g" "$header.in" >"$header"
export CPLUS_INCLUDE_PATH="$prim/rocprim/include${CPLUS_INCLUDE_PATH:+:$CPLUS_INCLUDE_PATH}"
