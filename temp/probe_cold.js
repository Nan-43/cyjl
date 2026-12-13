const fs=require('fs'),vm=require('vm'),path=require('path');
const html=fs.readFileSync(path.join(__dirname,'..','dist','index.html'),'utf8');
const jsonText=html.match(/<script id="bundle" type="application\/json">([\s\S]*?)<\/script>/)[1];
const appJs=html.match(/<script>\s*\n?([\s\S]*?)<\/script>/g).map(s=>s.replace(/^<script[^>]*>|<\/script>$/g,'')).filter(s=>s.includes('byStart')).pop();
function fakeEl(){return{children:[],_html:'',textContent:'',hidden:false,disabled:false,value:'',className:'',dataset:{},onclick:null,style:{},checked:true,classList:{add(){},remove(){},toggle(){}},appendChild(c){this.children.push(c)},addEventListener(){},focus(){},querySelector(){return{dataset:{mode:'study'},children:[]}},set innerHTML(v){this._html=v;this.children=[]},get innerHTML(){return this._html}}}
const reg={};
const document={getElementById:id=>id==='bundle'?{textContent:jsonText}:(reg[id]=reg[id]||fakeEl()),createElement:()=>fakeEl(),body:{scrollHeight:0}};
const ctx={document,window:{scrollTo(){}},console,setTimeout,clearTimeout,JSON,Math,Object,Int32Array,Float64Array,isNaN,Promise,localStorage:{getItem:()=>null,setItem:()=>{}}};
vm.createContext(ctx);vm.runInContext(appJs,ctx);
const DB=ctx.DB,LOG_MAX=Math.log(1+1400);
function oldScore(id,head,prevTone){const g=ctx.G,tail=DB.ends[id]>>3,r=g.rem[tail];
 let v=2.0*Math.log(1+r)/LOG_MAX+1.2*Math.log(1+ctx.minOut(tail))/LOG_MAX+0.5*(ctx.natural(id,head)+1)+1.5*ctx.commonness(id);
 if((DB.starts[id]&7)===prevTone)v+=0.15;if(tail===head)v-=1.0;if(g.recent.indexOf(tail)>=0)v-=0.45;
 v-=0.35*Math.log(1+(g.sylUsed[tail]||0));return v;}
function oldChoose(head,prevTone){const pool=ctx.cands(head,ctx.G.allowTone?0:prevTone);let best=-1,bv=-Infinity;
 for(const id of pool){const v=oldScore(id,head,prevTone);if(v>bv){bv=v;best=id;}}return best;}
const cache={};
function makePlayer(K){if(cache[K])return cache[K];const know=new Set();
 for(const s in DB.byStart){const list=DB.byStart[s].slice().sort((a,b)=>ctx.commonness(b)-ctx.commonness(a));
  for(let i=0;i<Math.min(K,list.length);i++)know.add(list[i]);}return cache[K]=know;}
function playerMove(know){const g=ctx.G,head=DB.ends[g.last]>>3,tone=ctx.needTone();
 const pool=ctx.cands(head,tone).filter(id=>know.has(id));return pool.length?pool[Math.floor(Math.random()*pool.length)]:-1;}
function runGame(chooser,know,start,fresh){ctx.resetGame();if(fresh)ctx.PF=ctx.newProfile();ctx.G.mode='study';
 if(!ctx.userPlay(DB.words[start]))return 0;
 for(let step=0;step<400;step++){
  const head=DB.ends[ctx.G.last]>>3,tone=ctx.needTone();const id=chooser(head,tone);
  if(id<0){ctx.endGame('x','user');break;}
  ctx.play(id,'bot');
  if(!ctx.cands(DB.ends[ctx.G.last]>>3,ctx.needTone()).length){ctx.endGame('x','bot');break;}
  const mv=playerMove(know);if(mv<0){ctx.endGame('x','bot');break;}
  ctx.userPlay(DB.words[mv]);if(ctx.G.over)break;}
 return ctx.G.rounds;}
const starts=[];for(let i=0;i<40;i++)starts.push(Math.floor(Math.random()*DB.n));
console.log('冷启动（每局都清空画像，相当于新账号第一局）');
for(const K of [1,2,3,5]){
 const know=makePlayer(K);let so=0,sn=0;
 for(let i=0;i<30;i++){so+=runGame(oldChoose,know,starts[i],true);sn+=runGame(ctx.choose,know,starts[i],true);}
 console.log(`  K=${K}  旧 ${(so/30).toFixed(1)}  新 ${(sn/30).toFixed(1)}`);
}
console.log('\n同一账号连打 5 局（画像累积），K=2');
const know=makePlayer(2);const seq=[];
for(let g=0;g<5;g++)seq.push(runGame(ctx.choose,know,starts[g],g===0));
console.log('  各局轮数：'+seq.join(' / '));
