(() => {
 const root=document.getElementById('kb-chat'); if(!root)return;
 const panel=root.querySelector('.kb-panel'),toggle=root.querySelector('.kb-toggle'),log=root.querySelector('.kb-log'),input=root.querySelector('input'),suggestions=root.querySelector('.kb-suggestions'),form=root.querySelector('form'),send=form.querySelector('button');
 const history=[]; let pending=false;
 function message(value,who){const el=document.createElement('div');el.className='kb-message '+who;el.textContent=value;el.style.whiteSpace='pre-wrap';log.append(el);log.scrollTop=log.scrollHeight;return el;}
 async function ask(q){
  q=q.trim().slice(0,500);if(!q||pending)return;
  pending=true;send.disabled=true;message(q,'kb-user');input.value='';
  const waiting=message('Thinking…','kb-bot');
  try{
   const response=await fetch(root.dataset.chatUrl,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({question:q,history:history.slice(-4)})});
   const result=await response.json();
   waiting.textContent=result.answer||'Sorry, I could not answer that question.';
   history.push({role:'user',content:q});
   if(history.length>8)history.shift();
  }catch(e){waiting.textContent='The project assistant could not reach KiBot+. Please check the connection and try again.';}
  finally{pending=false;send.disabled=false;log.scrollTop=log.scrollHeight;}
 }
 function open(value){panel.hidden=!value;toggle.setAttribute('aria-expanded',String(value));if(value)input.focus();else toggle.focus();}
 toggle.addEventListener('click',()=>open(panel.hidden));root.querySelector('.kb-close').addEventListener('click',()=>open(false));root.addEventListener('keydown',e=>{if(e.key==='Escape'&&!panel.hidden)open(false);});
 form.addEventListener('submit',e=>{e.preventDefault();ask(input.value);});
 ['How does KiBot+ work?','How do I use the dashboard?','Can I use KiBot+ without Raspberry Pi?'].forEach(q=>{const b=document.createElement('button');b.type='button';b.textContent=q;b.addEventListener('click',()=>ask(q));suggestions.append(b);});
 message('Hello! Welcome to KiBot+. How can I assist you today?','kb-bot');
})();
