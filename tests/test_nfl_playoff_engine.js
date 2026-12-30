'use strict';
const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const E=require('../assets/nfl_playoff_engine.js');
const assets=path.join(__dirname,'../assets');
const D=JSON.parse(fs.readFileSync(path.join(assets,'nfl_playoff_2026_bracket.json')));
const P=E.normalizePlayers(E.parseCSV(fs.readFileSync(path.join(assets,'nfl_playoff_2026_adp.csv'),'utf8')),D.allTeams);
const p=(pos,team='BUF',n=0)=>({id:pos+team+n,name:pos+n,pos,team,adp:10,points:20});
const close=(x,y,tol=1e-7)=>assert.ok(Math.abs(x-y)<tol,`${x} != ${y}`);
test('correct five slots; flex never accepts a second QB or double uses a player',()=>{
 const full=[p('QB'),p('RB'),p('W/T','SF'),p('W/T','SF',1),p('RB','SF')];
 assert.equal(E.coverage(full).full,true);assert.equal(E.coverage([...full.slice(0,4),p('QB','SF')]).full,false);
 assert.equal(E.coverage([p('QB'),p('RB'),p('RB','SF'),p('RB','SF',1),p('W/T','SF')]).slots,4);
 const l=E.lineup(full);assert.equal(new Set(l.map(x=>x.player.id)).size,5);
});
test('all position mixtures agree with exhaustive legal lineup enumeration',()=>{
 for(let q=0;q<=3;q++)for(let r=0;r<=5;r++)for(let w=0;w<=5;w++){
  const ps=[...Array.from({length:q},(_,i)=>p('QB','BUF',i)),...Array.from({length:r},(_,i)=>p('RB','BUF',i)),...Array.from({length:w},(_,i)=>p('W/T','BUF',i))];
  const legal=q>=1&&r>=1&&w>=2&&r+w>=4;
  assert.equal(E.coverage(ps).full,legal);assert.equal(E.lineup(ps).filter(x=>x.player).length,E.coverage(ps).slots);
 }
});
test('49 cross-conference outcomes sum to one, normalizing AFC 101%',()=>{
 const sc=E.scenarios(D.teams);assert.equal(sc.length,49);close(sc.reduce((s,x)=>s+x.p,0),1);assert.ok(sc.every(x=>x.a!==x.n));
 close(sc.find(s=>s.a==='BUF'&&s.n==='SF').p,.39/1.01*.45/1.03);
 const r=[p('QB'),p('RB'),p('W/T','SF'),p('W/T','SF',1),p('RB','SF')],v=E.evaluate(r,sc);
 close(v.full,sc.find(s=>s.a==='BUF'&&s.n==='SF').p);
 assert.equal(E.evaluate([p('QB','GB')],sc).slots,0);
});
test('full final lineup gain identifies the actual missing flex',()=>{
 const r=[p('QB'),p('RB'),p('W/T','SF'),p('W/T','SF',1)];
 const cs=E.recommend([p('QB','SF'),p('RB','SF')],r,D.teams);
 assert.equal(cs[0].pos,'RB');assert.ok(cs[0].fullGain>0);assert.equal(cs.find(x=>x.pos==='QB').fullGain,0);
 assert.equal(E.recommend([p('RB','SF')],Array.from({length:10},(_,i)=>p('QB','BUF',i)),D.teams).length,0);
});
test('completion respects picks left, missing positions and exclusions',()=>{
 const s={a:'BUF',n:'SF'},r=[p('QB'),p('RB')],av=[p('W/T','SF'),p('W/T','SF',1),p('RB','SF')];
 assert.equal(E.finishPath(r,av,s,3).canFinish,true);assert.equal(E.finishPath(r,av,s,2).canFinish,false);
 assert.equal(E.finishPath(r,av.slice(0,1),s,8).canFinish,false);
});
test('late depth does not displace premium early picks solely on team odds',()=>{
 const candidates=P.filter(p=>p.points>0),ranked=E.recommend(candidates,[],D.teams,{pick:1,next:12,size:6});
 const gibbs=ranked.find(p=>p.name==='Jahmyr Gibbs'),depth=ranked.find(p=>p.name.endsWith('Stribling'));
 assert.ok(gibbs&&depth);assert.ok(gibbs.score>depth.score);
});
test('snake slots and ADP timing',()=>{
 assert.deepEqual([1,2,3,4].map(r=>E.nextPick(1,r,6)),[1,12,13,24]);
 assert.deepEqual([1,2,3,4].map(r=>E.nextPick(6,r,6)),[6,7,18,19]);
 assert.ok(E.probabilitySurvives(10,20)<E.probabilitySurvives(10,5));
});
test('invalid seeds, duplicates and zero conference mass fail',()=>{
 const x=structuredClone(D.teams);x[0].seed=2;assert.throws(()=>E.scenarios(x));
 const y=structuredClone(D.teams);y[0].odds=NaN;assert.throws(()=>E.scenarios(y));
 const z=structuredClone(D.teams);z.filter(t=>t.conf==='AFC').forEach(t=>t.odds=0);assert.throws(()=>E.scenarios(z));
});
test('64 legal paths per conference with NFL reseeding and no bye scoring',()=>{
 const ts=D.teams.filter(t=>t.conf==='AFC'),paths=E.conferenceOutcomes(ts,Object.fromEntries(ts.map(t=>[t.code,1])));
 assert.equal(paths.length,64);close(paths.reduce((s,p)=>s+p.p,0),1);
 for(const x of paths){assert.deepEqual(x.rounds.map(r=>r.length),[6,4,2,1]);assert.ok(!x.rounds[0].includes('BUF'));assert.ok(x.rounds[1].includes('BUF'));for(let i=1;i<4;i++)if(i!==1)assert.ok(x.rounds[i].every(t=>x.rounds[i-1].includes(t)));}
 // When BUF wins its divisional game, its other championship opponent must
 // come from the two better-seeded Wild Card winners, never the lowest seed.
 for(const x of paths.filter(x=>x.rounds[2].includes('BUF'))){const wc=x.rounds[1].filter(t=>t!=='BUF'),low=wc.sort((a,b)=>ts.find(t=>t.code===b).seed-ts.find(t=>t.code===a).seed)[0];assert.ok(!x.rounds[2].includes(low));}
});
test('calibration reproduces market winner weights and earlier round probabilities stay bounded',()=>{
 for(const conf of ['AFC','NFC']){const ts=D.teams.filter(t=>t.conf===conf),fit=E.fitConference(ts);assert.ok(fit.error<.0001,fit.error);}
 const r=[p('QB'),p('RB'),p('W/T','SF'),p('W/T','SF',1),p('RB','SF')];
 const result=E.roundCoverage(r,D.teams);assert.equal(result.rows[0].slots,0);
 for(const x of result.rows){assert.ok(x.full>=0&&x.full<=1.00000001);assert.ok(x.slots>=0&&x.slots<=5.00000001);}
 close(result.rows[3].full,E.evaluate(r,E.scenarios(D.teams)).full);
});
test('CSV preserves supplied 2026 teams and quoted names; missing numbers never become NaN',()=>{
 assert.equal(P.length,1448);assert.equal(P.find(p=>p.name==='Kenneth Walker III').team,'KC');
 assert.equal(P.find(p=>p.name==='D.J. Moore').team,'BUF');assert.ok(P.every(p=>Number.isFinite(p.points)&& (p.adp===null||p.adp>0)));
 assert.deepEqual(E.parseCSV('\uFEFFname,team\r\n"A, B","X"\r\n'),[{name:'A, B',team:'X'}]);
 assert.throws(()=>E.parseCSV('a,b\n"unfinished,b'));assert.throws(()=>E.parseCSV('a,a\n1,2'));assert.throws(()=>E.parseCSV('a,b\n1,2,3'));
});
test('zero-weight teams and asymmetric odds calibrate without nonfinite values',()=>{
 const ts=structuredClone(D.teams.filter(t=>t.conf==='AFC'));ts.forEach((t,i)=>t.odds=i===6?100:0);const fit=E.fitConference(ts);assert.ok(fit.error<.0001,fit.error);assert.ok(fit.paths.every(p=>Number.isFinite(p.p)));
});
const named=name=>{const v=P.find(p=>p.name===name);assert.ok(v,name);return v;};
const sfFour=()=>['Brock Purdy','Christian McCaffrey','George Kittle','Mike Evans'].map(named);
test('SF-heavy roster: survival mode protects R1 while final mode can secure a fifth SF starter',()=>{
 const r=sfFour(),pool=P.filter(p=>p.points>0),cs=E.recommend(pool,r,D.teams,{pick:25,next:36,size:6,strategy:'survival'}),final=E.recommend(pool,r,D.teams,{pick:25,next:36,size:6,strategy:'final'});
 const extraSf=cs.find(p=>p.name==='Deebo Samuel'),activeQb=cs.find(p=>p.name==='Caleb Williams');
 assert.equal(extraSf.bye,true);assert.equal(extraSf.wcGain,0);assert.equal(activeQb.wcCanComplete,true);assert.equal(cs[0].bye,false);assert.equal(final[0].team,'SF');assert.ok(final[0].fullGain>.4);assert.ok(final[0].wcCanComplete);
 assert.match(extraSf.reason,/zero R1 points/);
});
test('sixth bye player cannot crowd out the five remaining first-round scoring slots',()=>{
 const r=[...sfFour(),named('Deebo Samuel')],cs=E.recommend(P,r,D.teams,{pick:36,next:37});
 const wc=E.wildcardReadiness(r,D.teams,P);assert.equal(wc.slots,0);assert.equal(wc.needed,5);assert.equal(wc.slack,0);
 assert.equal(cs.find(p=>p.name==='Josh Allen').wcCanComplete,false);
 assert.equal(cs.find(p=>p.name==='Caleb Williams').wcCanComplete,true);
 let blocked=false;for(const p of cs){if(!p.wcCanComplete)blocked=true;else assert.equal(blocked,false);}
});
test('last pick repairs the missing Wild Card QB even with an existing bye-team QB',()=>{
 const r=[...sfFour(),...['Jahmyr Gibbs',"D'Andre Swift",'Amon-Ra St. Brown','Rome Odunze','Chuba Hubbard'].map(named)];
 const cs=E.recommend(P,r,D.teams,{pick:60,next:61});
 assert.equal(E.wildcardReadiness(r,D.teams,P).slots,4);assert.equal(cs[0].pos,'QB');assert.equal(cs[0].bye,false);assert.equal(cs[0].wcSlotsAfter,5);assert.match(cs[0].reason,/Completes five Wild Card/);
});
test('opening-round repairs require actual available positive-projection players',()=>{
 const r=sfFour(),pool=[p('QB','CHI'),p('RB','CHI'),p('W/T','CHI'),p('W/T','CHI',1),p('RB','CHI',1)];
 assert.equal(E.wildcardReadiness(r,D.teams,pool).canComplete,true);
 assert.equal(E.wildcardReadiness(r,D.teams,pool.slice(1)).canComplete,false);
 assert.equal(E.wildcardReadiness(r,D.teams,[{...pool[0],points:0},...pool.slice(1)]).canComplete,false);
 const wc=E.wildcardReadiness([p('QB','GB'),p('QB','BUF'),p('QB','SF')],D.teams,pool);assert.equal(wc.active,0);assert.equal(wc.byeCount,2);
});
test('bye handling follows edited seeds, and SF is not banned once first-round coverage exists',()=>{
 const edited=structuredClone(D.teams);edited.find(t=>t.code==='SF').seed=2;edited.find(t=>t.code==='CHI').seed=1;
 assert.equal(E.wildcardReadiness(sfFour(),edited,P).slots,4);
 const r=['Caleb Williams',"D'Andre Swift",'Rome Odunze','Luther Burden','Amon-Ra St. Brown'].map(named);
 assert.equal(E.wildcardReadiness(r,D.teams,P).full,true);
 const cs=E.recommend(P,r,D.teams,{pick:36,next:37}),sf=cs.find(p=>p.name==='Christian McCaffrey');assert.equal(sf.wcCanComplete,true);assert.ok(sf.score>0);
});
test('confirmed advancement structure reaches the 375-entry final',()=>{
 assert.deepEqual(E.ADVANCEMENT.slice(0,3).map(r=>[r.advance,r.group]),[[2,6],[1,10],[1,10]]);
 close(112500*E.ADVANCEMENT.slice(0,3).reduce((s,r)=>s*r.advance/r.group,1),375);assert.equal(E.ADVANCEMENT[3].finalists,375);
});

