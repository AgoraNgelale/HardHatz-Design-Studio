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

// A single observer prepares only content that starts below the viewport.
// There is no per-scroll JS, forced layout during scrolling, or looping animation.
if ('IntersectionObserver' in window && !window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
  const motionPreference = window.matchMedia('(prefers-reduced-motion: reduce)');
  const targets = [...document.querySelectorAll(
    '.section-head, .service-card, .process-intro, .steps article, .quality-lede, .quality-grid article, .owner-photo, .owner-copy, .reviews-intro, .testimonial, .job-card, .neighborhood-copy, .community-town, .about-panel, .about-copy, .review-feature, .review-themes, .faq-grid>div:first-child, .questions details'
  )];
  // Batch all initial geometry reads before changing any classes.
  const upcoming = targets.filter(el => el.getBoundingClientRect().top > window.innerHeight + 18);
  const reveal = (el, animate = true) => {
    el.classList.remove('hh-pending');
    if (animate && !motionPreference.matches) el.classList.add('hh-reveal');
    observer.unobserve(el);
  };
  const observer = new IntersectionObserver(entries => {
    for (const entry of entries) {
      if (entry.isIntersecting) reveal(entry.target);
    }
  }, {rootMargin: '0px 0px 18px 0px', threshold: 0});
  upcoming.forEach(el => {
    observer.observe(el);
    el.classList.add('hh-pending');
  });
  // Keyboard focus must never land on temporarily transparent content.
  document.addEventListener('focusin', event => {
    const pending = event.target.closest?.('.hh-pending');
    if (pending) reveal(pending, false);
  });
  // Clear pending content if the user enables reduced motion while viewing.
  motionPreference.addEventListener?.('change', event => {
    if (event.matches) {
      document.querySelectorAll('.hh-pending').forEach(el => reveal(el, false));
      observer.disconnect();
    }
  });
}

// Demo call buttons show the fictional number without initiating a call.
// Real company builds use an ordinary tel: link instead.
const phoneDemo=document.querySelector('#phone-demo');
if(phoneDemo){
  document.querySelectorAll('[data-demo-phone]').forEach(button=>button.addEventListener('click',()=>phoneDemo.showModal()));
  phoneDemo.addEventListener('click',event=>{if(event.target===phoneDemo)phoneDemo.close()});
}

// Give the final booking band its own one-time, full-panel slide.
// Observe its stationary container so the moving surface never affects triggering.
const closingBand=document.querySelector('.cta-band');
if(closingBand && 'IntersectionObserver' in window){
  const preference=window.matchMedia('(prefers-reduced-motion: reduce)');
  if(!preference.matches && closingBand.getBoundingClientRect().top>window.innerHeight){
    const showClosingBand=(animate=true)=>{
      closingBand.classList.remove('hh-cta-pending');
      closingBand.classList.toggle('hh-cta-revealed',animate && !preference.matches);
      closingObserver.disconnect();
    };
    const closingObserver=new IntersectionObserver(entries=>{
      if(entries.some(entry=>entry.isIntersecting)) showClosingBand();
    },{threshold:0.08});
    closingBand.classList.add('hh-cta-pending');
    closingObserver.observe(closingBand);
    closingBand.addEventListener('focusin',()=>showClosingBand(false),{once:true});
    preference.addEventListener?.('change',event=>{if(event.matches)showClosingBand(false)});
  }
}
