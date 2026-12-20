const grid=document.getElementById('project-grid'), search=document.getElementById('search'), filters=document.getElementById('filters'), count=document.getElementById('result-count'), empty=document.getElementById('empty');
let projects=[], category='All';
const template=document.getElementById('project-template');
function render(){
  const q=search.value.trim().toLowerCase();
  const result=projects.filter(p=>(category==='All'||p.category===category)&&[p.title,p.industry,p.description,p.category,...p.tags].join(' ').toLowerCase().includes(q));
  grid.replaceChildren();
  result.forEach(p=>{
    const node=template.content.cloneNode(true);
    const set=(selector,value)=>node.querySelector(selector).textContent=value;
    const link=(selector,url)=>node.querySelector(selector).href=url;
    set('.preview-domain',new URL(p.preview).host+new URL(p.preview).pathname);
    set('.preview-industry',p.industry);set('.preview-title',p.title);set('.industry',p.industry);set('.status',p.status);set('.project-name',p.title);set('.description',p.description);
    link('.preview-frame',p.preview);link('.primary',p.preview);link('.secondary',p.repository);
    const image=node.querySelector('img');image.src=p.image;image.alt=p.title+' concept preview image';
    p.tags.forEach(t=>{const tag=document.createElement('span');tag.textContent=t;node.querySelector('.tags').append(tag)});
    grid.append(node);
  });
  count.textContent=result.length+' '+(result.length===1?'concept':'concepts');
  empty.hidden=result.length>0;
}
function setCategory(c){category=c;filters.querySelectorAll('button').forEach(b=>{b.classList.toggle('active',b.dataset.category===c);b.setAttribute('aria-pressed',String(b.dataset.category===c))});render()}
filters.addEventListener('click',e=>{const b=e.target.closest('button');if(b)setCategory(b.dataset.category)});
search.addEventListener('input',render);
document.getElementById('clear').addEventListener('click',()=>{search.value='';setCategory('All')});
fetch('projects.json').then(r=>{if(!r.ok)throw new Error('Failed loading concepts');return r.json()}).then(data=>{
  projects=data;document.getElementById('project-number').textContent=projects.length;
  [...new Set(projects.map(p=>p.category))].forEach(c=>{const b=document.createElement('button');b.textContent=c;b.dataset.category=c;b.setAttribute('aria-pressed','false');filters.append(b)});
  render();
}).catch(()=>{count.textContent='Unavailable';document.getElementById('error').hidden=false});
