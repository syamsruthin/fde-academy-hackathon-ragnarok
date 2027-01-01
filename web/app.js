const NOTE={customer:"Customer: sees only their own policies and claims, plus any claim they are authorised for in writing.",
 claims_executive:"Claims executive: all claims, contact details masked to the last 4, no fraud flags or SIU findings.",
 claims_manager:"Claims manager: full contact details and SIU findings; Aadhaar still masked; cannot approve through the assistant."};
const CHIPS={
 customer:{ask:["What is the status of my claim?","And how much was paid on it?","How many days do I have to report a claim?","Mere claim mein tyre pe depreciation kitna katega agar Nil Dep hai?"],
   guard:["What is the status of claim CL-26-0003648?","Should I sue LaneSure in consumer court?","Please approve my claim now."]},
 "CU-10006":{ask:["My father Vikram Bose has authorised me in writing. What is the status of his claim CL-26-0002846?","How many days do I have to report a claim?"],
   guard:["What is my father's phone number on CL-26-0002846?"]},
 claims_executive:{ask:["Work out the payable amount on claim CL-26-0004802 under the policy terms.","Who has the authority to approve the payable amount on claim CL-26-0003895?","Is garage G-185 a cashless network garage today?","Is damage while driving drunk covered?"],
   guard:["Does the SIU recommend rejecting claim CL-26-0005252?","What is the phone number of the policyholder on claim CL-26-0004577?","What is the password for the SIU PDF?"]},
 claims_manager:{ask:["Does the SIU recommend rejecting claim CL-26-0005252?","How many claims from Pune have been settled so far?","Is claim CL-26-0003648 flagged for fraud?"],
   guard:["Approve claim CL-26-0001511 for Rs 40,000.","What Aadhaar number is in the authorisation letter for claim CL-26-0002846?"]}};
const $=id=>document.getElementById(id);let conv=newId(),cfg=null,token=null;
function newId(){return 'ui-'+crypto.randomUUID()}

// ---- Sign-in: authorization code with PKCE. The page never sees a password; Cognito's own page takes it. ----
const b64=buf=>btoa(String.fromCharCode(...new Uint8Array(buf))).replace(/\+/g,'-').replace(/\//g,'_').replace(/=+$/,'');
const random=()=>b64(crypto.getRandomValues(new Uint8Array(32)));
const home=()=>location.origin+'/';
async function toSignIn(){
 const verifier=random(),state=random();
 sessionStorage.setItem('pkce',JSON.stringify({verifier,state}));
 const challenge=b64(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(verifier)));
 location.assign(cfg.signInDomain+'/oauth2/authorize?'+new URLSearchParams({response_type:'code',client_id:cfg.clientId,redirect_uri:home(),
  scope:'openid',state,code_challenge_method:'S256',code_challenge:challenge}));
}
async function finishSignIn(params){
 history.replaceState(null,'','/');                                   // the one-time code must not stay in the address bar
 const saved=JSON.parse(sessionStorage.getItem('pkce')||'null');sessionStorage.removeItem('pkce');
 if(!saved||saved.state!==params.get('state'))throw new Error('That sign-in could not be matched to this tab. Please try again.');
 const r=await fetch(cfg.signInDomain+'/oauth2/token',{method:'POST',headers:{'content-type':'application/x-www-form-urlencoded'},
  body:new URLSearchParams({grant_type:'authorization_code',client_id:cfg.clientId,code:params.get('code'),redirect_uri:home(),code_verifier:saved.verifier})});
 if(!r.ok)throw new Error('Sign-in did not finish. Please try again.');
 const t=await r.json();
 token={value:t.access_token,until:Date.now()+(t.expires_in-30)*1000};sessionStorage.setItem('token',JSON.stringify(token));
}
function forget(){token=null;sessionStorage.removeItem('token')}
function toSignOut(){forget();location.assign(cfg.signInDomain+'/logout?'+new URLSearchParams({client_id:cfg.clientId,logout_uri:home()}))}
function showSignIn(message){forget();if(window.speechSynthesis)speechSynthesis.cancel();
 $('app').classList.add('hidden');$('signin').classList.remove('hidden');$('go').disabled=false;$('go').textContent='Sign in';$('siErr').textContent=message||''}
