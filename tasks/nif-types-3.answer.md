```python
import struct
import zlib
import sys
import os
import io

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
            name_hash, file_count, offset = struct.unpack('<QII', f.read(16))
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

    version = struct.unpack('<I', f.read(4))[0]
    endian = struct.unpack('<B', f.read(1))[0]
    user_version = struct.unpack('<I', f.read(4))[0]
    num_blocks = struct.unpack('<I', f.read(4))[0]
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

if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python nif_types.py <archive.bsa> <path inside archive>")
    else:
        main(sys.argv[1], sys.argv[2])
```

### Notes:
1. **Line 25**: Changed the struct format from `'<QIII'` to `'<QII'` to match the correct size of 16 bytes.
2. **Line 51**: Separately read the version, endian, user_version, and num_blocks to correctly handle the endian byte.
3. **Line 70**: Removed the tuple indexing `[0]` as it was unnecessary.
4. **Removed try/except**: Exceptions will now raise naturally.
5. **BSA v104 structure**: Adjusted the logic to correctly parse folder names and file records in the specified order.
