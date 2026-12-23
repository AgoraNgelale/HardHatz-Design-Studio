const dialog=document.querySelector('#booking');
const form=document.querySelector('#booking-form');
const success=document.querySelector('#success');
document.querySelectorAll('[data-book]').forEach(button=>button.addEventListener('click',()=>{
  form.reset();
  success.hidden=true;
  if(button.dataset.service)form.elements.service.value=button.dataset.service;
  dialog.showModal();
}));
dialog.querySelector('.close').addEventListener('click',()=>dialog.close());
dialog.addEventListener('click',event=>{if(event.target===dialog)dialog.close()});
form.addEventListener('submit',event=>{
  event.preventDefault();
  success.hidden=false;
  form.reset();
  success.scrollIntoView({block:'nearest',behavior:'auto'});
});
const menu=document.querySelector('.menu');
const nav=document.querySelector('#nav-links');
menu.addEventListener('click',()=>{
  const open=nav.classList.toggle('open');
  menu.setAttribute('aria-expanded',String(open));
  menu.setAttribute('aria-label',open?'Close menu':'Open menu');
});
nav.querySelectorAll('a').forEach(link=>link.addEventListener('click',()=>{nav.classList.remove('open');menu.setAttribute('aria-expanded','false');menu.setAttribute('aria-label','Open menu')}));

// Navigation remains instant; reveal motion does not alter scrolling.

// Content is always visible. One shared observer triggers a short entrance only once.
if ('IntersectionObserver' in window && !window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
  const revealTargets = document.querySelectorAll(
    '.section-head, .service-card, .steps article, .quality-grid article, .owner-photo, .owner-copy, .testimonial, .job-card, .neighborhood-grid'
  );
  const observer = new IntersectionObserver(entries => {
    for (const entry of entries) {
      if (!entry.isIntersecting) continue;
      entry.target.classList.add('hh-reveal');
      observer.unobserve(entry.target);
    }
  }, {threshold: 0.14});
  revealTargets.forEach(el => observer.observe(el));
}
