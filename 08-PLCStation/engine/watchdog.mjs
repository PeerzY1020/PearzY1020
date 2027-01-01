export class ScanWatchdog {
 constructor(timeoutMs=3000){
  if(!Number.isFinite(timeoutMs)||timeoutMs<=0)throw new RangeError('timeoutMs must be positive')
  this.timeoutMs=timeoutMs
  this.tick=undefined
  this.at=0
  this.hasSample=false
  this.tripped=false
  this.restartTick=undefined
 }
 observe(tick,now=Date.now(),resetState=false){
  if(!Number.isInteger(tick)||tick< -2147483648||tick>2147483647||!Number.isFinite(now))
   throw new TypeError('Expected a signed DINT tick and finite timestamp')
  // Serial-number arithmetic allows signed DINT wrap, but not delayed frames.
  const delta=(tick-this.tick)>>>0
  let restarted=false
  if(this.hasSample&&delta>=0x80000000){
   const candidate=resetState&&tick>=0&&(this.tick<0||tick<this.tick)
   const previous=this.restartTick
   restarted=candidate&&previous!==undefined&&tick>previous.tick&&
     now>=previous.at&&now-previous.at<this.timeoutMs
   this.restartTick=candidate?{tick,at:now}:undefined
   if(!restarted){
    const tripped=!this.tripped
    this.tripped=true
    return {advanced:false,recovered:false,expired:true,tripped,rollback:true}
   }
  }
  if(!this.hasSample||delta>0){
   const recovered=this.tripped
   this.tick=tick
   this.at=now
   this.hasSample=true
   this.tripped=false
   this.restartTick=undefined
   return {advanced:true,recovered,expired:false,tripped:false,...(restarted?{restarted:true}:{})}
  }
  this.restartTick=undefined
  const expired=this.tripped||now-this.at>=this.timeoutMs
  const tripped=expired&&!this.tripped
  if(tripped)this.tripped=true
  return {advanced:false,recovered:false,expired,tripped}
 }
 online(now=Date.now()){
  return this.hasSample&&!this.tripped&&now>=this.at&&now-this.at<this.timeoutMs
 }
}
