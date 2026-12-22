! Vol. 1 SUBS1.BIN (name entry) extension: player names typed in Latin letters are kept as plain ASCII,
! up to 8 letters, instead of 3 full-width characters. Port of the Vol. 3 patch; Vol. 1's name entry is
! different code, so the hooks differ (see notes/longer-names.md).
!
! Where the code lives: SUBS1 has no free space, so this blob is stored in the zero-filled tail of
! SUBS1.BIN (its BSS). SUBS1's entry literal is pointed at `stub`, which copies the blob to free low work
! RAM (CODE), re-zeroes the tail, restores the entry literal and jumps to SUBS1's real main.
!
! Name blocks at struct+0x14c (surname) / +0x1bc (given name) in ASCII form, as DISPLAY expects:
!   +0 u32  min(len,3)    +4 u32 MAGIC    +8 ASCII name, NUL terminated, at most 8 letters
! During entry the ASCII names live in `asc` (two 12-byte buffers); the confirm hook writes the blocks.

        .set CTXP,     0x0605e144       ! -> name-entry context
        .set TEXTSET,  0x0603e818       ! (r4 fieldobj, r5 textobj, r6 pos, r7 nchars, [sp] SJIS src)
        .set RENDER,   0x06037e28       ! (r4 textobj, r5 SJIS string) -> field sprite in VDP1 VRAM
        .set SOUND,    0x0603de58
        .set CONFIRM,  0x0603e678
        .set COUNT,    0x0603e414       ! (r4 SJIS field) -> number of characters
        .set MAGIC,    0xA54E4D21
        .set MAXLEN,   8
        .set SPRDRAW,  0x0603d4d0       ! called after the name-entry loop places the six pencil sprites

        .text
        .global F_main, F_save, stub, my_textset, my_render, my_del, my_confirm, my_pencil, kprw, blob_end

! ================================================================ loader (runs from the SUBS1 tail)
! position independent: only pc-relative loads (S_src holds its own address). r4-r7 and pr are left for main.
stub:
        mov.l   S_src,r1                ! r1 = where the blob is now
        mov.l   S_dst,r2
        mov.l   S_words,r3
1:      mov.l   @r1+,r0
        mov.l   r0,@r2
        dt      r3
        bf/s    1b
        add     #4,r2
        mov.l   S_fin,r0
        jmp     @r0
        nop
        .align 2
S_dst:   .long stub
S_words: .long (blob_end - stub) / 4
S_fin:   .long finish
S_src:   .long 0                        ! filled in by apply: the blob's address in SUBS1

! runs from CODE: zero the copy in SUBS1's BSS, put main's first 12 bytes back, start main
finish:
        mov.l   F_src,r1
        mov.l   @r1,r1
        mov.l   F_words,r3
        mov     #0,r0
1:      mov.l   r0,@r1
        dt      r3
        bf/s    1b
        add     #4,r1
        mov.l   F_main,r1
        mova    F_save,r0
        mov.l   @r0+,r2
        mov.l   r2,@r1
        mov.l   @r0+,r2
        mov.l   r2,@(4,r1)
        mov.l   @r0+,r2
        mov.l   r2,@(8,r1)
        jmp     @r1
        nop
        .align 2
F_src:  .long S_src
F_words: .long (blob_end - stub) / 4
F_main: .long 0                         ! apply_names.py: the file's main (SUBS1 and SUBS1S differ) ...
F_save: .space 12                       ! ... and its first 12 bytes, replaced there by a jump to the loader

! ================================================================ typing a character
! replaces TEXTSET in the pool used by the two insert sites (nchars 1, followed by cursor++ in the caller)
! and the reset loop (nchars 16).
my_textset:
        mov     #1,r0
        cmp/eq  r0,r7
        bt      ts_ins
        mov.l   L_asc,r1                ! reset: forget the ASCII names
        mov     #0,r0
        mov.b   r0,@r1
        mov.b   r0,@(12,r1)
        mov.l   L_textset,r0
        jmp     @r0
        nop
