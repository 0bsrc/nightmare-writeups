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
-A -> Analyse All -> Analyse binart and figure out its structure 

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

**Output Analysis**
- `call sym.__x86.get_pc_thunk.ax` -> this is a function that compilers in 32-bits system using PIC(Position Independent Code) use to store the next instruction address into the eax register. These systems don't have any way to read the eip directly. The call instruction pushes onto the stack the next instruction address, while the function basically does:
```nasm
mov eax, [esp]  ; Copy the return address from the top of the stack into EAX
ret             ; Return to the caller, pop the return address and then jumps to it.
```
*Note: In radare2 `sym` just indicates that the symbol name specified later comes from the binary itself*
- `add eax, 0x2e2a` -> add `0x2e2a` to `eax`, why tho??\
    The address calculated after the addition in instruction `0x080491ca` is `0x080491ca + 0x2e2a = 0x0804bff4`

Let's analyse that address: 
- `iS` (for sections) `iSS` (for segments)
- gdb counterpart: `info files` (or `info target`) and `info proc mappings`

Let's execute `iS`. The output at line 23 is:
`23  0x00002ff4   0x18 0x0804bff4   0x18 -rw- 0x3   PROGBITS    .got.plt`
- `23` is the index
- `0x00002ff4` is the offset
- `0x18` is the size in disk
- `0x0804bff4` is the virtual address (we can see that PIE is disabled as `0x08048000` is the base address that is used by 32-bit x86 Linux systems)
- `0x18` is the size in RAM
- `0x3` -> section flags (`sh_flags`)

  `0x1` (`SHF_WRITE`) -> writable  
  `0x2` (`SHF_ALLOC`) -> is actually loaded into RAM  
  `0x4` (`SHF_EXECINSTR`) -> contains machine instructions  

  `0x3 = 0x1 + 0x2` -> So that memory region is writable and is loaded into RAM

- `PROGBITS` -> indicates the section contains real bytes of the program stored physically on disk.

The value we got earlier, `0x0804bff4`, as we just saw, is the virtual address for the `.got.plt` table.

Even after all this, the `sym.unsafe` function is still called without needing the value saved in `eax`. All of this process is done by GCC every time a non-leaf function (a function that calls other functions, even recursively) is compiled on 32-bit x86 Linux systems, in case the function might need to access globals or call external functions that DO need the GOT. `sym.unsafe` doesn't need the GOT to be called because it's an internal function defined in our binary rather than a shared library.

**Let's analyse `sym.unsafe`**

Let's execute: `r2 -d vuln`

Issues: I had some issues from the start analysing this file in radare2 because I would run `r2 vuln`, while I needed to run `r2 -d vuln` instead.

