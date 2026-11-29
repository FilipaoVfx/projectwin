/** Read server-only settings. Never copy private values into publicConfig. */
import {readFile} from 'node:fs/promises';
import path from 'node:path';
import vm from 'node:vm';
export async function readRuntime(root,env=process.env){
 const sandbox={window:{}};
 vm.runInNewContext(await readFile(path.join(root,'config.js'),'utf8'),sandbox,{timeout:1000});
 const publicConfig=JSON.parse(JSON.stringify(sandbox.window.BELO_CONFIG||{}));
 // Even accidental secret settings cannot be returned by the runtime config endpoint.
 for(const key of ['apiKey','token','clave','secret','PULSO_API_KEY'])delete publicConfig[key];
 let text='';for(const name of ['.env.local','.env']){try{text=await readFile(path.join(root,name),'utf8');}catch(error){if(error.code!=='ENOENT')throw error;}}
 const values={};for(const line of text.split(/\r?\n/)){
  const match=line.match(/^\s*(PULSO_API_URL|PULSO_API_KEY)\s*=\s*(.*?)\s*$/);if(!match)continue;
  let value=match[2];if(value.startsWith('"')){try{value=JSON.parse(value);}catch{throw new Error('Revisa el formato de .env.');}}else if(value.startsWith("'")&&value.endsWith("'"))value=value.slice(1,-1);
  values[match[1]]=value;
 }
 const upstream=env.PULSO_API_URL||values.PULSO_API_URL||publicConfig.apiBase;
 const apiKey=env.PULSO_API_KEY||values.PULSO_API_KEY||'';
 return {publicConfig,upstream,apiKey};
}
