/*
 * The mod's own songs in the game's sequence table, after the game's own lines so that no id of the game's moves
 * (docs/how-it-works.md, "The ROM layout and the text table"): each one's id is the next after the line above it,
 * from 0x80. tools/kit.py new-seq adds a line at the end (append only: a song's place is its id), and tools/kit.py list
 * songs shows them.
 *
 * No include guard: the patch includes this file at the end of include/tables/sequence_table.h, which the game
 * includes several times over with DEFINE_SEQUENCE defined differently each time (the NA_BGM_* enum in sequence.h and
 * aseq.h, the sequence table's lines in src/audio/tables/sequence_table.c, the build's sequence order for the audio
 * tables). The include is by its path from that file's folder, so every one of those includes finds it (the
 * sequences' own preprocessing has no src/ on its include path).
 */
