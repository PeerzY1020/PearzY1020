export class ScanWatchdog {
 constructor(timeoutMs=3000){
  if(!Number.isFinite(timeoutMs)||timeoutMs<=0)throw new RangeError('timeoutMs must be positive')
  this.timeoutMs=timeoutMs
  this.tick=undefined
  this.at=0
  this.hasSample=false
  this.tripped=false
 }
 observe(tick,now=Date.now()){
  if(!Number.isFinite(tick)||!Number.isFinite(now))throw new TypeError('tick and now must be finite numbers')
  if(!this.hasSample||tick!==this.tick){
   const recovered=this.tripped
   this.tick=tick
   this.at=now
   this.hasSample=true
   this.tripped=false
   return {advanced:true,recovered,expired:false,tripped:false}
  }
  const expired=now-this.at>=this.timeoutMs
  const tripped=expired&&!this.tripped
  if(tripped)this.tripped=true
  return {advanced:false,recovered:false,expired,tripped}
 }
 online(now=Date.now()){
  return this.hasSample&&!this.tripped&&now-this.at<this.timeoutMs
 }
}
