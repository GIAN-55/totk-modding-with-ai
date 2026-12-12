import re
BASE=0x80019000
pat='08050011f50b40f9'
for base in range(0x80FB0000,0x81000000,0x40000):
    open('pkt.txt','w').write('m%x,%x'%(base,0x40000))
    import time; time.sleep(0.35)
    data=open('rsp.txt','rb').read()
    if data.startswith(b'OK'):
        hx=data[2:].decode()
        i=hx.find(pat)
        if i>=0: print('FOUND at 0x%x'%(base+i//2)); break
        open('rsp.txt','w').write('')