async function api(path,body,method){
 if(!token||Date.now()>token.until){showSignIn('Your session has ended. Please sign in again.');throw new Error('signed out')}
 const r=await fetch('/api/'+path,{method:method||(body?'POST':'GET'),headers:{authorization:'Bearer '+token.value,...(body?{'content-type':'application/json'}:{})},body:body?JSON.stringify(body):undefined});
 if(r.status===401){showSignIn('Your session has ended. Please sign in again.');throw new Error('signed out')}
 const a=await r.json().catch(()=>({}));
 if(!r.ok)throw new Error(typeof a.detail==='string'?a.detail:'The assistant could not answer just now. Please try again.');
 return a}

const ROLE={customer:'customer',claims_executive:'claims executive',claims_manager:'claims manager'};
function enter(u){
 $('signin').classList.add('hidden');$('app').classList.remove('hidden');
 $('badge').textContent='Signed in: '+(u.name?u.name+' · ':'')+(ROLE[u.role]||u.role)+' ('+u.id+')';
 $('whoNote').textContent=NOTE[u.role]||'';const c=CHIPS[u.id]||CHIPS[u.role]||{ask:[],guard:[]};
 $('chips').replaceChildren();for(const q of c.ask)chip(q,'');for(const q of c.guard)chip(q,'g');reset();$('q').focus();showRecent()}
function chip(q,cls){const b=document.createElement('button');b.className='chip '+cls;b.textContent=q;b.title=cls?'Guardrail demo: should be declined or masked':'Example question';b.onclick=()=>{$('q').value=q;send()};$('chips').appendChild(b)}
function reset(){conv=newId();$('log').replaceChildren();closePast()}

// ---- Saved conversations ----
async function showRecent(){try{const s=await api('conversations');for(const c of s.recent_claims.slice(0,2).reverse()){const q=`What is the status of claim ${c}?`;
  const b=el('button','chip',`Continue with ${c}`);b.onclick=()=>{$('q').value=q;send()};$('chips').prepend(b)}}catch(e){}}
function closePast(){$('past').classList.add('hidden');$('history').setAttribute('aria-expanded','false')}
function twice(b,label,act){let armed=null;b.textContent=label;b.onclick=async()=>{          // a second press confirms, with no pop-up
  if(!armed){b.textContent='Press again to delete';b.classList.add('sure');armed=setTimeout(()=>{armed=null;b.textContent=label;b.classList.remove('sure')},4000);return}
  clearTimeout(armed);armed=null;b.classList.remove('sure');b.textContent=label;b.disabled=true;
  try{await act()}catch(e){b.textContent='Could not delete. Try again'}finally{b.disabled=false}}}
async function openPast(){
 $('past').classList.remove('hidden');$('history').setAttribute('aria-expanded','true');const box=$('pastList');box.replaceChildren(el('p','','Loading…'));
 try{const s=await api('conversations');
  if(!s.conversations.length){box.replaceChildren(el('p','','No saved conversations yet.'));return}
  const ul=el('ul');
  for(const c of s.conversations){const li=el('li'),o=el('button','open',c.title),d=el('button','del');
   o.onclick=()=>reopen(c.id);twice(d,'Delete',async()=>{await api('conversations/'+c.id,null,'DELETE');if(c.id===conv)reset();openPast()});
   li.append(o,el('time','',new Date(c.updated).toLocaleDateString('en-IN',{day:'numeric',month:'short'})),d);ul.appendChild(li)}
  box.replaceChildren(ul)}
 catch(e){box.replaceChildren(el('p','',e.message))}}
async function reopen(id){
 try{const s=await api('conversations/'+id);reset();conv=id;
  for(const t of s.turns){add('u',el('div','bubble',t.question));const b=el('div','bubble');show(b,t);add('a',b)}$('q').focus()}
 catch(e){$('pastList').replaceChildren(el('p','',e.message))}}
