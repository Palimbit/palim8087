; SPDX-License-Identifier: GPL-3.0-or-later
; Original 8086 DOS observation runner. No 8087 arithmetic oracle is embedded.
; Each case is bound to the host manifest by a CRC of its compiled input record.
bits 16
cpu 8086
org 100h
%include "suite_config.inc"

start:
    push cs
    pop ds
    push cs
    pop es
    cld
    mov word [control_probe],0a55ah
    fninit
    fnstcw [control_probe]
    call guard_delay
    mov ax,[control_probe]
    and ax,01fbfh
    cmp ax,003bfh
    je .present
    mov dx,missing_message
    call print_z
    call flush_output
    mov ax,04c01h
    int 21h
.present:
    mov ah,30h
    int 21h
    mov [dos_version],ax
    int 11h
    mov [equipment],ax
    mov dx,header
    call print_z
    mov ax,PROBE_CASE_COUNT
    call print_word
    call comma
    mov ax,cs
    call print_word
    call comma
    mov ax,[dos_version]
    call print_word
    call comma
    mov ax,[equipment]
    call print_word
    call newline
    mov dx,columns
    call print_z
    mov si,case_data
    mov word [remaining],PROBE_CASE_COUNT
.case_loop:
    mov ax,[si]
    mov [case_id],ax
    mov ax,[si+2]
    mov [case_cw],ax
    mov al,[si+4]
    mov [case_flags],al
    mov al,[si+5]
    mov [stack_count],al
    mov al,[si+6]
    mov [memory_count],al
    mov al,[si+7]
    mov [capture_count],al
    mov al,[si+8]
    mov [code_count],al
    xor ax,ax
    mov al,[stack_count]
    mov bx,ax
    shl ax,1
    shl bx,1
    shl bx,1
    shl bx,1
    add ax,bx
    add ax,9
    xor bx,bx
    mov bl,[memory_count]
    add ax,bx
    mov bl,[code_count]
    add ax,bx
    mov cx,ax
    mov bx,si
    add bx,ax
    mov [next_case],bx
    call crc_record
    mov [case_crc],ax
    add si,9
    mov [payload_pointer],si
    ; Populate every physical payload with a known normal anchor, then empty
    ; the tags. This makes retained empty-register contents useful observations.
    fninit
    fwait
    mov si,anchor_data
    mov cx,8
.anchors:
    fld tword [si]
    fwait
    add si,10
    loop .anchors
    fninit
    fwait
    mov si,[payload_pointer]
    xor cx,cx
    mov cl,[stack_count]
    jcxz .stack_ready
.stack:
    fld tword [si]
    fwait
    add si,10
    loop .stack
.stack_ready:
    mov ax,0a55ah
    mov di,mem_in
    mov cx,64
    rep stosw
    mov di,mem_out
    mov cx,64
    rep stosw
    mov di,env_before
    mov cx,7
    rep stosw
    mov di,save_after
    mov cx,47
    rep stosw
    mov di,mem_in
    xor cx,cx
    mov cl,[memory_count]
    rep movsb
    mov di,op_buffer
    xor cx,cx
    mov cl,[code_count]
    rep movsb
    mov byte [di],0c3h
    fnclex
    fwait
    fldcw [case_cw]
    fwait
    mov byte [case_status],0
    mov word [pit_start],0ffffh
    mov word [pit_end],0ffffh
    pushf
    cli
    test byte [case_flags],1
    jz .untimed_start
    call read_pit
    mov [pit_start],ax
.untimed_start:
    call op_buffer
    test byte [case_flags],1
    jz .untimed_end
    ; The builder only enables this path for defined, fully masked cases.
    fwait
    call read_pit
    mov [pit_end],ax
.untimed_end:
    call guard_delay
    mov cx,256
.poll:
    ; Sentinel is BUSY with IR clear, never a false completed/trapped status.
    mov word [poll_status],08000h
    fnstsw [poll_status]
    call poll_delay
    test word [poll_status],00080h
    jnz .completed
    test word [poll_status],08000h
    jz .completed
    loop .poll
    mov byte [case_status],1
    mov byte [any_timeout],1
    fninit
    call guard_delay
    mov word [control_probe],0a55ah
    mov word [recovery_status],08000h
    fnstcw [control_probe]
    fnstsw [recovery_status]
    call guard_delay
    mov ax,[control_probe]
    and ax,01fbfh
    cmp ax,003bfh
    jne .recovery_failed
    test word [recovery_status],08080h
    jz .completed
.recovery_failed:
    mov byte [case_status],3
    mov byte [fatal_probe],1
    jmp .restore_cpu
.completed:
    ; No WAIT occurs between an unmasked operation and FNCLEX. IEM stays set
    ; for these cases, and maskable CPU interrupts stay disabled in this window.
    fnstenv [env_before]
    call guard_delay
    fnclex
    fwait
    fldcw [default_cw]
    fwait
    fnsave [save_after]
    fwait