ts_ins:
        sts.l   pr,@-r15
        mov.l   r8,@-r15
        mov.l   r9,@-r15
        mov.l   r10,@-r15
        mov.l   r11,@-r15
        mov.l   r12,@-r15
        mov.l   r13,@-r15
        mov.l   r6,@-r15
        mov     r4,r9                   ! r9 = field object
        mov     r5,r10                  ! r10 = text object
        mov.l   @(32,r15),r11           ! r11 = SJIS source (5th argument)
        bsr     field_of                ! r8 = ASCII buffer, r12 = first cursor slot
        nop
        mov.b   @r11,r0
        extu.b  r0,r4
        shll8   r4
        mov.b   @(1,r11),r0
        extu.b  r0,r0
        or      r0,r4                   ! r4 = SJIS code
        mov.b   @r8,r5                  ! r5 = field already Latin
        bsr     sj2a
        nop
        tst     r0,r0
        bf      ts_latin
        mov.b   @r8,r0                  ! not a Latin character: fine in an empty field, refused in a Latin one
        tst     r0,r0
        bt      ts_orig
        bra     ts_reject
        nop
ts_latin:
        mov     r0,r6                   ! r6 = ASCII character
        bsr     strlen
        mov     r8,r4
        mov     r0,r13                  ! r13 = length
        mov     #MAXLEN,r1
        cmp/hs  r1,r13
        bt      ts_reject
        mov     r8,r2
        add     r13,r2
        mov.b   r6,@r2                  ! append, then check it still fits the dialogue budget
        mov     #0,r0
        mov.b   r0,@(1,r2)
        bsr     kpr_width
        mov     r8,r4
        mov.l   L_budget,r1
        cmp/hi  r1,r0
        bf      1f
        mov     r8,r2
        add     r13,r2
        mov     #0,r0
        bra     ts_reject
        mov.b   r0,@r2
1:      add     #1,r13
        mov     #3,r1                   ! mirror the first 3 letters in the game's own text buffer
        cmp/hi  r1,r13
        bt      2f
        mov.l   r11,@-r15
        mov     r9,r4
        mov     r10,r5
        mov     r13,r6
        add     #-1,r6
        mov.l   L_textset,r0
        jsr     @r0
        mov     #1,r7
        add     #4,r15
2:      mov     r10,r4
        bsr     draw_field
        mov     r8,r5
        bsr     cur_for                 ! the caller adds 1 to the cursor
        mov     r13,r4
        bra     set_cur
        add     #-1,r0
ts_reject:
        mov.l   L_ctxp,r0
        mov.l   @r0,r0
        add     #108,r0
        mov.l   @r0,r0
        add     #-1,r0
set_cur:
        mov.l   L_ctxp,r1
        mov.l   @r1,r1
        add     #108,r1
        mov.l   r0,@r1
        mov.l   @r15+,r6
pop_ret:
        mov.l   @r15+,r13
        mov.l   @r15+,r12
        mov.l   @r15+,r11
        mov.l   @r15+,r10
        mov.l   @r15+,r9
        mov.l   @r15+,r8
        lds.l   @r15+,pr
        rts
        nop
ts_orig:
        mov     r9,r4
        mov     r10,r5
        mov.l   @r15+,r6
        mov     #1,r7
        mov.l   @r15+,r13
        mov.l   @r15+,r12
        mov.l   @r15+,r11
        mov.l   @r15+,r10
        mov.l   @r15+,r9
        mov.l   @r15+,r8
        lds.l   @r15+,pr
        mov.l   L_textset,r0
        jmp     @r0
        nop

! ================================================================ B button (delete)
! replaces the sound call that follows "cursor-- if > 0" (r4 = 1, r5 = 0)
my_del:
        sts.l   pr,@-r15
        mov.l   r8,@-r15
        mov.l   r9,@-r15
        mov.l   r10,@-r15
        mov.l   r11,@-r15
        mov.l   r12,@-r15
        mov.l   r13,@-r15
        bsr     field_of
        nop
        mov.b   @r8,r0
        tst     r0,r0
        bt      del_snd
        bsr     strlen
        mov     r8,r4
        add     #-1,r0
        mov     r0,r13                  ! r13 = new length
        mov     r8,r2
        add     r13,r2
        mov     #0,r0
        mov.b   r0,@r2
        mov.l   L_ctxp,r0               ! r10 = the field's text object
        mov.l   @r0,r0
        add     #92,r0
        tst     r12,r12
        bt      1f
        add     #4,r0
