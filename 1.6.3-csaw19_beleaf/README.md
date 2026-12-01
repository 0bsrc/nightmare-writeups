# CSAW_2019_Beleaf

 * **Category:** Reverse Engineering
 * **Techniques:** **

## Overview : What the binary does and output of `file` and `checksec`

 `file beleaf`:
 ```
 beleaf: ELF 64-bit LSB pie executable, x86-64, version 1 (SYSV), dynamically linked, interpreter /lib64/ld-linux-x86-64.so.2, for GNU/Linux 3.2.0, BuildID[sha1]=6d305eed7c9bebbaa60b67403a6c6f2b36de3ca4, stripped
 ```

 It's an ELF file, and we have execution permission.

 Let's execute the binary:

 ```
 ./beleaf          
 Enter the flag
 >>> I don't know
 Incorrect!
 ```
 Let's execute `pwn checksec beleaf`:
 ```text
 Arch:     amd64-64-little
 RELRO:    Full RELRO
 Stack:    Canary found
 NX:       NX enabled
 PIE:      PIE enabled
 ```
* **Environment:** Arch Linux(WSL2)

## Reverse Engineering and Vulnerability : Core functionality and exact bug

 Let's do a static analysis of the file, with ghidra. This binary is stripped, meaning that no symbol table in loaded. Indeed, in the "functions" section we cannot see the human-readable names for functions, such as "main", but we see different strange names. Ghidra gave main the name FUN_001008a1.

---
 **Digression (Just a curiosity driven research)**

 I was curious about how i could refer to the functions inside GDB. Ghidra assign the functions their names based on their position in memory. They are labels that Ghidra itself gives the functions, meaning they cannot be clearly used outside of ghidra.

 I cannot really come up with any idea regarding how to refer to the functions in GDB, so i did some research on google and learned how it works: 

 - I already knew that instructions and data in a binary occupy a certain position, an offset, that depends from the base of the binary and that is fixed. 
   When PIE is not enabled the binary is not randomly loaded into RAM, and both GDB and ghidra follows the conventional base address, which are 0x00400000 for x86_64 systems and 0x08048000 for x86 systems.

 - When the binary is stored in a random way in memory (PIE enabled) actually it's the base address for that binary that is loaded randomly into memory. The position of every instructions and data in that binary relative to the base address remains the same. For example the main function can always be at position 0x1901 from the start of the binary, even if the base address changes continuesly (just an example).

   When PIE is enabled ghidra assign the base address the value 0x00100000, meaning that every function and instructions will be at address 0x00100000 + offset. By default ASLR would load the program in memory in a random way, but GDB makes things easier disabling it and by selecting a dummy base address: 0x555555554000 on x86_64 systesm (on other systems it might be different).

 NEW INSTRUCTIONS LEARNED:
 - `starti` -> makes sure gdb actually loads the program in RAM (when you do `gdb program_name` the program still remains in storage) and stop at the first instruction.
 - `info proc mappings` -> Prints a sort of virtual map of the memory.

 After executing the second function we can see that the start address is actually 0x0000555555400000

 That means that the name FUN_001008a1 used for referencing to the main function in ghidra is obtained with this operation: 0x00100000 + 0x08a1, where 0x08a1 is the offset of the main operation. In order to refer to the main function in gdb i just have to take the dummy base address from gdb and add the offset of main. The main function, in GDB, is at address 0x0000555555400000 + 0x08a1 

 To access that address we can do one of these:
 - `b *(0x0000555555400000 + 0x08a1)`
 - `pie breakpoint 0x8a1` (just specify the offset)

---

 Ghidra FUN_001008a1 (main) function content:

 ```c
 undefined8 FUN_001008a1(void)

 {
  size_t sVar1;
  long lVar2;
  long in_FS_OFFSET;
  ulong local_b0;
  char local_98 [136];
  long local_10;
  
  local_10 = *(long *)(in_FS_OFFSET + 0x28);
  printf("Enter the flag\n>>> ");
  __isoc99_scanf(&DAT_00100a78,local_98);
  sVar1 = strlen(local_98);
  if (sVar1 < 0x21) {
    puts("Incorrect!");
                    /* WARNING: Subroutine does not return */
    exit(1);
  }
  for (local_b0 = 0; local_b0 < sVar1; local_b0 = local_b0 + 1) {
    lVar2 = FUN_001007fa((int)local_98[local_b0]);
    if (lVar2 != *(long *)(&DAT_003014e0 + local_b0 * 8)) {
      puts("Incorrect!");
                    /* WARNING: Subroutine does not return */
      exit(1);
    }
  }
  puts("Correct!");
  if (local_10 != *(long *)(in_FS_OFFSET + 0x28)) {
                    /* WARNING: Subroutine does not return */
    __stack_chk_fail();
  }
  return 0;
 }

 ```
 
 ### First Section: The Input


 The main function ask for an input from the user:
 ```c
 printf("Enter the flag\n>>> ");
 __isoc99_scanf(&DAT_00100a78,local_98);
 ```

 `__isoc99_scanf()` function is the calling definition of the c function used by glibc (GNU C library, standard C library used on basically every linux systems). From what i've understood there have been different c versions: C89, C99, C11, C17 and C23. Even though there are new different c versions the C99 is particularly important and famous because it was the version that made C actually modern and portable among different compilers.

 The `__isoc99_scanf()` function takes two parameters : &DAT\_00100a78 is the address of the format string ("%s" in this case). While local_98 is the destination buffer, meaning where the input value will be stored at. Note: &DAT\_00100a78 is just the name invented by ghidra(this binary is stripped, so the original human readable names are unknown).

 ### Second Section: Input Validation

 The code section we're interested in is this one:
 ```c
 for (local_b0 = 0; local_b0 < sVar1; local_b0 = local_b0 + 1) {
  lVar2 = FUN_001007fa((int)local_98[local_b0]);
  if (lVar2 != *(long *)(&DAT_003014e0 + local_b0 * 8)) {
    puts("Incorrect!");
                    /* WARNING: Subroutine does not return */
    exit(1);
  }
 }
 ```

 This section contains a `for` loop. The counter start from 0, all the way up to sVar1-1, where `sVar1 = strlen(local_98)`, meaning sVar1 is the number of characters from our input. This loop will select every character from our input and do these operations:

 - `lVar2 = FUN_001007fa((int)local_98[local_b0]);` lVar2 contains the output from the function FUN_001007fa, whose parameter is the integer value of a character from local\_98.

 


## Exploitation Strategy
## Exploit script
## Flag
