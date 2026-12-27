'use strict';
// Preserve the first source and last article, including navigation from Japanese pages.
(() => { try {
  if (!sessionStorage.getItem('leam_src')) {
    const q = new URLSearchParams(location.search), d = {};
    ['utm_source','utm_medium','utm_campaign','utm_content','utm_term','fbclid','gclid','ttclid','msclkid','yclid'].forEach(k => { if (q.get(k)) d[k]=q.get(k).slice(0,120); });
    if (document.referrer) d.ref = new URL(document.referrer).hostname;
    d.lp = location.pathname;
    sessionStorage.setItem('leam_src',JSON.stringify(d));
  }
  const m=location.pathname.match(/^\/(en|zh)\/insights\/([a-z0-9-]+)\/$/);
  if (m) sessionStorage.setItem('leam_col_intl',m[1]+'/insights/'+m[2]);
} catch (_) {} })();
// Link tracking is outside the form-only block, so it also works on other pages.
document.addEventListener('click', e => {
  const a=e.target.closest && e.target.closest('a'); if (!a) return;
  const href=a.getAttribute('href')||'', area=(a.className||'inline').split(' ')[0].slice(0,40);
  let name, action;
  if (a.hasAttribute('download') && /wechat_qr[^/]*\.(jpg|png|svg)$/.test(href)) { name='wechat_qr_save'; action=['wechat','qr_save']; }
  else if (/#wechat$/.test(href)) { name='wechat_open'; action=['wechat','open']; }
  else if (a.protocol==='mailto:') { name='contact_email_click'; action=['contact','email']; }
  if (!name) return;
  try { if (typeof window.gtag==='function') window.gtag('event',name,{link_area:area}); } catch (_) {}
  try { window._hmt && window._hmt.push(['_trackEvent',...action,document.documentElement.lang]); } catch (_) {}
});
// The body, navigation, tables and FAQ are static HTML. JS only enhances controls.
(() => {
  const toggle = document.querySelector('.menu-toggle');
  const nav = document.getElementById('site-nav');
  if (toggle && nav) {
    const setMenu = open => {
      toggle.setAttribute('aria-expanded', String(open));
      toggle.querySelector('span').textContent = open ? toggle.dataset.close : toggle.dataset.open;
      nav.classList.toggle('is-open', open);
    };
    toggle.addEventListener('click', () => setMenu(toggle.getAttribute('aria-expanded') !== 'true'));
    document.addEventListener('keydown', event => {
      if (event.key === 'Escape' && toggle.getAttribute('aria-expanded') === 'true') {
        setMenu(false);
        toggle.focus();
      }
    });
  }
  const form = document.getElementById('contact-form');
  if (!form) return;
  const config = JSON.parse(form.dataset.config);
  const button = form.querySelector('button[type=submit]');
  const label = button.querySelector('span');
  const originalLabel = label.textContent;
  const status = form.querySelector('.form-status');
  const HS = 'https://api.hsforms.com/submissions/v3/integration/submit/245162498/830cbd08-8915-419e-9c55-75c45b15e6a1';
  let busy = false;
  form.querySelectorAll('input,textarea').forEach(input => {
    const validation = () => {
      input.setCustomValidity('');
      if (input.validity.valueMissing || (input.required && !input.value.trim())) input.setCustomValidity(config.error_required);
      else if (input.type === 'email' && (input.validity.typeMismatch || (input.value && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(input.value)))) input.setCustomValidity(config.error_email);
    };
    input.addEventListener('input', validation);
    input.addEventListener('invalid', validation);
  });
  form.addEventListener('submit', async event => {
    event.preventDefault();
    if (busy || !form.reportValidity()) return;
    const data = new FormData(form);
    if (data.get('website')) { button.disabled = true; return; }
    const get = key => String(data.get(key) || '').trim();
    const interest = get('interest');
    // 2026-12-13: optional "how did you hear about LEAM". The same Japanese tag in all three languages so inquiries can be counted together.
    const heardTag=({'Search':'検索','搜索':'検索','AI assistant (ChatGPT, Gemini, etc.)':'AI','AI 助手（ChatGPT、DeepSeek 等）':'AI','Social media':'SNS','社交媒体':'SNS','Referral':'ご紹介','朋友或合作方介绍':'ご紹介','Ad':'広告','广告':'広告','Other':'その他','其他':'その他'})[get('heard')]||'';
    const rawMessage = get('message');
    const topic=({'Short videos':'short_video','短视频':'short_video','LIVE':'live','直播':'live','Both':'both','两个都想了解':'both'})[interest]||'none';
    let article='(none)', src='[Source: direct]';
    try {
      article=sessionStorage.getItem('leam_col_intl')||sessionStorage.getItem('leam_col')||'(none)';
      const d=JSON.parse(sessionStorage.getItem('leam_src')||'{}'), bits=[];
      ['utm_source','utm_medium','utm_campaign','utm_content','utm_term'].forEach(k=>{if(d[k]) bits.push(k+'='+d[k]);});
      ['fbclid','gclid','ttclid','msclkid','yclid'].forEach(k=>{if(d[k]) bits.push(k);});
      if (!bits.length) bits.push(d.ref?'referrer='+d.ref:'direct');
      if (d.lp && !/\/contact\/?$/.test(d.lp)) bits.push('first_page='+String(d.lp).slice(0,80));
      if (article!=='(none)') bits.push('last_article='+article);
      src='[Source: '+bits.join(' ')+']';
    } catch (_) {}
    const evp=method=>({lang:config.lang,method,topic,article,intent:'consult'});
    const message = `【${config.lang.toUpperCase()}】\nInterest / 兴趣: ${interest || '—'}\nBrand URL / 品牌链接: ${get('brand_url') || '—'}\n\n${rawMessage}\n\n${heardTag?'［きっかけ：'+heardTag+'］\n':''}${src}`;
    const payload = {
      fields: [
        {name:'firstname',value:get('name')},
        {name:'email',value:get('email')},
        {name:'company',value:get('company')},
        {name:'message',value:message}
      ],
      context: {pageUri:location.href,pageName:document.title}
    };
    const hutk = (document.cookie.match(/(?:^|;\s*)hubspotutk=([^;]+)/) || [])[1];
    if (hutk) payload.context.hutk = hutk;
    const subject = `【${config.lang.toUpperCase()}】LEAM / ${get('company')} / ${interest}`;
    const body = `${message}\n\nCompany: ${get('company')}\nName: ${get('name')}\nEmail: ${get('email')}`;
    const mailto = `mailto:info@leam.co.jp?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`;
    form.dataset.mailto = mailto;
    busy = true;
    button.disabled = true;
    label.textContent = config.sending;
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 15000);
    try {
      const response = await fetch(HS, {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload),signal:controller.signal});
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      // Analytics failure must never turn an accepted submission into a mail retry.
      try { if (typeof window.gtag === 'function') window.gtag('event','contact_submit',evp('hubspot')); } catch (_) {}
      // contact_submit_ok is derived in GA4 from contact_submit + method=hubspot. Never double-send.
      try { window._hmt && window._hmt.push(['_trackEvent','contact','submit',config.lang]); } catch (_) {}
      status.textContent = config.success_message;
      label.textContent = originalLabel;
      form.dataset.state = 'sent';
    } catch (_) {
      status.textContent = config.fallback;
      button.disabled = false;
      label.textContent = originalLabel;
      busy = false;
      form.dataset.state = 'fallback';
      try { if (typeof window.gtag==='function') window.gtag('event','contact_submit',evp(config.lang==='zh'?'wechat':'mailto')); } catch (_) {}
      try { window._hmt && window._hmt.push(['_trackEvent','contact','fallback',config.lang]); } catch (_) {}
      if (config.lang==='zh') status.scrollIntoView({block:'center'});
      else window.location.href = mailto;
    } finally { clearTimeout(timeout); }
  });
})();

