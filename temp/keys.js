const fs=require('fs'),vm=require('vm'),path=require('path');
const html=fs.readFileSync(path.join(__dirname,'..','dist','index.html'),'utf8');
const jsonText=html.match(/<script id="bundle" type="application\/json">([\s\S]*?)<\/script>/)[1];
const appJs=html.match(/<script>\s*\n?([\s\S]*?)<\/script>/g).map(s=>s.replace(/^<script[^>]*>|<\/script>$/g,'')).filter(s=>s.includes('byStart')).pop();
function fakeEl(){return {children:[],_html:'',textContent:'',hidden:false,disabled:false,value:'',className:'',dataset:{},onclick:null,style:{},checked:true,classList:{add(){},remove(){},toggle(){}},appendChild(c){this.children.push(c);},addEventListener(){},focus(){},querySelector(){return {dataset:{mode:'study'},children:[]};},set innerHTML(v){this._html=v;this.children=[];},get innerHTML(){return this._html;}};}
const reg={};
const document={getElementById:id=>id==='bundle'?{textContent:jsonText}:(reg[id]=reg[id]||fakeEl()),createElement:()=>fakeEl(),body:{scrollHeight:0}};
const ctx={document,window:{scrollTo(){}},console,setTimeout,clearTimeout,JSON,Math,Object,Int32Array,Float64Array,Int8Array,isNaN,Promise,localStorage:{getItem:()=>null,setItem:()=>{}}};
vm.createContext(ctx);vm.runInContext(appJs,ctx);
const DB=ctx.DB;
console.log('DB keys:',Object.keys(DB).join(', '));
for (const k of Object.keys(DB)) {
  const v = DB[k];
  const t = Array.isArray(v) ? 'Array' : (v && v.constructor ? v.constructor.name : typeof v);
  let len = '';
  if (v && typeof v.length === 'number') len = ' len=' + v.length;
  else if (v && typeof v === 'object') len = ' keys=' + Object.keys(v).length;
  console.log(' ', k, '=>', t + len);
}
