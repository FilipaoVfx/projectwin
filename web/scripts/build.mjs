/** Zero-dependency ES-module bundler for this project's named local imports only. */
import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
const root=path.resolve(fileURLToPath(new URL('../',import.meta.url)));
const seen=new Set(),chunks=[];
const moduleId=file=>'__module_'+path.relative(root,file).replace(/[^a-zA-Z0-9_]/g,'_');
async function visit(file){
 if(seen.has(file))return;seen.add(file);
 let source=await fs.readFile(file,'utf8');
 const imports=[...source.matchAll(/^import\s*\{([^}]+)\}\s*from\s*['"]([^'"]+)['"];?\s*$/gm)];
 for(const match of imports)await visit(path.resolve(path.dirname(file),match[2]));
 const declarations=imports.map(match=>`const {${match[1].replace(/\s+as\s+/g,': ')}}=${moduleId(path.resolve(path.dirname(file),match[2]))};`).join('\n');
 source=source.replace(/^import\s*\{[^}]+\}\s*from\s*['"][^'"]+['"];?\s*$/gm,'');
 const exports=[...source.matchAll(/\bexport\s+(?:async\s+)?(?:function|class|const|let)\s+([A-Za-z_$][\w$]*)/g)].map(m=>m[1]);
 source=source.replace(/\bexport\s+(?=(?:async\s+)?(?:function|class|const|let)\b)/g,'');
 if(/^\s*import\s/m.test(source))throw new Error(`Unsupported import in ${file}`);
 chunks.push(`const ${moduleId(file)}=(()=>{\n${declarations}\n${source}\nreturn {${exports.join(',')}};\n})();`);
}
await visit(path.join(root,'src/app.js'));
// Versión visible en la app: fecha y hora de Colombia del build + huella corta del código.
const {createHash:huella}=await import('node:crypto');
const codigo=chunks.join('\n');
const version={codigo:huella('sha256').update(codigo).update(await fs.readFile(path.join(root,'src/styles.css'),'utf8')).digest('hex').slice(0,7),
 fecha:new Date().toLocaleString('es-CO',{timeZone:'America/Bogota',day:'numeric',month:'short',hour:'2-digit',minute:'2-digit',hour12:false}),creada:new Date().toISOString()};
const bundle='/* BELO LIFE - generated from src/. Run npm run build after edits. */\n"use strict";\nglobalThis.BELO_VERSION='+JSON.stringify(version)+';\n'+codigo;
const css=await fs.readFile(path.join(root,'src/styles.css'),'utf8');
const index=await fs.readFile(path.join(root,'index.html'),'utf8');
const config=await fs.readFile(path.join(root,'config.js'),'utf8');
const icon=await fs.readFile(path.join(root,'assets/favicon.svg'));
await fs.mkdir(path.join(root,'dist/assets'),{recursive:true});
await fs.writeFile(path.join(root,'dist/app.js'),bundle);
await fs.writeFile(path.join(root,'dist/styles.css'),css);
await fs.writeFile(path.join(root,'dist/config.js'),config);
await fs.writeFile(path.join(root,'dist/assets/favicon.svg'),icon);
// PWA: manifiesto, página sin conexión, íconos y service worker con la versión del build (cambia si cambia el código).
const {createHash}=await import('node:crypto');const revision=createHash('sha256').update(bundle).update(css).update(index).digest('hex').slice(0,12);
await fs.mkdir(path.join(root,'dist/assets/icons'),{recursive:true});
for(const f of await fs.readdir(path.join(root,'assets/icons')))await fs.copyFile(path.join(root,'assets/icons',f),path.join(root,'dist/assets/icons',f));
for(const f of ['manifest.webmanifest','offline.html'])await fs.copyFile(path.join(root,f),path.join(root,'dist',f));
await fs.writeFile(path.join(root,'dist/version.json'),JSON.stringify(version)+'\n');
await fs.writeFile(path.join(root,'dist/sw.js'),(await fs.readFile(path.join(root,'sw.js'),'utf8')).replace('__REVISION__',revision));
await fs.writeFile(path.join(root,'dist/index.html'),index.replace('href="src/styles.css"','href="styles.css"').replace('type="module" src="src/app.js"','defer src="app.js"'));
const single=index.replace('<link rel="stylesheet" href="src/styles.css">',()=>`<style>${css}</style>`).replace('href="assets/favicon.svg"',()=>`href="data:image/svg+xml;base64,${icon.toString('base64')}"`).replace('<script src="config.js"></script>','<script>window.BELO_CONFIG={mode:"demo",forceDemo:true,apiBase:"http://localhost:8760",timeout:12000,pollInterval:15000};</script>').replace('<script type="module" src="src/app.js"></script>',()=>`<script>${bundle.replace(/<\/script/gi,'<\\/script')}</script>`);
// La demo de un solo archivo no es instalable: sin manifiesto ni ícono externo.
await fs.writeFile(path.join(root,'belo-life-demo.html'),single.replace(/<link rel="manifest"[^>]*>/,'').replace(/<link rel="apple-touch-icon"[^>]*>/,''));
console.log(`Versión ${version.fecha} · ${version.codigo}. Built dist/ and belo-life-demo.html. ${seen.size} modules; ${(Buffer.byteLength(bundle)/1024).toFixed(1)} KB JavaScript; ${(Buffer.byteLength(css)/1024).toFixed(1)} KB CSS.`);