test('latest bracket, market and NFL qualification inputs match source snapshot',()=>{
 assert.equal(D.retrieved,'2026-12-30');
 assert.match(D.adpRetrieved, /^\d{4}-\d{2}-\d{2}$/);
 if(D.adpVersion)assert.equal(D.adpVersion,require('node:crypto').createHash('sha256').update(fs.readFileSync(path.join(assets,'nfl_playoff_2026_adp.csv'))).digest('hex'));
 const teams=Object.fromEntries(D.teams.map(t=>[t.code,t]));
 assert.equal(teams.CAR.seed,3);assert.equal(teams.NYG.seed,4);
 assert.equal(teams.BUF.odds,39);assert.equal(teams.SF.odds,45);
 assert.equal(teams.SF.championshipQuote,'29%');assert.equal(teams.PIT.championshipQuote,'<1%');
 close(E.wildcardPlayChance(teams.BUF),.01);close(E.wildcardPlayChance(teams.SF),.16);
 close(E.wildcardPlayChance(teams.CHI),.89);close(E.wildcardPlayChance(teams.NYG),.77);
});
test('joint path counts overlap once and requires the same completion to cover R1 and SB',()=>{
 const s=[{a:'BUF',n:'SF',p:1}],r=[p('QB','BUF'),p('RB','BUF'),p('W/T','SF'),p('W/T','SF',1)];
 const av=[p('RB','SF'),p('QB','CHI'),p('RB','CHI'),p('W/T','CHI'),p('W/T','CHI',1),p('RB','CHI',1)];
 const j=E.jointPaths(r,av,D.teams,s);assert.equal(j.paths[0].minPicks,6);assert.equal(j.reachable,1);
 assert.equal(E.jointPaths([...r,p('QB','SF')],av,D.teams,s).reachable,0);
 assert.equal(E.jointPaths(r,av.filter(x=>x.pos!=='QB'),D.teams,s).reachable,0);
 const both=[p('QB','CIN'),p('RB','CIN'),p('W/T','CHI'),p('W/T','CHI',1),p('RB','CHI')];
 assert.equal(E.jointPaths([],both,D.teams,[{a:'CIN',n:'CHI',p:1}]).paths[0].minPicks,5);
});
test('joint minimum agrees with brute-force legal subset completion',()=>{
 const s=[{a:'BUF',n:'CHI',p:1}],pool=[p('QB','BUF'),p('RB','BUF'),p('W/T','BUF'),p('QB','CHI'),p('RB','CHI'),p('W/T','CHI'),p('W/T','CHI',1),p('RB','CIN'),p('W/T','CIN')];
 for(let i=0;i<pool.length;i++){
  const r=pool.slice(0,i),av=pool.slice(i);let min=Infinity;
  for(let mask=0;mask<(1<<av.length);mask++){
   const add=av.filter((_,i)=>mask&(1<<i)),all=[...r,...add];
   if(E.coverage(all.filter(p=>p.team!=='BUF')).full&&E.coverage(all.filter(p=>p.team==='BUF'||p.team==='CHI')).full)min=Math.min(min,add.length);
  }
  assert.equal(E.jointPaths(r,av,D.teams,s).paths[0].minPicks,min);
 }
});
test('same-team QB stack with Chase and Higgins outranks an unrelated competing QB',()=>{
 const r=["Ja'Marr Chase",'Tee Higgins'].map(named);
 const ranked=E.recommend(P,r,D.teams,{pick:13,next:24,size:6,strategy:'final'});
 assert.ok(ranked.find(x=>x.name==='Joe Burrow').score>ranked.find(x=>x.name==='Caleb Williams').score);
});
test('all-round coverage is joint and bounded by each round; bye-only build cannot cover all rounds',()=>{
 const r=sfFour();assert.equal(E.roundCoverage(r,D.teams).allRoundsFull,0);
 const full=['Caleb Williams',"D'Andre Swift",'Rome Odunze','Luther Burden','Amon-Ra St. Brown','Josh Allen','James Cook','D.J. Moore','Khalil Shakir','Christian McCaffrey'].map(named);
 const result=E.roundCoverage(full,D.teams);
 assert.ok(result.allRoundsFull>0);assert.ok(result.rows.every(x=>result.allRoundsFull<=x.full+.0001));
});
test('updated defaults replace stale cached seeds while preserving draft data and explicitly edited brackets',()=>{
 const old=structuredClone(D.teams);old.find(t=>t.code==='CAR').seed=4;old.find(t=>t.code==='NYG').seed=3;
 const state={teams:old,picks:['a'],history:['draft'],bracketEdited:false};
 const fresh=E.refreshDefaultBracket(state,D.teams);
 assert.equal(fresh.teams.find(t=>t.code==='CAR').seed,3);assert.deepEqual(fresh.picks,['a']);assert.deepEqual(fresh.history,['draft']);
 const custom={...state,bracketEdited:true};assert.equal(E.refreshDefaultBracket(custom,D.teams),custom);
});
