; SPDX-License-Identifier: GPL-3.0-or-later
; Original DOS .COM diagnostic. 8086/8088 integer ISA and original 8087 only.
; Writes CSV to standard output; does not create files, program hardware ports,
; measure the FPU clock or identify its stepping. Starts/ends with FNINIT.
bits 16
cpu 8086
org 100h
%include "cases.inc"

start:
    push cs
    pop ds
    cld
    mov word [control_probe],0a55ah
    ; Both commands are self-synchronizing CU operations. No WAIT is issued
    ; until a compatible initialization word has actually reached memory.
    fninit
    fnstcw [control_probe]
    mov cx,0400h
.detect_delay:
    loop .detect_delay
    mov ax,[control_probe]
    and ax,01fbfh
    cmp ax,003bfh
    je .present
    jmp no_fpu
.present:
    mov dx,header
    call print_text
    mov si,case_data
    mov word [case_index],0
.case_loop:
    mov byte [rounding_index],0
.round_loop:
    xor ax,ax
    mov al,[rounding_index]
    mov cl,10
    shl ax,cl
    or ax,003ffh
    mov [control_word],ax
    mov byte [variant],0
.variant_loop:
    fninit
    fldcw [control_word]
    fwait
    fld tword [si]
    fwait
    cmp byte [variant],0
    je .already_prepared
    frndint
    fwait
.already_prepared:
    fnclex
    fwait
    mov word [bcd_result],0a55ah
    mov word [bcd_result+2],0a55ah
    mov word [bcd_result+4],0a55ah
    mov word [bcd_result+6],0a55ah
    mov word [bcd_result+8],0a55ah
    fbstp tword [bcd_result]
    fwait
    fnstsw [status_word]
    fwait
    call print_row
    inc byte [variant]
    cmp byte [variant],2
    jne .variant_loop
    inc byte [rounding_index]
    cmp byte [rounding_index],4
    jne .round_loop
    add si,10
    inc word [case_index]
    cmp word [case_index],PROBE_CASE_COUNT
    jae .done
    jmp .case_loop
.done:
    fninit
    mov ax,04c00h
    int 21h
no_fpu:
    mov dx,missing
    call print_text
    mov ax,04c01h
    int 21h

print_text:
    mov ah,9
    int 21h
    ret
print_comma:
    push ax
    push dx
    mov dl,','
    mov ah,2
    int 21h
    pop dx
    pop ax
    ret
print_hex_nibble:
    push ax
    push dx
    mov dl,al
    add dl,'0'
    cmp dl,'9'
    jbe .digit
    add dl,7
.digit:
    mov ah,2
    int 21h
    pop dx
    pop ax
    ret
print_hex_byte:
    push ax
    push bx
    push cx
    mov bl,al
    mov cl,4
    shr al,cl
    and al,15
    call print_hex_nibble
    mov al,bl
    and al,15
    call print_hex_nibble
    pop cx
    pop bx
    pop ax
    ret
print_hex_word:
    push ax
    mov al,ah
    call print_hex_byte
    pop ax
    call print_hex_byte
    ret
print_row:
    push ax
    push bx
    push cx
    push dx
    push di
    mov ax,[case_index]
    call print_hex_word
    call print_comma
    mov ax,[control_word]
    call print_hex_word
    call print_comma
    mov al,[variant]
    call print_hex_byte
    call print_comma
    lea di,[si+9]
    mov cx,10
.input:
    mov al,[di]
    call print_hex_byte
    dec di
    loop .input
    call print_comma
    mov di,bcd_result+9
    mov cx,10
.output:
    mov al,[di]
    call print_hex_byte
    dec di
    loop .output
    call print_comma
    mov ax,[status_word]
    call print_hex_word
    mov dx,newline
    call print_text
    pop di
    pop dx
    pop cx
    pop bx
    pop ax
    ret

header db 'PALIM8087_BCD_V1',13,10
       db 'case,cw,variant,input80_be,bcd80_be,sw',13,10,'$'
missing db 'PALIM8087_BCD_V1: compatible 8087 initialization not detected',13,10,'$'
newline db 13,10,'$'
control_probe dw 0
control_word dw 003ffh
status_word dw 0
case_index dw 0
rounding_index db 0
variant db 0
bcd_result times 10 db 0
case_data:
    incbin "cases.bin"
