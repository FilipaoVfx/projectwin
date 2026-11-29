import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {readRuntime} from './settings.mjs';
import {createFrontendServer} from './server.mjs';
const args=process.argv.slice(2),portIndex=args.indexOf('--port');
const port=Number(process.env.PORT||(portIndex>=0?args[portIndex+1]:5173));
if(!Number.isInteger(port)||port<1||port>65535)throw new Error('Invalid port: use --port 5173 or set PORT.');
const project=path.resolve(fileURLToPath(new URL('../',import.meta.url)));
const runtime=await readRuntime(project);
if(!runtime.apiKey)throw new Error("Falta PULSO_API_KEY en .env");
// Despliegue público (detrás de un túnel o proxy): BELO_PUBLICO=1 acepta el host público; BELO_ACCESO pide una clave;
// BELO_ESCRITURAS_REALES=1 deja pasar escrituras a una API en modo real (por defecto se bloquean).
const si=v=>['1','true','si','sí'].includes(String(v||'').toLowerCase());
const publico=si(process.env.BELO_PUBLICO),acceso=process.env.BELO_ACCESO||'';
if(publico&&!acceso)throw new Error('BELO_PUBLICO=1 exige BELO_ACCESO: el puente lleva la clave de la API.');
const server=createFrontendServer({root:path.join(project,args.includes('--dist')?'dist':'.'),...runtime,publico,acceso,escriturasReales:si(process.env.BELO_ESCRITURAS_REALES)});
server.on('error',error=>{console.error(error.code==='EADDRINUSE'?'El puerto esta ocupado. Cierra la otra terminal o usa --port 5174.':error.message);process.exitCode=1;});
server.listen(port,'127.0.0.1',()=>{
 console.log(`BELO LIFE: http://localhost:${port}${publico?' (publico, con clave de acceso)':''}`);
 console.log(`API simulada desplegada: ${runtime.upstream}`);
 console.log(runtime.apiKey?'Clave privada cargada desde el entorno del servidor.':'Falta la clave privada en .env.');
 console.log('No necesitas iniciar Python ni el backend en este computador. Ctrl+C para cerrar.');
});
