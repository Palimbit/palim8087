; SPDX-License-Identifier: GPL-3.0-or-later
; DOS 3+, 8086. Reserve 256 KiB for one module and ZIP growth.
bits 16
cpu 8086
org 100h
mov ah,36h
xor dl,dl
int 21h
cmp ax,0ffffh
je failure
mul cx
or dx,dx
jnz enough
mul bx
cmp dx,4
jb full
enough:
mov ax,4c00h
int 21h
full:
mov ax,4c02h
int 21h
failure:
mov ax,4c04h
int 21h
