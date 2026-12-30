import * as T from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {RoomEnvironment} from 'three/addons/environments/RoomEnvironment.js';

const $=id=>document.getElementById(id);
const canvas=$('model'), stage=$('stage'), art=$('source');
const D=Math.PI/180, scene=new T.Scene(), camera=new T.OrthographicCamera(-1,1,1,-1,.01,8);
const reference=new Image(), orientation=new T.Vector3();
let controls,renderer,model,scheduled=false,ready=false,compared=false,shadow;
let zoom='full',anim=0,mat='color',gray,unit=1,viewHeight=1.63;
const range={full:[.753,1.63,.55,.004],torso:[1.081,.955,.51,.012],face:[1.387,.284,.248,.024]};
const layers={hair:[],brows:[]},parts=new Map();
const on=(b,v)=>b.setAttribute('aria-pressed',String(v));
const buttons=(id,fn)=>{for(const el of $(id).querySelectorAll('button'))fn(el)};
const set=(id,fn)=>buttons(id,el=>on(el,fn(el)));
const clamp=(v,a,b)=>Math.max(a,Math.min(b,v));
const norm=x=>((x+540)%360)-180;

function bytes(name){
 const d=$(name),raw=d.textContent.trim();d.remove();
 if(Uint8Array.fromBase64)return Uint8Array.fromBase64(raw);
 const out=new Uint8Array(Math.floor(raw.length*.75)-(raw.endsWith('==')?2:raw.endsWith('=')?1:0));
 for(let off=0;off<raw.length;off+=1048576){
  const part=atob(raw.slice(off,off+1048576));
  for(let j=0;j<part.length;j++)out[off*.75+j]=part.charCodeAt(j);
 }
 return out
}
function invalidate(){
 if(scheduled||!ready)return;
 scheduled=true;requestAnimationFrame(draw)
}
function updateSize(){
 if(!renderer)return;
 const w=Math.max(1,stage.clientWidth),h=Math.max(1,stage.clientHeight);
 const aspect=w/h;
 unit=Math.max(1.63,.55/aspect);
 const last=viewHeight;
 camera.top=unit/2;camera.bottom=-unit/2;camera.left=-aspect*unit/2;camera.right=-camera.left;
 viewHeight=zoom?Math.max(range[zoom][1],range[zoom][2]/aspect):last;
 controls.minZoom=unit/3.95;controls.maxZoom=unit/.066;
 camera.zoom=clamp(unit/viewHeight,controls.minZoom,controls.maxZoom);camera.updateProjectionMatrix();
 renderer.setSize(w,h,false);invalidate()
}
function drawReference(a){
 const side=Math.abs(norm(a-90))<46;
 $('refname').textContent='参考图　'+(side?'侧面':'正面');
 if(!reference.naturalWidth)return;
 const ratio=renderer.getPixelRatio(),w=Math.round(art.clientWidth*ratio),h=Math.round(art.clientHeight*ratio);
 if(w!==art.width||h!==art.height){art.width=w;art.height=h}
 if(!w||!h)return;
 const ctx=art.getContext('2d'),s=h/viewHeight*.001,cx=side?320-controls.target.z*1000:340+controls.target.x*1000;
 const cy=1516-controls.target.y*1000;
 ctx.fillStyle=side?'#c4c2c6':'#bcbabc';ctx.fillRect(0,0,w,h);
 const x=w*.5-cx*s,y=h*.5-cy*s,x0=side?680:0;
 // Extend only the outermost background pixels beyond the source sheet.
 const extend=(sx,sy,sw,sh,dx,dy,dw,dh)=>{if(dw>0&&dh>0)ctx.drawImage(reference,sx,sy,sw,sh,dx,dy,dw,dh)};
 const W=680*s,H=1536*s;
 const X=[0,x,x+W,w], Y=[0,y,y+H,h];
 for(let row=0;row<3;row++){
  for(let col=0;col<3;col++){
   let xx=X[col],yy=Y[row],ww=X[col+1]-xx,hh=Y[row+1]-yy;
   extend(x0+(col===2?679:0),row===2?1535:0,col===1?680:1,row===1?1536:1,xx,yy,ww,hh)
  }
 }
}
function draw(){
 scheduled=false;
 viewHeight=unit/camera.zoom;
 const yaw=controls.getAzimuthalAngle()/D,el=90-controls.getPolarAngle()/D;
 $('yaw').textContent=Math.round(yaw)+'°';$('pitch').textContent=Math.round(el)+'°';
 $('arrow').setAttribute('transform','rotate('+(-yaw)+')');
 set('views',el0=>Math.abs(norm(yaw-(+el0.dataset.angle)))<.55&&Math.abs(el)<.55);
 set('frame',b=>b.dataset.view===zoom);
 if(compared)drawReference(yaw);
 shadow.quaternion.copy(camera.quaternion);
 shadow.material.opacity=clamp(1-Math.abs(camera.position.y-controls.target.y)*.84,0,1);
 renderer.render(scene,camera)
}
function change(az,target,height,instant=false){
 cancelAnimationFrame(anim);
 const a0=controls.getAzimuthalAngle()/D, da=norm(az-a0);
 const el=90-controls.getPolarAngle()/D;
 const p0=controls.target.clone(), h0=unit/camera.zoom;
 const t0=performance.now();
 const span=instant||matchMedia('(prefers-reduced-motion: reduce)').matches?0:310;
 function tick(t){
  const x=span?clamp((t-t0)/span,0,1):1, f=x*x*(3-2*x),a=(a0+da*f)*D,b=el*(1-f)*D;
  camera.zoom=unit/(h0*(height/h0)**f);camera.updateProjectionMatrix();
  controls.target.lerpVectors(p0,target,f);
  orientation.set(Math.sin(a)*Math.cos(b),Math.sin(b),Math.cos(a)*Math.cos(b));
  camera.position.copy(controls.target).addScaledVector(orientation,3.12);
  controls.update();invalidate();
  if(x<1)anim=requestAnimationFrame(tick);
 }
 tick(t0)
}
function frame(v,angle=null,instant=false){
 zoom=v;
 const [y,h,w,z]=range[v];
 change(angle??controls.getAzimuthalAngle()/D,new T.Vector3(0,y,z),Math.max(h,w*stage.clientHeight/stage.clientWidth),instant)
}
function surface(mode){
 mat=mode;
 for(const [o,m] of parts)o.material=mat==='color'?m:gray;
 set('material',b=>b.dataset.mode===mode);
 invalidate()
}
function step(factor){
 cancelAnimationFrame(anim);zoom='';
 camera.zoom=clamp(camera.zoom*factor,controls.minZoom,controls.maxZoom);
 camera.updateProjectionMatrix();controls.update();invalidate()
}
function layer(name,v){
 for(const n of layers[name])n.visible=v;
 on($(name),v);renderer.shadowMap.needsUpdate=true;invalidate()
}
function compare(v){
 compared=v;document.body.classList.toggle('compare',v);on($('compare'),v);
 updateSize();invalidate()
}
function panel(v){
 $('settings').classList.toggle('open',v);$('toggle').setAttribute('aria-expanded',String(v))
}
function reset(){
 panel(false);layer('hair',true);layer('brows',true);surface('color');compare(false);frame('full',0)
}
function ui(){
 $('toggle').onclick=()=>panel(!$('settings').matches('.open'));
 $('compare').onclick=()=>compare(!compared);
 $('reset').onclick=reset;
 $('closer').onclick=()=>step(1.32);$('farther').onclick=()=>step(1/1.32);
 for(const name of ['hair','brows'])$(name).onclick=()=>layer(name,$(name).getAttribute('aria-pressed')!=='true');
 buttons('material',b=>b.onclick=()=>surface(b.dataset.mode));
 buttons('frame',b=>b.onclick=()=>frame(b.dataset.view));
 buttons('views',b=>b.onclick=()=>change(+b.dataset.angle,controls.target.clone(),unit/camera.zoom));
 if(!document.fullscreenEnabled)$('expand').hidden=true;
 $('expand').onclick=async()=>{
  if(document.fullscreenElement)await document.exitFullscreen();else await document.documentElement.requestFullscreen();
 };
 document.onfullscreenchange=()=>{
  const label=document.fullscreenElement?'退出全屏':'全屏';
  $('expand').title=label;$('expand').setAttribute('aria-label',label)
 };
 document.addEventListener('pointerdown',e=>{if(!e.target.closest('#toggle,aside'))panel(false)});
 document.addEventListener('keydown',e=>{
  if(e.metaKey||e.ctrlKey||e.altKey||e.isComposing)return;
  switch(e.key.toLowerCase()){
    case 'r':reset();break;
    case 'escape':panel(false);break;
    case '=':case '+':step(1.25);break;
    case '-':step(.8);break;
    case 'arrowleft':case 'arrowright':change(controls.getAzimuthalAngle()/D+(e.key==='ArrowLeft'?-15:15),controls.target.clone(),unit/camera.zoom);break
  }
 });
 canvas.ondblclick=e=>{e.preventDefault();frame(zoom==='face'?'full':'face')};
 let old;
 controls.addEventListener('start',()=>{
  cancelAnimationFrame(anim);old=[camera.zoom,controls.target.clone()];
 });
 controls.addEventListener('change',()=>{if(old&&(Math.abs(camera.zoom-old[0])>.0001||old[1].distanceTo(controls.target)>.0001))zoom='';invalidate()});
 controls.addEventListener('end',()=>old=undefined);
 new ResizeObserver(updateSize).observe(stage);window.addEventListener('resize',updateSize);
}
function lighting(){
 const pmrem=new T.PMREMGenerator(renderer),room=new RoomEnvironment();
 scene.environment=pmrem.fromScene(room,.035).texture;
 scene.environmentIntensity=.26;
 pmrem.dispose();room.dispose();
 scene.add(new T.HemisphereLight(0xfffaf6,0xe2e7fa,.54));
 const spot=(xyz,col,intensity)=>{
  const sun=new T.DirectionalLight(col,intensity);
  sun.position.set(...xyz);sun.target.position.set(0,.8,0);scene.add(sun,sun.target);return sun
 };
 const sun=spot([1.25,2.22,2.25],0xfff2e8,1.36);
 sun.castShadow=true;sun.shadow.mapSize.set(2048,2048);
 Object.assign(sun.shadow.camera,{left:-.51,right:.51,top:.91,bottom:-.91,near:1,far:5});
 sun.shadow.camera.updateProjectionMatrix();sun.shadow.bias=-.00013;sun.shadow.normalBias=.00084;
 spot([-1.6,1.51,1.28],0xe1eeff,.52);spot([-.71,2.4,-1.54],0xfff8f1,1.56);
 spot([1.2,1.32,-2.15],0xe4e6ff,.86);
 const pad=document.createElement('canvas');pad.width=pad.height=192;
 const c=pad.getContext('2d'),grad=c.createRadialGradient(96,96,0,96,96,96);
 grad.addColorStop(0,'#28253558');grad.addColorStop(.5,'#28253529');grad.addColorStop(1,'#28253500');
 c.fillStyle=grad;c.fillRect(0,0,192,192);
 const map=new T.CanvasTexture(pad);map.colorSpace=T.SRGBColorSpace;
 shadow=new T.Mesh(new T.PlaneGeometry(.61,.067),new T.MeshBasicMaterial({map,transparent:true,depthWrite:false}));
 shadow.position.set(0,.009,-.075);shadow.renderOrder=-1;

 scene.add(shadow)
}
async function init(){
 const binary=bytes('data');
 reference.onload=invalidate;reference.src=URL.createObjectURL(new Blob([bytes('art')],{type:'image/png'}));
 renderer=new T.WebGLRenderer({canvas,alpha:true,antialias:true,powerPreference:'high-performance'});
 renderer.setPixelRatio(clamp(window.devicePixelRatio||1,1.22,2));
 renderer.outputColorSpace=T.SRGBColorSpace;
 renderer.toneMapping=T.NoToneMapping;
 
 renderer.shadowMap.enabled=true;renderer.shadowMap.type=T.PCFSoftShadowMap;
 renderer.shadowMap.autoUpdate=false;renderer.shadowMap.needsUpdate=true;
 controls=new OrbitControls(camera,canvas);controls.enableDamping=false;
 controls.screenSpacePanning=true;controls.zoomToCursor=true;
 controls.minPolarAngle=.03;controls.maxPolarAngle=Math.PI-.03;
 controls.target.set(0,.753,.004);camera.position.set(0,.753,3.124);controls.update();
 lighting();
 model=(await new GLTFLoader().parseAsync(binary.buffer,'')).scene;
 gray=new T.MeshStandardMaterial({color:0xb4b4b7,roughness:.82,side:T.DoubleSide});
 const fabrics=new Set();
 model.traverse(o=>{
  if(/^(发根|内层|后发|别耳|侧分|耳鬓|薄刘海|月光)/.test(o.name))layers.hair.push(o);
  if(/睫|眉/.test(o.name))layers.brows.push(o);
  if(!o.isMesh)return;
  // The glTF exporter stores Blender’s sheen color but drops its weight.
  if(o.material.name.startsWith('衣料') && o.material.sheen>0)fabrics.add(o.material);
  parts.set(o,o.material);
  o.castShadow=o.receiveShadow=true;
 });
 for(const m of fabrics){
  m.sheen=.055;
  // Match the dark wool to the reference under this viewer's fill light.
  if(/午夜蓝|绀青/.test(m.name))m.color.multiplyScalar(.76);
 }
 scene.add(model);
 ui();updateSize();frame('full',0,true);ready=true;
 $('status').hidden=true;
 invalidate()
}
init().catch(e=>{
 console.error(e);
 $('status').innerHTML='<span>当前浏览器无法显示三维模型。请用支持 WebGL 2 的浏览器打开本页。</span>';
});
