#!/usr/bin/env bash
set -euo pipefail

abi=$1
target=$2
cc_var=CC_${target//-/_}
cc=${!cc_var}
readelf=$(dirname "$cc")/llvm-readelf
cd dist

jq -e --arg target "$target" '
    .schema == 1 and .target == $target and
    .core.file == "libconcord.so" and .tsnet.file == "libconcord_tsnet.so"
' dist.json
jq -r '.core, .tsnet | "\(.sha256)  \(.file)"' dist.json > checksums
sha256sum -c checksums

for lib in libconcord.so libconcord_tsnet.so; do
    "$readelf" -lW "$lib" | awk '$1 == "LOAD" {print $NF}' > alignments
    test -s alignments
    while read -r alignment; do
        if (( alignment < 16384 )); then
            echo "$lib has LOAD alignment $alignment below 16 KiB" >&2
            exit 1
        fi
    done < alignments
done

# Link a consumer for this ABI without executing any of the calls.
cat > smoke.c <<'C'
#include "concord.h"
static bool deliver(void *context, const uint8_t *data, size_t len) { return false; }
extern int32_t cts_abi_version(void);
int main(void) {
    concord_start(NULL, NULL);
    concord_set_platform_host(NULL);
    uint64_t session = concord_open_callback(deliver, NULL, NULL);
    concord_send(session, NULL, 0);
    concord_close(session);
    concord_adopt_fd(-1);
    concord_init_dart_api(NULL);
    concord_open(0);
    return cts_abi_version();
}
C
"$cc" -Wall -Werror -I../.github/android smoke.c -L. -lconcord -lconcord_tsnet -o smoke
"$cc" -x c++ -Wall -Werror -I../.github/android -fsyntax-only smoke.c

# The input list belongs to the local build cache and includes runner paths.
jq --arg revision "$GITHUB_SHA" 'del(.inputs) + {revision: $revision}' dist.json > manifest
mv manifest dist.json
zip -j "../concord-android-$abi.zip" libconcord.so libconcord_tsnet.so dist.json ../LICENSE ../THIRD_PARTY_NOTICES.md
