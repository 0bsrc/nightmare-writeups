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

 This section contains a `for` loop. The counter start from 0, all the way up to sVar1-1, where `sVar1 = strlen(local_98)`, where sVar1 is the number of characters from our input. This loop will select every character from our input (`localb0 = 0,1,...,sVar1-1`) and do these operations:

 - `lVar2 = FUN_001007fa((int)local_98[local_b0]);` lVar2 contains the output from the function FUN_001007fa, whose parameter is the integer value of the selected (`local_98[localb0]`) character.
 - `lVar2 != *(long *)(&DAT_003014e0 + local_b0 * 8)` IF STATEMENT: lVar2 is compared with the value stored in the address `(long *)(&DAT_003014e0 + local_b0 * 8)`. If they are different we get an `Incorrect` output. Otherwise the loop continues until the last character.

 1. If `localb0 = 0` then -> `(&DAT_003014e0 + 0 * 8)` = `&DAT_003014e0`
    This address is at offset `003014e0 - 0x00100000 = 0x002014e0` and from this point start the sequence of the 21 values of size 8B.

    To analyse the value at that address we can use the command `x/a`:
    ```
    gef➤  x/a (0x0000555555400000+0x002014e0)
    0x5555556014e0: 0x1
    ```
    It automatically selects 8 bytes in memory starting from that calculated address.

    Why? Because we examined that passed value as an address, and an address is the value of a pointer and a pointer in x86_64 systems have a size of 8 Bytes.

 2. Let's execute the command x/21a which examine the following 21 groups of 8 Bytes from the first address: 
    ```c
    gef➤  x/21a (0x0000555555400000+0x2014e0)
    0x5555556014e0: 0x1     0x9
    0x5555556014f0: 0x11    0x27
    0x555555601500: 0x2     0x0
    0x555555601510: 0x12    0x3
    0x555555601520: 0x8     0x12
    0x555555601530: 0x9     0x12
    0x555555601540: 0x11    0x1
    0x555555601550: 0x3     0x13
    0x555555601560: 0x4     0x3
    0x555555601570: 0x5     0x15
    0x555555601580: 0x2e
    ```

    The values in order, in decimal, are: [1, 9, 17, 39, 2, 0, 18, 3, 8, 18, 9, 18, 17, 1, 3, 19, 4, 3, 5, 21, 46]
    Those values were obtained executing: `x/21gd (0x0000555555400000+0x2014e0)` where g stands for giant word (4*WORD_SIZE = 4 * 2 = 8 Bytes) and d stands for decimal format.
 
    Basically :
    - `lVar2 = FUN_001007fa((int)local_98[0])` MUST BE equal to 1
    - `lVar2 = FUN_001007fa((int)local_98[1])` MUST BE equal to 9
    ...
    - `lVar2 = FUN_001007fa((int)local_98[20])` MUST BE equal to 46

    If only one of those values are different then we automatically get the "Incorrect" message.

 ### FOURTH SECTION: The BOSS: FUN_001007fa()

 Content (From ghidra):
 ```c
 long FUN_001007fa(char param_1)

 {
  long lVar1;
  
  lVar1 = 0;
  while ((lVar1 != -1 && ((int)param_1 != *(int *)(&DAT_00301020 + lVar1 * 4)))) {
    if ((int)param_1 < *(int *)(&DAT_00301020 + lVar1 * 4)) {
      lVar1 = lVar1 * 2 + 1;
    }
    else if (*(int *)(&DAT_00301020 + lVar1 * 4) < (int)param_1) {
      lVar1 = (lVar1 + 1) * 2;
    }
  }
  return lVar1;
 }
 ```

 I discovered after some research this thing is called "Binary Tree". Need to know more.

## Exploitation Strategy
## Exploit script
## Flag
