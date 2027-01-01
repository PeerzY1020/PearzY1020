/* Offline DDM decoder. All page addresses are absolute within the selected page. */
'use strict';
const DDM = (() => {
  const protocols = ['SFF-8472','SFF-8636','CMIS'];
  const keys = ['temp','vcc','bias','tx','rx'];
  const labels = ['模块温度','供电电压','偏置电流','发射光功率','接收光功率'];
  const limits = ['高告警','低告警','高预警','低预警'];
  const idNames = {3:'SFP / SFP+',12:'QSFP',13:'QSFP+',17:'QSFP28',24:'QSFP-DD',25:'OSFP',26:'SFP-DD',27:'DSFP',30:'QSFP+ CMIS',31:'SFP-DD CMIS',32:'SFP+ CMIS'};
  const hex = n => n.toString(16).padStart(2,'0').toUpperCase();
  const signed = n => n >= 32768 ? n-65536 : n;
  function toDbm(mw) {
    if(!Number.isFinite(mw)||mw<0) throw Error('光功率必须为非负有限数');
    return mw===0 ? -Infinity : 10*Math.log10(mw);
  }
  function toMw(dbm) {
    if(dbm===-Infinity) return 0;
    const mw=10**(dbm/10);
    if(!Number.isFinite(dbm)||!Number.isFinite(mw)||mw===0) throw Error('dBm 超出转换范围');
    return mw;
  }
  function fromHex(s) {
    if(typeof s!=='string') throw Error('需要十六进制文本');
    const out=[];
    for(let line of s.split(/\r?\n/)) {
      line=line.split(/[#|]/)[0].trim();
      if(!line) continue;
      const m=line.match(/^(?:0x)?([0-9a-f]{1,8})\s*:\s*/i);
      if(m) {
        if(parseInt(m[1],16)!==out.length) throw Error('HEX 行地址不连续，请从 0000 顺序排列');
        line=line.slice(m[0].length).trim();
      }
      for(const item of line.split(/[\s,]+/)) {
        const h=item.replace(/^0x/i,'');
        if(!/^(?:[a-f0-9]{2})+$/i.test(h)) throw Error('HEX 字节非法或不完整');
        for(let j=0;j<h.length;j+=2) out.push(parseInt(h.slice(j,j+2),16));
      }
    }
    return Uint8Array.from(out);
  }
  function bytes(x) {
    if(x instanceof Uint8Array) return x;
    if(typeof x==='string') return fromHex(x);
    if(Array.isArray(x)&&x.every(n=>Number.isInteger(n)&&n>=0&&n<=255)) return Uint8Array.from(x);
    throw Error('页数据须为 HEX 字符串或 0–255 整数数组');
  }
  function read(data,name='dump.bin') {
    const b=bytes(data);
    if(b.length>1048576) throw Error('单文件限 1 MB');
    if(/\.(bin|rom|eeprom)$/i.test(name)) return b;
    const text=new TextDecoder('utf-8',{fatal:true}).decode(b).trim();
    return /\.json$/i.test(name)||text.startsWith('{') ? JSON.parse(text) : fromHex(text);
  }
  function unpack(input,selection,issues) {
    const obj=input && typeof input==='object'&&!Array.isArray(input)&&!(input instanceof Uint8Array);
    const raw=obj?null:bytes(input);
    const p={};
    if(obj) {
      if(!input.pages||typeof input.pages!=='object') throw Error('JSON 缺少 pages 对象');
      for(const [key,v] of Object.entries(input.pages)){
        if(!['lower','00','01','02','03','11','A0','A2'].includes(key)) throw Error('未知页名 '+key);
        p[key]=bytes(v);
        if(!key.startsWith('A')&&key!=='lower'&&p[key].length===256) {
          if(key==='00'&&input.pages.lower==null)p.lower=p[key].slice(0,128);
          p[key]=p[key].slice(128);
        }
        if(!p[key].length||p[key].length>(key.startsWith('A')?256:128)) throw Error(key+' 页大小错误');
      }
    }
    const first=raw??p.A0??p.lower;
    if(!first?.length) throw Error('缺少起始数据，需要 A0 或 lower');
    if(first.every(v=>v===255)||first.every(v=>v===0)) throw Error('起始数据全为 00 或 FF，无法识别有效模块');
    const id=first[0];
    const auto=id===3?protocols[0]:[12,13,17].includes(id)?protocols[1]:idNames[id]?protocols[2]:null;
    const protocol=selection==='auto'?(input.protocol==='SFF'?protocols[0]:input.protocol??auto):selection;
    if(!protocols.includes(protocol)) throw Error('无法识别协议，标识符 0x'+hex(id)+'，请检查文件或手选协议');
    if(!auto||protocol!==auto) issues.push('标识符 0x'+hex(id)+' 与所选协议不匹配，请核对内存布局');
    const sfp=protocol===protocols[0], cmis=protocol===protocols[2];
    if(raw){
      if(sfp) {
        if(raw.length>512) throw Error('SFP 最多 512 字节，请按 A0 + A2 排列');
        p.A0=raw.slice(0,256);
        if(raw.length>256)p.A2=raw.slice(256);
        if(raw.length===256) issues.push('256 字节按完整 A0 处理，双 128 字节请用 JSON 明确区分 A0 与 A2');
      } else {
        // Compact upper pages, or contiguous QSFP pages 00..03.
        const order=cmis?['lower','00','01','02','11']:raw.length>384?['lower','00','01','02','03']:['lower','00','03'];
        if(raw.length>640) throw Error('超出紧凑布局，非连续页请转为 JSON');
        order.forEach((k,i)=>{if(raw.length>128*i) p[k]=raw.slice(i*128,128*i+128)});
      }
    }
    if(!p[sfp?'A0':'lower']||Object.keys(p).some(k=>k.startsWith('A')!==sfp)) throw Error('页名与协议不符');
    if(obj&&input.lanes!=null&&(!cmis||!Number.isInteger(input.lanes)||input.lanes<1||input.lanes>8)) throw Error('仅 CMIS 可通过 lanes 指定 1–8 条连续媒体通道');
    return {p,id,protocol,sfp,cmis};
  }
  function decode(input,selection='auto',displayUnit='dBm'){
    // A report lists decoded lane IDs. Only an explicit input override is a lane count.
    // Recompute readings, flags and active media lanes from the actual bytes.
    if(input?.pages&&Array.isArray(input.lanes)&&protocols.includes(input.meta?.protocol)&&Array.isArray(input.rows)){
      input={pages:input.pages,protocol:input.meta.protocol,lanes:input.laneCountOverride};
    }
    const issues=[],rows=[];
    const {p,id,protocol,sfp,cmis}=unpack(input,selection,issues);
    const warn=s=>{if(!issues.includes(s))issues.push(s)};
    const base=k=>k==='lower'||k.startsWith('A')?0:128;
    const byte=(k,a)=>p[k]?.[a-base(k)];
    const word=(k,a)=>byte(k,a+1)==null?null:byte(k,a)*256+byte(k,a+1);
    const at=(k,a)=>k+(k==='lower'?'':'h')+' ['+a+'–'+(a+1)+']';
    function ascii(k,a,n){
      if(byte(k,a+n-1)==null){warn(k+' 身份信息不完整');return null}
      const arr=p[k].slice(a-base(k),a-base(k)+n);
      if(arr.some(v=>v<32||v>126)||arr.every(v=>v===32)) warn(k+' ['+a+'] 字符为空或非标准 ASCII');
      return String.fromCharCode(...arr).replace(/[^\x20-\x7e]/g,'�').trim()||null;
    }
    function checksum(k,start,end){
      if(byte(k,end)==null) return;
      const sum=p[k].slice(start-base(k),end-base(k)).reduce((a,b)=>a+b,0)&255;
      if(sum!==byte(k,end))warn(k+' ['+end+'] 校验和不符，需复核原始页');
    }
    const infoPage=sfp?'A0':'00';
    const [vendor,part,serial]= (sfp?[20,40,68]:cmis?[129,148,166]:[148,168,196]).map(a=>ascii(infoPage,a,16));
    if(!cmis){
      const a=sfp?0:128;
      checksum(infoPage,a,a+63);checksum(infoPage,a+64,a+95);
      if(sfp)checksum('A2',0,95);
      else if(byte('00',128)!=null&&byte('00',128)!==id) warn('上下页标识符不一致');
    }
    const meta={vendor,part,serial,protocol,id,form:idNames[id]||'未知',calibration:'内部校准'};
    // Threshold order is high alarm, low alarm, high warning, low warning.
    function metric(i,lane,k,a,t,start,flagPairs,{scale=1,convert=x=>x,disabled=false,noThreshold=false}={}){
      const divisor=[256,10000,500/scale,10000,10000][i];
      const val=x=>{
        if(x==null||disabled)return null;
        const r=convert(i===0?signed(x):x)/divisor;
        return Number.isFinite(r)&&(i===0||r>=0)?r:null;
      };
      const raw=word(k,a), value=val(raw);
      const thresholdRaw=limits.map((_,j)=>noThreshold?null:word(t,start+2*j));
      let thresholds=thresholdRaw.map(val);
      let reason=null;
      if(disabled) reason=disabled;
      else if(raw==null)reason='缺少读数';
      else if(value==null)reason='校准结果无效';
      if(!disabled&&raw===65535&&i!==0)warn(at(k,a)+' 为 FFFF，请确认是否为填充值');
      const [ha,la,hw,lw]=thresholds;
      if(thresholds.some(x=>x==null)||!(ha>=hw&&hw>=lw&&lw>=la&&ha>la)){
        if(!disabled&&!noThreshold) warn(at(t,start)+(thresholdRaw.includes(null)?' 阈值缺失':' 阈值无效或次序错误'));
        thresholds=null;
      }
      const flags=[];
      if(flagPairs&&!disabled) flagPairs.forEach(([page,addr,bit],j)=>{
        const b=byte(page,addr);
        if(b==null)warn(page+' 告警标志不完整');
        else if(b&(1<<bit)) flags.push(limits[j]);
      });
      let comparison=null;
      if(value!=null&&thresholds) comparison=value>ha?limits[0]:value<la?limits[1]:value>hw?limits[2]:value<lw?limits[3]:'正常';
      const rank=s=>s?.includes('告警')?3:s?.includes('预警')?2:s==='正常'?0:1;
      const status=[...flags,comparison||'待核验'].sort((a,b)=>rank(b)-rank(a))[0];
      rows.push({key:keys[i],label:labels[i],lane,raw,value,unit:['°C','V','mA','mW','mW'][i],
        dbm:i>=3&&value>0?toDbm(value):null,thresholds,thresholdRaw,comparison,flags,status,reason,
        address:at(k,a),thresholdAddress:at(t,start).replace('–'+(start+1),'–'+(start+7)),flagPairs});
    }
    if(sfp){
      const mode=byte('A0',92),ext=!!(mode&16),ready=byte('A2',110);
      const bad=mode===255?'DDM 声明为 FF':!(mode&64)?'未声明 DDM':!!(mode&32)===ext?'校准标志无效':(ready&1)?'数据未就绪':false;
      meta.calibration=bad|| (ext?'外部校准':'内部校准');
      meta.rxType=mode&8?'平均功率':'OMA';
      if(bad)warn(bad);
      if(ready==null)warn('缺少 A2 状态字节');
      if(ready&2)warn('模块报告 Rx LOS 接收信号丢失');
      if(ready&4)warn('模块报告 Tx Fault 发射故障');
      const hasFlags=byte('A0',93)&128;
      keys.forEach((_,i)=>{
        let convert,disabled=bad;
        if(!bad&&ext){
          if(i===4){
            const c=byte('A2',75)==null?[]:Array.from({length:5},(_,j)=>new DataView(p.A2.buffer,p.A2.byteOffset+56+4*j,4).getFloat32(0,false));
            if(c.length!==5||!c.every(Number.isFinite)||!c.slice(0,4).some(x=>x!==0))disabled='Rx 校准系数无效';
            else convert=x=>c.reduce((y,a)=>y*x+a,0);
          }else{
            const a=[84,88,76,80][i],s=word('A2',a),o=word('A2',a+2);
            if(!s||o==null)disabled='校准斜率或偏移无效';
            else convert=x=>x*s/256+signed(o);
          }
        }
        if(i===3&&(ready&0xC0))disabled='发射已禁用';
        const flags=hasFlags?limits.map((_,j)=>['A2',112+Math.floor(i/4)+4*(j>>1),7-2*(i%4)-j%2]):null;
        metric(i,i<2?0:1,'A2',96+i*2,'A2',8*i,flags,{convert,disabled});
      });
    }else if(!cmis){
      
      const mode=byte('00',220), rev=byte('lower',1), state=byte('lower',2);
      meta.rxType=mode==null?'未知':mode&8?'平均功率':'OMA';
      if(state&4)warn('平坦内存不提供 03h 阈值页');
      if(state&1)warn('数据未就绪');
      if(mode==null)warn('缺少监控能力声明');
      keys.forEach((_,i)=>{
        const disabled=(state&1)?'数据未就绪':mode!=null&&((rev>=8&&i<2&&!(mode&(32>>i)))||(i===3&&!(mode&4)))?'未声明支持':false;
        for(let l=0;l<(i<2?1:4);l++){
          const flags=limits.map((_,j)=>['lower',[6,7,11,13,9][i]+(l>>1),7-4*(l%2)-j]);
          metric(i,i<2?0:l+1,'lower',[22,26,42,50,34][i]+2*l,'03',[128,144,184,192,176][i],flags,{disabled,noThreshold:!!(state&4)});
        }
      });
    }else{

      checksum('00',128,222);checksum('01',130,255);checksum('02',128,255);
      const rev=byte('lower',1),state=(byte('lower',3)>>1)&7,flat=byte('lower',2)&128;
      meta.revision=rev==null?'未知':(rev>>4)+'.'+(rev&15);
      if(rev!=null&&((rev>>4)!==5||(rev&15)>3)) warn('CMIS '+meta.revision+' 超出 5.0–5.3 预期范围');
      if(state!==3)warn('模块状态非 ModuleReady，读数需复核');
      if(flat)warn('平坦内存不提供分页诊断');
      const cap=byte('01',160),mult=cap==null?null:[1,2,4,null][(cap>>3)&3];
      meta.biasMultiplier=mult;
      if(cap==null)warn('缺少 01h [160]，无法确定偏置倍率');
      else if(!mult)warn('偏置倍率为保留编码');
      if(byte('00',128)!=null&&byte('00',128)!==id)warn('上下页标识符不一致');
      const mask=byte('00',210);
      if(mask==null&&!input.lanes)warn('媒体通道掩码缺失，暂列 8 个位置');
      const lanes=Array.from({length:input.lanes??8},(_,i)=>i).filter(i=>input.lanes||!(mask&(1<<i)));
      if(!lanes.length)warn('未声明可用媒体通道');
      for(let i=0;i<2;i++)metric(i,0,'lower',14+i*2,'02',128+i*8,limits.map((_,j)=>['lower',9,4*i+j]),{disabled:flat?'平坦内存':byte('01',159)!=null&&!(byte('01',159)&(1<<i))?'未声明支持':false});
      for(const i of [2,3,4]){
        const disabled=flat?'平坦内存':i===2&&!mult?'倍率未知':cap!=null&&!(cap&[0,0,1,2,4][i])?'未声明支持':false;
        for(const l of lanes){
          metric(i,l+1,'11',[0,0,170,154,186][i]+l*2,'02',[0,0,184,176,192][i],
            limits.map((_,j)=>['11',[0,0,143,139,149][i]+j,l]),{disabled,scale:i===2?mult:1});
        }
      }
    }
    const lanes=[...new Set(rows.map(r=>r.lane).filter(Boolean))];
    const count=part=>rows.filter(r=>r.status.includes(part)).length;
    const alarms=count('告警'),warnings=count('预警'),unknown=count('待核验');
    const status=alarms?'告警':warnings?'预警':unknown||issues.length?'待核验':'正常';
    const notes=rows.filter(r=>/告警|预警/.test(r.status)).map(r=>{
      const head=(r.lane?'CH '+String(r.lane).padStart(2,'0')+' ':'')+r.label;
      const j=limits.indexOf(r.comparison);
      const evidence=j<0?'':format(r,r.value,displayUnit)+' '+(j%2?'低于':'高于')+' '+format(r,r.thresholds[j],displayUnit)+'（'+r.comparison+'）';
      return head+' · '+[evidence,r.flags.length?'模块标志 '+r.flags.join('、'):''].filter(Boolean).join('，');
    });
    if(unknown)notes.push(unknown+' 项缺少有效数据或判据，请核对原始页和模块能力。');
    if(status==='正常')notes.push('所列读数均在模块预警范围内，未发现有效告警标志。');
    return {meta,lanes,rows,issues,notes,summary:{status,alarms,warnings,unknown},pages:Object.fromEntries(Object.entries(p).map(([k,b])=>[k,Array.from(b,hex).join(' ')]))};
  }
  function format(r,x=r.value,unit='dBm',show=true){
    if(x==null)return '—';
    const db=r.unit==='mW'&&unit==='dBm';
    const n=db?(x===0?'−∞':toDbm(x).toFixed(2)):x.toFixed({'°C':2,V:4,mA:3,mW:4}[r.unit]);
    return n+(show?' '+(db?'dBm':r.unit):'');
  }
  function csv(d) {
    const lines=[['厂商','型号','序列号','协议','通道','参数','地址','原码','读数','单位','dBm','高告警','低告警','高预警','低预警','比较','模块标志','状态','说明']];
    for(const r of d.rows)lines.push([d.meta.vendor,d.meta.part,d.meta.serial,d.meta.protocol,r.lane||'模块',r.label,r.address,r.raw,r.value,r.unit,r.dbm,...(r.thresholds||Array(4).fill(null)),r.comparison,r.flags.join('/'),r.status,r.reason]);
    return '\ufeff'+lines.map(line=>line.map(x=>'"'+(typeof x==='string'&&/^[=+@\-\t\r]/.test(x)?"'":'')+String(x??'').replaceAll('"','""')+'"').join(',')).join('\r\n');
  }
  return {decode,read,fromHex,toDbm,toMw,format,csv,hex};
})();
if(typeof module!=='undefined')module.exports=DDM;


