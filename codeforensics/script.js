'use strict'
const $=id=>document.getElementById(id), main=$('main')
const esc=x=>String(x??'—').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const date=t=>new Date(t*1000).toLocaleDateString('en-GB',{year:'numeric',month:'short',day:'numeric'})
const pct=x=>x==null?'—':Math.round(x*100)+'%'
const card=(title,body)=>'<section class="card"><h2>'+esc(title)+'</h2>'+body+'</section>'
const hint=x=>'<p class="muted">'+esc(x)+'</p>'
const table=(heads,rows)=>rows.length?'<div class="table-wrap"><table><thead><tr>'+heads.split('|').map(h=>'<th>'+esc(h)+'</th>').join('')+'</tr></thead><tbody>'+rows.map(r=>'<tr>'+r.map(c=>'<td>'+esc(c)+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>':hint('No eligible records in this sample.')
const metrics=items=>'<dl class="metric-list">'+Object.entries(items).map(([k,v])=>'<div class="metric"><dt>'+esc(k)+'</dt><dd>'+esc(v)+'</dd></div>').join('')+'</dl>'
const names={codeforces:'Codeforces',leetcode:'LeetCode'}
const labels={overflow:'Integer overflow',boundary:'Boundary condition',assumption:'Incorrect assumption',implementation:'Implementation',complexity:'Time or memory limit',wrong_answer:'Wrong answer',runtime:'Runtime error',other:'Other verdict'}
let data, busy=false
const nav=[...document.querySelectorAll('[data-view]')]
const scope='Codeforces uses up to 1,000 recent submissions from finished rounds. LeetCode uses up to 20 recent public submissions older than 24 hours and separate contest results.'
function summary(s){
 return metrics({'Problem sessions':s.problems,'Solved':s.solved,'Solve rate':pct(s.solve_rate),'Failed attempts':s.failures,'Retries':s.retries,'Unresolved':s.problems-s.solved})
}
function chart(groups){
 return Object.entries(groups).sort(([a],[b])=>a.localeCompare(b,undefined,{numeric:true})).map(([name,s])=>'<div class="rate-row"><span>'+esc(name.replace('/',' · '))+'</span><meter min="0" max="1" value="'+s.solve_rate+'"></meter><b>'+pct(s.solve_rate)+'</b><small>'+s.solved+'/'+s.problems+' solved · '+s.failures+' failures</small></div>').join('')||hint('No matching metadata.')
}
function patterns(a,details){
 return a.patterns.map(p=>card(labels[p.category]+(p.recurring?' · recurring':''),hint(p.failures+' failed attempts across '+p.distinct_problems+' problems and '+p.contests+' timed contests')+'<p>'+esc(p.objective)+'</p>'+(details?table('Source|Problem|Topics|Verdict|Evidence',p.evidence.map(e=>[names[e.platform],e.problem,e.tags.join(', '),e.verdict,e.basis])):''))).join('')||card('Mistake patterns',hint('No failed attempts observed in this sample.'))
}
function pressure(a){
 const x=a.pressure.early,y=a.pressure.last_quarter
 const diff=x.attempts&&y.attempts?Math.round((y.failure_rate-x.failure_rate)*100):null
 return card('Contest clock',hint('Only timed attempts with a known start and duration are included.')+table('Period|Attempts|Failures|Failure rate',[['First 75%',x],['Final 25%',y]].map(([title,v])=>[title,v.attempts,v.failures,pct(v.failure_rate)]))+hint(diff==null?'Both periods need submissions for comparison.':'Final quarter change in failure rate • '+(diff>0?'+':'')+diff+' percentage points. Problem difficulty can also affect this difference.'))
}
function history(){
 return Object.entries(data.history).map(([k,events])=>{
 const changes=events.map((e,i)=>i?Math.round(e.rating-events[i-1].rating):null)
 const line=events.length>1?'Rating change from first to last listed round • '+Math.round(events.at(-1).rating-events[0].rating):'At least two results are needed for a rating trend.'
 return card(names[k]+' · rated history',hint(line)+table('Date|Contest|Rank|Rating|Change|Solved',events.map((e,i)=>[date(e.start),e.title,e.rank,Math.round(e.rating),changes[i],e.total?e.solved+'/'+e.total:null]).reverse()))
 }).join('')
}
function submissions(){
 return card('Judge records',hint('Add a judge diagnostic or a confirmed cause to a failed submission. Changes stay in this session until the next profile lookup.')+'<input id="filter" type="search" placeholder="Filter by problem, platform or verdict" aria-label="Filter submissions"><div id="matches"></div>')
}
function filter(){
 let q=$('filter').value.toLowerCase()
 let rows=data.rows.map((r,i)=>[r,i]).filter(([r])=>[r.title,r.problem,r.verdict,r.platform,...(r.tags||[])].join(' ').toLowerCase().includes(q)).sort(([a],[b])=>b.timestamp-a.timestamp)
 $('matches').innerHTML=rows.map(([r,i])=>'<article><strong>'+esc(r.title||r.problem)+'</strong> <span class="pill">'+esc(r.verdict)+'</span>'+hint(names[r.platform]+' · '+date(r.timestamp)+' · '+(r.contest?r.event:r.scope||'practice')+' · '+(r.difficulty||'unrated')+' · '+(r.tags||[]).join(', '))+(r.verdict==='OK'?'':'<details><summary>'+(r.cause||r.diagnostic?'Edit evidence':'Add evidence')+'</summary><form data-row="'+i+'"><input aria-label="Diagnostic" maxlength="500" placeholder="Paste the judge message" value="'+esc(r.diagnostic||'')+'"><select aria-label="Cause"><option value="">Automatic classification</option>'+Object.entries(labels).map(([key,name])=>'<option value="'+key+'" '+(key===r.cause?'selected':'')+'>'+name+'</option>').join('')+'</select><button class="btn btn-primary">Update report</button></form></details>')+'</article>').join('')||hint('No matching submissions.')
}
function render(){
 const active=nav.find(n=>n.dataset.view===location.hash.slice(1))||nav[0]
 nav.forEach(n=>n.setAttribute('aria-current',n===active?'page':'false'))
 if(busy)return
 if(!data){
 main.innerHTML='<section class="intro card"><span class="pill">Post-contest review</span><h1>Where did you lose attempts?</h1><p>Enter a Codeforces handle, a LeetCode username, or both above. Review repeated errors, compare contest results and choose what to practise next.</p><button class="btn btn-primary" id="begin">Enter a profile ↑</button></section>'+card('Data coverage',hint(scope))
 $('begin').onclick=()=>$('handle-input').focus()
 return
 }
 const a=data.analysis, view=active.dataset.view
 let content=''
 switch(view){
 case 'overview':
 content=summary(a.summary)+card('Solve rate by topic',chart(a.by_topic))+patterns({...a,patterns:a.patterns.slice(0,2)},false);break
 case 'submissions':content=submissions();break
 case 'forensics':content=hint('A pattern recurs on two or more distinct problems. Verdict-only groups describe symptoms. Add diagnostics in Submission History to refine them.')+patterns(a,true);break
 case 'contests':
 content=card('Timed rounds',table('Date|Round|Solved in order|Retries|Unresolved',a.timeline.slice().reverse().map(t=>[date(t.start),t.contest.split('/')[1],t.solve_order.join(' → ')||'—',t.retries,t.unresolved.join(', ')||'—'])))+
 card('Attempt sequence',hint('Span measures first to last observed submission through acceptance. It excludes time before the first submission.')+table('Round|Problem|Order|First minute|Span (min)|Attempts|Result',a.problems.filter(g=>g.first_attempt_order).map(g=>[g.scope.split('/')[1],g.problem,g.first_attempt_order,Math.floor(g.first_elapsed_seconds/60),Math.round(g.span_seconds/6)/10,g.attempts,g.solved?'Solved':'Unresolved'])))+history();break
 case 'difficulty':content=card('Solve rate by difficulty',hint('Each platform retains its own rating scale. Unknown means no difficulty was returned.')+chart(a.by_difficulty))+card('Solve rate by topic',chart(a.by_topic));break
 case 'pressure':content=pressure(a);break
 case 'report':content='<button class="btn btn-primary" id="print-report">Print / Save PDF</button>'+summary(a.summary)+patterns(a,false)+pressure(a)+card('Difficulty',chart(a.by_difficulty));break
 }
 main.innerHTML='<h1>'+esc(active.textContent.trim())+'</h1>'+hint(Object.entries(data.profiles).map(([k,h])=>names[k]+' / '+h).join('    •    '))+data.warnings.map(w=>'<p class="warn">'+esc(w)+'</p>').join('')+content+card('Reading this report',hint(scope+' A session groups one problem within a contest, practice or unlinked history. '+a.notes.join(' ')))
 if(view==='submissions'){$('filter').oninput=filter;filter()}
 if($('print-report'))$('print-report').onclick=()=>window.print()
}
async function post(path,body){
 const res=await fetch('/api/'+path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body),signal:AbortSignal.timeout(85000)})
 const result=await res.json()
 if(!res.ok)throw Error(result.error||'Lookup failed')
 return result
}
document.addEventListener('submit',async e=>{
 e.preventDefault()
 if(busy)return
 const form=e.target, lookup=form.id==='analyze-form', err=$('handle-error')
 err.hidden=true
 busy=true
 $('analyze-btn').disabled=true
 try{
 if(lookup){
 data=null
 $('source-badge').textContent='Connecting…'
 main.innerHTML=card('Fetching public history',hint('Codeforces requests are spaced to respect rate limits. This may take several seconds.'))
 data=await post('analyze',{codeforces:$('handle-input').value.trim(),leetcode:$('lc').value.trim()})
 location.hash='overview'
 }else{
 const rows=data.rows.slice(),i=Number(form.dataset.row)
 rows[i]={...rows[i],cause:form.querySelector('select').value||null,diagnostic:form.querySelector('input').value}
 data.analysis=await post('review',rows)
 data.rows=rows
 location.hash='forensics'
 }
 }catch(ex){err.textContent=location.protocol==='file:'?'Open Start.bat to launch the backend.':ex.message;err.hidden=false}
 finally{busy=false;$('analyze-btn').disabled=false;$('source-badge').textContent=data?'Live · '+data.rows.length+' records':'No data loaded';render();window.scrollTo(0,0)}
})
function closeMenu(){document.body.classList.remove('sidebar-open');$('overlay').hidden=true}
$('sidebar-toggle').onclick=()=>{
 const mobile=matchMedia('(max-width:899px)').matches
 const toggled=document.body.classList.toggle(mobile?'sidebar-open':'sidebar-collapsed')
 $('overlay').hidden=!(mobile&&toggled)
 $('sidebar-toggle').setAttribute('aria-expanded',String(mobile?toggled:!toggled))
}
$('overlay').onclick=closeMenu
nav.forEach(n=>n.onclick=closeMenu)
window.onhashchange=()=>{render();window.scrollTo(0,0)}
render()