// Progressive enhancement: without JS, all article cards remain visible.
document.querySelectorAll('[data-filter]').forEach(button => {
  button.addEventListener('click', () => {
    document.querySelectorAll('[data-filter]').forEach(b => b.setAttribute('aria-pressed', String(b === button)));
    document.querySelectorAll('[data-pillar]').forEach(card => {
      card.hidden = button.dataset.filter !== 'all' && card.dataset.pillar !== button.dataset.filter;
    });
  });
});

// Keep detailed overseas-contract/company information one tap away on mobile.
// Native details still works without JavaScript; desktop starts expanded.
document.querySelectorAll('[data-home-details]').forEach(details => {
  const viewport = window.matchMedia('(min-width: 720px)');
  details.open = viewport.matches;
  viewport.addEventListener('change', event => { details.open = event.matches; });
});

// R9: source-backed mobile companions; titles/notes stay outside the scrollport.
(async () => {
  const ns='http://www.w3.org/2000/svg';
  await Promise.all([...document.querySelectorAll('.article-figure')].map(async figure => {
    const host=figure.querySelector('.figure-scroll'), img=host?.querySelector('img');
    if (!img) return;
    try {
      const cached=JSON.parse(document.getElementById('figure-mobile-data')?.textContent||'{}')[img.getAttribute('src')];
      let meta,title;
      if(cached){meta=cached.meta;title=cached.title;}
      else{
        const response=await fetch(img.getAttribute('src')); if (!response.ok) return;
        const doc=new DOMParser().parseFromString(await response.text(),'image/svg+xml');
        meta=JSON.parse(doc.querySelector('metadata').textContent);title=doc.querySelector('title').textContent;
      }
      if (!meta.mobile_mode) return;
      figure.dataset.mobileMode=meta.mobile_mode;
      if (meta.mobile_mode==='reflow') {
        const picture=document.createElement('picture'), source=document.createElement('source');
        source.media='(max-width: 1199px)';source.srcset=img.getAttribute('src').replace(/\.svg$/,'.mobile.svg');
        img.before(picture);picture.append(source,img);host.classList.add('r9-reflow');
        return;
      }
      const mobile=document.createElement('div');mobile.className='r9-mobile-scroll';
      const heading=document.createElement('p');heading.className='r9-figure-title';heading.textContent=title;mobile.append(heading);
      const legendBlocks=meta.blocks.filter(b=>b.role==='legend');
      const bodyTop=Math.max(meta.body_top,...legendBlocks.map(b=>b.y+b.lines.length*b.size*1.42+14)), bodyBottom=meta.footer_top, scale=meta.kind==='matrix'?0.62:5/6, right=1152;
      const fixed=meta.blocks.filter(b=>b.y>=bodyTop && b.y<bodyBottom && b.x<100 && b.width<=400 && b.size<=28 && !['legend','note'].includes(b.role));
      let split=fixed.length?Math.min(430,Math.max(...fixed.map(b=>b.x+b.width))+20):0;
      if (split<200) split=0;
      const legends=meta.blocks.filter(b=>b.role==='legend' || (b.y>=bodyTop && b.y<bodyBottom && b.x<100 && b.width>400));
      if (legends.length) {const legend=document.createElement('p');legend.className='r9-legend';legend.textContent=legends.map(b=>b.text).join(' · ');mobile.append(legend);}
      const frame=document.createElement('div');frame.className='r9-scroll-frame';
      const viewport=document.createElement('div');viewport.className='r9-scrollport';viewport.tabIndex=0;viewport.setAttribute('role','region');viewport.setAttribute('aria-label',img.alt);
      const svg=document.createElementNS(ns,'svg');svg.setAttribute('viewBox',`${split} ${bodyTop} ${right-split} ${bodyBottom-bodyTop}`);svg.setAttribute('width',(right-split)*scale);svg.setAttribute('height',(bodyBottom-bodyTop)*scale);svg.setAttribute('aria-label',img.alt);svg.setAttribute('role','img');
      const image=document.createElementNS(ns,'image');image.setAttribute('href',img.getAttribute('src'));image.setAttribute('width',1200);image.setAttribute('height',meta.height);svg.append(image);viewport.append(svg);
      if (split) {
        frame.classList.add('has-pinned');if(meta.kind==='matrix')frame.classList.add('r9-matrix');const pinned=document.createElement('div');pinned.className='r9-pinned';pinned.style.height=`${(bodyBottom-bodyTop)*scale}px`;
        fixed.forEach(b=>{const label=document.createElement('span');label.textContent=b.text;label.style.top=`${(b.y-bodyTop)*scale}px`;pinned.append(label);});frame.append(pinned);
      }
      frame.append(viewport);mobile.append(frame);
      const hint=document.createElement('p');hint.className='r9-scroll-hint';hint.textContent=document.documentElement.lang.startsWith('zh')?'← 左右滑动查看 →':'← Scroll to compare →';mobile.insertBefore(hint,frame);
      const update=()=>{hint.dataset.start=String(viewport.scrollLeft<=1);hint.dataset.end=String(viewport.scrollLeft+viewport.clientWidth>=viewport.scrollWidth-1);};viewport.addEventListener('scroll',update,{passive:true});update();
      const notes=document.createElement('div');notes.className='r9-figure-notes';meta.blocks.filter(b=>b.y>=bodyBottom).forEach(b=>{
        const p=document.createElement('p');
        // Keep the existing numeric range, unit and following punctuation
        // together. This is the visible note, generated from SVG metadata.
        const rx=/[（(]?(?:(?:\d{4}年)?\d{1,2}月\d{1,2}日\s*[—–]\s*(?:\d{4}年)?\d{1,2}月\d{1,2}日|\d{4}年\d{1,2}月\d{1,2}日(?:前|后|起)?|\d[\d,]*(?:\.\d+)?\s*[%％]?\s*[—–]\s*\d[\d,]*(?:\.\d+)?(?:\s*(?:[%％]|个|名|条|年|月|日|家|秒|岁))?)[，,、。；;）)]?/g;
        let start=0;
        for(const match of b.text.matchAll(rx)){
          p.append(b.text.slice(start,match.index));
          const span=document.createElement('span');span.className='r69-note-range';span.textContent=match[0];p.append(span);start=match.index+match[0].length;
        }
        p.append(b.text.slice(start));notes.append(p);
      });mobile.append(notes);
      host.after(mobile);
    } catch(error) { figure.dataset.mobileError=String(error); }
  }));
  document.documentElement.dataset.r9Ready='true';
})();

