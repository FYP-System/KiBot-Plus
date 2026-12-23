document.getElementById('menuToggle')?.addEventListener('click',()=>document.getElementById('sidebar').classList.toggle('open'));document.querySelectorAll('.nav a').forEach(a=>a.addEventListener('click',()=>document.getElementById('sidebar')?.classList.remove('open')));
const pageBackButton=document.getElementById('pageBackButton');
pageBackButton?.addEventListener('click',()=>{
  const fallback=pageBackButton.dataset.fallback;
  try{
    const previous=new URL(document.referrer);
    if(previous.origin===window.location.origin && window.history.length>1){window.history.back();return;}
  }catch(error){}
  window.location.assign(fallback);
});
