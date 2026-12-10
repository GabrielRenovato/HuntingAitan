// Janela de teste isolada e oculta. Não carrega perfis, IPC nem motores reais.
const {app,BrowserWindow}=require('electron'),fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict'),{pathToFileURL}=require('node:url');
const root=path.resolve(__dirname,'..'),out=path.join(root,'build','teste-seletores');fs.mkdirSync(out,{recursive:true});
const ui=path.join(root,'aika_hunt_app'),html=fs.readFileSync(path.join(ui,'index.html'),'utf8');
const select=html.match(/<select id="patrol-mode">[\s\S]*?<\/select>/)[0];
fs.writeFileSync(path.join(out,'index.html'),`<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><link rel="stylesheet" href="${pathToFileURL(path.join(ui,'seletores.css'))}"></head><body style="background:#17261f;color:#ecdfc3;font:14px Tahoma;padding:20px"><label for="patrol-mode">Modo de caça</label>${select}<select id="disabled" disabled><option>Bloqueado</option></select><script>window.counts={input:0,change:0};document.querySelector('#patrol-mode').addEventListener('input',()=>counts.input++);document.querySelector('#patrol-mode').addEventListener('change',()=>counts.change++);</script><script src="${pathToFileURL(path.join(ui,'seletores.js'))}"></script></body></html>`);
let win;
app.whenReady().then(async()=>{
 try{
  win=new BrowserWindow({show:false,width:390,height:600,webPreferences:{sandbox:true,contextIsolation:true,nodeIntegration:false}});
  await win.loadFile(path.join(out,'index.html'));
  const js=code=>win.webContents.executeJavaScript(code);
  async function pointer(selector){const p=await js(`(()=>{const r=document.querySelector(${JSON.stringify(selector)}).getBoundingClientRect();return {x:Math.round(r.x+r.width/2),y:Math.round(r.y+r.height/2)}})()`);win.webContents.sendInputEvent({type:'mouseDown',button:'left',clickCount:1,...p});win.webContents.sendInputEvent({type:'mouseUp',button:'left',clickCount:1,...p});await new Promise(resolve=>setTimeout(resolve,60));}
  await pointer('#patrol-mode');
  let state=await js(`({open:document.querySelector('dialog').open,options:document.querySelectorAll('[role=option]').length,value:document.querySelector('select').value,counts})`);
  assert.equal(state.open,true);assert.equal(state.options,16);assert.equal(state.value,'base');assert.deepEqual(state.counts,{input:0,change:0});
  fs.writeFileSync(path.join(out,'lista-farms.png'),(await win.webContents.capturePage()).toPNG());
  await js(`document.querySelectorAll('[role=option]')[11].click()`);
  state=await js(`({open:document.querySelector('dialog').open,value:document.querySelector('select').value,counts})`);
  assert.equal(state.open,false);assert.equal(state.value,'termes_verit_leste');assert.deepEqual(state.counts,{input:1,change:1});
  await pointer('#patrol-mode');await js(`document.querySelector('.ha-select-cancel').click()`);
  assert.equal(await js(`counts.change`),1);
  await pointer('#patrol-mode');
  await js(`(()=>{const s=document.querySelector('input[type=search]');s.value='Penza';s.dispatchEvent(new Event('input'))})()`);
  assert.equal(await js(`[...document.querySelectorAll('[role=option]')].filter(b=>!b.hidden).length`),2);
  await js(`document.querySelector('.ha-select-cancel').click()`);
  await pointer('#disabled');assert.equal(await js(`document.querySelector('dialog').open`),false);
  await js(`(()=>{const s=document.createElement('select');s.id='dynamic';s.innerHTML='<option value="a">A</option><option value="b">B</option>';document.body.append(s);s.focus();s.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true,cancelable:true}))})()`);
  assert.equal(await js(`document.querySelector('dialog').open`),true);
  await js(`document.querySelectorAll('[role=option]')[1].click()`);
  assert.equal(await js(`document.querySelector('#dynamic').value`),'b');
  await pointer('#patrol-mode');win.webContents.sendInputEvent({type:'keyDown',keyCode:'Escape'});win.webContents.sendInputEvent({type:'keyUp',keyCode:'Escape'});await new Promise(resolve=>setTimeout(resolve,50));
  assert.equal(await js(`document.querySelector('dialog').open`),false);
  assert.equal(await js(`counts.change`),1);
  fs.writeFileSync(path.join(out,'resultado.json'),JSON.stringify({ok:true,options:16,checks:8,screenshot:'lista-farms.png'},null,2));
  console.log('Seletores no Electron: 8 cenários OK; lista renderizada na própria página.');win.destroy();app.exit(0);
 }catch(error){console.error(error);if(win&&!win.isDestroyed())win.destroy();app.exit(1);}
});
