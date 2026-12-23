const startButton=document.getElementById('startSessionButton');const endButton=document.getElementById('endSessionButton');const cameraFeed=document.getElementById('cameraFeed');const cameraMessage=document.getElementById('cameraMessage');const sessionStatus=document.getElementById('sessionStatus');const systemMessage=document.getElementById('systemMessage');const currentDate=document.getElementById('currentDate');const currentTime=document.getElementById('currentTime');function updateClock(){const now=new Date();currentDate.textContent=now.toLocaleDateString('en-GB',{day:'numeric',month:'long',year:'numeric'});currentTime.textContent=now.toLocaleTimeString('en-US',{hour:'numeric',minute:'2-digit',second:'2-digit'});}updateClock();setInterval(updateClock,1000);startButton.addEventListener('click',async()=>{systemMessage.textContent='Starting camera...';try{const response=await fetch(START_URL,{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:'course='+encodeURIComponent(document.getElementById('courseSelect')?.value||'')});const result=await response.json();if(!response.ok||!result.ok)throw new Error(result.message||'Unable to start session.');sessionStatus.textContent='Scanning';cameraMessage.classList.add('hidden');cameraFeed.src=VIDEO_FEED_URL+'?t='+Date.now();cameraFeed.classList.remove('hidden');systemMessage.textContent=result.message||'Camera active — attendance session started.';}catch(error){sessionStatus.textContent='Camera Error';cameraFeed.classList.add('hidden');cameraMessage.classList.remove('hidden');systemMessage.textContent=error.message;}});endButton.addEventListener('click',async()=>{try{await fetch(END_URL,{method:'POST'});}finally{cameraFeed.src='';cameraFeed.classList.add('hidden');cameraMessage.classList.remove('hidden');sessionStatus.textContent='Idle';systemMessage.textContent='Attendance session ended.';}});
const recognizedList=document.getElementById('recognizedList');
async function refreshRecognized(){
 if(sessionStatus.textContent!=='Scanning'||!recognizedList)return;
 try{
  const response=await fetch(RECOGNIZED_URL,{cache:'no-store'});
  if(!response.ok)return;
  const data=await response.json();
  recognizedList.replaceChildren();
  if(!data.students.length){recognizedList.textContent='Waiting for verified check-ins...';return;}
  const table=document.createElement('table');table.className='data-table';
  const header=document.createElement('tr');
  for(const label of ['Matric','Name','Check-in','Expression']){
   const th=document.createElement('th');th.textContent=label;header.appendChild(th);
  }
  table.appendChild(header);
  for(const student of data.students){
   const tr=document.createElement('tr');
   for(const value of [student.matric_no,student.name,student.checked_at,student.emotion||'Not available']){
    const td=document.createElement('td');td.textContent=value;tr.appendChild(td);
   }
   table.appendChild(tr);
  }
  recognizedList.appendChild(table);
 }catch(e){ /* Keep camera session alive if a polling request fails. */ }
}
setInterval(refreshRecognized,2500);
