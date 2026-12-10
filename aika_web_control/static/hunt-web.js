'use strict';
(() => {
 const character=location.pathname.split('/').filter(Boolean)[1];
 const listeners=new Set();let sequence=0,polling=false,watcherEnabled=false;
 async function rpc(method,value=null){
  const response=await fetch(`/api/hunt/${encodeURIComponent(character)}/${method}`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(value)});
  const result=await response.json();if(!result.ok)throw new Error(result.error||'Falha no HuntingAitan');return result.data;
 }
 async function poll(){if(polling||document.hidden||!listeners.size)return;polling=true;try{
  const state=await rpc('events',sequence);
  watcherEnabled=state.watcher;const watcherButton=document.getElementById('web-watcher');if(watcherButton)watcherButton.textContent=watcherEnabled?'Monitor de avisos: ligado':'Monitorar avisos';
  for(const callback of listeners)callback({event:'web_state',...state});
  for(const event of state.events){sequence=Math.max(sequence,event.sequence);for(const callback of listeners)callback(event)}
 }catch(error){console.warn(error.message)}finally{polling=false}}
 function back(){if(parent!==window)parent.postMessage('close-hunting',location.origin);else location.href='/'}
 window.hunt=Object.freeze({
  info:()=>rpc('info'),checkUpdates:async()=>{alert('Esta integração usa o motor HuntingAitan instalado no PC. Atualizações continuam pelo aplicativo desktop.');return true},
  load:()=>rpc('load'),save:p=>rpc('save',p),clients:()=>rpc('clients'),position:()=>rpc('position'),bar:()=>rpc('barra'),
  native:async profile=>{const path=prompt('Caminho completo do AHI*.bin no PC (pasta C:/GoLevel/AikaOnline/UI):');return path?rpc('native',{path,profile}):null},
  start:p=>rpc('start',p),stop:()=>rpc('stop'),pause:paused=>rpc(paused?'pause':'resume'),
  minimize:async()=>back(),close:async()=>back(),setTitle:async title=>{document.title=title+' · HuntingAitan'},flowEditor:async()=>true,
  logs:async()=>{document.getElementById('activity')?.classList.remove('hidden');document.getElementById('activity')?.scrollIntoView({behavior:'smooth'})},
  onEvent:callback=>{listeners.add(callback);return()=>listeners.delete(callback)}
 });
 setInterval(poll,700);document.addEventListener('visibilitychange',poll);
 document.addEventListener('DOMContentLoaded',()=>{const backLink=document.querySelector('.web-hunt-header a');if(backLink)backLink.onclick=event=>{event.preventDefault();back()};const monitor=document.createElement('button');monitor.id='web-watcher';monitor.textContent='Monitorar avisos';monitor.onclick=async()=>{try{await rpc('watcher',!watcherEnabled);poll()}catch(e){alert(e.message)}};document.querySelector('.web-hunt-header')?.append(monitor)});
})();
