// 探针：在 vm 里跑 dist 的脚本，检查 say()/makeOptions()/数据异常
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
console.log('== 音节显示检查 ==');
for(const s of ['luv','luve','nuv','nuve','juv','xuv','yuv','yie','ha','yi']){
  const i=DB.syls.indexOf(s);
  if(i<0){console.log(s,'不在音节表');continue;}
  console.log(s,'->',[1,2,3,4,5].map(t=>ctx.say(i*8+t)).join(' / '));
}
console.log('\n== 四选一候选在多少首音上凑不满 4 个 ==');
const heads=Object.keys(DB.byStart).map(Number);
let short=[],tails={};
for(const h of heads){
  const set=new Set(DB.byStart[h].map(id=>DB.ends[id]>>3));
  if(set.size<4) short.push([DB.syls[h],set.size]);
}
console.log('首音总数',heads.length,'凑不满4个的',short.length,short.slice(0,10));
console.log('\n== 学习模式在整局中是否总能给出4个候选 ==');
ctx.resetGame();ctx.userPlay('一心一意');
let minOpts=9,steps=0,stuckAt=null;
for(let i=0;i<500;i++){
  const h=DB.ends[ctx.G.last]>>3;
  const list=ctx.makeOptions(h,0);
  if(list.length<minOpts){minOpts=list.length;}
  if(!list.length){stuckAt=DB.words[ctx.G.last];break;}
  ctx.pickOption?0:0;
  const pick=list[0];
  ctx.userPlay(DB.words[pick]);
  if(ctx.G.over)break;
  ctx.botTurn();
  if(ctx.G.over)break;
  steps++;
}
console.log('步数',steps,'最少候选数',minOpts,'卡在',stuckAt);
console.log('\n== 死路成语（末字音节没有任何成语以其开头）==');
const dead=[];
for(let i=0;i<DB.n;i++){const t=DB.ends[i]>>3;if(!DB.byStart[t]||!DB.byStart[t].length)dead.push([DB.words[i],DB.syls[t]]);}
console.log('共',dead.length,'条，示例',dead.slice(0,6));
console.log('\n== 数据里带 v 的音节对应的真实拼音显示 ==');
for(const s of ['luv','luve','nuv','nuve']){const i=DB.syls.indexOf(s);const t=DB.byStart[i]?.[0];console.log(s,'例词',t!==undefined?DB.words[t]:'-');}