1:      mov.l   @r0,r10
        mov     #3,r1                   ! blank the mirrored letter
        cmp/hs  r1,r13
        bt      2f
        mov.w   W_154,r2
        add     r10,r2
        add     r13,r2
        add     r13,r2
        mov.w   W_8140,r0
        mov.w   r0,@r2
2:      tst     r13,r13
        bf      3f
        mov     r10,r4                  ! empty again: the game draws its own (blank) text
        mov.w   W_154,r5
        mov.l   L_render,r0
        jsr     @r0
        add     r10,r5
        bra     4f
        mov     r12,r0
3:      mov     r10,r4
        bsr     draw_field
        mov     r8,r5
        bsr     cur_for
        mov     r13,r4
4:      mov.l   L_ctxp,r1
        mov.l   @r1,r1
        add     #108,r1
        mov.l   r0,@r1
del_snd:
        mov.l   @r15+,r13
        mov.l   @r15+,r12
        mov.l   @r15+,r11
        mov.l   @r15+,r10
        mov.l   @r15+,r9
        mov.l   @r15+,r8
        lds.l   @r15+,pr
        mov     #1,r4
        mov     #0,r5
        mov.l   L_sound,r0
        jmp     @r0
        nop

! ================================================================ the pencil
! replaces SPRDRAW in the pool used right after the loop that puts one pencil sprite per box (x = 94 + 16*slot,
! second name 150 + 16*(slot-3)). For a Latin name the visible pencil is moved to just after the last letter
! (6-pixel letters) instead of the 16-pixel box, so it no longer covers the end of the name.
my_pencil:
        mov.l   r4,@-r15
        mov.l   r5,@-r15
        sts.l   pr,@-r15
        mov.l   P_ctxp,r0
        mov.l   @r0,r0
        add     #108,r0
        mov.l   @r0,r2                  ! cursor 0..5 (6 = done)
        mov     #5,r1
        cmp/hi  r1,r2
        bt      9f
        mov.l   P_asc,r4
        mov     #94,r5
        mov     #2,r1
        cmp/hi  r1,r2
        bf      1f
        add     #12,r4
        mov.w   P_150,r5
1:      mov.b   @r4,r0
        tst     r0,r0
        bt      9f
        bsr     strlen
        nop
        mov     r0,r1                   ! x = start + 6*len + PEN_DX
        add     r0,r0
        add     r1,r0
        add     r0,r0
        add     r0,r5
        add     #PEN_DX,r5
        shll16  r5
        mov     r13,r0                  ! pencil object for this slot: @(@(r13+72) + 0x11c + 4*slot)
        add     #72,r0
        mov.l   @r0,r0
        shll2   r2
        add     r2,r0
        mov.w   P_11c,r1
        add     r1,r0
        mov.l   @r0,r0
        mov.l   @(8,r0),r0
        mov.l   r5,@(16,r0)
9:      lds.l   @r15+,pr
        mov.l   @r15+,r5
        mov.l   @r15+,r4
        mov.l   P_draw,r0
        jmp     @r0
        nop
        .align 2
P_150:  .short 150
P_11c:  .short 0x11c
        .align 2
P_ctxp: .long CTXP
P_asc:  .long asc
P_draw: .long SPRDRAW

! ================================================================ helpers
! field_of: -> r8 = ASCII buffer of the field under the cursor, r12 = its first cursor slot (uses r0, r1)
field_of:
        mov.l   L_ctxp,r0
        mov.l   @r0,r0
        add     #108,r0
        mov.l   @r0,r0
        mov.l   L_asc,r8
        mov     #2,r1
        cmp/gt  r1,r0
        bt      1f
        rts
        mov     #0,r12
1:      add     #12,r8
        rts
        mov     #3,r12

