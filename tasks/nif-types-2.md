Write one Python 3.12 script, standard library only, `nif_types.py`:

    python nif_types.py <archive.bsa> <path inside archive>

It extracts one file from a Bethesda BSA archive, version 104 (Fallout 3 / New Vegas), and prints the NIF block
types of that file.

BSA v104 layout (all little-endian):
- Header, 36 bytes: char[4] "BSA\0"; uint32 version (104); uint32 folder_record_offset (36);
  uint32 archive_flags; uint32 folder_count; uint32 file_count; uint32 total_folder_name_length;
  uint32 total_file_name_length; uint32 file_flags.
- archive_flags bit 0x1 = folder names present, 0x2 = file names present, 0x4 = files compressed by default,
  0x100 = file data starts with a bstring (uint8 length + chars) holding the full path ("embed names").
- Folder records, folder_count of them, 16 bytes each: uint64 name_hash; uint32 file_count; uint32 offset.
- Then for each folder: a bzstring name (uint8 length incl. the NUL, then chars, then NUL), followed by
  file_count file records of 16 bytes: uint64 name_hash; uint32 size; uint32 offset (from start of the archive).
  Size bit 0x40000000 flips the archive's default compression for that file; mask it off for the real size.
- After all folder blocks: the file name block, total_file_name_length bytes of NUL-terminated names, in the same
  order as the file records.
- File data at offset: if embed names, skip the bstring first. If compressed: uint32 original_size then zlib data.

Match the requested path case-insensitively with backslashes ("meshes\clutter\junk\camera01.nif").

NIF header (version 20.2.0.7, Fallout 3/NV), little-endian:
- A text line ending in 0x0A ("Gamebryo File Format, Version 20.2.0.7\n").
- uint32 version (0x14020007); uint8 endian; uint32 user_version; uint32 num_blocks;
- uint32 user_version_2 (only when user_version >= 10);
- Export info: three short strings (uint8 length then chars): creator, export info 1, export info 2.
- uint16 num_block_types; then num_block_types sized strings (uint32 length then chars);
- uint16 block_type_index[num_blocks];
- uint32 block_size[num_blocks];
- uint32 num_strings; uint32 max_string_length; num_strings sized strings (uint32 length then chars);
- uint32 num_groups; uint32 groups[num_groups].

Print: the header numbers, then one line per block: index, type name, size. Then the string table.
Exit with a clear message if the file is not found. Reply with the complete script only, in one ```python block.

Your script:
```python
import struct
import zlib
import sys
import os

def read_bzstring(f):
    length = struct.unpack('<B', f.read(1))[0]
    return f.read(length).decode('utf-8')

def read_bstring(f):
    length = struct.unpack('<I', f.read(4))[0]
    return f.read(length).decode('utf-8')

def extract_file_from_bsa(bsa_file, target_path):
    with open(bsa_file, 'rb') as f:
        header = f.read(36)
        magic, version, folder_record_offset, archive_flags, folder_count, file_count, total_folder_name_length, total_file_name_length, file_flags = struct.unpack('<4sIIIIIIII', header)
        if magic != b'BSA\x00' or version != 104:
            raise ValueError("Unsupported BSA file format")

        f.seek(folder_record_offset)
        folders = []
        for _ in range(folder_count):
            name_hash, file_count, offset = struct.unpack('<QIII', f.read(16))
            folders.append((name_hash, file_count, offset))

        for name_hash, file_count, offset in folders:
            folder_name = read_bzstring(f)
            for _ in range(file_count):
                name_hash, size, offset = struct.unpack('<QII', f.read(16))
                if archive_flags & 0x100:
                    f.seek(offset)
                    full_path = read_bstring(f)
                    if full_path.lower() == target_path.lower():
                        return f, offset, size & 0xBFFFFFFF
                else:
                    folder_name = os.path.basename(folder_name)
                    file_name = read_bzstring(f)
                    full_path = os.path.join(folder_name, file_name)
                    if full_path.lower() == target_path.lower():
                        return f, offset, size & 0xBFFFFFFF

    raise FileNotFoundError(f"File {target_path} not found in archive {bsa_file}")

def parse_nif(f):
    header = f.read(32).decode('utf-8').strip()
    if header != "Gamebryo File Format, Version 20.2.0.7":
        raise ValueError("Unsupported NIF file format")

    version, endian, user_version, num_blocks = struct.unpack('<IIII', f.read(16))
    if user_version >= 10:
        user_version_2 = struct.unpack('<I', f.read(4))[0]
    else:
        user_version_2 = 0

    creator = read_bzstring(f)
    export_info1 = read_bzstring(f)
    export_info2 = read_bzstring(f)

    num_block_types = struct.unpack('<H', f.read(2))[0]
    block_types = [read_bzstring(f) for _ in range(num_block_types)]

    block_type_index = struct.unpack(f'<{num_blocks}H', f.read(2 * num_blocks))
    block_size = struct.unpack(f'<{num_blocks}I', f.read(4 * num_blocks))

    num_strings, max_string_length = struct.unpack('<II', f.read(8))
    strings = [read_bzstring(f) for _ in range(num_strings)]

    num_groups = struct.unpack('<I', f.read(4))
    groups = struct.unpack(f'<{num_groups}I', f.read(4 * num_groups))

    return {
        'version': version,
        'user_version': user_version,
        'user_version_2': user_version_2,
        'creator': creator,
        'export_info1': export_info1,
        'export_info2': export_info2,
        'block_types': block_types,
        'block_type_index': block_type_index,
        'block_size': block_size,
        'strings': strings,
        'groups': groups
    }

def main(bsa_file, target_path):
    try:
        f, offset, size = extract_file_from_bsa(bsa_file, target_path)
        f.seek(offset)
        if archive_flags & 0x4:
            compressed_size = struct.unpack('<I', f.read(4))[0]
            data = zlib.decompress(f.read(size))
        else:
            data = f.read(size)

        nif_data = io.BytesIO(data)
        nif_info = parse_nif(nif_data)

        print(f"Version: {nif_info['version']}")
        print(f"User Version: {nif_info['user_version']}")
        print(f"User Version 2: {nif_info['user_version_2']}")
        print(f"Creator: {nif_info['creator']}")
        print(f"Export Info 1: {nif_info['export_info1']}")
        print(f"Export Info 2: {nif_info['export_info2']}")
        print("Blocks:")
        for i in range(nif_info['num_blocks']):
            print(f"  {i}: {nif_info['block_types'][nif_info['block_type_index'][i]]}, size {nif_info['block_size'][i]}")
        print("Strings:")
        for s in nif_info['strings']:
            print(f"  {s}")
    except FileNotFoundError as e:
        print(e)
    except Exception as e:
        print(f"An error occurred: {e}")

if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python nif_types.py <archive.bsa> <path inside archive>")
    else:
        main(sys.argv[1], sys.argv[2])
```

Running it on 'Fallout - Meshes.bsa' printed: An error occurred: unpack requires a buffer of 20 bytes
Find the bug (check every struct.unpack size against the layout above; folder records are 16 bytes, file records 16 bytes, header 36 bytes). Do not hide exceptions; let tracebacks show. Reply with the complete fixed script in one python block.
