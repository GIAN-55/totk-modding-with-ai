import socket,struct,time,os,sys,threading,queue

HOST,PORT='127.0.0.1',6543
CMDF=r'C:/tmp/dbg/cmd.txt'; RESF=r'C:/tmp/dbg/res.txt'

class RSP:
    def __init__(self):
        while True:
            try:
                self.s=socket.create_connection((HOST,PORT),timeout=60); break
            except Exception:
                time.sleep(1)
        self.s.settimeout(None); self.buf=b''; self.lock=threading.Lock()
        self.async_q=queue.Queue()
        threading.Thread(target=self._reader,daemon=True).start()
    def _reader(self):
        try:
            while True:
                c=self.s.recv(8192)
                if not c: break
                self.buf+=c
                while True:
                    i=self.buf.find(b'#')
                    if i<0 or len(self.buf)<i+3: break
                    pkt=self.buf[1:i]; self.buf=self.buf[i+3:]
                    if pkt[:1].isdigit() and b':' in pkt[:4]:
                        pkt=pkt[pkt.find(b':')+1:]
                    self.async_q.put(pkt)
        except Exception: pass
    def _send(self,data):
        cs=sum(data)&0xff
        self.s.sendall(b'$'+data+b'#'+bytes(f'{cs:02x}','ascii'))
    def cmd(self,data,timeout=60):
        with self.lock:
            while not self.async_q.empty():
                try: self.async_q.get_nowait()
                except: break
            self._send(data)
            try: self.s.sendall(b'+')
            except: pass
            return self.async_q.get(timeout=timeout)
    def cont(self):
        with self.lock:
            while not self.async_q.empty():
                try: self.async_q.get_nowait()
                except: break
            self._send(b'c')
    def wait_stop(self,timeout=None):
        return self.async_q.get(timeout=timeout)
    def stop(self):
        self.s.sendall(b'\x03')
        return self.async_q.get(timeout=10)
    def read_mem(self,a,n):
        r=self.cmd(b'm'+f'{a:x},{n:x}'.encode())
        if r.startswith(b'E'): return None
        return bytes.fromhex(r.decode())
    def bp(self,a,on=True,kind=4):
        t='Z1' if on else 'z1'
        return self.cmd(f'{t},{a:x},{kind:x}'.encode())
    def wp(self,a,size=4,on=True):
        t='Z2' if on else 'z2'
        return self.cmd(f'{t},{a:x},{size:x}'.encode())

g=RSP()
open(RESF,'w').write('connected\n')
g.cont()   # let it boot
open(RESF,'a').write('continued\n')

while True:
    time.sleep(0.05)
    if not os.path.exists(CMDF): continue
    try:
        line=open(CMDF).read().strip(); os.remove(CMDF)
    except: continue
    if not line: continue
    try:
        parts=line.split()
        op=parts[0]
        if op=='m':      r=g.read_mem(int(parts[1],16),int(parts[2],16))
        elif op=='bp':   r=g.bp(int(parts[1],16))
        elif op=='rbp':  r=g.bp(int(parts[1],16),on=False)
        elif op=='wp':   r=g.wp(int(parts[1],16),int(parts[2],16) if len(parts)>2 else 4)
        elif op=='rwp':  r=g.wp(int(parts[1],16),int(parts[2],16) if len(parts)>2 else 4,on=False)
        elif op=='c':    g.cont(); r=b'ok-continued'
        elif op=='stop': r=g.stop()
        elif op=='wait': r=g.wait_stop(timeout=int(parts[1]) if len(parts)>1 else 300)
        elif op=='q':    r=g.cmd(parts[1].encode())
        elif op=='raw':  r=g.cmd(parts[1].encode())
        else: r=b'unknown'
        out=r.hex() if isinstance(r,bytes) else str(r)
        open(RESF,'a').write(f'[{op}] {out}\n')
    except Exception as e:
        open(RESF,'a').write(f'ERR {e}\n')
