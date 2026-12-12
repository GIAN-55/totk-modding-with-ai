import socket,sys,struct

class RSP:
    def __init__(self,host='127.0.0.1',port=6543):
        self.s=socket.create_connection((host,port),timeout=30)
        self.s.settimeout(30)
        self.buf=b''
    def _recv_pkt(self):
        while True:
            st=self.buf.find(b'$')
            if st>0: self.buf=self.buf[st:]
            if st==0:
                i=self.buf.find(b'#')
                if i>=0 and len(self.buf)>=i+3:
                    pkt=self.buf[1:i]; self.buf=self.buf[i+3:]
                    if pkt[:1].isdigit() and b':' in pkt[:4]:
                        pkt=pkt[pkt.find(b':')+1:]
                    return pkt
            try:
                c=self.s.recv(8192)
            except socket.timeout: return None
            if not c: raise ConnectionError('stub closed')
            self.buf+=c
    def _send(self,data):
        cs=sum(data)&0xff
        self.s.sendall(b'$'+data+b'#'+bytes(f'{cs:02x}','ascii'))
    def cmd(self,data,retries=3):
        for _ in range(retries):
            self._send(data)
            pkt=self._recv_pkt()
            if pkt is not None:
                # send ack
                try: self.s.sendall(b'+')
                except: pass
                return pkt
        return None
    def read_mem(self,addr,n):
        r=self.cmd(b'm'+f'{addr:x},{n:x}'.encode())
        if r is None or r.startswith(b'E'): return None
        return bytes.fromhex(r.decode())
    def write_mem(self,addr,data):
        r=self.cmd(b'M'+f'{addr:x},{len(data):x}:'.encode()+data.hex().encode())
        return r
    def regs(self):
        r=self.cmd(b'g')
        if r and not r.startswith(b'E'):
            return [struct.unpack('<Q',bytes.fromhex(r.decode())[i*8:i*8+8])[0] for i in range(len(r)//16)]
        return r
    def cont(self):
        self.s.sendall(b'$c#63')
        self.s.sendall(b'+')
        return self._recv_pkt()
    def stop(self):
        self.s.sendall(b'\x03')
        return self._recv_pkt()
    def step(self):
        r=self.cmd(b's'); return r
    def bp_set(self,addr,kind=4):
        return self.cmd(f'Z1,{addr:x},{kind:x}'.encode())
    def bp_del(self,addr,kind=4):
        return self.cmd(f'z1,{addr:x},{kind:x}'.encode())
    def wp_set(self,addr,size=4,write=True):
        t='Z2' if write else 'Z3'
        return self.cmd(f'{t},{addr:x},{size:x}'.encode())
    def wp_del(self,addr,size=4,write=True):
        t='z2' if write else 'z3'
        return self.cmd(f'{t},{addr:x},{size:x}'.encode())
    def query(self,q):
        return self.cmd(q)

if __name__=='__main__':
    g=RSP()
    print('attached, halt reason:',g.cmd(b'?'))
    mm=g.query(b'qXfer:memory-map:read::0,2000')
    print('memmap:',mm[:500] if mm else mm)
