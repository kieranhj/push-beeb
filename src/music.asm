\ ******************************************************************
\ *	music.asm (beebasm) - the music on the host: vgm-player-bbc's VGI
\ *	player (v3), assembled at &2000 in host main RAM; its 2 KB ring in HAZEL at &C100.
\ *	The tune (space-trip-beeb tools/sn/push.py's push.vgi, KC's 2026-11-24
\ *	SN version of Push.mod) sits at &8000 in sideways bank 4, its last
\ *	bytes running on into HAZEL at &C000 (ACCCON Y): both paged in only
\ *	while the player runs, in the host's VSync event (tools/build.py
\ *	splits it: TUNEA for *SRLOAD, TUNEB for the host to copy).
\ *	Entry points (fixed, host.6502 calls them):
\ *	  &2000 music_init   A, X, Y: as vgm_init (ring page; tune lo, hi);
\ *	                     also takes IRQ1V for the bass (flags kept)
\ *	  &2003 music_tick   one 50 Hz frame (in the VSync event: IRQs off)
\ *	The SOFT bass (decision 5; space-trip-beeb tools/sn/push_disc.asm's,
\ *	its SOFT mode fixed): a filter on the player's sn_write holds tone 3,
\ *	its volume, the noise and its volume; after each frame, where the
\ *	stream sets periodic noise clocked by tone 3 (the bass), tone 3 is
\ *	parked at N = 1 and the User VIA's T1 toggles its volume every 60 N us
\ *	(a square wave at the note, 4 dB over the noise's level); elsewhere
\ *	the held writes go through as the stream says.
\ ******************************************************************

ORG &A0
GUARD &A4
INCLUDE "D:/beeb/mine/vgm-player-bbc/lib/vgiplayer.h.asm"

IRQ1V    = &0204
USR_T1CL = &FE64
USR_T1CH = &FE65
USR_T1LL = &FE66
USR_T1LH = &FE67
USR_ACR  = &FE6B
USR_IFR  = &FE6D
USR_IER  = &FE6E

ORG &2000
GUARD &3000
.start
    jmp init
    jmp tick
INCLUDE "D:/beeb/mine/vgm-player-bbc/lib/vgiplayer.asm"

.init
{
    php : sei
    pha
    lda #&4C : sta sn_write          \ sn_write -> JMP filter
    lda #lo(filter) : sta sn_write + 1
    lda #hi(filter) : sta sn_write + 2
    lda IRQ1V : sta old_irq
    lda IRQ1V + 1 : sta old_irq + 1
    lda #lo(irq) : sta IRQ1V
    lda #hi(irq) : sta IRQ1V + 1
    lda USR_ACR : and #&3F : ora #&40 : sta USR_ACR \ T1 free-run, no PB7
    lda #&40 : sta USR_IER           \ (T1's interrupt goes on with the bass)
    pla
    plp
    jmp vgm_init
}

.tick
    jsr vgm_update
\ After each frame: tone 3, its volume, the noise and its volume - the SOFT bass, or the stream's
.commit
{
    lda sh_nctl : cmp #3 : beq bass  \ periodic noise clocked by tone 3: the bass
    jmp plain
.bass
    lda #&FF : jsr chip              \ the noise is silent
    lda sh_t2hi : asl a : asl a : asl a : asl a
    ora sh_t2lo : sta n15            \ n15 = N, tone 3's period (10 bits)
    lda sh_t2hi : lsr a : lsr a : lsr a : lsr a : sta n15 + 1
    lda n15 : sta tmp : lda n15 + 1 : sta tmp + 1   \ tmp = N
    \ tone 3 parked at N = 1; T1 toggles its volume every 60 N us (latch 60 N - 2)
    lda sh_v3 : cmp #15 : beq ls     \ 4 dB over the noise's level (a full square: louder)
    sec : sbc #2 : bcs ls : lda #0
.ls sta att
    lda #&C1 : jsr chip : lda #0 : jsr chip
    lda att : ora #&D0 : sta bass_on
    asl tmp : rol tmp + 1 : asl tmp : rol tmp + 1   \ tmp = 4 N
    ldx #6                           \ n15 = 64 N
.m64 asl n15 : rol n15 + 1 : dex : bne m64
    sec                              \ tmp = 64 N - 4 N - 2
    lda n15 : sbc tmp : sta tmp
    lda n15 + 1 : sbc tmp + 1 : sta tmp + 1
    sec
    lda tmp : sbc #2 : sta tmp
    lda tmp + 1 : sbc #0 : sta tmp + 1
    lda soft_on : bne running
    lda tmp : sta USR_T1LL : sta USR_T1CL
    lda tmp + 1 : sta USR_T1LH : sta USR_T1CH       \ (starts it)
    lda #&C0 : sta USR_IER           \ T1's interrupt on
    lda #1 : sta soft_on
    rts
.running
    lda tmp : sta USR_T1LL           \ the next half cycle's length, without a restart
    lda tmp + 1 : sta USR_T1LH
    rts
    \ no bass this frame: what the stream says
.plain
    jsr soft_off
    lda sh_t2lo : ora #&C0 : jsr chip
    lda sh_t2hi : jsr chip
    lda sh_v2 : ora #&D0 : jsr chip
    lda n_dirty : bne wn
    lda sh_nctl : cmp chip_nctl : beq vn
.wn lda sh_nctl : sta chip_nctl : ora #&E0 : jsr chip
    lda #0 : sta n_dirty
.vn lda sh_v3 : ora #&F0 : jmp chip
}

.soft_off
{
    lda soft_on : beq out
    lda #&40 : sta USR_IER           \ T1's interrupt off
    lda #0 : sta soft_on : sta bass_phase
.out
    rts
}

\ A to the SN76489, as the player's own sn_write does it, with interrupts off. Clobbers X.
.chip
{
    php : sei
    bit chip_bit7 : beq data         \ a latch byte: remembered for the bass interrupt
    sta last_latch
.data
    ldx #255 : stx &FE43
    sta &FE4F
    inx : stx &FE40
    lda &FE40 : ora #8 : sta &FE40
    plp
    rts
}

\ The player's writes. Keeps Y, clobbers X, returns A non-zero (sn_write's contract).
.filter
{
    bpl data
    pha
    lsr a : lsr a : lsr a : lsr a : and #7 : sta latch
    pla
    ldx latch
    cpx #4 : bcc out                 \ tones 1-2 and their volumes: through
    beq t2lo
    cpx #5 : beq v2
    cpx #6 : beq nz
    and #15 : sta sh_v3 : bpl held   \ 7: the noise's volume
.v2 and #15 : sta sh_v2 : bpl held
.nz and #7 : sta sh_nctl
    lda #1 : sta n_dirty : bne held
.t2lo
    and #15 : sta sh_t2lo : bpl held
.data
    ldx latch
    cpx #4 : bcc out
    and #63 : sta sh_t2hi            \ only tone 3's period comes as data
.held
    lda #&FF
    rts
.out
    jsr chip
    lda #&FF
    rts
}

