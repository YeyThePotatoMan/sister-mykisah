#!/bin/bash
set -e
cd "$(dirname "$0")/samples"
SAMPLES=(basic_arith control_flow functions_calls arrays_strings structs_basic zeta)
REQ_FLAGS="-O1 -fno-inline -fno-omit-frame-pointer -no-pie"

mkdir -p bin
g++ -c _stub_main.cpp -o bin/_stub_main.o $REQ_FLAGS

build_one() {
    local s="$1"; local flags="$2"; local outdir="$3"
    mkdir -p "$outdir"
    local need_main
    need_main=$(grep -c "int main" "$s.cpp" || true)
    if [ "$need_main" -gt 0 ]; then
        g++ "$s.cpp" -o "$outdir/$s" $flags
    else
        g++ -c "$s.cpp" -o "$outdir/$s.o" $flags
        g++ "$outdir/$s.o" bin/_stub_main.o -o "$outdir/$s" $flags
    fi
}

for s in "${SAMPLES[@]}"; do
    build_one "$s" "$REQ_FLAGS" bin
done

# bonus variants
for opt in O2 O3; do
    d="bin_$opt"
    flags="-$opt -fno-inline -fno-omit-frame-pointer -no-pie"
    for s in "${SAMPLES[@]}"; do
        build_one "$s" "$flags" "$d"
    done
done

# PIE variant
for s in "${SAMPLES[@]}"; do
    build_one "$s" "-O1 -fno-inline -fno-omit-frame-pointer -pie" bin_pie
done

echo "build complete"
