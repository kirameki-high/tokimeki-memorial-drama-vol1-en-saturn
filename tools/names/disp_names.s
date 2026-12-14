! DISPLAY.BIN: replacement for the routine at 0x06038378 that builds the player-name
! substitution strings (#高見# -> surname, #公人# -> given name).
! A name block with MAGIC at +4 holds a plain ASCII name at block+8 (written by the name-entry
! patch, subs1_names.s): point the substitution string straight at it. Otherwise build the original 8e/8f glyph strings.
        .text
        .global start
start:
        mov.l   r8,@-r15
        mov.l   r9,@-r15
        mov.l   r14,@-r15
        sts.l   pr,@-r15
        mov     r15,r14
        mov.l   L_res,r0
        jsr     @r0
        mov     #3,r4
        tst     r0,r0
        bt      done
        mov     r0,r5           ! struct
        mov.l   L_str,r3        ! 0x0604b4a8: string pointer slots
        mov.l   L_glp,r2        ! 0x0604d26c: glyph pointer slots
        mov     #8,r6           ! struct field: 8 = surname block, 12 = given block
        mov     #-114,r9        ! glyph code high byte 0x8e, then 0x8f
loop:
        mov     r6,r0
        mov.l   @(r0,r5),r7
        add     r5,r7           ! r7 = block
        mov     r7,r1
        add     #4,r1
        mov.l   r1,@r2          ! glyph data pointer (as before)
        mov.l   @(4,r7),r0
        mov.l   L_magic,r4
        cmp/eq  r4,r0           ! ASCII name block (see subs1_names.s)
        bf      glyphs
        add     #4,r1
        bra     next
        mov.l   r1,@r3          ! string = ASCII name at block+8
glyphs:
        mov.l   L_buf,r4        ! the game's own string buffers (7 bytes each)
        mov     #12,r0
        cmp/eq  r0,r6
        bf      g0
        add     #7,r4
g0:     mov.l   r4,@r3
        mov.l   @r7,r8          ! glyph count
        mov     #0,r1
g1:     cmp/ge  r8,r1
        bt      g2
        add     #1,r1
        mov.b   r9,@r4
        add     #1,r4
        mov.b   r1,@r4
        bra     g1
        add     #1,r4
g2:     mov     #0,r1
        mov.b   r1,@r4
next:
        add     #4,r2
        add     #4,r3
        add     #1,r9
        mov     #12,r0
        cmp/eq  r0,r6
        bf/s    loop
        mov     #12,r6
done:
        mov     r14,r15
        lds.l   @r15+,pr
        mov.l   @r15+,r14
        mov.l   @r15+,r9
        rts
        mov.l   @r15+,r8
        .align 2
L_res:  .long 0x0600a38c
L_str:  .long 0x0604b4a8
L_glp:  .long 0x0604d26c
L_buf:  .long 0x06038308
L_magic: .long 0xA54E4D21