! cur_for: r4 length, r12 first slot -> r0 cursor: the pencil follows the 6-pixel letters (16-pixel boxes)
cur_for:
        mov     r4,r0
        add     r0,r0
        add     r4,r0
        add     r0,r0
        add     #8,r0
        shlr2   r0
        shlr2   r0
        mov     #1,r1
        cmp/hs  r1,r0
        bt      1f
        mov     r1,r0
1:      mov     #2,r1
        cmp/hi  r1,r0
        bf      2f
        mov     r1,r0
2:      rts
        add     r12,r0

! strlen: r4 -> r0 (uses r1)
strlen:
        mov     #-1,r0
1:      mov.b   @r4+,r1
        tst     r1,r1
        bf/s    1b
        add     #1,r0
        rts
        nop

! kpr_width: r4 string -> r0 width in the dialogue font (uses r1-r3)
kpr_width:
        mov     #0,r0
        mov.l   L_kprw,r3
1:      mov.b   @r4+,r1
        extu.b  r1,r1
        tst     r1,r1
        bt      2f
        add     #-32,r1
        mov     #95,r2
        cmp/hs  r2,r1
        bt      1b
        add     r3,r1
        mov.b   @r1,r1
        extu.b  r1,r1
        bra     1b
        add     r1,r0
2:      rts
        nop

! sj2a: r4 SJIS code, r5 = field already Latin -> r0 ASCII or 0 (uses r1-r3)
sj2a:
        mov.w   W_8260,r1
        extu.w  r1,r1
        mov     r4,r0
        sub     r1,r0
        mov     #26,r2
        cmp/hs  r2,r0
        bt      1f
        rts
        add     #65,r0
1:      mov.w   W_8281,r1
        extu.w  r1,r1
        mov     r4,r0
        sub     r1,r0
        cmp/hs  r2,r0
        bt      2f
        rts
        add     #97,r0
2:      mov.w   W_824f,r1
        extu.w  r1,r1
        mov     r4,r0
        sub     r1,r0
        mov     #10,r2
        cmp/hs  r2,r0
        bt      3f
        rts
        add     #48,r0
3:      tst     r5,r5                   ! punctuation and space only inside a Latin name
        bt      5f
        mova    punct,r0
        mov     r0,r1
4:      mov.w   @r1+,r2
        extu.w  r2,r2
        tst     r2,r2
        bt      5f
        mov.w   @r1+,r3
        cmp/eq  r4,r2
        bf      4b
        rts
        mov     r3,r0
5:      rts
        mov     #0,r0

        .align 2
W_154:  .short 0x0154
W_8140: .short 0x8140
W_8260: .short 0x8260
W_8281: .short 0x8281
W_824f: .short 0x824f
        .align 2
punct:  .short 0x8140, 0x20     ! space
        .short 0x817c, 0x2d     ! -
        .short 0x815d, 0x2d     ! hyphen
        .short 0x8144, 0x2e     ! .
        .short 0x8166, 0x27     ! '
        .short 0x8165, 0x27     ! '
        .short 0x8149, 0x21     ! !
        .short 0x8148, 0x3f     ! ?
        .short 0x8195, 0x26     ! &
        .short 0, 0
        .align 2
L_ctxp:    .long CTXP
L_asc:     .long asc
L_textset: .long TEXTSET
L_render:  .long RENDER
L_sound:   .long SOUND
L_budget:  .long NAME_BUDGET
L_kprw:    .long kprw

! ================================================================ the name boxes
! replaces RENDER (r4 text object, r5 string): a field holding a Latin name is drawn from its ASCII buffer.
! A new string for a field (not its own buffer) means the game set the name itself: back to normal.
my_render:
        mov.l   L2_ctxp,r0
        mov.l   @r0,r0
        tst     r0,r0
        bt      r_orig
        mov.l   L2_asc,r2
        add     #92,r0
        mov.l   @r0,r1
        cmp/eq  r1,r4
        bt      1f
        add     #12,r2
        mov.l   @(4,r0),r1
        cmp/eq  r1,r4
        bf      r_orig
1:      mov.b   @r2,r0
        tst     r0,r0
        bt      r_orig
        mov.w   W2_154,r1
        add     r4,r1
        cmp/eq  r1,r5
        bt      2f
        mov     #0,r0
        bra     r_orig
        mov.b   r0,@r2