- `r2 -d vuln` -> Asks the kernel to initialize a real process, the same thing that happens when you use GDB. In this way the program is mapped into RAM. With this configuration you can use:

  - `dcu main` - Run until `main` and pause (like GDB's `start`).
  - `aaa` - Scan the binary and figure out its structure (Analyse all).
  - `ds` - Step one real CPU instruction (like `si`).
  - `dso` - Step over a function call (like `ni`).
  - `dc` - Continue running normally (like `c`).
  - `dr` - Print all general registers.
  - `dr register_name` - Print a specific register.
  - `drr` - Print all registers + dereference pointers.
   
Let's execute `s main; pdf`

Then, `s sym.unsafe; pdf`: 
```nasm
┌ 57: sym.unsafe ();
│ afv: vars(2:sp[0x8..0x34])
│           0x08049186      55             push ebp
│           0x08049187      89e5           mov ebp, esp
│           0x08049189      53             push ebx
│           0x0804918a      83ec34         sub esp, 0x34
│           0x0804918d      e82effffff     call sym.__x86.get_pc_thunk.bx
│           0x08049192      81c3622e0000   add ebx, 0x2e62
│           0x08049198      83ec0c         sub esp, 0xc
│           0x0804919b      8d8314e0ffff   lea eax, [ebx - 0x1fec]
│           ;-- eip:
│           0x080491a1 ●    50             push eax
│           0x080491a2      e8a9feffff     call sym.imp.puts           ; int puts(const char *s)
│           0x080491a7      83c410         add esp, 0x10
│           0x080491aa      83ec0c         sub esp, 0xc
│           0x080491ad      8d45d0         lea eax, [var_30h]
│           0x080491b0      50             push eax
│           0x080491b1      e88afeffff     call sym.imp.gets           ; char *gets(char *s)
│           0x080491b6      83c410         add esp, 0x10
│           0x080491b9      90             nop
│           0x080491ba      8b5dfc         mov ebx, dword [var_4h]
│           0x080491bd      c9             leave
└           0x080491be      c3             ret
```
After executing `db 0x080491a1; dc; drr`, we see that the `eax` register contains the value `"Overflow me"`. This is the argument that will be passed to the function `sym.imp.puts`.

This instruction: `0x080491b1      e88afeffff     call sym.imp.gets` calls the function `gets`, which was deprecated in C99 and removed completely from C starting from C11. This function is meant for reading data, but doesn't specify the expected size for that data, which is why it's easily exploitable for a buffer overflow.

This instruction `0x080491ad      8d45d0         lea eax, [var_30h]` saves the address for `var_30h` (that means `ebp - 0x30`, so it occupies 48 Bytes before the ebp) inside `eax`, that is then pushed onto the stack. The pushed address will be used as parameter for the sym.imp.gets function.

Considering the stack grows downward it's mapped like this:
`
ebp+0x10 -> Third function argument
ebp+0xc -> Second function argument
ebp+0x8 -> First function argument
ebp+0x4 -> saved return address pointer
ebp       | This is the expected space the input data is expected to occupy
ebp-0x30  |
`

Let's set a breakpoint at instruction `0x08049189`. Then let's see the ebp register content, with `dr ebp` and we get `0xffe46a78`. That means that the ebp pointer contains that address. That is the base address of the stack frame.

There is data, starting from that address. Let's analyse it: `px @ 0xffd5e708`. Output:
```
0xffd5e708  18e7 d5ff d491 0408 0000 0000 e4e7 d5ff  ................
0xffd5e718  a0cc f8f7 4086 d1f7 0100 0000 e4e7 d5ff  ....@...........
0xffd5e728  ece7 d5ff 0000 0000 2c2e f3f7 0100 0000  ........,.......
0xffd5e738  e4e7 d5ff 8d90 0408 2034 f3f7 14dd f8f7  ........ 4......
0xffd5e748  a096 f3f7 0100 0000 2c2e f3f7 2c2e f3f7  ........,...,...
0xffd5e758  fcbe 0408 a0cc f8f7 da32 7a8c ca7a b884  .........2z..z..
0xffd5e768  0000 0000 0000 0000 0000 0000 9483 0408  ................
0xffd5e778  c9bf f6f7 00ec eca7 40db f8f7 2c2e f3f7  ........@...,...
0xffd5e788  0000 0000 9e87 d1f7 741a f5f7 fcbe 0408  ........t.......
0xffd5e798  0000 0000 00d0 f8f7 0000 0000 405d f6f7  ............@]..
0xffd5e7a8  1d87 d1f7 f4bf 0408 0100 0000 6090 0408  ............`...
0xffd5e7b8  0000 0000 8890 0408 8d90 0408 0100 0000  ................
0xffd5e7c8  e4e7 d5ff 0000 0000 0000 0000 e071 f5f7  .............q..
0xffd5e7d8  dce7 d5ff 3800 0000 0100 0000 3906 d6ff  ....8.......9...
0xffd5e7e8  0000 0000 4006 d6ff 5406 d6ff 8a06 d6ff  ....@...T.......
0xffd5e7f8  bc06 d6ff c706 d6ff d806 d6ff e806 d6ff  ................
```

Let's try overflowing that address. We can give the `gets()` function as input a data that is 48(expected)+4 Bytes of data, in order to occupy both the expected space and 4B from ebp.

Let's, set a breakpoint exactly after the gets() function with `db 0x080491b6` and then let's continue the execution of the program with `dc` :
```
[0x08049186]> db 0x080491b6
[0x08049186]> dc
Overflow me
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAABBBB
```

Let's analyse that memory again: `px @ 0xffd5e708`. Output:

```nasm
0xffd5e708  4242 4242 0091 0408 0000 0000 e4e7 d5ff  BBBB............
0xffd5e718  a0cc f8f7 4086 d1f7 0100 0000 e4e7 d5ff  ....@...........
0xffd5e728  ece7 d5ff 0000 0000 2c2e f3f7 0100 0000  ........,.......
0xffd5e738  e4e7 d5ff 8d90 0408 2034 f3f7 14dd f8f7  ........ 4......
0xffd5e748  a096 f3f7 0100 0000 2c2e f3f7 2c2e f3f7  ........,...,...
0xffd5e758  fcbe 0408 a0cc f8f7 da32 7a8c ca7a b884  .........2z..z..
0xffd5e768  0000 0000 0000 0000 0000 0000 9483 0408  ................
0xffd5e778  c9bf f6f7 00ec eca7 40db f8f7 2c2e f3f7  ........@...,...
0xffd5e788  0000 0000 9e87 d1f7 741a f5f7 fcbe 0408  ........t.......
0xffd5e798  0000 0000 00d0 f8f7 0000 0000 405d f6f7  ............@]..
0xffd5e7a8  1d87 d1f7 f4bf 0408 0100 0000 6090 0408  ............`...
0xffd5e7b8  0000 0000 8890 0408 8d90 0408 0100 0000  ................
0xffd5e7c8  e4e7 d5ff 0000 0000 0000 0000 e071 f5f7  .............q..
0xffd5e7d8  dce7 d5ff 3800 0000 0100 0000 3906 d6ff  ....8.......9...
0xffd5e7e8  0000 0000 4006 d6ff 5406 d6ff 8a06 d6ff  ....@...T.......
0xffd5e7f8  bc06 d6ff c706 d6ff d806 d6ff e806 d6ff  ................
```
As you can see the last 4 Bytes (`BBBB`) actually did occupy ebp.
This is an example of buffer overflow.
