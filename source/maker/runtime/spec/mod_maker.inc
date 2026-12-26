// Mod: the Zelda maker's pool (src/static/mod_maker_pool.c, src/mod_maker.h): the very last file of the ROM layout,
// uncompressed, 16 bytes of zeros in the runtime. makerkit (maker/makerkit/) puts a project's pool past the ROM's last
// file and points this file's row of the file table at it, so its VROM can grow past every other file's
beginseg
    name "mod_maker_pool"
    include "$(BUILD_DIR)/src/static/mod_maker_pool.o"
endseg