2:      bra     draw_field
        mov     r2,r5
r_orig: mov.l   L2_render,r0
        jmp     @r0
        nop

! draw_field: r4 text object, r5 ASCII name -> its 48x12 4bpp sprite in VDP1 VRAM
draw_field:
        sts.l   pr,@-r15
        mov.l   r8,@-r15
        mov     r4,r8
        mov.l   L2_fbuf,r1              ! clear the 13-row work buffer (the font is 13 rows)
        mov     #78,r2
        mov     #0,r0
1:      mov.l   r0,@r1
        dt      r2
        bf/s    1b
        add     #4,r1
        mov.l   L2_par,r4
        mov.l   L2_fbuf,r0
        mov.l   r0,@r4                  ! dst
        mov     #24,r0
        mov.l   r0,@(4,r4)              ! stride
        mov     #0,r0
        mov.l   r0,@(8,r4)              ! x0
        mov     #FIELD_Y0,r0
        mov.l   r0,@(12,r4)             ! y0
        mov     #48,r0
        mov.l   r0,@(16,r4)             ! max width
        mov     #0,r0
        mov.l   r0,@(20,r4)             ! left aligned
        mov     #2,r0
        mov.l   r0,@(24,r4)             ! 2bpp levels
        mov.l   L2_ffont,r0
        mov.l   r0,@(28,r4)
        bsr     draw_text
        mov.l   r5,@(32,r4)
        mov.w   W2_17c,r0               ! VRAM = 0x25c75020 + slot * 0x600, as the game's renderer
        mov.l   @(r0,r8),r1
        mov.w   W2_600,r2
        mulu.w  r1,r2
        sts     macl,r1
        mov.l   L2_vram,r2
        add     r2,r1
        mov.l   L2_fbuf,r2
        mov     #72,r3                  ! 12 rows x 24 bytes
2:      mov.l   @r2+,r0
        mov.l   r0,@r1
        dt      r3
        bf/s    2b
        add     #4,r1
        mov.l   @r15+,r8
        lds.l   @r15+,pr
        rts
        mov     #0,r0

! ================================================================ confirm
! replaces CONFIRM (r4 first box SJIS, r5 second box SJIS): the game's work, then the ASCII blocks and the speaker tab.
! English name order: the first (left) box is the given name and the second the surname, so the game's
! CONFIRM gets them swapped. Returns -2 / -1 for an empty first / second box, as the game expects (the caller
! then fills that box with a random name; apply_names.py swaps the two random-name lists to match).
my_confirm:
        sts.l   pr,@-r15
        mov.l   r8,@-r15
        mov.l   r9,@-r15
        mov.l   r10,@-r15
        mov.l   r11,@-r15
        mov     r4,r8                   ! r8 = first box (given name), r9 = second box (surname)
        mov     r5,r9
        mov.l   L2_count,r0
        jsr     @r0
        nop
        tst     r0,r0
        bt/s    9f
        mov     #-2,r11                 ! first box empty
        mov     r9,r4
        mov.l   L2_confirm,r0
        jsr     @r0
        mov     r8,r5
        mov     r0,r11
        cmp/eq  #-2,r0                  ! the game's "surname empty" is the second box
        bf      8f
        mov     #-1,r11
8:      cmp/pz  r11
        bf      9f
        mov.l   L2_ctxp,r0              ! r9 = name struct (ctx+0x80 holds struct+16)
        mov.l   @r0,r0
        mov.w   W2_80,r1
        add     r1,r0
        mov.l   @r0,r9
        add     #-16,r9
        mov.l   L2_asc,r8               ! first box -> given-name block, second box -> surname block
        mov.w   W2_1bc,r10
        bsr     put_block
        add     r9,r10
        add     #12,r8
        mov.w   W2_14c,r10
        bsr     put_block
        add     r9,r10
        mov.l   L2_asc,r8               ! the tab shows the given name (first box), else the surname
        mov.b   @r8,r0
        tst     r0,r0
        bf      1f
        add     #12,r8
        mov.b   @r8,r0
        tst     r0,r0
        bt      9f