\ The bass: T1 every half cycle, tone 3's volume toggled. The MOS has saved A in &FC. The flag
\ is tested against the enable (a disabled timer still sets its flag); anything else chains on.
.irq
{
    lda USR_IFR : and USR_IER : and #&40 : beq chain
    sta USR_IFR
    lda #255 : sta &FE43
    lda bass_phase : eor #1 : sta bass_phase
    beq off
    lda bass_on : bne wr
.off
    lda #&DF
.wr sta &FE4F
    lda #0 : sta &FE40
    lda &FE40 : ora #8 : sta &FE40
    \ that write latched tone 3's volume; the foreground may be between a latch byte and its
    \ data byte: send its latch byte again so the data byte goes where it was meant to
    lda last_latch : sta &FE4F
    lda #0 : sta &FE40
    lda &FE40 : ora #8 : sta &FE40
    lda &FC
    rti
.chain
    jmp (old_irq)
}

.latch      EQUB 0
.sh_t2lo    EQUB 15
.sh_t2hi    EQUB 63
.sh_v2      EQUB 15
.sh_nctl    EQUB 0
.sh_v3      EQUB 15
.n_dirty    EQUB 0
.chip_nctl  EQUB &FF
.last_latch EQUB &9F
.chip_bit7  EQUB &80
.att        EQUB 15
.n15        EQUW 0
.tmp        EQUW 0
.soft_on    EQUB 0
.bass_on    EQUB &DF
.bass_phase EQUB 0
.old_irq    EQUW 0
.end
SAVE "build/MUSIC", start, end
PRINT "MUSIC &", ~start, "-&", ~end, " (its ring: HAZEL &C100, host.6502)"
