const fs=require('fs'),path=require('path'),esbuild=require('esbuild')
const root=path.resolve(__dirname,'../..'),read=(f)=>fs.readFileSync(f,'utf8')
const js=esbuild.buildSync({entryPoints:['viewer.js'],bundle:true,write:false,platform:'browser',minify:true,target:['safari16','chrome100'],legalComments:'none'}).outputFiles[0].text
const html=read('viewer.html').replace('@STYLE@',()=>read('viewer.css')).replace('@JS@',()=>js.replace(/<\/script/ig,'<\\/script'))
 .replace('@MODEL@',()=>fs.readFileSync(path.join(root,'回眸.glb')).toString('base64'))
 .replace('@REF@',()=>fs.readFileSync(path.join(root,'参考图.png')).toString('base64'))
 .replace('@NOTICE@',()=>read('node_modules/three/LICENSE'))
fs.writeFileSync('index.new',html);fs.renameSync('index.new',path.join(root,'index.html'))
console.log('index.html', (Buffer.byteLength(html)/1048576).toFixed(1),'MiB')