1:      mov     r9,r10                  ! clear the tab inside its 1-pixel frame (40x15 at struct+0x20)
        add     #32,r10
        mov     r10,r1
        add     #20,r1
        mov     #13,r3
2:      mov.b   @r1,r0
        and     #0xf0,r0
        mov.b   r0,@r1
        mov     #0,r0
        mov     #18,r2
3:      add     #1,r1
        dt      r2
        bf/s    3b
        mov.b   r0,@r1
        add     #1,r1
        mov.b   @r1,r0
        and     #0x0f,r0
        mov.b   r0,@r1
        dt      r3
        bf/s    2b
        add     #1,r1
        mov.l   L2_par,r4
        mov.l   r10,@r4
        mov     #20,r0
        mov.l   r0,@(4,r4)
        mov     #2,r0
        mov.l   r0,@(8,r4)
        mov     #TAB_Y0,r0
        mov.l   r0,@(12,r4)
        mov     #36,r0
        mov.l   r0,@(16,r4)
        mov     #1,r0
        mov.l   r0,@(20,r4)
        mov     #0,r0
        mov.l   r0,@(24,r4)
        mov.l   L2_tfont,r0
        mov.l   r0,@(28,r4)
        bsr     draw_text
        mov.l   r8,@(32,r4)
9:      mov     r11,r0
        mov.l   @r15+,r11
        mov.l   @r15+,r10
        mov.l   @r15+,r9
        mov.l   @r15+,r8
        lds.l   @r15+,pr
        rts
        nop

! put_block: r8 ASCII name, r10 block -> ASCII block if the name is Latin (uses r0-r4)
put_block:
        mov.b   @r8,r0
        tst     r0,r0
        bt      9f
        mov     r8,r4
        mov     #-1,r1
1:      mov.b   @r4+,r0                 ! copy with the NUL, counting
        mov     r10,r2
        add     #9,r2
        add     r1,r2
        mov.b   r0,@r2
        tst     r0,r0
        bf/s    1b
        add     #1,r1
        mov     #3,r2
        cmp/hi  r2,r1
        bf      2f
        mov     r2,r1
2:      mov.l   r1,@r10
        mov.l   L2_magic,r0
        mov.l   r0,@(4,r10)
9:      rts
        nop

        .align 2
W2_154: .short 0x0154
W2_17c: .short 0x017c
W2_600: .short 0x0600
W2_80:  .short 0x0080
W2_14c: .short 0x014c
W2_1bc: .short 0x01bc
        .align 2
L2_ctxp:    .long CTXP
L2_asc:     .long asc
L2_render:  .long RENDER
L2_confirm: .long CONFIRM
L2_count:   .long COUNT
L2_magic:   .long MAGIC
L2_vram:    .long 0x25c75020
L2_fbuf:    .long fbuf
L2_par:     .long par
L2_ffont:   .long field_font
L2_tfont:   .long tab_font

! ================================================================ text renderer (from Vol. 3)
! text_width: r4 string, r5 font -> r0 total advance (uses r1, r2)
text_width:
        mov     #0,r0
1:      mov.b   @r4+,r1
        extu.b  r1,r1
        tst     r1,r1
        bt      2f
        add     #-32,r1
        mov     #95,r2
        cmp/hs  r2,r1
        bt      1b
        shll2   r1
        add     r5,r1
        add     #6,r1
        mov.b   @r1,r1
        extu.b  r1,r1
        bra     1b
        add     r1,r0
2:      rts
        nop

! next_valid: r4 -> r4 at the next char that has a glyph (or the NUL) (uses r1, r2)
next_valid:
        mov.b   @r4,r1
        extu.b  r1,r1
        tst     r1,r1
        bt      1f
        add     #-32,r1
        mov     #95,r2
        cmp/hs  r2,r1
        bf      1f
        bra     next_valid
        add     #1,r4
1:      rts
        nop

