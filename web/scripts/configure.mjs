/** Configure once, keep credential in a hidden server-only file. Never print it. */
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {writeFile} from 'node:fs/promises';
import readline from 'node:readline/promises';
import {Writable} from 'node:stream';
import {readRuntime} from './settings.mjs';
const root=path.resolve(fileURLToPath(new URL('../',import.meta.url)));
const current=await readRuntime(root);
let muted=false;
const output=new Writable({write(chunk,encoding,done){if(!muted)process.stdout.write(chunk,encoding);done();}});
const rl=readline.createInterface({input:process.stdin,output,terminal:process.stdin.isTTY});
try{
 console.log('BELO LIFE - conectar la instancia SIMULADA desplegada. No uses la clave real.');
 const value=(await rl.question(`URL de la API [Enter = ${current.upstream}]: `)).trim()||current.upstream;
 const u=new URL(value);
 if(u.protocol!=='https:'||u.username||u.password||u.search||u.hash)throw new Error('Usa la URL HTTPS sin claves ni parametros.');
 if(/\/[^/]+/.test(u.pathname)&&u.pathname!=='/')throw new Error('Introduce solo la URL base de la instancia.');
 process.stdout.write('Pega la clave SIMULADA del PDF (no se vera al escribir): ');muted=true;
 const supplied=(await rl.question('')).trim();muted=false;process.stdout.write('\n');
 const key=supplied||current.apiKey;
 if(!key)throw new Error('Falta la clave simulada.');
 if(!/^pulso_simulado_[A-Za-z0-9_-]+$/.test(key))throw new Error('Usa exclusivamente la clave de la fila Simulada del documento.');
 await writeFile(path.join(root,'.env'),`# Privado. No subir a GitHub ni publicar.\nPULSO_API_URL=${u.href.replace(/\/$/,'')}\nPULSO_API_KEY=${JSON.stringify(key)}\n`,{mode:0o600});
 console.log('Configuracion guardada en .env. Ahora ejecuta: npm.cmd run dev');
 console.log('El servidor no entrega este archivo al navegador ni lo incluye en dist/.');
}catch(error){muted=false;console.error('\n'+error.message);process.exitCode=1;}finally{rl.close();}
