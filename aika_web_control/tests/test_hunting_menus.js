const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict'),path=require('node:path');
const html=fs.readFileSync(path.join(__dirname,'../static/index.html'),'utf8'),panel=fs.readFileSync(path.join(__dirname,'../static/hunt-desktop.html'),'utf8');
const code=html.slice(html.indexOf('function selectRemoteCharacter('),html.indexOf('\nconnect();',html.indexOf('function selectRemoteCharacter(')));
function setup(){
 const calls=[],listeners={},frame={contentWindow:{}},button={};
 const context=vm.createContext({character:'terceira',desktopReturnCharacter:null,location:{origin:'http://pc'},window:{currentStatus:null,addEventListener:(kind,fn)=>listeners[kind]=fn},$:id=>id==='huntFrame'?frame:button,document:{querySelectorAll:()=>[]},clearMouseGesture:()=>calls.push('release-mouse'),stopStick:()=>calls.push('stop-stick'),send:action=>calls.push(action),closeHunting:()=>calls.push('close-viewer'),enterBattle:()=>calls.push('show-desktop'),toast:()=>{},renderBattle:()=>calls.push('render'),openHunting:()=>calls.push('open-existing-bot'),updateInfo:()=>{}});
 vm.runInContext(code,context);return {context,calls,listeners,frame};
}
{
 const s=setup();s.listeners.message({origin:'http://outro',source:s.frame.contentWindow,data:'open-hunting-menus'});s.listeners.message({origin:'http://pc',source:{},data:'open-hunting-menus'});
 assert.equal(s.calls.length,0);assert.equal(s.context.character,'terceira');
 s.listeners.message({origin:'http://pc',source:s.frame.contentWindow,data:'open-hunting-menus'});
 assert.equal(s.context.character,'desktop');assert.equal(s.context.desktopReturnCharacter,'terceira');assert.ok(s.calls.includes('show-desktop'));
 vm.runInContext('returnFromHuntingMenus()',s.context);
 assert.equal(s.context.character,'terceira');assert.equal(s.context.desktopReturnCharacter,null);assert.equal(s.calls.at(-1),'open-existing-bot');
 assert.ok(!s.calls.some(call=>['start','stop','save','hunt_key'].includes(call)));
}
{
 const s=setup();vm.runInContext('returnFromHuntingMenus()',s.context);assert.equal(s.calls.length,0);
 s.context.character='desktop';vm.runInContext('showHuntingMenus()',s.context);assert.equal(s.calls.length,0);
}
assert.ok(panel.includes('id="showMenus"'));assert.ok(panel.includes('data-key="UP"'));assert.ok(panel.includes('data-key="DOWN"'));
assert.ok(panel.includes("parent.postMessage('open-hunting-menus',location.origin)"));
console.log('Menus: origem/iframe validados, Desktop, retorno à mesma conta e nenhum comando ao motor: OK');