! draw_text(r4 = par): par = dst, stride, x0, y0, maxw, center, shift, font, string.
! Writes 4bpp pixels (high nibble = left). A string wider than maxw is squeezed to fit.
draw_text:
        sts.l   pr,@-r15
        mov.l   r8,@-r15
        mov.l   r9,@-r15
        mov.l   r10,@-r15
        mov.l   r11,@-r15
        mov.l   r12,@-r15
        mov.l   r13,@-r15
        mov.l   r14,@-r15
        mov     r4,r14
        mov.l   @(28,r14),r5
        mov.l   @(32,r14),r4
        bsr     text_width
        nop
        tst     r0,r0
        bt      dt_done
        mov     r0,r12                  ! r12 = T (source width)
        mov.l   @(16,r14),r1
        mov     r12,r11                 ! r11 = out width = min(T, maxw)
        cmp/hi  r1,r11
        bf      1f
        mov     r1,r11
1:      mov.l   @(8,r14),r10            ! r10 = x
        mov.l   @(20,r14),r0
        tst     r0,r0
        bt      2f
        sub     r11,r1
        shar    r1
        add     r1,r10
2:      mov.l   @(32,r14),r4
        bsr     next_valid
        nop
        mov     r4,r9                   ! r9 = current char
        mov     #0,r8                   ! r8 = column in char
        mov     #0,r13                  ! r13 = DDA accumulator
        mov.l   r11,@(36,r14)           ! columns left
dt_col:
        mov.l   @(28,r14),r3
        mov.b   @r3,r5
        extu.b  r5,r5
        mov.b   @r9,r1
        extu.b  r1,r1
        add     #-32,r1
        shll2   r1
        add     r3,r1
        add     #4,r1
        mov.w   @r1,r7
        extu.w  r7,r7
        add     r3,r7
        add     r8,r7
        mov.b   @(2,r1),r0
        extu.b  r0,r6
        mov.l   @(12,r14),r4            ! r4 = y
dt_row:
        mov.b   @r7,r0
        extu.b  r0,r0
        mov.l   @(24,r14),r1
        tst     r1,r1
        bt      3f
        shlr2   r0
3:      tst     r0,r0
        bt      dt_next
        mov     r0,r2                   ! r2 = level
        mov.l   @(4,r14),r1
        mul.l   r1,r4
        sts     macl,r3
        mov     r10,r1
        shlr    r1
        add     r1,r3
        mov.l   @r14,r1
        add     r1,r3                   ! r3 = byte address
        mov.b   @r3,r1
        mov     r10,r0
        tst     #1,r0
        bf      4f
        shll2   r2
        shll2   r2
        mov     #15,r0
        bra     5f
        and     r0,r1
4:      mov     #-16,r0
        and     r0,r1
5:      or      r2,r1
        mov.b   r1,@r3
dt_next:
        add     r6,r7
        dt      r5
        bf/s    dt_row
        add     #1,r4
        add     #1,r10
        add     r12,r13
6:      cmp/hs  r11,r13
        bf      8f
        sub     r11,r13
        add     #1,r8
        cmp/hs  r6,r8
        bf      6b
        mov     #0,r8
        mov     r9,r4
        bsr     next_valid
        add     #1,r4
        mov     r4,r9
        mov.b   @r9,r0
        tst     r0,r0
        bt      dt_done
        mov.l   @(28,r14),r3
        extu.b  r0,r1
        add     #-32,r1
        shll2   r1
        add     r3,r1
        mov.b   @(6,r1),r0
        bra     6b
        extu.b  r0,r6
8:      mov.l   @(36,r14),r0
        dt      r0
        bf/s    dt_col
        mov.l   r0,@(36,r14)
dt_done:
        mov.l   @r15+,r14
        mov.l   @r15+,r13
        mov.l   @r15+,r12
        mov.l   @r15+,r11
        mov.l   @r15+,r10
        mov.l   @r15+,r9
        mov.l   @r15+,r8
        lds.l   @r15+,pr
        rts
        nop

        .align 2
asc:    .space 24               ! surname, given name: ASCII, NUL terminated (empty = not a Latin name)
par:    .space 40
fbuf:   .space 312              ! 48x13 4bpp
kprw:   .space 95               ! KPRFONT.MDB ASCII widths, filled in by apply_names.py from the disc
        .align 2
field_font: .incbin "field.fnt"
        .align 2
tab_font:   .incbin "tab.fnt"
        .align 2
blob_end:
