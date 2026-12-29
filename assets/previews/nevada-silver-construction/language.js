(() => {
 const key='nevada-silver-language-explicit-v1';
 const dialog=document.getElementById('fg-language-dialog'), toggle=document.getElementById('fg-language-switch');
 let language=null;
 const saved=()=>{try{const v=localStorage.getItem(key);if(v==='en'||v==='es')return v}catch{}try{const v=sessionStorage.getItem(key);if(v==='en'||v==='es')return v}catch{}return null}
 function apply(lang){language=lang;document.documentElement.lang=lang;document.title=document.body.dataset[lang==='es'?'titleEs':'titleEn'];document.querySelector('meta[name=description]').content=document.body.dataset[lang==='es'?'descriptionEs':'descriptionEn'];document.querySelectorAll('option[data-en]').forEach(o=>{o.textContent=o.dataset[lang]});toggle.setAttribute('aria-label',lang==='es'?'Cambiar idioma':'Change language');}
 let fallback=false;
 function open(){if(dialog.open)return;try{dialog.showModal()}catch{fallback=true;dialog.setAttribute('open','');dialog.classList.add('fg-language-fallback');document.body.classList.add('fg-language-fallback-open')}dialog.querySelector('button').focus()}
 function close(){if(fallback){dialog.removeAttribute('open');dialog.classList.remove('fg-language-fallback');document.body.classList.remove('fg-language-fallback-open');fallback=false;}else if(dialog.open)dialog.close()}
 function select(lang){apply(lang);try{localStorage.setItem(key,lang)}catch{}try{sessionStorage.setItem(key,lang)}catch{}close();toggle.focus()}
 dialog.querySelectorAll('[data-nv-choice]').forEach(b=>b.addEventListener('click',()=>select(b.dataset.nvChoice)));
 dialog.addEventListener('cancel',event=>{event.preventDefault();if(language)close()});
 toggle.addEventListener('click',open);
 const current=saved();if(current)apply(current);else open();
 addEventListener('pageshow',()=>{const current=saved();if(current)apply(current);else open()});
})();