// R10: motion enhances already visible, accessible content; no dependency or hidden sections.
(() => {
  const reduce = matchMedia('(prefers-reduced-motion: reduce)');
  const active = new Set();
  let observer;
  function install() {
    if (reduce.matches || !('IntersectionObserver' in window)) return;
    observer = new IntersectionObserver(entries => {
      entries.forEach(entry => {
        if (!entry.isIntersecting) return;
        const el = entry.target;
        observer.unobserve(el);
        const animation = el.animate([{opacity:.35,transform:'translateY(18px)'},{opacity:1,transform:'translateY(0)'}],{duration:580,easing:'cubic-bezier(.2,.7,.3,1)'});
        active.add(animation); animation.finished.then(() => active.delete(animation)).catch(() => {});
      });
    },{threshold:.08});
    document.querySelectorAll('.section-heading,.comparison-column,.insight-card,.article-header,.service-art,.contact-aside').forEach(el => observer.observe(el));
    // Count only an existing leading integer, without changing its unit or provenance.
    const countObserver = new IntersectionObserver(entries => entries.forEach(entry => {
      if (!entry.isIntersecting) return;
      countObserver.unobserve(entry.target);
      const el=entry.target, text=el.firstChild;
      if (!text || text.nodeType!==Node.TEXT_NODE) return;
      const m=text.textContent.match(/^(250\+|1,000\+)(?=\s)/);
      if (!m) return;
      const original=text.textContent, number=Number(m[1].replace(/[^0-9]/g,'')), start=performance.now();
      function tick(now) {
        if (reduce.matches) {text.textContent=original;return;}
        const p=Math.min(1,(now-start)/450), value=Math.round(number*(1-Math.pow(1-p,3)));
        text.textContent=p===1?original:value.toLocaleString('en-US')+(m[1].endsWith('+')?'+':'')+original.slice(m[1].length);
        if(p<1)requestAnimationFrame(tick);
      }
      requestAnimationFrame(tick);
    }),{threshold:.5});
    document.querySelectorAll('.section-body>p,.section-body li>span').forEach(el => {
      if (/^(250\+|1,000\+)\s/.test(el.textContent)) countObserver.observe(el);
    });
  }
  install();
  reduce.addEventListener('change',() => {observer?.disconnect();active.forEach(a=>a.cancel());if(!reduce.matches)install();});
  document.addEventListener('visibilitychange',() => {document.documentElement.dataset.motionPaused=String(document.hidden);});
  const menu=document.getElementById('site-nav'), toggle=document.querySelector('.menu-toggle');
  menu?.addEventListener('click', e => {if(e.target.closest('a') && toggle?.getAttribute('aria-expanded')==='true')toggle.click();});
  // A compact native table of contents on phones; never hides the article itself.
  const toc=document.querySelector('.article-toc');
  if(toc && matchMedia('(max-width:719px)').matches)toc.open=false;
})();

