const fs=require('fs'),vm=require('vm'),path=require('path');
const html=fs.readFileSync(path.join(__dirname,'..','dist','index.html'),'utf8');
const jsonText=html.match(/<script id="bundle" type="application\/json">([\s\S]*?)<\/script>/)[1];
const appJs=html.match(/<script>\s*\n?([\s\S]*?)<\/script>/g).map(s=>s.replace(/^<script[^>]*>|<\/script>$/g,'')).filter(s=>s.includes('byStart')).pop();
function fakeEl(){return{children:[],_html:'',textContent:'',hidden:false,disabled:false,value:'',className:'',dataset:{},onclick:null,style:{},checked:true,classList:{add(){},remove(){},toggle(){}},appendChild(c){this.children.push(c)},addEventListener(){},focus(){},querySelector(){return{dataset:{mode:'study'},children:[]}},set innerHTML(v){this._html=v},get innerHTML(){return this._html}};}
const reg={};
const document={getElementById:id=>id==='bundle'?{textContent:jsonText}:(reg[id]=reg[id]||fakeEl()),createElement:()=>fakeEl(),body:{scrollHeight:0}};
const ctx={document,window:{scrollTo(){}},console,setTimeout,JSON,Math,Object,Int32Array,isNaN,Promise,localStorage:{store:{},getItem(k){return this.store[k]||null},setItem(k,v){this.store[k]=String(v)}}};
vm.createContext(ctx);vm.runInContext(appJs,ctx);
const DB=ctx.DB;
console.log('ye存在?',DB.syls.includes('ye'),'yie存在?',DB.syls.includes('yie'));
console.log('以ye开头的成语数',(DB.byStart[DB.syls.indexOf('ye')]||[]).length);
console.log('以yie开头的成语数',(DB.byStart[DB.syls.indexOf('yie')]||[]).length);
// 索引构建耗时
let t=Date.now(); vm.runInContext(appJs,ctx); console.log('二次建索引 ms',Date.now()-t);
// bot 决策耗时
ctx.resetGame();ctx.userPlay('一心一意');
let times=[];
for(let i=0;i<200&&!ctx.G.over;i++){
  const h=DB.ends[ctx.G.last]>>3;
  const list=ctx.makeOptions(h,0);
  if(!list.length)break;
  ctx.userPlay(DB.words[list[0]]);
  if(ctx.G.over)break;
  const t0=Date.now(); ctx.botTurn(); times.push(Date.now()-t0);
  if(ctx.G.over)break;
}
times.sort((a,b)=>a-b);
console.log('bot决策 次数',times.length,'中位',times[Math.floor(times.length/2)],'最大',times[times.length-1],'ms');
// 严格同调下平均可接数
let sum=0,cnt=0,zero=0;
for(const h of Object.keys(DB.byStart).map(Number)){
  for(const tone of [1,2,3,4]){
    const n=(DB.byStart[h]||[]).filter(id=>(DB.starts[id]&7)===tone).length;
    sum+=n;cnt++; if(n===0)zero++;
  }
}
console.log('严格同调 平均可接',(sum/cnt).toFixed(1),'组合中无解的占比',(zero/cnt*100).toFixed(1)+'%');
// 宽松
let s2=0,c2=0;
for(const h of Object.keys(DB.byStart).map(Number)){s2+=DB.byStart[h].length;c2++;}
console.log('宽松 平均可接',(s2/c2).toFixed(1));
