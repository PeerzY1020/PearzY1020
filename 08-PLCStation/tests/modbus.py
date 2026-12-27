"""Acceptance client. Start station.mjs on a clean session first."""
import csv,time,pathlib
from pymodbus.client import ModbusTcpClient
root=pathlib.Path(__file__).resolve().parents[1]/'runtime'
client=ModbusTcpClient('127.0.0.1',port=15028,timeout=6,retries=0)
assert client.connect()
out=open(root/'trace.csv','w',encoding='utf-8',newline='')
log=csv.writer(out)
log.writerow('tick state alarm step part good bad abort pause clamp dock test OK NG req reply'.split())
checks=[]
seen=set()
def check(label):
    checks.append(label)
    print('PASS',label,flush=True)
def read():
    res=client.read_holding_registers(0,count=68,device_id=1)
    assert not res.isError(),res
    r=res.registers
    for j,idx in enumerate((43,40,3,4,5,6,26,34,35)):
        hi,lo=r[50+2*j:52+2*j]
        assert lo==r[idx]
        n=(hi<<16)|lo
        r[idx]=n if n<2**31 else n-2**32
    log.writerow([r[i] for i in (43,0,1,2,3,4,5,6,7,15,16,17,20,21,34,35)])
    seen.add(r[0])
    assert not(r[20] and r[21]),r
    if r[17]:assert r[11] and r[13] and r[10] and not r[7] and not r[1],r
    if r[20] or r[21]:assert r[14] and r[11] and r[18] and not r[7],r
    if r[1]:assert not any(r[i] for i in (17,18,20,21)),r
    return r
def wait(fn,limit=19):
    until=time.monotonic()+limit
    while time.monotonic()<until:
        r=read()
        if fn(r):return r
        time.sleep(.09)
    raise AssertionError(r)
def cmd(n,reject=False):
    before=read()[40]
    res=client.write_register(100,n,device_id=1)
    assert not res.isError(),res
    assert res.address==100 and res.registers==[n],res
    r=wait(lambda x:x[40]!=before and x[41]==n and x[42]==(2 if reject else 1))
    return r
try:
    time.sleep(2)
    first=wait(lambda r:r[0]==10)
    assert first[3]==0,'Use a fresh, idle session'
    assert client.write_register(0,1,device_id=1).exception_code==2
    assert client.write_register(100,99,device_id=1).exception_code==3
    check('FC03 / FC06, invalid address and illegal command')
    cmd(31);cmd(1);time.sleep(1.5);r=read();assert r[0]==15 and r[3]==0
    check('Empty feed: no phantom part')
    cmd(31);wait(lambda r:r[0]==40);p=cmd(3);time.sleep(1.4);r=read()
    assert r[7] and r[2]==p[2] and r[15:17]==p[15:17] and r[17]==0
    check('Paused timer and axes, test request inhibited')
    cmd(4);r=wait(lambda r:r[0]==10)
    assert r[4:7]==[1,0,0] and r[30]==0 and r[34]==r[35]
    check('Resume and OK bin, signed Tx and handshake')
    for mode,reason in [(23,1),(24,3)]:
        cmd(mode);cmd(1);r=wait(lambda r:r[0]==10)
        assert r[30]==reason and r[5]==mode-22 and r[27]>32767
        check('NG bin reason '+str(reason))
    for fault,alarm in [(11,101),(12,102),(14,103),(13,104),(15,105)]:
        cmd(fault);cmd(1);r=wait(lambda r:r[0]==90)
        assert r[1]==alarm and r[4:6]==[1,2],r
        cmd(6,True);cmd(7);r=read();assert r[0]==90
        cmd(6);s=wait(lambda r:r[0]==10)
        assert s[15:17]==[0,0] and s[6]==r[6]+1 and not s[9] and s[1]==0
        check('E%d latched, reset blocked, ordered recovery, isolated part'%alarm)
    # Signal-suppression injections stay armed before the target step so the
    # 50 ms PLC scan cannot pass the step before the Modbus poll observes it.
    for fault,alarm,target in [(16,106,60),(17,107,70),(18,108,75)]:
        wait(lambda x:x[0]==10 and x[8]==0 and x[36]==0)
        cmd(22);cmd(fault);cmd(1)
        r=wait(lambda x:x[0]==target)
        r=wait(lambda x:x[0]==90)
        assert r[1]==alarm and r[4:6]==[1,2],r
        assert r[34] and r[35]==r[34],r
        cmd(6,True);cmd(7);r=read();assert r[0]==90
        cmd(6);s=wait(lambda x:x[0]==10)
        assert s[15:17]==[0,0] and s[6]==r[6]+1 and not s[9] and s[1]==0
        check('E%d feedback suppression, latched timeout, reset and part isolation'%alarm)
    baseline=read()
    cmd(22);cmd(2)
    wait(lambda r:r[4]>baseline[4] and r[3]>baseline[3],limit=60)
    cmd(5);r=wait(lambda x:x[0]==10,limit=60)
    assert r[4]>=baseline[4]+1 and r[5]==baseline[5] and r[6]==baseline[6],r
    check('Continuous feed and stop after current part')
    assert {10,15,18,20,30,40,50,60,70,75,80,90}.issubset(seen),seen
    check('Observed production steps and mutual exclusion across samples')
    cmd(21)
    print('FINAL',r,'\nSTATES',sorted(seen))
    (root/'acceptance.txt').write_text('\n'.join('PASS '+s for s in checks)+'\nStates '+str(sorted(seen))+'\nFinal registers '+str(r)+'\n',encoding='utf-8')
finally:
    out.close();client.close()
