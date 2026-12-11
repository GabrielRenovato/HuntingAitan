const fs=require('node:fs');
const path=require('node:path');
// No Linux (Bazzite), o motor e o cliente do Aika rodam no mesmo prefixo Wine:
// as APIs Win32 que o motor usa so enxergam o jogo pelo mesmo wineserver.
const caminhoWine=p=>'Z:'+path.resolve(p).replace(/\//g,'\\');
module.exports=({app,dirname,platform=process.platform,env=process.env})=>{
 const root=path.resolve(dirname,'..');
 if(app.isPackaged){
  const command=path.join(process.resourcesPath,'backend','hunt_backend.exe');
  if(!fs.existsSync(command))throw new Error('Motor ausente. Reinstale o HuntingAitan.');
  return {root:path.dirname(command),dataRoot:app.getPath('userData'),command,args:[]};
 }
 const local=path.join(dirname,'runtime.local.json');
 const config=fs.existsSync(local)?JSON.parse(fs.readFileSync(local,'utf8')):{};
 if(platform==='linux'){
  const prefixo=env.AIKA_WINEPREFIX||config.wineprefix;
  if(!prefixo)throw new Error('Defina wineprefix em aika_hunt_app/runtime.local.json (prefixo Wine onde o Aika roda).');
  const python=env.AIKA_PYTHON||config.python||'C:\\Python312\\python.exe';
  return {root,dataRoot:root,command:env.AIKA_WINE||config.wine||'wine',args:[python,'-u',caminhoWine(path.join(root,'hunt_bridge.py'))],
   env:{WINEPREFIX:prefixo,WINEDEBUG:env.WINEDEBUG||'-all'},caminhoMotor:caminhoWine};
 }
 return {root,dataRoot:root,command:process.env.AIKA_PYTHON||config.python||'python',args:['-u',path.join(root,'hunt_bridge.py')]};
};
