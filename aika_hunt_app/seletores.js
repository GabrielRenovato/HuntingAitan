// O popup nativo do Chromium não faz parte do HWND capturado pelo Remote.
// Mantém os selects originais e emite os mesmos eventos somente ao confirmar.
(()=>{
 'use strict';
 const dialog=document.createElement('dialog');dialog.id='hunting-select-dialog';dialog.className='ha-select-dialog';
 const title=document.createElement('h2');title.id='hunting-select-title';dialog.setAttribute('aria-labelledby',title.id);
 const search=document.createElement('input');search.type='search';search.placeholder='Buscar opção…';search.setAttribute('aria-label','Buscar opção na lista');
 const list=document.createElement('div');list.className='ha-select-options';list.setAttribute('role','listbox');
 const cancel=document.createElement('button');cancel.type='button';cancel.className='ha-select-cancel';cancel.textContent='Cancelar';
 dialog.append(title,search,list,cancel);document.body.append(dialog);let source=null;
 function clearSource(){const previous=source;source=null;if(previous?.isConnected){previous.setAttribute('aria-expanded','false');previous.focus();}}
 function close(){if(dialog.open)dialog.close();clearSource();}
 dialog.addEventListener('close',()=>{if(!dialog.open)clearSource();});
 cancel.addEventListener('click',close);
 search.addEventListener('input',()=>{const query=search.value.trim().toLocaleLowerCase('pt-BR');for(const button of list.children)button.hidden=!button.textContent.toLocaleLowerCase('pt-BR').includes(query);});
 dialog.addEventListener('keydown',event=>{
  if(!['ArrowDown','ArrowUp','Home','End'].includes(event.key))return;
  const buttons=[...list.children].filter(button=>!button.hidden&&!button.disabled);if(!buttons.length)return;
  event.preventDefault();const at=buttons.indexOf(document.activeElement);
  const next=event.key==='Home'?0:event.key==='End'?buttons.length-1:at<0?(event.key==='ArrowDown'?0:buttons.length-1):Math.max(0,Math.min(buttons.length-1,at+(event.key==='ArrowDown'?1:-1)));
  buttons[next].focus();buttons[next].scrollIntoView({block:'nearest'});
 });
 function open(select){
  if(select.disabled||select.multiple||select.size>1)return;
  if(dialog.open)close();source=select;search.value='';list.replaceChildren();
  title.textContent=select.labels?.[0]?.textContent.trim()||select.getAttribute('aria-label')||'Selecionar opção';
  for(const option of select.options){
   const button=document.createElement('button');button.type='button';button.textContent=option.label;button.setAttribute('role','option');button.setAttribute('aria-selected',String(option.selected));
   button.disabled=option.disabled||(option.parentElement?.tagName==='OPTGROUP'&&option.parentElement.disabled);
   button.addEventListener('click',()=>{
    const current=source;
    if(!current?.isConnected||current.disabled||![...current.options].includes(option)||button.disabled){close();return;}
    const changed=current.value!==option.value;current.value=option.value;close();
    if(changed){current.dispatchEvent(new Event('input',{bubbles:true}));current.dispatchEvent(new Event('change',{bubbles:true}));}
   });list.append(button);
  }
  select.setAttribute('aria-expanded','true');select.setAttribute('aria-controls',dialog.id);dialog.showModal();
  const selected=list.querySelector('[aria-selected="true"]:not(:disabled)')||list.querySelector('button:not(:disabled)');
  if(selected){selected.focus();selected.scrollIntoView({block:'nearest'});}else cancel.focus();
 }
 document.addEventListener('pointerdown',event=>{const select=event.target.closest?.('select');if(!select||select.disabled||select.multiple||select.size>1||event.button!==0)return;event.preventDefault();event.stopPropagation();open(select);},true);
 document.addEventListener('click',event=>{const select=event.target.closest?.('select');if(!select||select.disabled||select.multiple||select.size>1)return;event.preventDefault();event.stopPropagation();if(source!==select||!dialog.open)open(select);},true);
 document.addEventListener('keydown',event=>{const select=event.target.closest?.('select');if(!select||!['Enter',' '].includes(event.key)&&!(event.key==='ArrowDown'&&event.altKey))return;event.preventDefault();event.stopPropagation();open(select);},true);
})();
