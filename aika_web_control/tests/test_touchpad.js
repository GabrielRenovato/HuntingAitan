// Exercita o JavaScript real da página, sem acessar o navegador ou o Windows.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict'),path=require('node:path');
const html=fs.readFileSync(path.join(__dirname,'../static/index.html'),'utf8');
const code=html.slice(html.indexOf('const mouseTouches='),html.indexOf('function openHunting()'));
function setup(){
 let now=0,next=0;const timers=new Map(),actions=[],events={};
 const battle={addEventListener:(kind,fn)=>events[kind]=fn,setPointerCapture:()=>{},getBoundingClientRect:()=>({width:1000,height:500})};
 const context=vm.createContext({Map,Math,performance:{now:()=>now},character:'desktop',battleOpen:true,pending:new Map(),document:{hidden:false,addEventListener:()=>{}},window:{addEventListener:()=>{}},$:id=>id==='battle'?battle:{},resetFrame:()=>{},toast:()=>{},send:(action,params)=>{actions.push({action,...params});return true},setTimeout:(fn,delay)=>{timers.set(++next,{fn,at:now+delay});return next},clearTimeout:id=>timers.delete(id),setInterval:()=>0,clearInterval:()=>{}});
 vm.runInContext(code,context);
 function advance(ms){now+=ms;for(const [id,t]of [...timers])if(t.at<=now){timers.delete(id);t.fn();}}
 function event(kind,id=1,x=100,y=100){events[kind]({pointerId:id,clientX:x,clientY:y,target:{closest:()=>null},preventDefault:()=>{}});}
 return {context,actions,event,advance};
}
for(const duration of [40,449,475,499]){
 const s=setup();s.event('pointerdown');s.advance(duration);s.event('pointerup');
 assert.equal(s.actions.filter(a=>a.action==='mouse_hold'&&a.pressed).length,1,`toque de ${duration}ms`);
 s.advance(80);assert.equal(s.actions.at(-1).pressed,false);
}
{
 const s=setup();s.event('pointerdown');s.event('pointerdown',2);s.event('pointerup');s.event('pointerup',2);
 assert.equal(s.actions.at(-1).action,'click_cursor');assert.equal(s.actions.at(-1).button,'right');assert.ok(!s.actions.some(a=>a.pressed));
}
{
 const s=setup();s.event('pointerdown');s.advance(510);s.event('pointermove',1,150,120);s.event('pointerup');
 assert.deepEqual(s.actions.filter(a=>a.action==='mouse_hold').map(a=>a.pressed),[true,false]);
}
{
 const s=setup();s.event('pointerdown');s.event('pointermove',1,130,100);s.event('pointerup');
 assert.ok(s.actions.some(a=>a.action==='mouse_move'&&a.dx>0));assert.ok(!s.actions.some(a=>a.action==='mouse_hold'));
}
{
 const s=setup();s.event('pointerdown');s.advance(510);s.event('lostpointercapture');
 assert.equal(s.actions.at(-1).pressed,false);
}
{
 const s=setup();vm.runInContext('clickCursor();clickCursor();clearMouseGesture()',s.context);
 assert.deepEqual(s.actions.map(a=>a.pressed),[true,false,true,false]);s.advance(1000);assert.equal(s.actions.length,4);
}
console.log('9 cenários de toque, clique, arrastar e liberação: OK');
