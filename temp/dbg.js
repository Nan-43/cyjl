const fs=require('fs'),vm=require('vm'),path=require('path');
const html=fs.readFileSync('dist/index.html','utf8');
const jsonText=html.match(/<script id="bundle" type="application\/json">([\s\S]*?)<\/script>/)[1];
const appJs=html.match(/<script>\s*\n?([\s\S]*?)<\/script>/g).map(s=>s.replace(/^<script[^>]*>|<\/script>$/g,'')).filter(s=>s.includes('byStart')).pop();
function fakeEl(){return{children:[],_html:'',textContent:'',hidden:false,disabled:false,value:'',className:'',dataset:{},onclick:null,style:{},checked:true,classList:{add(){},remove(){},toggle(){}},appendChild(c){this.children.push(c)},addEventListener(){},focus(){},querySelector(){return{dataset:{mode:'study'},children:[]}},set innerHTML(v){this._html=v},get innerHTML(){return this._html}}}
const reg={};
const document={getElementById:id=>id==='bundle'?{textContent:jsonText}:(reg[id]=reg[id]||fakeEl()),createElement:()=>fakeEl(),body:{scrollHeight:0}};
const cloud={};let online=false;
const fetchMock=async(url,opts)=>{if(!online)throw new Error('offline');const body=opts&&opts.method==='POST'?JSON.parse(opts.body):null;const name=body?body.name:decodeURIComponent(url.split('name=')[1]||'');if(body){const c=Number.isInteger(body.rounds)&&body.rounds>=0?body.rounds:0;cloud[name]=Math.max((cloud[name]||0)+1,c)}return{ok:true,status:200,json:async()=>({name,rounds:cloud[name]||0})}};
const ctx={document,window:{scrollTo(){}},console,setTimeout,clearTimeout,JSON,Math,Object,Int32Array,isNaN,Promise,fetch:fetchMock,localStorage:{store:{},getItem(k){return this.store[k]||null},setItem(k,v){this.store[k]=String(v)}}};
vm.createContext(ctx);vm.runInContext(appJs,ctx);
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
(async()=>{
 await sleep(30);
 ctx.setAccount('离线侠'); await sleep(30);
 for(let i=0;i<5;i++){
   ctx.resetGame();
   const ok=ctx.userPlay('不哼不哈');
   ctx.botTurn();
   await sleep(10);
   console.log(i,'ok='+ok,'over='+ctx.G.over,'rounds='+ctx.G.rounds,'acct='+ctx.acct.rounds,'store='+ctx.localStorage.store['cyjl.rounds.离线侠']);
 }
})();
