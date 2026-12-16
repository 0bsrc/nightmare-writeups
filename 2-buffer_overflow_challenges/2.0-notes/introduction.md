# What really is Binary Exploitation

## Definition

Binary exploitation is the process of discovering a system vulnerabilities and using them to get access to classified information, to do authentication bypasses or to cause a Remote Code Execution (RCE).

**Vocabulary** 
- Classified Information -> Sensitive data whose permissions to access is restricted to authorized individuals.
- Authentication Bypass -> The process of obtaining access to data without providing valid credentials
- RCE -> Code execution on another machine

## Stack Buffer Overflow

A type of Binary Exploitation is Stack Buffer overflow, meant to exploit vulnerabilities in stack in order to get access to certain data, or to cause execution of code even if it was not meant to.

When a function is called through the `call function_address` the return address, meaning the address pointing to the next instruction after the function ends, is pushed onto the stack. By modifying that value a malicious individual can ensure that other code is executed.

Example with explanation:
```nasm
; Caller (in this case the vuln function is called inside main)
main:
    call vuln              ; 1. Pushes address of `xor  eax, eax` (push next_instruction_address) onto the stack, jumps to vuln (the call instruction do both things)
    xor  eax, eax          ; Normal continuation 
    ret

; Vulnerable function
vuln:
    push rbp               ; 2. Saves caller's base pointer (8 bytes) on the stack
    mov  rbp, rsp          ; 3. Align rbp and rsp to the same address

    sub  rsp, 16           ; 4. Reserves 16 bytes for the buffer local buffer: buf[16] at [rbp-16]

    lea  rdi, [rbp-16]     ; 1st arg to gets: pointer to buf. Calculates the address rbp-16 and moves it to rdi. Address of the buffer. Size = 16
    call gets              ; 5. `gets` will only get the buffer as argument. It keeps reading until it finds a '\n' (when you press ENTER) or EOF

    leave                  ; 6. Restores rsp = rbp (basically do `mov rsp, rbp`, then pops saved rbp (of the previous function, main)
    ret                    ; 7. Pops top of stack (saved RIP) into RIP (it basically does `pop rip`) and jumps there

; Function that was never supposed to run
win:
    ; ... prints flag / spawns shell ...
    ret

```

**BUG with the gets function calling**

The gets function input is meant to be only 16 bytes. If the user puts more than that then the addresses will flood UPWARD, modifying the saved rbp and rip.
After that the `leave` and `ret` instructions do this:
- `leave`\
    `mov rsp, rbp` -> Align rsp to rbp\
    `pop rbp` -> *should* pop the previous function base pointer. But this portion of memory was corrupted by data flooding
- `ret`\
    `pop rip` -> *should* pop the previously pushed next instruction address into the rip register and then jump there, but that portion of data was modified because the `gets` bug caused the flooding of data.

Basically, in order to modify the previously pushed rbp and rip we need to give the `gets` function 16Bytes + 8Bytes + 8Bytes = 32Bytes of data. The first 16Bytes are needed because it's the amount of data that the stack reserved for the gets buffer. The other 8Bytes are for flooding the rbp and the rip. This is valid only if we're in a 64bits system, where registers have a fixed size of 8Bytes.

## Analysis

Trying to analyse the program at path : resources/introduction

There are two files: `source.c` and `vuln`
`source.c` contains the source code. `vuln` is the executable obtained

Let's compile source.c, ensuring that no pie and no NX security features are applied: 
`gcc source.c -o vuln -no-pie -fno-stack-protector -z execstack -m32 -std=gnu89`

- `-no-pie` -> Disables PIE
- `-fno-stack-protector` -> Disables stack canaries
- `-z execstack` -> Makes the stack segment executable (disables NX). Normally the stack is not exeuctable, for security reasons. This allows the cpu to execute data in stack as code.
- `-m32` -> targets 32-bit systems 
- `-std=gnu89`
    `gets` was removed from stdio in C11 and deprecated in C89/C90. In order to make sure stdio covers it, `-std=gnu89` is needed. It tells the compiler to compile the program using rules of ANSI C standard (c89 / c90).
  *It's safer using`fgets()` instead of `gets()` because the former allows to specify, besides the buffer itself, also the expected size of the buffer and the channel. `fgets()` stops after reading `sizeof(buffer)-1` characters or after reading a new line character ('\n') or if it teaches an EOF line. After that it places a '\0' character that ends the read string. If the user input has a size bigger than sizeof(buffer)-1 the rest of the bytes will wait in the channel buffer. (only stderr is unbuffered)*

    *Since `gets()` is deprecated in C89/C90, even after including `-std=gnu89`, compilation still causes warnings.*

**radare2** : `r2 -d -A vuln`
-d -> debugger mode
-A -> Execute the executable with 'aaa' as argument

Inside radare2 we can use:
- `s address(or function name)` -> This command `seeks` that address or function name. Basically it moves there.
- `pdf` -> print disassembly function

We can do both : `s main; pdf`. Output:

```nasm
┌ 24: int main (int argc, char **argv, char **envp);
│           0x080491bf      55             push ebp
│           0x080491c0      89e5           mov ebp, esp
│           0x080491c2      83e4f0         and esp, 0xfffffff0
│           0x080491c5      e80d000000     call sym.__x86.get_pc_thunk.ax
│           0x080491ca      052a2e0000     add eax, 0x2e2a
│           0x080491cf      e8b2ffffff     call sym.unsafe
│           0x080491d4      90             nop
│           0x080491d5      c9             leave
└           0x080491d6      c3             ret
```

**Output Analsys**
- `call sym.__x86.get_pc_thunk.ax` -> this is a function that compilers in 32-bits system using PIC(Position Independent Code) use to store the next instruction address into the eax register. These systems don't have any way to read the eip directly. The call instruction pushes onto the stack the next instruction address, while the function basically does:
```nasm
mov eax, [esp]  ; Copy the return address from the top of the stack into EAX
ret             ; Return to the caller, pop the return address and then jumps to it.
```
*Note: In radare2 `sym` just indicates that the symbol name specified later comes from the binary itself*
- `add eax, 0x2e2a` -> add `0x2e2a` to `eax`, why tho??\
    The address calculated after the addition in instruction `0x080491ca` is `0x080491ca + 0x2e2a = 0x0804bff4`

    Let's analyse the program segments mapping in memory with this command (in radare2): `iS`
  
****


