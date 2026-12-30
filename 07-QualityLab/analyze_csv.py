"""Independent CSV analysis. Never infer measurement approval or limits from observations."""
import argparse,csv,json
from pathlib import Path
import numpy as np
from quality import capability
from build import serial

def read_groups(path,column):
    seen=set()
    result=[]
    with Path(path).open(encoding='utf-8-sig',newline='') as source:
        reader=csv.DictReader(source)
        fields=reader.fieldnames or []
        if len(set(fields))!=len(fields):
            raise ValueError('Duplicate CSV column')
        if not {'case','group','within',column}.issubset(fields):
            raise ValueError('Missing required CSV column')
        for i,r in enumerate(reader):
            if (int(r['group']),int(r['within']))!=(1+i//5,1+i%5):
                raise ValueError('Expected ordered groups 1..N with within 1..5')
            case=r['case'].strip()
            if not case or case in seen: raise ValueError('Duplicate or empty case')
            seen.add(case)
            result.append(float(r[column]))
    if len(result)%5 or not 130<=len(result)<=5000:
        raise ValueError('Expected 26..1000 complete subgroups')
    return np.array(result).reshape(-1,5)

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('input',type=Path)
    cli.add_argument('--column',required=True)
    cli.add_argument('--ref',type=int,required=True)
    cli.add_argument('--lsl',type=float)
    cli.add_argument('--usl',type=float,required=True)
    cli.add_argument('--msa-approved',action='store_true',help='Only after an independent gauge review')
    cli.add_argument('--out',type=Path)
    args=cli.parse_args()
    x=read_groups(args.input,args.column)
    result=capability(x,args.ref,args.lsl,args.usl,args.msa_approved)
    result.update(column=args.column,msa_approved=args.msa_approved)
    data=json.dumps(result,ensure_ascii=False,default=serial,allow_nan=False,indent=2)
    if args.out:
        with args.out.open('x',encoding='utf-8') as f: f.write(data)
    else: print(data)
