; Educational pseudo-disassembly, not directly assemblable
; target: 79, 120, 225, 210, 147, 199, 40, 30
mov ebx, 0x31
add ebx, 0x29
xor ecx, ecx
xor edx, edx
cmp len, 8
jne fail
loop: movzx eax, byte [input+ecx]
push eax
call transform
cmp al, byte [target+ecx]
jne fail
pop eax
imul eax, ecx+1
add edx, eax
inc ecx
cmp ecx, 8
jl loop
cmp edx, 2462
jne fail
jmp success
transform: xor al, bl
rol al, 3
add al, cl
add al, 7
ret
fail: halt
success: halt
