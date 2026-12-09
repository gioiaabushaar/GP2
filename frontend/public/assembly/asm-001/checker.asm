; Educational x86-style pseudocode; len is a virtual input length.
; target: 0x79, 0x72, 0x6f, 0x62, 0x64, 0x0
cmp len, 6
jne failure
mov ecx, 0
loop:
movzx eax, byte [input+ecx]
xor eax, 0x37
cmp al, byte [target+ecx]
jne failure
inc ecx
cmp ecx, 6
jl loop
jmp success
failure: ret
success: ret
