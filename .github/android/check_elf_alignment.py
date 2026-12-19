"""Check Android shared libraries against https://developer.android.com/guide/practices/page-sizes."""

import argparse
import json
import subprocess
import sys

PAGE = 16 * 1024


def check(headers):
    loads = [h for h in headers if h["Type"]["Name"] == "PT_LOAD"]
    if not loads:
        raise ValueError("no LOAD segments")
    for load in loads:
        align = load["Alignment"]
        address = load["VirtualAddress"]
        if align < PAGE or align & (align - 1):
            raise ValueError(f"LOAD at {address:#x} has invalid alignment {align:#x}")
        if (address - load["Offset"]) % PAGE:
            raise ValueError(f"LOAD at {address:#x} and file offset differ modulo 16 KB")

    for relro in headers:
        if relro["Type"]["Name"] != "PT_GNU_RELRO":
            continue
        end = relro["VirtualAddress"] + relro["MemSize"]
        if end % PAGE == 0:
            continue
        # The linker rounds protection up to the next page. A dedicated RELRO
        # segment can end mid-page if no writable data occupies that tail.
        page_end = end + PAGE - end % PAGE
        for load in loads:
            if not any(flag["Name"] == "PF_W" for flag in load["Flags"]["Flags"]):
                continue
            start = load["VirtualAddress"]
            if max(start, end) < min(start + load["MemSize"], page_end):
                raise ValueError(f"GNU_RELRO ending at {end:#x} shares a 16 KB page with writable data")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--readelf", default="llvm-readelf")
    parser.add_argument("libraries", nargs="+")
    args = parser.parse_args()
    failed = False
    for path in args.libraries:
        try:
            output = subprocess.check_output([args.readelf, "--elf-output-style=JSON", "-l", path])
            [elf] = json.loads(output)
            check([item["ProgramHeader"] for item in elf["ProgramHeaders"]])
            print(f"{path}: 16 KB LOAD and RELRO checks passed")
        except (OSError, subprocess.CalledProcessError, ValueError, KeyError) as error:
            print(f"{path}: {error}", file=sys.stderr)
            failed = True
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
