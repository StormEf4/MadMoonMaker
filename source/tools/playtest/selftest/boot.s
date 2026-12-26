# The play test's own test program (tools/playtest/route.py --selftest; docs/how-it-works.md, "The play test"): a tiny
# N64 program of the mod's own, no Nintendo code in it, run from the RSP's data memory as a ROM's boot code. It proves
# the harness on every push without a ROM (check.yml): the plugins, the core, the frame callback, the input, reading RAM
# by the ELF's symbols, a crash seen and named, and a hang seen.
#
# It installs an exception handler, which records a crash where the game's fault thread does (a FaultMgr's
# faultedThread and that thread's saved registers, at the offsets of tools/playtest/mm.py's LAYOUT, reached through
# sFaultInstance) and stops. Then it loops, as the game's scheduler does: hands the RSP a graphics task (a frame), waits
# for the RDP's interrupt (which the harness's video plugin raises), polls controller 1 through the PIF as libultra
# does, and stores the pad and a frame count where the harness reads them. With A and Start held it reads address 0 (a
# TLB miss, the commonest crash: a NULL pointer); with B and Start it stops drawing (a hang); with Z and Start it goes on
# polling and counting frames but hands the RSP no more tasks, as the game's graph thread does when a display list
# has overflowed its buffer (graph.c, THGA_IsCrash: the game runs, nothing is drawn). With R and Start it sets the audio
# interface's rate (about 32 kHz) and from then on keeps it fed with a square wave it wrote at RDRAM 0x4000 (1,024
# stereo frames, 32 up and 32 down: 500 Hz), which the harness's audio plugin measures (selftest-audio).
#
# Built by scripts/playtest.sh: mips-linux-gnu-as, then ld at the boot code's place (0xA4000040), then a 1 MB ROM.
    .set noreorder
    .set noat
    .text

# Where it keeps things in RDRAM (the harness finds them by these names)
    .globl gSelftestMagic
    .set gSelftestMagic, 0x80000500
    .type gSelftestMagic, @object
    .size gSelftestMagic, 4
    .globl gSelftestPad
    .set gSelftestPad, 0x80000504
    .type gSelftestPad, @object
    .size gSelftestPad, 4
    .globl gSelftestFrames
    .set gSelftestFrames, 0x80000508
    .type gSelftestFrames, @object
    .size gSelftestFrames, 4
    .globl sFaultInstance
    .set sFaultInstance, 0x80000800
    .type sFaultInstance, @object
    .size sFaultInstance, 4
    # The stand-in fault manager (FaultMgr.faultedThread at 0x7D0, msgId at 0x7CD) and the faulted thread (OSThread:
    # context.pc at 0x11C, cause 0x120, badvaddr 0x124)
    .set FAULT_MGR, 0x1000
    .set FAULT_THREAD, 0x2000

    .globl Selftest_Main
    .type Selftest_Main, @function
Selftest_Main:
    lui   $t0, 0xA000            # uncached RDRAM
    li    $t1, 0x4D4D5754        # 'MMWT'
    sw    $t1, 0x0500($t0)
    sw    $zero, 0x0504($t0)
    sw    $zero, 0x0508($t0)
    move  $s0, $zero
    move  $s1, $zero             # 1: no more graphics tasks (Z and Start)
    move  $s2, $zero             # 1: the square wave played (R and Start)
    # The fault manager: no thread faulted yet
    lui   $t1, 0x8000
    ori   $t1, $t1, FAULT_MGR
    sw    $t1, 0x0800($t0)
    sw    $zero, FAULT_MGR + 0x7D0($t0)
    sw    $zero, FAULT_MGR + 0x7D8($t0)
    sb    $zero, FAULT_MGR + 0x7CD($t0)
    # The exception handler, copied to the TLB refill vector and the general one
    la    $t2, Selftest_Fault
    la    $t3, Selftest_FaultEnd
    move  $t4, $zero
