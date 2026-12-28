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
 close(sc.find(s=>s.a==='BUF'&&s.n==='SF').p,.4/1.01*.44);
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
