/** Original authorized 8815 weather policy, connected to our independent scene. */
import {r as policy,b as rainRamp,t as dayPhase} from '../vendor/authorized-environment/weather-transition.js';
import {Clock,solarAngles,lunarAngles} from '../vendor/authorized-environment/celestial-clock.js';
export {policy,solarAngles,lunarAngles,dayPhase};
const finite=(n,fallback)=>Number.isFinite(n)?n:fallback;
export class AuthorizedWeather {
  constructor(hours=15.6, random=Math.random) {
    this.clock=new Clock(hours); this.random=random; this.mode='clear';
    this.target='clear'; this.rain=0; this.fromRain=0; this.elapsed=0;
    this.remaining=this.hold('clear'); this.transitioning=false;
  }
  hold(mode){const [lo,hi]=policy.hold[mode];return lo+(hi-lo)*this.random()}
  pick(){const weights=Object.entries(policy.next[this.mode]);let r=this.random();for(const [mode,w] of weights){r-=w;if(r<=0)return mode}return weights.at(-1)[0]}
  select(mode,{instant=false}={}){
    if(!(mode in policy.rain))return;
    this.target=mode;this.fromRain=this.rain;this.elapsed=0;
    this.transitioning=!instant; if(instant){this.mode=mode;this.rain=policy.rain[mode];this.remaining=this.hold(mode)}
  }
  update(dt,{advanceClock=true,automatic=true}={}){
    dt=Math.max(0,finite(dt,0));this.clock.running=advanceClock;this.clock.update(dt);
    if(this.transitioning){this.elapsed=Math.min(policy.transitionSeconds,this.elapsed+dt);this.rain=rainRamp(this.fromRain,policy.rain[this.target],this.elapsed/policy.transitionSeconds);if(this.elapsed>=policy.transitionSeconds){this.mode=this.target;this.transitioning=false;this.remaining=this.hold(this.mode)}}
    else if(automatic){this.remaining-=dt;if(this.remaining<=0)this.select(this.pick())}
    return this.state();
  }
  state(){return {hours:this.clock.hours,phase:dayPhase(this.clock.hours),mode:this.mode,target:this.target,rain:this.rain,transitioning:this.transitioning,remaining:this.remaining}}
}