.restore_cpu:
    popf
    call print_row
    cmp byte [io_error],0
    jne .io_exit
    cmp byte [fatal_probe],0
    jne .fatal_exit
    mov si,[next_case]
    dec word [remaining]
    jz .finished
    jmp .case_loop
.finished:
    call flush_output
    cmp byte [io_error],0
    jne .io_exit
    fninit
    mov ax,04c00h
    cmp byte [any_timeout],0
    je .exit
    mov ax,04c02h
.exit:
    int 21h
.fatal_exit:
    call flush_output
    mov ax,04c01h
    int 21h
.io_exit:
    mov ax,04c03h
    int 21h

guard_delay:
    push cx
    mov cx,1024
.loop:
    loop .loop
    pop cx
    ret
poll_delay:
    push cx
    mov cx,16
.loop:
    loop .loop
    pop cx
    ret
read_pit:
    ; Counter-0 latch/read only. Mode/divisor are not reprogrammed or inferred.
    xor al,al
    out 43h,al
    in al,40h
    mov ah,al
    in al,40h
    xchg al,ah
    ret
crc_record:
    push si
    push bx
    push cx
    mov ax,0ffffh
.byte:
    xor ah,[si]
    inc si
    mov bl,8
.bit:
    shl ax,1
    jnc .no_xor
    xor ax,01021h
.no_xor:
    dec bl
    jnz .bit
    loop .byte
    pop cx
    pop bx
    pop si
    ret
print_row:
    mov ax,[case_id]
    call print_word
    call comma
    mov ax,[case_crc]
    call print_word
    call comma
    mov ax,[case_cw]
    call print_word
    call comma
    mov ax,[poll_status]
    call print_word
    call comma
    mov al,[case_status]
    call print_byte
    call comma
    mov ax,[pit_start]
    call print_word
    call comma
    mov ax,[pit_end]
    call print_word
    call comma
    mov di,env_before
    mov cx,14
    call print_blob
    call comma
    mov di,save_after
    mov cx,94
    call print_blob
    call comma
    mov di,mem_out
    xor cx,cx
    mov cl,[capture_count]
    call print_blob
    call newline
    ret
print_blob:
    jcxz .done
.loop:
    mov al,[di]
    call print_byte
    inc di
    loop .loop
.done:
    ret
print_z:
    push si
    mov si,dx
.loop:
    lodsb
    or al,al
    jz .done
    call emit_char
    jmp .loop
.done:
    pop si
    ret
comma:
    mov al,','
    call emit_char
    ret
newline:
    mov al,13
    call emit_char
    mov al,10
    call emit_char
    ret
print_word:
    push ax
    mov al,ah
    call print_byte
    pop ax
    call print_byte
    ret
print_byte:
    push ax
    push bx
    push cx
    mov bl,al
    mov cl,4
    shr al,cl
    and al,15
    call print_nibble
    mov al,bl
    and al,15
    call print_nibble
    pop cx
    pop bx
    pop ax
    ret
print_nibble:
    add al,'0'
    cmp al,'9'
    jbe .digit
    add al,7
.digit:
    call emit_char
    ret
emit_char:
    push ax
    push bx
    mov bx,[output_length]
    mov [output_buffer+bx],al
    inc bx
    mov [output_length],bx
    cmp bx,1024
    jb .done
    call flush_output
.done:
    pop bx
    pop ax
    ret
flush_output:
    push ax
    push bx
    push cx
    push dx
    mov cx,[output_length]
    jcxz .done
    mov bx,1
    mov dx,output_buffer
    mov ah,40h
    int 21h
    jc .failed
    cmp ax,[output_length]
    je .written
.failed:
    mov byte [io_error],1
.written:
    mov word [output_length],0
.done:
    pop dx
    pop cx
    pop bx
    pop ax
    ret

header db 'PALIM8087_SUITE_V1,',SUITE_ID,',',MODULE_TAG,',',0
columns db 'case,crc16,cw,poll_sw,status,pit_start,pit_end,env_le,save_le,memory_le',13,10,0
missing_message db 'PALIM8087_SUITE_V1: compatible 8087 initialization not detected',13,10,0
align 2
default_cw dw 003ffh
control_probe dw 0
recovery_status dw 0
dos_version dw 0
equipment dw 0
case_id dw 0
case_cw dw 0
case_crc dw 0
next_case dw 0
payload_pointer dw 0
remaining dw 0
poll_status dw 0
pit_start dw 0
pit_end dw 0
output_length dw 0
case_flags db 0
stack_count db 0
memory_count db 0
capture_count db 0
code_count db 0
case_status db 0
any_timeout db 0
fatal_probe db 0
io_error db 0
align 2
mem_in times 128 db 0
mem_out times 128 db 0
env_before times 14 db 0
save_after times 94 db 0
op_buffer times 33 db 090h
output_buffer times 1024 db 0
anchor_data:
%include "suite_anchors.inc"
case_marker db 'P87_CASES_BEGIN'
case_data:
%include "suite_cases.inc"
case_end_marker db 'P87_CASES_END'
