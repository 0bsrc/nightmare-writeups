# Helithumper RE
 
 * **Category:** Reverse Engineering
 * **Techniques:** Static Analysis (ghidra)

## Overview : What the binary does and output of `file` and `checksec`

 1. Let's run `file rev`. Output:
 ```
 rev: ELF 64-bit LSB pie executable, x86-64, version 1 (SYSV), dynamically linked, interpreter /lib64/ld-linux-x86-64.so.2, BuildID[sha1]=e4dbcb1281821db359d566c68fea7380aeb27378, for GNU/Linux 3.2.0, not stripped
```
 The file is an **ELF** (Executable Linkable Format) : 
 - The file is executable, meaning that it contains instructions and the OS can execute them.
 - The file is linkable: Programs functionalities are splited into different source files and basically every program relies on external libraries. When the program must be compiled all of those external libraries and source files must be sort of united into a functioning single program.

 2. Let's run `pwn checksec rev`. Output:
 ```
 Arch:       amd64-64-little
 RELRO:      Full RELRO
 Stack:      Canary found
 NX:         NX enabled
 PIE:        PIE enabled
 Stripped:   No
 ```

 The command output shows the anti-hacking defenses that are active:
 - **Arch(itecture)** `Arch:       amd64-64-little`
   The program is built for x86_64 processors that uses little-endian.
 - **Relocation Read Only** `RELRO:      Full RELRO`
   RELRO is a security feature that can make the GOT (Global Offset Table, containing the actual addresses of shared libraries functions) and relocations sections as read-only after a program loads (in RAM), so that they cannot be modified, changing the program execution flow.

### RELRO : Relocation Read Only

 Relocation is the process of adjusting addresses of certain locations to their real addresses after the program is loaded into memory.
 
 Shared libraries (pre-compiled machine code loaded into RAM, that is used by multiple programs) is dynamically loaded, meaning their memory addresses changes between execution.

 The program needs to know how to access those shared libraries. It uses the dynamic linker, a program helper that searches for the actual address of those shared libraries functions. The dynamic linker uses relocation sections. These sections contain information such as what is needed to be relocated (the symbol of the function), where the actual address must be saved onto the GOT (the GOT entry) and the relocation type (the type of relocation operation). 

 When the program needs a function, let's say puts, it calls puts<plt> (we already talked about this in the first sections of this repo), that basically is a set of machine code that : jumps in the GOT entry for puts, pushes the relocation section index for puts onto the stack. After that the plt transfer the control to the dynamic linker, that uses the index to jump to the specific relocation entry for puts inside the relocation section (.rela.plt) and uses the entry information to identify puts, resolve its address and update the GOT.

 The dynamic linker can resolve the functions addresses in two way, lazy and eager binding.

 **Lazy binding**:
 The dynamic linker resolves the function each time they are called in the main function. Only the first time a function is needed the dynamic linker resolve its address and update the GOT entry. After that if the function is called other times its address would be accessed from GOT directly, .got.plt. You can imagine .got.plt as a sort of table that would contain the addresses for the resolved functions. Each slot or entry have an address and the .plt uses that address to jump into the specific entry. .got.plt remains writable during lazy binding. why? because the GOT needs to be constantly updated as other functions in the program need to be resolved. 

 **Eager binding**
 Before the main function is executed all required functions are resolved and their address is saved into GOT. Meaning .got.plt doesn't need to remain writable. .got.plt is read only.

 **PARTIAL RELRO**:
 It protects certain regions of memory agains modification after relocation.
 Partial Relro uses lazy binding, so it leaves .got.plt writable, since the dynamic linker could later resolve other functions. 

 **FULL RELRO**:
 It uses eager binding, instead of lazy binding, meaning the dynamic linker resolve the necessary functions before main execution and FULL RELRO makes the got entries corresponding to those functions read only.

  - NX (No-Exec) `NX:         NX enabled`
  Without NX the CPU would blindly execute every single byte as instructions, but thanks to this security feature the it distinguishes between points in memory meant for data storing and others meant for instructions.
  - PIE (Position Independent Executable)
  With PIE, every time the binary is run, it's base address will be at different points in memory. (the offsets, that depends from the base address, for everything remain the same tho).
  - Stripple -> If NO, it means that the symbol table (containing explict name for every function) remains intact, so you can see the name as they are. For example the main function is still "main", and not something like FUN_00101189(in ghidra), or raw addresses, in GDB. 
  
 * **Environment:** Arch Linux (WSL2) - Kernel 6.18.58.1-microsoft-standard-WSL2 x86_64

## Reverse Engineering, Vulnerability : Core functionality and exact bug

 I used Ghidra for Static Analysis. Static Analysis is the process of analysing a binary without executing it.
 The flaw of this system is that the function that validates the input required by the executable (validate function) is quite easy to access.
 
 After using ghidra i searched for "main" in the functions section. As shown earlier this executable is not stripped, meaning in ghidra i literally just had to search for main, instead of expecting something like funxxx...

 Here's how main is presented:
 ```c
 bool main(void)

 {
      char *pcVar1;
      undefined8 uVar2;
      bool bVar3;
      
      pcVar1 = calloc(0x32,1);
      puts(&DAT_00102008);
      __isoc99_scanf(&DAT_0010203b,pcVar1);
      uVar2 = validate(pcVar1);
      bVar3 = (int)uVar2 == 0;
      if (bVar3) {
        puts(&DAT_00102050);
      }
      else {
        puts("Right this way...");
      }
      return bVar3;
 }
 ```

 Let's read the validate function: 

 ```c
 undefined8 validate(char *param_1)

 {
      size_t sVar1;
      undefined8 uVar2;
      long in_FS_OFFSET;
      int local_50;
      int local_48 [14];
      long local_10;
      
      local_10 = *(long *)(in_FS_OFFSET + 0x28);
      local_48[0] = 0x66;
      local_48[1] = 0x6c;
      local_48[2] = 0x61;
      local_48[3] = 0x67;
      local_48[4] = 0x7b;
      local_48[5] = 0x48;
      local_48[6] = 0x75;
      local_48[7] = 0x43;
      local_48[8] = 0x66;
      local_48[9] = 0x5f;
      local_48[10] = 0x6c;
      local_48[0xb] = 0x41;
      local_48[0xc] = 0x62;
      local_48[0xd] = 0x7d;
      sVar1 = strlen(param_1);
      local_50 = 0;
      do {
        if ((int)sVar1 <= local_50) {
          uVar2 = 1;
    LAB_001012b7:
          if (local_10 != *(long *)(in_FS_OFFSET + 0x28)) {
                        /* WARNING: Subroutine does not return */
            __stack_chk_fail();
          }
          return uVar2;
        }
        if ((int)param_1[local_50] != local_48[local_50]) {
          uVar2 = 0;
          goto LAB_001012b7;
        }
        local_50 = local_50 + 1;
      } while( true );
 }
 ```

 This function just compares the input from the user (*param1) with another string, that can be build combining all local_48[0], local_48[1], ..., local_48[13] characters. The compiler doesn't manage to convert the source code exactly as it is to the machine code. For example it would save in memory a string that occupies more than the size of a register in different instructions. For this reason ghidra, seeing data in different instructions doesn't interpret them as a single thing. 

## Flag

 local_47[14] would be  : flag{HuCf_lAb}

## END

 This challenge was cool. To top that i finally installed ghidra and tried to learn about it. Initially i thought the challenge would be much harder, for this reason i spent a lot of time doing research on NX, PIE and so. I didn't want to use ghidra cuz i considered it like cheating, hehe, but without it things would be impossible to solve. Bye bye

