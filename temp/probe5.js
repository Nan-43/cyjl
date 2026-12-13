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
const chars=Object.keys(DB.cf).sort((a,b)=>DB.cf[b]-DB.cf[a]);
console.log('最常见字',chars.slice(0,5).map(c=>c+':'+DB.cf[c]));
let mx=0,mw='';
for(let i=0;i<DB.n;i++){const v=ctx.commonness(i);if(v>mx){mx=v;mw=DB.words[i];}}
console.log('commonness 最大值',mx.toFixed(3),mw,'理论>1?',mx>1);
console.log('LOG_CF',Math.log(1+3000).toFixed(3));
// 平均每步候选池
let sum=0,c=0;
for(const h of Object.keys(DB.byStart)){sum+=DB.byStart[h].length;c++;}
console.log('平均每步可接',(sum/c).toFixed(1));
// 学习模式 4 候选的出口范围
ctx.resetGame();ctx.userPlay('一心一意');
const list=ctx.makeOptions(DB.ends[ctx.G.last]>>3,0);
console.log('开局四选一', list.map(id=>[DB.words[id],DB.syls[DB.ends[id]>>3],ctx.G.rem[DB.ends[id]>>3]]));
// 一局学习模式能走多长（一路选第一个候选）
let steps=0;
ctx.resetGame();ctx.userPlay('一心一意');
while(!ctx.G.over&&steps<1000){
  const h=DB.ends[ctx.G.last]>>3;const l=ctx.makeOptions(h,0);
  if(!l.length)break;
  ctx.userPlay(DB.words[l[0]]); if(ctx.G.over)break;
  ctx.botTurn(); steps++;
}
console.log('一路选第一个候选：步数',steps,'结束原因',ctx.G.over?'结束':'未结束');