copy:
    lw    $t5, 0($t2)
    addu  $t6, $t0, $t4
    sw    $t5, 0x0000($t6)
    sw    $t5, 0x0180($t6)
    addiu $t2, $t2, 4
    addiu $t4, $t4, 4
    bne   $t2, $t3, copy
    nop
    mfc0  $t1, $12               # Status: BEV, ERL, EXL and IE off, so the vectors are the ones in RDRAM
    li    $t2, 0xFFBFFFF8
    and   $t1, $t1, $t2
    mtc0  $t1, $12
    # The PIF's command block at RDRAM 0x600: read controller 1's buttons, then the end mark; byte 63 = run
    li    $t1, 0xFF010401
    sw    $t1, 0x0600($t0)
    li    $t1, 0xFFFFFFFF
    sw    $t1, 0x0604($t0)
    li    $t1, 0xFE000000
    sw    $t1, 0x0608($t0)
    li    $t2, 0x060C
clear:
    addu  $t3, $t0, $t2
    sw    $zero, 0($t3)
    addiu $t2, $t2, 4
    slti  $t3, $t2, 0x063C
    bnez  $t3, clear
    nop
    li    $t1, 0x00000001
    sw    $t1, 0x063C($t0)
    # A display list for a renderer that reads it: a full sync (which raises the RDP's interrupt), then its end
    li    $t1, 0xE9000000        # G_RDPFULLSYNC
    sw    $t1, 0x0700($t0)
    sw    $zero, 0x0704($t0)
    li    $t1, 0xDF000000        # G_ENDDL
    sw    $t1, 0x0708($t0)
    sw    $zero, 0x070C($t0)
    # The graphics task in DMEM 0xFC0: type 1 (graphics), its data the display list above
    lui   $t2, 0xA400
    li    $t1, 1
    sw    $t1, 0x0FC0($t2)
    li    $t1, 0x00000700
    sw    $t1, 0x0FF0($t2)

    # The square wave at RDRAM 0x4000: 1,024 stereo frames, +0x4000 for 32 then -0x4000 for 32 (both sides alike)
    move  $t4, $zero
square:
    andi  $t5, $t4, 32
    li    $t1, 0x40004000
    beqz  $t5, square_store
    nop
    li    $t1, 0xC000C000
square_store:
    sll   $t6, $t4, 2
    addu  $t6, $t6, $t0
    sw    $t1, 0x4000($t6)
    addiu $t4, $t4, 1
    slti  $t5, $t4, 1024
    bnez  $t5, square
    nop

loop:
    # The audio interface, once R and Start have started it: its next buffer whenever its queue isn't full
    beqz  $s2, draw
    nop
    lui   $t2, 0xA450
    lw    $t5, 0x000C($t2)       # AI_STATUS: bit 31, full
    bltz  $t5, draw
    nop
    li    $t1, 0x00004000
    sw    $t1, 0x0000($t2)       # AI_DRAM_ADDR
    li    $t1, 4096
    sw    $t1, 0x0004($t2)       # AI_LEN: the buffer's DMA queued
draw:
    bnez  $s1, poll              # (drawing nothing: only the pad and the frame count)
    nop
    # The RSP: once it's halted, run the task (clear halt, broke and the signals; break raises the SP interrupt)
    lui   $t2, 0xA404
wait_sp:
    lw    $t5, 0x0010($t2)       # SP_STATUS
    andi  $t5, $t5, 1
    beqz  $t5, wait_sp
    nop
    li    $t1, 0x0000012D        # CLR_HALT | CLR_BROKE | CLR_INTR | CLR_SSTEP | SET_INTR_BREAK, as osSpTaskStartGo
    sw    $t1, 0x0010($t2)
    # The RDP's interrupt (a full sync), as the game's scheduler waits for it; then cleared
    lui   $t2, 0xA430
wait_dp:
    lw    $t5, 0x0008($t2)       # MI_INTR
    andi  $t5, $t5, 0x20         # DP
    beqz  $t5, wait_dp
    nop
    li    $t1, 0x00000800        # MI_MODE: clear the DP interrupt
    sw    $t1, 0x0000($t2)