// The original number and unit stay in HTML; animation finishes with that exact text.
(() => {
 const reduce=matchMedia('(prefers-reduced-motion: reduce)');
 if(reduce.matches||!('IntersectionObserver' in window))return;
 const counts=new IntersectionObserver(entries=>entries.forEach(entry=>{
  if(!entry.isIntersecting)return;counts.unobserve(entry.target);
  const el=entry.target, original=el.textContent, target=Number(el.dataset.count),start=performance.now();
  const tick=now=>{const p=Math.min(1,(now-start)/450);el.textContent=reduce.matches||p===1?original:String(Math.round(target*(1-(1-p)**3)));if(p<1&&!reduce.matches)requestAnimationFrame(tick);};
  requestAnimationFrame(tick);
 }),{threshold:.4});
 document.querySelectorAll('[data-count]').forEach(el=>counts.observe(el));
})();

// R10 round 5: animate the five approved MCN numbers, preserving final source text.
(() => {
 const reduce=matchMedia('(prefers-reduced-motion: reduce)'), running=new Map();
 const restore=()=>{running.forEach((original,el)=>{el.textContent=original});running.clear()};
 const io=new IntersectionObserver(entries=>entries.forEach(entry=>{
  if(!entry.isIntersecting)return;io.unobserve(entry.target);
  const el=entry.target,original=el.textContent;
  if(reduce.matches)return;
  const value=Number(el.dataset.value),decimals=Number(el.dataset.decimals),start=performance.now();running.set(el,original);
  function tick(now){
   if(reduce.matches){restore();return}
   const progress=Math.min(1,(now-start)/850),current=value*(1-Math.pow(1-progress,3));
   const number=current.toLocaleString('en-US',{minimumFractionDigits:decimals,maximumFractionDigits:decimals});
   el.textContent=progress===1?original:original.replace(/[\d,]+(?:\.\d+)?/,number);
   if(progress<1)requestAnimationFrame(tick);else running.delete(el);
  }requestAnimationFrame(tick);
 }),{threshold:.3});
 document.querySelectorAll('.mcn-count').forEach(el=>io.observe(el));
 reduce.addEventListener('change',()=>{if(reduce.matches)restore()});
})();
// ROUND 8. Intersection-triggered diagrams remain readable without JavaScript.
(() => {
 const reduce=matchMedia('(prefers-reduced-motion: reduce)'),running=new Set();let io;
 const play=(el,frames,options)=>{if(reduce.matches)return;const a=el.animate(frames,options);running.add(a);a.finished.catch(()=>{}).finally(()=>running.delete(a));};
 function install(){
  if(reduce.matches||!('IntersectionObserver' in window))return;
  io=new IntersectionObserver(entries=>entries.forEach(({target:el,isIntersecting})=>{
   if(!isIntersecting)return;io.unobserve(el);el.dataset.r8Played='true';el.classList.add('r8-active');
   if(el.dataset.r8Motion==='bar')play(el,[{transform:'scaleX(0)'},{transform:'scaleX(1)'}],{duration:850,easing:'cubic-bezier(.2,.7,.3,1)'});
   else{
    play(el,[{opacity:.25,transform:'translateY(16px)'},{opacity:1,transform:'translateY(0)'}],{duration:600,delay:Math.min(240,[...el.parentElement.children].indexOf(el)*65),easing:'cubic-bezier(.2,.7,.3,1)'});
    if(el.classList.contains('r8-card')||el.matches('.r8-flow>li'))el.querySelectorAll('svg path,svg rect,svg circle').forEach(path=>{try{const n=path.getTotalLength();play(path,[{strokeDasharray:`${n} ${n}`,strokeDashoffset:n},{strokeDasharray:`${n} ${n}`,strokeDashoffset:0}],{duration:1000,easing:'ease-out'});}catch(_){}});
   }
  }),{threshold:.16});
  document.querySelectorAll('[data-r8-motion]').forEach(el=>io.observe(el));
 }
 install();reduce.addEventListener('change',()=>{io?.disconnect();running.forEach(a=>a.cancel());document.querySelectorAll('.r8-active').forEach(el=>el.classList.remove('r8-active'));if(!reduce.matches)install()});
})();

// Round 24: keep the LIVE note inside its own fee cell at every width.
// Table overflow is based on the actual available width, including open disclosures.
(()=>{const tables=[...document.querySelectorAll('.article-table')];
 const update=e=>e.classList.toggle('is-overflow',e.scrollWidth>e.clientWidth+1);
 const ro=new ResizeObserver(entries=>tables.forEach(update));
 tables.forEach(e=>{ro.observe(e);if(e.firstElementChild)ro.observe(e.firstElementChild);update(e)});
 document.querySelectorAll('details').forEach(e=>e.addEventListener('toggle',()=>tables.forEach(update)));
 document.fonts.ready.then(()=>tables.forEach(update));
})();
