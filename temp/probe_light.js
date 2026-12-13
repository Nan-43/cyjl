const fs=require('fs'),vm=require('vm');
const html=fs.readFileSync('dist/index.html','utf8');
const jsonText=html.match(/<script id="bundle" type="application\/json">([\s\S]*?)<\/script>/)[1];
const appJs=html.match(/<script>\s*\n?([\s\S]*?)<\/script>/g).map(s=>s.replace(/^<script[^>]*>|<\/script>$/g,'')).filter(s=>s.includes('byStart')).pop();
function fakeEl(){return{children:[],_html:'',textContent:'',hidden:false,disabled:false,value:'',className:'',dataset:{},onclick:null,style:{},checked:true,classList:{add(){},remove(){},toggle(){}},appendChild(c){this.children.push(c)},addEventListener(){},focus(){},querySelector(){return{dataset:{mode:'study'},children:[]}},set innerHTML(v){this._html=v},get innerHTML(){return this._html}}}
const reg={};
const document={getElementById:id=>id==='bundle'?{textContent:jsonText}:(reg[id]=reg[id]||fakeEl()),createElement:()=>fakeEl(),body:{scrollHeight:0}};
const ctx={document,window:{scrollTo(){}},console,setTimeout,clearTimeout,JSON,Math,Object,Int32Array,isNaN,Promise,fetch:async()=>{throw new Error('offline')},localStorage:{store:{},getItem(k){return this.store[k]||null},setItem(k,v){this.store[k]=String(v)}}};
vm.createContext(ctx);vm.runInContext(appJs,ctx);
const DB=ctx.DB;
// 找一条末字轻声、且该音节后面还有大量可接成语的
const out=[];
for(let i=0;i<DB.n;i++){
  if((DB.ends[i]&7)!==5) continue;
  const h=DB.ends[i]>>3;
  const pool=ctx.cands(h,0);
  if(pool.length>5) out.push(`${DB.words[i]} | 末字 ${DB.syls[h]} | 宽松可接 ${pool.length}`);
}
fs.writeFileSync('temp/light_cases.txt',out.slice(0,10).join('\n'),'utf8');
// 严格模式：机器接在轻声后面，能不能接上
const id=DB.words.findIndex((w,i)=>(DB.ends[i]&7)===5 && ctx.cands(DB.ends[i]>>3,0).length>5);
ctx.resetGame(); ctx.G.mode='study'; ctx.G.allowTone=false;
ctx.G.last=id;
const chosen=ctx.choose(DB.ends[id]>>3, 5);
console.log('末字轻声的成语:', DB.words[id], '| needTone=', ctx.needTone(), '| 机器选:', chosen<0?'（接不上！）':DB.words[chosen]);
