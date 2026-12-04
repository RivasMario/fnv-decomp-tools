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
