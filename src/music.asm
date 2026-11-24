\ ******************************************************************
\ *	music.asm (beebasm) - the music on the host: vgm-player-bbc's VGI
\ *	player (v3), assembled at &2000 in host main RAM, with its 2 KB ring.
\ *	The tune (space-trip-beeb tools/sn/push.py's push.vgi, KC's 2026-11-24
\ *	SN version of Push.mod) sits at &8000 in sideways bank 4, its last
\ *	bytes running on into HAZEL at &C000 (ACCCON Y): both paged in only
\ *	while the player runs, in the host's VSync event (tools/build.py
\ *	splits it: TUNEA for *SRLOAD, TUNEB for the host to copy).
\ *	Entry points (fixed, host.6502 calls them):
\ *	  &2000 music_init   A, X, Y: as vgm_init (ring page; tune lo, hi)
\ *	  &2003 music_tick   one 50 Hz frame
\ ******************************************************************

ORG &A0
GUARD &A4
INCLUDE "D:/beeb/mine/vgm-player-bbc/lib/vgiplayer.h.asm"

ORG &2000
GUARD &3000
.start
    jmp vgm_init
    jmp vgm_update
INCLUDE "D:/beeb/mine/vgm-player-bbc/lib/vgiplayer.asm"
ALIGN 256
.ring
    SKIP VGI_NUM_STREAMS * 256
.end
SAVE "build/MUSIC", start, end
PRINT "MUSIC &", ~start, "-&", ~end, " ring &", ~ring
