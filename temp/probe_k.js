const fs=require('fs'),vm=require('vm'),path=require('path');
const html=fs.readFileSync(path.join(__dirname,'..','dist','index.html'),'utf8');
const jsonText=html.match(/<script id="bundle" type="application\/json">([\s\S]*?)<\/script>/)[1];
const appJs=html.match(/<script>\s*\n?([\s\S]*?)<\/script>/g).map(s=>s.replace(/^<script[^>]*>|<\/script>$/g,'')).filter(s=>s.includes('byStart')).pop();
function fakeEl(){return{children:[],_html:'',textContent:'',hidden:false,disabled:false,value:'',className:'',dataset:{},onclick:null,style:{},checked:true,classList:{add(){},remove(){},toggle(){}},appendChild(c){this.children.push(c)},addEventListener(){},focus(){},querySelector(){return{dataset:{mode:'study'},children:[]}},set innerHTML(v){this._html=v;this.children=[]},get innerHTML(){return this._html}}}
const reg={};
const document={getElementById:id=>id==='bundle'?{textContent:jsonText}:(reg[id]=reg[id]||fakeEl()),createElement:()=>fakeEl(),body:{scrollHeight:0}};
const ctx={document,window:{scrollTo(){}},console,setTimeout,clearTimeout,JSON,Math,Object,Int32Array,Float64Array,isNaN,Promise,localStorage:{getItem:()=>null,setItem:()=>{}}};
vm.createContext(ctx);vm.runInContext(appJs,ctx);
const DB=ctx.DB;
const cache={};
function makePlayer(K){if(cache[K])return cache[K];const know=new Set();
 for(const s in DB.byStart){const list=DB.byStart[s].slice().sort((a,b)=>ctx.commonness(b)-ctx.commonness(a));
  for(let i=0;i<Math.min(K,list.length);i++)know.add(list[i]);}
 return cache[K]=know;}
function playerMove(know){const g=ctx.G,head=DB.ends[g.last]>>3,tone=ctx.needTone();
 const pool=ctx.cands(head,tone).filter(id=>know.has(id));
 return pool.length?pool[Math.floor(Math.random()*pool.length)]:-1;}
function runGame(chooser,know,start){ctx.resetGame();ctx.G.mode='study';
 if(!ctx.userPlay(DB.words[start]))return 0;
 for(let step=0;step<400;step++){
  const head=DB.ends[ctx.G.last]>>3,tone=ctx.needTone();
  const id=chooser(head,tone);
  if(id<0){ctx.endGame('x','user');break;}
  ctx.play(id,'bot');
  if(!ctx.cands(DB.ends[ctx.G.last]>>3,ctx.needTone()).length){ctx.endGame('x','bot');break;}
  const mv=playerMove(know);
  if(mv<0){ctx.endGame('x','bot');break;}
  ctx.userPlay(DB.words[mv]);
  if(ctx.G.over)break;}
 return ctx.G.rounds;}
const starts=[];for(let i=0;i<60;i++)starts.push(Math.floor(Math.random()*DB.n));
const K=+process.argv[2]||5, N=+process.argv[3]||40;
const know=makePlayer(K);let sum=0,cap=0;
for(let i=0;i<N;i++){const r=runGame(ctx.choose,know,starts[i%starts.length]);sum+=r;if(r>=400)cap++;}
console.log(`K=${K} N=${N} 平均 ${(sum/N).toFixed(1)} 轮，打到 400 上限 ${cap} 局`);
