"""List the NIF block types of one file inside a Fallout 3/New Vegas BSA (v104).

  python -I nif_types.py "<Data>/Fallout - Meshes.bsa" "meshes\\clutter\\junk\\camera01.nif"
(Written by Claude after three qwen2.5-coder:14b attempts did not converge; see tasks/nif-types-*.md.)
"""
import struct
import sys
import zlib


def bsa_file(path, wanted):
    wanted = wanted.lower().replace("/", "\\")
    with open(path, "rb") as f:
        magic, version, _, flags, folders, files, _, names_len, _ = struct.unpack("<4sIIIIIIII", f.read(36))
        if magic != b"BSA\0" or version != 104:
            raise SystemExit(f"not a v104 BSA: {magic} {version}")
        records = [struct.unpack("<QII", f.read(16)) for _ in range(folders)]
        entries = []
        for _, count, _ in records:
            n = f.read(1)[0]
            folder = f.read(n)[:-1].decode("cp1252")
            for _ in range(count):
                _, size, offset = struct.unpack("<QII", f.read(16))
                entries.append((folder, size, offset))
        names = f.read(names_len).split(b"\0")
        for (folder, size, offset), name in zip(entries, names):
            if f"{folder}\\{name.decode('cp1252')}".lower() != wanted:
                continue
            compressed = bool(flags & 0x4) != bool(size & 0x40000000)
            size &= 0x3FFFFFFF
            f.seek(offset)
            if flags & 0x100:
                skip = f.read(1)[0]
                f.read(skip)
                size -= skip + 1
            data = f.read(size)
            return zlib.decompress(data[4:]) if compressed else data
    raise SystemExit(f"{wanted} not in {path}")


def nif_blocks(d):
    end = d.index(b"\n")
    print(d[:end].decode())
    p = end + 1
    version, endian, user, blocks = struct.unpack_from("<IBII", d, p)
    p += 13
    user2 = 0
    if user >= 10:
        user2, = struct.unpack_from("<I", d, p)
        p += 4
    print(f"version {version:#x} user {user} user2 {user2} blocks {blocks}")
    for _ in range(3):
        p += 1 + d[p]
    ntypes, = struct.unpack_from("<H", d, p)
    p += 2
    types = []
    for _ in range(ntypes):
        n, = struct.unpack_from("<I", d, p)
        types.append(d[p + 4:p + 4 + n].decode())
        p += 4 + n
    index = struct.unpack_from(f"<{blocks}H", d, p)
    p += 2 * blocks
    sizes = struct.unpack_from(f"<{blocks}I", d, p)
    p += 4 * blocks
    for i, (t, s) in enumerate(zip(index, sizes)):
        print(f"{i:3} {types[t & 0x7FFF]:32} {s}")
    nstr, _ = struct.unpack_from("<II", d, p)
    p += 8
    strings = []
    for _ in range(nstr):
        n, = struct.unpack_from("<I", d, p)
        strings.append(d[p + 4:p + 4 + n].decode("cp1252"))
        p += 4 + n
    print("strings:", strings)


if __name__ == "__main__":
    nif_blocks(bsa_file(sys.argv[1], sys.argv[2]))