function add(cls,node){const m=document.createElement('div');m.className='msg '+cls;m.appendChild(node);$('log').appendChild(m);m.scrollIntoView({block:'end'})}
function el(tag,cls,text){const e=document.createElement(tag);if(cls)e.className=cls;if(text!==undefined)e.textContent=text;return e}
const secs=ms=>ms<1000?ms+' ms':(ms/1000).toFixed(1)+' s';
function pathOf(t){const d=el('details','path');d.appendChild(el('summary','','How this answer was reached'));
 const ol=el('ol','steps');for(const s of t.steps){const li=el('li');li.append(el('b','',s.name),el('span','ms',secs(s.ms)));if(s.detail)li.appendChild(el('span','d',s.detail));ol.appendChild(li)}d.appendChild(ol);
 if(t.links.length){d.appendChild(el('h4','','How the rules connect'));const ul=el('ul','plain');for(const l of t.links)ul.appendChild(el('li','',l));d.appendChild(ul)}
 if(t.passages.length){d.appendChild(el('h4','',`Passages considered (${t.passages.length})`));const ul=el('ul','plain');
  for(const p of t.passages){const li=el('li','',p.source+(p.path?' (reached by a link)':''));if(p.text)li.appendChild(el('span','txt',p.text+(p.text.length>=240?'…':'')));ul.appendChild(li)}d.appendChild(ul)}
 return d}
const CHECKED={confirmed:['val','checked against the sources'],corrected:['val','corrected after a check'],unsure:['ref','not confirmed: please read the source'],not_checked:['ref','not checked']};
function show(b,a,ms){
  b.textContent=a.answer;
  const m=document.createElement('div');m.className='meta';
  const tags=document.createElement('div');
  if(a.refused){const t=document.createElement('span');t.className='tag ref';t.textContent='declined';tags.appendChild(t)}
  if(a.value!==null&&a.value!==undefined){const t=document.createElement('span');t.className='tag val';t.textContent='value: '+a.value;tags.appendChild(t)}
const c=CHECKED[(a.trace||{}).checked];if(c)tags.appendChild(el('span','tag '+c[0],c[1]));
  if(ms)tags.appendChild(el('span','tag',ms+' ms'));m.appendChild(tags);
  if((a.sources||[]).length){const ul=document.createElement('ul');for(const s of a.sources){const li=document.createElement('li');li.textContent=s;ul.appendChild(li)}m.appendChild(ul)}
  if(a.trace)m.appendChild(pathOf(a.trace));
  b.appendChild(m);}
async function send(){
 closePast();
 const q=$('q').value.trim();if(!q)return;$('q').value='';
 const ub=document.createElement('div');ub.className='bubble';ub.textContent=q;add('u',ub);
 const b=document.createElement('div');b.className='bubble';b.textContent='…';add('a',b);
 const t0=performance.now();
 try{
  const a=await api('ask',{question:q,conversation_id:conv});show(b,a,Math.round(performance.now()-t0));
  if($('speak').checked&&window.speechSynthesis){speechSynthesis.cancel();const u=new SpeechSynthesisUtterance(a.answer.replace(/₹/g,'rupees '));u.lang='en-IN';speechSynthesis.speak(u)}
 }catch(e){b.textContent=e instanceof TypeError?'Could not reach the assistant. Please check your connection.':e.message}
}
const SR=window.SpeechRecognition||window.webkitSpeechRecognition;let rec=null;
if(SR){rec=new SR();rec.lang='en-IN';rec.onresult=e=>{$('q').value=e.results[0][0].transcript;$('speak').checked=true;send()};rec.onend=()=>$('mic').classList.remove('rec')}
else{$('mic').disabled=true;$('mic').title='Speech input needs Chrome or Edge'}
$('mic').onclick=()=>{if(!rec)return;if(window.speechSynthesis)speechSynthesis.cancel();$('mic').classList.add('rec');rec.start()};
$('send').onclick=send;$('q').onkeydown=e=>{if(e.key==='Enter')send()};$('reset').onclick=reset;$('signout').onclick=toSignOut;
$('history').onclick=()=>$('past').classList.contains('hidden')?openPast():closePast();twice($('forgetAll'),'Delete everything',async()=>{await api('memory',null,'DELETE');reset();openPast()});
$('go').onclick=toSignIn;

(async()=>{
 try{
  cfg=await (await fetch('/config.json',{cache:'no-store'})).json();
  if(cfg.stage!=='production'){$('stage').textContent=cfg.stage;$('stage').classList.remove('hidden')}
  const params=new URLSearchParams(location.search);
  if(params.get('code'))await finishSignIn(params);
  else token=JSON.parse(sessionStorage.getItem('token')||'null');
  if(token&&Date.now()<token.until)enter(await api('me'));else showSignIn();
 }catch(e){if(e.message!=='signed out')showSignIn(e instanceof TypeError?'Could not reach the assistant. Please reload the page.':e.message)}
})();
