#!/bin/sh
# Runs INSIDE a Linux container with network. Downloads the v0.3.0 MSI, checks its SHA-256 against GitHub's digest,
# unpacks it with 7z (never executes anything) and looks at the Windows client binary.
set -e
EXPECT=3d8e58fe9de50db96f83176f8855cac56ed002b3a0c885660820832f03c96da9
mkdir -p /w/dl /w/x && cd /w/dl
python3 -c "import urllib.request as u,sys; u.urlretrieve(sys.argv[1], sys.argv[2])" https://github.com/walidboulanouar/freefall/releases/download/v0.3.0/Freefall-windows-x64.msi ff.msi
python3 -c "import urllib.request as u,sys; u.urlretrieve(sys.argv[1], sys.argv[2])" https://github.com/walidboulanouar/freefall/releases/download/v0.3.0/SHA256SUMS SHA256SUMS
echo "--- sha256 of download:"; sha256sum ff.msi; echo "expected (GitHub asset digest and attestation subject): $EXPECT"
echo "--- SHA256SUMS from the release:"; cat SHA256SUMS
(apt-get update -qq && apt-get install -y -qq p7zip-full binutils >/dev/null) 2>&1 | tail -2
7z x -y -o/w/x ff.msi >/dev/null 2>&1 || true
echo "--- files in MSI (top, by size):"; find /w/x -type f -printf '%s %p\n' | sort -rn | head -25
echo "--- file count:"; find /w/x -type f | wc -l
EXE=$(for f in $(find /w/x -type f -size +100k); do if head -c2 "$f" | grep -q MZ && strings -a "$f" | grep -q "freefall-windows"; then echo "$f"; break; fi; done); echo "--- client: $EXE"; ls -la "$EXE" 2>/dev/null
file "$EXE" 2>/dev/null || true
echo "--- imported DLLs of the client (strings)"; strings -a "$EXE" | grep -iE '^[a-z0-9_-]+\.dll$' | sort -u | head -40
echo "--- URLs / hosts inside the client binary"; strings -a "$EXE" | grep -oE 'https?://[A-Za-z0-9._:/-]+|wss?://[A-Za-z0-9._:/-]+' | sort -u | head -30
echo "--- any 'Authenticode' signature block? (PE security directory)"; python3 - "$EXE" <<'PY'
import struct,sys
d=open(sys.argv[1],'rb').read(); pe=struct.unpack_from('<I',d,0x3c)[0]
opt=pe+24; magic=struct.unpack_from('<H',d,opt)[0]; dd=opt+(112 if magic==0x20b else 96)
rva,size=struct.unpack_from('<II',d,dd+8*4)
print('PE32+' if magic==0x20b else 'PE32','security directory offset/size:',rva,size,'=> SIGNED' if size else '=> NOT SIGNED (no Authenticode)')
PY
