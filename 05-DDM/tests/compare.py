"""Run against an unpacked sonic-net/sonic-platform-common checkout."""
import sys, json, subprocess, math, re, hashlib
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
# Only load EEPROM field modules. Skip chassis initialization (Linux syslog).
import types
package=types.ModuleType('sonic_platform_base')
package.__path__=[str(Path(sys.argv[1]).resolve()/'sonic_platform_base')]
sys.modules['sonic_platform_base']=package
from sonic_platform_base.sonic_xcvr.xcvr_eeprom import XcvrEeprom
from sonic_platform_base.sonic_xcvr.mem_maps.public.sff8472 import Sff8472MemMap
from sonic_platform_base.sonic_xcvr.mem_maps.public.sff8636 import Sff8636MemMap
from sonic_platform_base.sonic_xcvr.mem_maps.public.cmis.cmis import CmisMemMap
from sonic_platform_base.sonic_xcvr.codes.public.sff8472 import Sff8472Codes
from sonic_platform_base.sonic_xcvr.codes.public.sff8636 import Sff8636Codes
from sonic_platform_base.sonic_xcvr.codes.public.cmis import CmisCodes
from sonic_platform_base.sonic_xcvr.fields import consts as c

root=Path(__file__).resolve().parents[1]
fields=dict(zip(('temp','vcc','bias','tx','rx'),('TEMPERATURE','VOLTAGE','TX_BIAS','TX_POWER','RX_POWER')))
def compare(path):
    expected=json.loads(subprocess.check_output(['node',str(root/'cli.js'),str(path)]))
    source=path.read_bytes()
    if path.suffix=='.bin':
        mm=Sff8472MemMap(Sff8472Codes())
        chunks={0:source}
    elif path.suffix=='.hex':
        mm=Sff8636MemMap(Sff8636Codes())
        raw=bytes.fromhex(source.decode())
        chunks={0:raw[:256],512:raw[256:]}
    else:
        mm=CmisMemMap(CmisCodes())
        chunks={0 if k=='lower' else 128*(int(k,16)+1):bytes.fromhex(v) for k,v in json.loads(source)['pages'].items()}
    def reader(offset,size):
        for start,data in chunks.items():
            if start<=offset and offset+size<=start+len(data):
                return bytearray(data[offset-start:offset-start+size])
        return None
    device=XcvrEeprom(reader,None,mm)
    checks=[]
    def check(field,ours,lane=0):
        other=device.read(getattr(c,field+'_FIELD'))
        if isinstance(other,dict):other=list(other.values())[lane-1]
        if isinstance(other,str):other=other.strip()
        ok=ours==other or (isinstance(ours,(float,int)) and isinstance(other,(float,int)) and math.isclose(ours,other,abs_tol=1e-8))
        if not ok:raise AssertionError((path.name,field,lane,ours,other))
        checks.append([field,lane,ours,other])
    for key,f in [('vendor','VENDOR_NAME'),('part','VENDOR_PART_NO'),('serial','VENDOR_SERIAL_NO')]:
        check(f,expected['meta'][key])
    done=set()
    for r in expected['rows']:
        f=fields[r['key']]
        if path.name=='cmis-invalid.json' and f=='TX_BIAS':
            if device.read(c.TX_BIAS_SCALE)!=3 or r['value'] is not None: raise AssertionError('reserved scale')
            if not r['lane'] or r['lane']==1:checks.append(['reserved scale code',0,3,3])
            continue
        check(f,r['value'],r['lane'])
        if f not in done:
            for suffix,x in zip(('HIGH_ALARM','LOW_ALARM','HIGH_WARNING','LOW_WARNING'),r['thresholds'] or [None]*4):
                check(f.replace('TEMPERATURE','TEMP')+'_'+suffix,x)
            done.add(f)
    return {'sha256':hashlib.sha256(source).hexdigest(),'count':len(checks),'checks':checks}
result={}
for path in sorted((root/'samples').iterdir()):
    result[path.name]=compare(path)
    print(path.name,result[path.name]['count'])
print('Total',sum(x['count'] for x in result.values()))
(root/'docs'/'sonic-results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')

from tempfile import TemporaryDirectory
with TemporaryDirectory() as tmp:
    subprocess.run(['node',str(root/'tests'/'sim-frames.js'),tmp],check=True)
    frames={p.name:compare(p) for p in sorted(Path(tmp).iterdir())}
    assert len(frames)==18
    print('Simulation frames',len(frames),'checks',sum(x['count'] for x in frames.values()))
    (root/'docs'/'sonic-sim.json').write_text(json.dumps(frames,ensure_ascii=False,indent=2),encoding='utf-8')