poll:
    # Controller 1 through the PIF: the command block in, then the answer out
    lui   $t2, 0xA480
    li    $t3, 0x00000600
    sw    $t3, 0x0000($t2)       # SI_DRAM_ADDR
    li    $t4, 0x1FC007C0
    sw    $t4, 0x0010($t2)       # SI_PIF_ADDR_WR64B: RDRAM -> PIF RAM
wait_si1:
    lw    $t5, 0x0018($t2)
    andi  $t5, $t5, 0x3
    bnez  $t5, wait_si1
    nop
    sw    $zero, 0x0018($t2)     # clear the SI interrupt
    li    $t3, 0x00000680
    sw    $t3, 0x0000($t2)
    sw    $t4, 0x0004($t2)       # SI_PIF_ADDR_RD64B: PIF RAM -> RDRAM
wait_si2:
    lw    $t5, 0x0018($t2)
    andi  $t5, $t5, 0x3
    bnez  $t5, wait_si2
    nop
    sw    $zero, 0x0018($t2)
    lw    $t6, 0x0684($t0)       # buttons (16), stick x (8), stick y (8)
    sw    $t6, 0x0504($t0)
    addiu $s0, $s0, 1
    sw    $s0, 0x0508($t0)
    srl   $t7, $t6, 16
    li    $t8, 0x9000            # A and Start: a crash
    beq   $t7, $t8, Selftest_Crash
    nop
    li    $t8, 0x5000            # B and Start: a hang
    beq   $t7, $t8, Selftest_Hang
    nop
    li    $t8, 0x1010            # R and Start: the audio interface started (its rate, 16-bit, its DMA on)
    bne   $t7, $t8, not_audio
    nop
    lui   $t2, 0xA450
    li    $t1, 1520
    sw    $t1, 0x0010($t2)       # AI_DACRATE: 48,681,812 / 1,521, about 32 kHz
    li    $t1, 15
    sw    $t1, 0x0014($t2)       # AI_BITRATE
    li    $t1, 1
    sw    $t1, 0x0008($t2)       # AI_CONTROL: DMA on
    li    $s2, 1
not_audio:
    li    $t8, 0x3000            # Z and Start: the game runs, drawing nothing
    bne   $t7, $t8, loop
    nop
    b     loop
    li    $s1, 1
    .size Selftest_Main, . - Selftest_Main

    .globl Selftest_Crash
    .type Selftest_Crash, @function
Selftest_Crash:
    lw    $t1, 0($zero)          # a NULL pointer read: a TLB miss
    b     loop
    nop
    .size Selftest_Crash, . - Selftest_Crash

    .globl Selftest_Hang
    .type Selftest_Hang, @function
Selftest_Hang:
    b     Selftest_Hang          # no more frames
    nop
    .size Selftest_Hang, . - Selftest_Hang

# The exception handler, run at 0x80000000 / 0x80000180: records the crash as the game's fault thread would, and stops
    .globl Selftest_Fault
    .type Selftest_Fault, @function
Selftest_Fault:
    lui   $k0, 0xA000
    mfc0  $k1, $13               # Cause
    sw    $k1, FAULT_THREAD + 0x120($k0)
    mfc0  $k1, $8                # BadVAddr
    sw    $k1, FAULT_THREAD + 0x124($k0)
    mfc0  $k1, $14               # EPC
    sw    $k1, FAULT_THREAD + 0x11C($k0)
    li    $k1, 2                 # a fault
    sb    $k1, FAULT_MGR + 0x7CD($k0)
    lui   $k1, 0x8000
    ori   $k1, $k1, FAULT_THREAD
    sw    $k1, FAULT_MGR + 0x7D0($k0)
stopped:
    b     stopped
    nop
Selftest_FaultEnd:
    .size Selftest_Fault, . - Selftest_Fault
