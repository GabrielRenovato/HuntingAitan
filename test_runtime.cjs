const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),os=require('node:os');
const resolve=require('./aika_hunt_app/runtime.cjs');
const dirname=path.join(__dirname,'aika_hunt_app');
const dev=resolve({app:{isPackaged:false},dirname,platform:'win32'});
assert.equal(dev.root,__dirname);assert.equal(dev.args[1],path.join(__dirname,'hunt_bridge.py'));
const testRoot=fs.mkdtempSync(path.join(os.tmpdir(),'huntingaitan-runtime-'));
const resources=path.join(testRoot,'resources');fs.mkdirSync(path.join(resources,'backend'),{recursive:true});
process.resourcesPath=resources;
assert.throws(()=>resolve({app:{isPackaged:true,getPath:()=>testRoot},dirname}),/Motor ausente/);
fs.writeFileSync(path.join(resources,'backend','hunt_backend.exe'),'');
const packaged=resolve({app:{isPackaged:true,getPath:()=>testRoot},dirname});
assert.equal(packaged.dataRoot,testRoot);assert.deepEqual(packaged.args,[]);assert.ok(packaged.command.endsWith('hunt_backend.exe'));
if(process.platform!=='win32'){
// Pasta sem runtime.local.json: o arquivo real da maquina nao interfere no teste.
const linuxDir=path.join(testRoot,'aika_hunt_app');fs.mkdirSync(linuxDir);
assert.throws(()=>resolve({app:{isPackaged:false},dirname:linuxDir,platform:'linux',env:{}}),/wineprefix/);
const linux=resolve({app:{isPackaged:false},dirname:linuxDir,platform:'linux',env:{AIKA_WINEPREFIX:'/home/u/Games/aika'}});
assert.equal(linux.command,'wine');assert.equal(linux.env.WINEPREFIX,'/home/u/Games/aika');
assert.equal(linux.args[2],'Z:'+path.join(testRoot,'hunt_bridge.py').replace(/\//g,'\\'));
assert.equal(linux.caminhoMotor('/home/u/x.json'),'Z:\\home\\u\\x.json');
}
console.log('OK: caminhos portateis, backend empacotado e dados separados da instalacao.');
