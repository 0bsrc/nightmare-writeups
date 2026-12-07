# TAMU' 19 : pwn1

 * **Category:** pwn
 * **Techniques:** stack buffer overflow

## Overview :

 Let's execute `file boi`. Output:
 ```
 boi: ELF 64-bit LSB executable, x86-64, version 1 (SYSV), dynamically linked, interpreter /lib64/ld-linux-x86-64.so.2, for GNU/Linux 2.6.32, BuildID[sha1]=1537584f3b2381e1b575a67cba5fbb87878f9711, not stripped
 ```
 The file is an ELF file, meaning an executable and linkable format file, meaning a binary file that contain instructions that will be executed by the CPU, the program is meant for x86_64 (64 bits) systems. The linker is a dynamically one, meaning that during compilation the program leaves placeholders instead of the actual addresses for some data and when the program is then loaded into memory the dynamically linker relocate them by using relocation sections. The program is not stripped, meaning that the symbol table is intact.

 Let's execute `pwn checksec boi`. Output:
 ```
 Arch:       amd64-64-little
 RELRO:      Partial RELRO
 Stack:      Canary found
 NX:         NX enabled
 PIE:        No PIE (0x400000)
 Stripped:   No
 ```

 1. RELRO (Relocation Section Read Only)

 RELRO is a security feature that makes some portion of memory read only in order to secure the program data. There are two types of RELRO:
 - PARTIAL RELRO

* **Environment:** Ubuntu 22.04 (`glibc 2.35`)

## Reverse Engineering, Vulnerability : Core functionality and exact bug
## Exploitation Strategy
## Exploit script
## Flag
