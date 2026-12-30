/* Exact roster accounting and reseeded playoff enumeration. No network calls. */
(function(root){
'use strict';
const POS=['QB','RB','W/T'];
function counts(players){const c={QB:0,RB:0,'W/T':0};for(const p of players)c[p.pos]=(c[p.pos]||0)+1;return c;}
function coverage(players){
 const c=counts(players),qb=Math.min(1,c.QB),rb=Math.min(1,c.RB),wt=Math.min(2,c['W/T']);
 const flex=Math.min(1,Math.max(0,c.RB-rb)+Math.max(0,c['W/T']-wt));
 const slots=qb+rb+wt+flex;
 const missing=[];if(!qb)missing.push('QB');if(!rb)missing.push('RB');for(let i=wt;i<2;i++)missing.push('W/T');if(!flex)missing.push('FLEX');
 return {counts:c,slots,full:slots===5,missing,active:players.length};
}
function lineup(players){
 const pool=players.slice().sort((a,b)=>(b.points||0)-(a.points||0));const used=new Set();
 function take(pos){const p=pool.find(p=>!used.has(p.id)&&pos.includes(p.pos));if(p)used.add(p.id);return p||null;}
 return [{slot:'QB',player:take(['QB'])},{slot:'RB',player:take(['RB'])},{slot:'W/T 1',player:take(['W/T'])},{slot:'W/T 2',player:take(['W/T'])},{slot:'FLEX',player:take(['RB','W/T'])}];
}
function validateTeams(teams){
 if(!Array.isArray(teams)||teams.length!==14)throw Error('Select seven teams in each conference.');
 if(new Set(teams.map(t=>t.code)).size!==14)throw Error('Each team must appear once.');
 for(const conf of ['AFC','NFC']){const group=teams.filter(t=>t.conf===conf);if(group.length!==7||group.some(t=>!Number.isInteger(t.seed)||t.seed<1||t.seed>7)||new Set(group.map(t=>t.seed)).size!==7)throw Error(conf+' needs unique seeds 1–7.');if(group.some(t=>!Number.isFinite(t.odds)||t.odds<0||t.odds>100)||group.reduce((s,t)=>s+t.odds,0)<=0)throw Error(conf+' odds must be 0–100 with a positive total.');}
 return teams;
}
function scenarios(teams){
 validateTeams(teams);let a=teams.filter(t=>t.conf==='AFC'),n=teams.filter(t=>t.conf==='NFC');const sa=a.reduce((s,t)=>s+t.odds,0),sn=n.reduce((s,t)=>s+t.odds,0);
 return a.flatMap(x=>n.map(y=>({a:x.code,n:y.code,p:(x.odds/sa)*(y.odds/sn)})));
}
function evaluate(roster,sc){let full=0,slots=0,qb=0,active=0;const paths=sc.map(s=>{const players=roster.filter(p=>p.team===s.a||p.team===s.n),c=coverage(players);full+=s.p*Number(c.full);slots+=s.p*c.slots;qb+=s.p*Number(c.counts.QB>0);active+=s.p*players.length;return {...s,...c,players};});return {full,slots,qb,active,paths};}
function nextPick(slot,round,teams=6){return (round-1)*teams+(round%2?slot:teams-slot+1);}
function probabilitySurvives(adp,pick){if(!Number.isFinite(adp)||adp<=0)return .55;const scale=Math.max(3,adp*.13);return 1/(1+Math.exp(Math.max(-40,Math.min(40,(pick-adp)/scale))));}
function finishPath(roster,available,s,room=10-roster.length){
 const active=roster.filter(p=>p.points>0&&(p.team===s.a||p.team===s.n));const c=coverage(active);let selected=active.slice();const added=[];
 const pool=available.filter(p=>p.points>0&&(p.team===s.a||p.team===s.n)&&!roster.some(r=>r.id===p.id)).slice().sort((a,b)=>(a.adp??1e6)-(b.adp??1e6));
 while(!coverage(selected).full&&added.length<room){const before=coverage(selected).slots;const p=pool.find(p=>!added.includes(p)&&coverage([...selected,p]).slots>before);if(!p)break;selected.push(p);added.push(p);}
 return {...c,canFinish:coverage(selected).full,needed:5-c.slots,added};
}
const ADVANCEMENT=Object.freeze([{round:'Wild Card',advance:2,group:6,label:'2 of 6 advance'},{round:'Divisional',advance:1,group:10,label:'1 of 10 advances'},{round:'Conference',advance:1,group:10,label:'1 of 10 advances'},{round:'Super Bowl',finalists:375,label:'375-entry final'}]);
function wildcardReadiness(roster,teams,available,opts={}){
 const playing=new Set(teams.filter(t=>t.seed!==1).map(t=>t.code)),byes=new Set(teams.filter(t=>t.seed===1).map(t=>t.code));
 const active=roster.filter(p=>playing.has(p.team)&&p.points>0),c=coverage(active),room=Math.max(0,10-roster.length),needed=5-c.slots;
 const ids=new Set(roster.map(p=>p.id));let pool=(available||[]).filter(p=>playing.has(p.team)&&p.points>0&&!ids.has(p.id));
 pool=[...new Map(pool.map(p=>[p.id,p])).values()];const selected=active.slice(),added=[];
 while(!coverage(selected).full&&added.length<room){const before=coverage(selected).slots,p=pool.find(p=>!added.includes(p)&&coverage([...selected,p]).slots>before);if(!p)break;selected.push(p);added.push(p);}
 const canComplete=Array.isArray(available)?coverage(selected).full:needed<=room;
 const target=Math.max(5,Math.min(10,opts.target||7));
 return {...c,players:active,byeCount:roster.filter(p=>byes.has(p.team)).length,room,needed,slack:room-needed,canComplete,added,target,depthNeeded:Math.max(0,target-active.length),depthPossible:Math.min(10,active.length+Math.min(room,pool.length))>=target};
}
function wildcardValue(players,quality){
 const pool=players.slice().sort((a,b)=>(quality[b.id]||0)-(quality[a.id]||0)),used=new Set();let value=0;
 for(const [positions,weight] of [[['QB'],1.2],[['RB'],1],[['W/T'],1],[['W/T'],1],[['RB','W/T'],1]]){
  const p=pool.find(p=>!used.has(p.id)&&positions.includes(p.pos));if(p){used.add(p.id);value+=weight*(quality[p.id]||0);}
 }
 // Depth improves best-ball options, but a pile of extra QBs is not skill depth.
 const depth=pool.filter(p=>!used.has(p.id)).slice(0,2).reduce((s,p)=>s+(p.pos==='QB'?.025:.08)*(quality[p.id]||0),0);
 return value+depth;
}
// Minimum number of future picks needed to fill BOTH legal lineups in the
// same final matchup. Count overlap once; test both possible flex positions.
const TARGETS=[[1,2,2],[1,1,3]];
function jointPaths(roster,available,teams,sc=scenarios(teams)){
 const wc=new Set(teams.filter(t=>t.seed!==1).map(t=>t.code)),field=new Set(teams.map(t=>t.code));
 const ids=new Set(roster.map(p=>p.id));
 const r=roster.filter(p=>p.points>0&&field.has(p.team)),pool=[...new Map(available.filter(p=>p.points>0&&field.has(p.team)&&!ids.has(p.id)).map(p=>[p.id,p])).values()];
 const byTeam=Object.fromEntries(teams.map(t=>[t.code,counts(pool.filter(p=>p.team===t.code))]));
 const wcPool=counts(pool.filter(p=>wc.has(p.team))),wcRoster=counts(r.filter(p=>wc.has(p.team))),room=Math.max(0,10-roster.length);
 let reachable=0,progress=0,full=0;
 const paths=sc.map(s=>{
  const pair=[s.a,s.n],sbPlayers=r.filter(p=>pair.includes(p.team)),sbRoster=counts(sbPlayers),slots=coverage(sbPlayers).slots;
  let min=Infinity;
  for(const wt of TARGETS)for(const st of TARGETS){
   let need=0;
   for(let i=0;i<POS.length;i++){
    const pos=POS[i],w=Math.max(0,wt[i]-wcRoster[pos]),b=Math.max(0,st[i]-sbRoster[pos]);
    const overlap=pair.filter(t=>wc.has(t)).reduce((n,t)=>n+(byTeam[t]?.[pos]||0),0);
    const sbSupply=pair.reduce((n,t)=>n+(byTeam[t]?.[pos]||0),0);
    if(w>wcPool[pos]||b>sbSupply){need=Infinity;break;}
    need+=w+b-Math.min(w,b,overlap);
   }
   min=Math.min(min,need);
  }
  const canFinish=min<=room;
  if(canFinish){reachable+=s.p;progress+=s.p*Math.pow(slots/5,2.3);if(slots===5)full+=s.p;}
  return {...s,slots,canFinish,minPicks:min};
 });
 return {reachable,progress,full,paths};
}
// Read the external qualification/bye forecast only on the default bracket.
// The selected bracket remains the conservative positional-coverage scenario.
function refreshDefaultBracket(state,sourceTeams){
 return state.bracketEdited?state:{...state,teams:sourceTeams.map(t=>({...t})),bracketEdited:false};
}
function wildcardPlayChance(team){
 if(Number.isFinite(team.playoffOdds)&&Number.isFinite(team.byeOdds))return Math.max(0,Math.min(1,(team.playoffOdds-team.byeOdds)/100));
 return team.seed===1?0:1;
}
function recommend(players,roster,teams,opts={}){
 const sc=scenarios(teams),base=evaluate(roster.filter(p=>p.points>0),sc),room=10-roster.length;if(room<=0)return [];
 const field=new Set(teams.map(t=>t.code));const eligible=players.filter(p=>field.has(p.team)&&p.points>0&&!roster.some(r=>r.id===p.id));
 const quality={};for(const pos of POS){const ps=[...eligible,...roster].filter(p=>p.pos===pos&&p.points>0),top=Math.max(1,...ps.map(p=>p.points));ps.forEach(p=>quality[p.id]=p.points/top);}
 const wc=wildcardReadiness(roster,teams,eligible),wcValue=wildcardValue(wc.players,quality),baseJoint=jointPaths(roster,eligible,teams,sc);
 const strategy=opts.strategy==='survival'?'survival':opts.strategy==='balanced'?'balanced':'final';
 const w=strategy==='survival'?{sb:.8,r1:1.35}:strategy==='balanced'?{sb:1,r1:1}:{sb:1.35,r1:.82};
 const pick=Number(opts.pick)||1,next=Number(opts.next)||pick+6;
 return eligible.map(p=>{
  const after=evaluate([...roster.filter(r=>r.points>0),p],sc),gain=after.slots-base.slots,fullGain=after.full-base.full;
  const joint=jointPaths([...roster,p],eligible,teams,sc),pathGain=joint.progress-baseJoint.progress,reachableGain=joint.reachable-baseJoint.reachable;
  const stackCount=roster.filter(r=>r.points>0&&r.team===p.team&&((r.pos==='QB'&&p.pos==='W/T')||(p.pos==='QB'&&r.pos==='W/T'))).length,stack=stackCount>0;
  const team=teams.find(t=>t.code===p.team),den=teams.filter(t=>t.conf===team.conf).reduce((s,t)=>s+t.odds,0),sb=team.odds/den;
  const availableNext=probabilitySurvives(p.adp,next),value=Number.isFinite(p.adp)?Math.max(-1,Math.min(1,(pick-p.adp)/15)):0;
  // Score slot gains by the supplied projection's relative positional strength.
  // Penalize big reaches beyond the next turn: a late depth piece should not
  // displace premium early talent just because its team has a high SB price.
  const q=quality[p.id]||0,reach=Number.isFinite(p.adp)?Math.min(1,Math.max(0,p.adp-next)/Math.max(12,2*(opts.size||6))):.5;
  const sbScore=100*(.22*gain*(.35+.65*q)+1.20*fullGain*(.65+.35*q)+1.65*pathGain+.55*reachableGain+.13*sb*q+.30*Math.min(2,stackCount)*sb*(p.pos==='QB'&&gain<1e-9?0:joint.reachable>0?1:.2)+.04*value+.04*(1-availableNext)-.24*reach);
  const afterWc=wildcardReadiness([...roster,p],teams,eligible),bye=team.seed===1,wcGain=afterWc.slots-wc.slots,playChance=wildcardPlayChance(team);
  const strengthGain=Math.max(0,wildcardValue(afterWc.players,quality)-wcValue);
  const completesWc=!wc.full&&afterWc.full;
  // Do not force seven WC players at the expense of a full final path.
  // Protect legal R1 feasibility, reduce urgency when picks remain, and favor
  // correlated SB constructions even when they contain high-upside bye teams.
  const urgency=wc.full?.75:Math.max(.55,1.25-.14*Math.max(0,wc.slack));
  const r1Score=urgency*(29*strengthGain+5*wcGain+7*Number(completesWc))*playChance;
  const depthPenalty=bye&&!wc.full?5*Math.max(0,2-afterWc.slack):0;
  const impossiblePenalty=afterWc.canComplete?0:220;
  const score=w.sb*sbScore+w.r1*r1Score-depthPenalty-impossiblePenalty;
  let reason=bye?'Wild Card bye · zero R1 points':wcGain>0?'Fills Wild Card '+(p.pos==='W/T'?'W/T / FLEX':p.pos+' / starting')+' slot':strengthGain>.001?'Improves Wild Card lineup / depth':'No added Wild Card scoring value';
  if(completesWc)reason='Completes five Wild Card starters';
  if(!afterWc.canComplete)reason+=' · cannot finish five R1 starters';
  else if(bye&&!wc.full&&afterWc.slack<=1)reason+=' · too few spare picks for R1';
  if(fullGain>.00001)reason+=' · completes '+(fullGain*100).toFixed(1)+' pp SB paths';
  else if(pathGain>.003)reason+=' · strengthens jointly reachable SB paths';
  if(joint.reachable<.000001&&afterWc.canComplete)reason+=' · no joint R1 + final route remains';
  if(stack)reason+=' · QB/receiver stack';
  if(Number.isFinite(p.adp)&&p.adp<pick-5)reason+=' · past ADP';
  if(reach>.4)reason+=' · likely available later';
  return {...p,score,fullGain,slotGain:gain,sb,availableNext,reason,fullAfter:after.full,bye,wcGain,wcStrengthGain:strengthGain,wcSlotsAfter:afterWc.slots,wcCanComplete:afterWc.canComplete,pathGain,reachableAfter:joint.reachable,reachableGain,playChance};
 }).sort((a,b)=>Number(b.wcCanComplete)-Number(a.wcCanComplete)||b.score-a.score||(a.adp??1e6)-(b.adp??1e6));
}
function conferenceOutcomes(teams,strength){
 const bySeed=teams.slice().sort((a,b)=>a.seed-b.seed);if(bySeed.length!==7)throw Error('Seven teams required.');
 function game(a,b){const x=strength[a.code]*(a.seed<b.seed?1.12:1),y=strength[b.code]*(b.seed<a.seed?1.12:1);const p=x+y>0?x/(x+y):.5;return [[a,p],[b,1-p]];}
 const out=[];
 for(const [a,pa] of game(bySeed[1],bySeed[6]))for(const [b,pb] of game(bySeed[2],bySeed[5]))for(const [c,pc] of game(bySeed[3],bySeed[4])){
  const wc=[a,b,c].sort((x,y)=>x.seed-y.seed),div=[bySeed[0],...wc];
  for(const [d,pd] of game(bySeed[0],wc[2]))for(const [e,pe] of game(wc[0],wc[1]))for(const [champ,pf] of game(d,e)){
   out.push({p:pa*pb*pc*pd*pe*pf,rounds:[bySeed.slice(1).map(t=>t.code),div.map(t=>t.code),[d.code,e.code],[champ.code]],champ:champ.code});
  }
 }
 return out;
}
function fitConference(teams){
 const total=teams.reduce((s,t)=>s+t.odds,0),target=Object.fromEntries(teams.map(t=>[t.code,t.odds/total]));
 let strength=Object.fromEntries(teams.map(t=>[t.code,Math.max(.000001,target[t.code])]));let paths,error=1;
 for(let i=0;i<160;i++){
  paths=conferenceOutcomes(teams,strength);const got=Object.fromEntries(teams.map(t=>[t.code,0]));paths.forEach(p=>got[p.champ]+=p.p);
  error=Math.max(...teams.map(t=>Math.abs(target[t.code]-got[t.code])));if(error<.000005)break;
  for(const t of teams)strength[t.code]*=Math.pow(Math.max(1e-9,target[t.code])/Math.max(1e-9,got[t.code]),.55);
  const max=Math.max(...Object.values(strength));for(const t of teams)strength[t.code]=Math.max(1e-12,strength[t.code]/max);
 }
 paths=conferenceOutcomes(teams,strength);const marg=Object.fromEntries(teams.map(t=>[t.code,0]));paths.forEach(p=>marg[p.champ]+=p.p);error=Math.max(...teams.map(t=>Math.abs(target[t.code]-marg[t.code])));
 return {paths,error,strength};
}
function roundCoverage(roster,teams){
 roster=roster.filter(p=>p.points>0);validateTeams(teams);const a=fitConference(teams.filter(t=>t.conf==='AFC')),n=fitConference(teams.filter(t=>t.conf==='NFC'));
 const rows=[0,1,2,3].map((r)=>({round:['Wild Card','Divisional','Conference','Super Bowl'][r],full:0,slots:0}));
 let allRoundsFull=0;
 for(const x of a.paths)for(const y of n.paths){let full=true;const p=x.p*y.p;for(let r=0;r<4;r++){const active=new Set([...x.rounds[r],...y.rounds[r]]),c=coverage(roster.filter(p=>active.has(p.team)));if(r<3){rows[r].full+=p*Number(c.full);rows[r].slots+=p*c.slots;}full=full&&c.full;}if(full)allRoundsFull+=p;}
 const sb=evaluate(roster,scenarios(teams));rows[3].full=sb.full;rows[3].slots=sb.slots;
 return {rows,allRoundsFull,error:Math.max(a.error,n.error)};
}
function parseCSV(text){
 if(text.length>8000000)throw Error('CSV is too large (8 MB maximum).');
 const rows=[];let row=[],cell='',quoted=false;
 for(let i=0;i<text.length;i++){let c=text[i];if(c==='"'){if(quoted&&text[i+1]==='"'){cell+='"';i++;}else if(!quoted&&cell!=='')throw Error('Malformed CSV quote.');else quoted=!quoted;}else if(c===','&&!quoted){row.push(cell);cell='';}else if((c==='\n'||c==='\r')&&!quoted){if(c==='\r'&&text[i+1]==='\n')i++;row.push(cell);if(row.some(x=>x!==''))rows.push(row);row=[];cell='';}else cell+=c;}
 if(quoted)throw Error('Unclosed CSV quote.');row.push(cell);if(row.some(x=>x!==''))rows.push(row);
 if(!rows.length)throw Error('CSV is empty.');const headers=rows.shift().map(x=>x.replace(/^\uFEFF/,'').trim());if(new Set(headers).size!==headers.length)throw Error('Duplicate CSV columns.');
 return rows.map(row=>{if(row.length!==headers.length)throw Error('CSV row has the wrong number of columns.');return Object.fromEntries(headers.map((h,i)=>[h,row[i]]));});
}
function normalizePlayers(rows,allTeams){
 if(!rows.length||!['firstName','lastName','slotName','teamName','adp','projectedPoints'].every(k=>k in rows[0]))throw Error('Use the Underdog rankings CSV with firstName, lastName, slotName, teamName, adp and projectedPoints.');
 const names=Object.fromEntries(allTeams.map(t=>[t.name,t.code])),seen=new Set();
 return rows.flatMap(r=>{const id=r.playerId||r.id,name=(r.firstName+' '+r.lastName).trim(),pos=r.slotName.trim(),team=names[r.teamName.trim()]||'';if(!id||!name||!POS.includes(pos)||seen.has(id))return [];seen.add(id);const adp=Number(r.adp),points=Number(r.projectedPoints);return [{id,name,pos,team,teamName:r.teamName,adp:Number.isFinite(adp)&&adp>0?adp:null,points:Number.isFinite(points)&&points>=0?points:0}];});
}
const api={counts,coverage,lineup,validateTeams,scenarios,evaluate,nextPick,probabilitySurvives,finishPath,wildcardReadiness,wildcardValue,jointPaths,wildcardPlayChance,refreshDefaultBracket,ADVANCEMENT,recommend,conferenceOutcomes,fitConference,roundCoverage,parseCSV,normalizePlayers};
if(typeof module!=='undefined'&&module.exports)module.exports=api;root.Playoff=api;
})(typeof globalThis!=='undefined'?globalThis:this);
