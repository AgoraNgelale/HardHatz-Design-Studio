
/* HardHatz owner portraits: sample art is only for non-live, labeled proposals. */
(function hhOwnerPortrait(){
  const body=document.body;
  if(!body||!body.classList.contains("hh-prospect"))return;
  const home=document.querySelector(".hero .hero-visual");
  const aboutGrid=document.querySelector(".seo-hero-grid");
  const aboutPage=aboutGrid&&Array.from(aboutGrid.querySelectorAll(".eyebrow")).some(el=>el.textContent.trim()==="ABOUT US");
  const target=home|| (aboutPage?aboutGrid:null);
  if(!target||target.querySelector(".hh-owner-figure"))return;
  const script=document.currentScript;
  if(!script)return;
  const demo=(document.querySelector('meta[name="robots"]')?.content||"").toLowerCase().includes("noindex");
  const name=(body.dataset.hhOwnerName||"").trim();
  const filename=(body.dataset.hhOwnerPortrait||"").trim();
  const real=body.dataset.hhOwnerApproved==="true"&&name&&/^[a-z0-9][a-z0-9_-]{0,100}\.(webp|jpg|jpeg|png)$/i.test(filename);
  if(!real&&!demo)return;
  const figure=document.createElement("figure");
  figure.className="hh-owner-figure"+(home?" hh-hero-owner":"");
  const caption=document.createElement("figcaption");
  const picture=document.createElement(real?"img":"div");
  picture.className="hh-owner-image";
  if(real){
    // Files are approved, local to the individual proposal; no third-party hotlinks.
    const base=aboutPage?new URL("../",location.href):new URL("./",location.href);
    picture.src=new URL(filename,base).href;
    picture.alt="Portrait of "+name;
    picture.loading="eager";
    picture.decoding="async";
    caption.textContent=name+" · Owner / operator";
    picture.addEventListener("error",()=>{
      figure.remove();
      if(home)target.classList.remove("hh-has-hero-owner");
      else target.classList.remove("with-photo","hh-owner-about-layout");
    },{once:true});
  }else{
    // Stable variant for this business on both the home and About page.
    const brand=(document.querySelector("header .brand b")?.textContent||document.title).trim();
    let hash=0;
    for(const c of brand)hash=(Math.imul(hash,31)+c.codePointAt(0))>>>0;
    const tile=0+(hash%2);
    picture.classList.add("hh-owner-tile-"+tile);
    picture.setAttribute("role","img");
    picture.setAttribute("aria-label","Illustrative contractor with folded arms, not the actual business owner");
    caption.textContent=home?"Sample portrait · not the owner":"Sample contractor portrait · not the actual owner";
    const load=()=>picture.classList.add("hh-owner-loaded");
    if(home&&"IntersectionObserver" in window){
      const observer=new IntersectionObserver(entries=>{
        if(entries.some(entry=>entry.isIntersecting)){load();observer.disconnect();}
      },{rootMargin:"250px"});
      observer.observe(picture);
    }else load();
  }
  figure.append(picture,caption);
  if(home){target.classList.add("hh-has-hero-owner");target.append(figure);}
  else{target.classList.add("with-photo","hh-owner-about-layout");target.append(figure);}
})();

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

// Highlight each visible trust seal for 1.5s, then rest for five seconds.
// Observe stationary cards, not the growing icons, to avoid edge jitter.
{
  const strip=document.querySelector('.community-trust');
  if(strip && 'IntersectionObserver' in window){
    const icons=Array.from(strip.querySelectorAll('.trust-badge-icon'));
    const toggle=strip.querySelector('.trust-motion-toggle');
    if(icons.length && toggle){
      const motion=window.matchMedia('(prefers-reduced-motion: reduce)');
      const byCard=new Map(icons.map(icon=>[icon.parentElement,icon]));
      const visible=new Set();
      let active=null,cycle=[],cursor=0,timer=null,paused=false,pageActive=true;
      const allowed=()=>!paused && !motion.matches && !document.hidden && pageActive && visible.size>0;
      const clearTimer=()=>{if(timer!==null){clearTimeout(timer);timer=null}};
      const clearActive=()=>{active?.classList.remove('hh-trust-active');active=null};
      const stop=()=>{clearTimer();clearActive();cycle=[];cursor=0};
      const wait=(fn,ms)=>{timer=setTimeout(()=>{timer=null;fn()},ms)};
      const showNext=()=>{
        clearActive();
        if(!allowed()){stop();return}
        // Skip cards that have moved out of view during this round.
        while(cursor<cycle.length && !visible.has(cycle[cursor]))cursor++;
        if(cursor>=cycle.length){
          // All highlights are off during the five-second intermission.
          wait(startCycle,5000);
          return;
        }
        active=cycle[cursor++];
        active.classList.add('hh-trust-active');
        wait(showNext,1500);
      };
      const startCycle=()=>{
        if(!allowed()){stop();return}
        cycle=icons.filter(icon=>visible.has(icon));cursor=0;
        showNext();
      };
      const sync=()=>{
        toggle.hidden=motion.matches;
        if(!allowed()){stop();return}
        if(active && !visible.has(active)){clearTimer();showNext();return}
        if(timer===null)startCycle();
      };
      const observer=new IntersectionObserver(entries=>{
        for(const entry of entries){
          const icon=byCard.get(entry.target);
          if(entry.isIntersecting && entry.intersectionRatio>=.6)visible.add(icon);
          else visible.delete(icon);
        }
        sync();
      },{threshold:[.6]});
      byCard.forEach((icon,card)=>observer.observe(card));
      toggle.hidden=motion.matches;
      toggle.addEventListener('click',()=>{
        paused=!paused;
        toggle.dataset.paused=String(paused);
        const label=paused?'Resume animated highlights':'Pause animated highlights';
        toggle.setAttribute('aria-label',label);toggle.title=label;sync();
      });
      motion.addEventListener?.('change',sync);
      document.addEventListener('visibilitychange',sync);
      window.addEventListener('pagehide',()=>{pageActive=false;stop()});
      window.addEventListener('pageshow',()=>{pageActive=true;sync()});
    }
  }
}
