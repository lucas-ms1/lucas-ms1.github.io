'use strict';
const books=JSON.parse(document.getElementById('catalog').textContent);
const byId=new Map(books.map(book=>[book.id,book]));
const dialog=document.getElementById('book-reader');
let selected=null,previousOverflow='';
function fitSpineText(){
  document.querySelectorAll('.shelf-book').forEach(button=>{
    const title=button.querySelector('.spine-title'),author=button.querySelector('.spine-author');
    const slot=button.closest('.book-slot');
    const share=Math.max(.18,Math.min(.36,author.textContent.length/(title.textContent.length+author.textContent.length)));
    button.style.setProperty('--author-share',`${share*100}%`);
    // Fixed readable typography; expand the physical spine for extra columns.
    title.style.removeProperty('font-size');author.style.removeProperty('font-size');
    for(let width=36;width<=240;width+=2){
      slot.style.setProperty('--spine-width',`${width}px`);
      if([title,author].every(label=>label.scrollHeight<=label.clientHeight&&label.scrollWidth<=label.clientWidth))break;
    }
  });
}
let fitFrame;
function scheduleSpineFit(){cancelAnimationFrame(fitFrame);fitFrame=requestAnimationFrame(fitSpineText)}
window.addEventListener('resize',scheduleSpineFit);
document.fonts.ready.then(scheduleSpineFit);
scheduleSpineFit();
function openBook(button){
  if(dialog.open)return;
  selected=button;
  const book=byId.get(button.dataset.book),from=button.getBoundingClientRect();
  const art=document.getElementById('reader-cover');
  art.replaceChildren();
  const fallback=document.createElement('div');fallback.className='missing-cover';
  const title=document.createElement('strong');title.textContent=book.title;
  const note=document.createElement('span');note.textContent='Cover not yet available';
  fallback.append(title,note);
  const url=book.embeddedCover||book.coverUrl;
  if(url){const img=document.createElement('img');img.src=url;img.alt=book.title+' cover';img.referrerPolicy='no-referrer';img.addEventListener('error',()=>art.replaceChildren(fallback));art.append(img)}else art.append(fallback);
  document.getElementById('reader-title').textContent=book.title;
  const description=document.getElementById('reader-description');
  description.textContent=book.description||'';description.hidden=!book.description;
  const link=document.getElementById('reader-link');link.href=book.bookUrl||book.sourceUrl||'https://www.google.com/search?q='+encodeURIComponent(book.title+' '+book.author);link.textContent=(book.bookUrl||book.sourceUrl)?'View book online':'Find book online';
  previousOverflow=document.body.style.overflow;document.body.style.overflow='hidden';
  dialog.showModal();button.classList.add('pulled');
  const to=art.getBoundingClientRect();
  if(!matchMedia('(prefers-reduced-motion: reduce)').matches)art.animate([
    {transform:`translate(${from.left+from.width/2-to.left-to.width/2}px,${from.top+from.height/2-to.top-to.height/2}px) rotateY(-80deg) scale(.8)`},
    {transform:'translate(0,0) rotateY(0) scale(1)'}
  ],{duration:550,easing:'cubic-bezier(.22,.8,.22,1)'});
  document.querySelector('.reader-close').focus();
}
function closeBook(){dialog.close();document.body.style.overflow=previousOverflow;selected?.classList.remove('pulled');selected?.focus({preventScroll:true})}
document.querySelectorAll('.shelf-book').forEach(button=>button.addEventListener('click',()=>openBook(button)));
document.querySelector('.reader-close').addEventListener('click',closeBook);
document.getElementById('return-book').addEventListener('click',closeBook);
dialog.addEventListener('cancel',event=>{event.preventDefault();closeBook()});
dialog.addEventListener('click',event=>{if(event.target!==dialog)return;const r=dialog.getBoundingClientRect();if(event.clientX<r.left||event.clientX>r.right||event.clientY<r.top||event.clientY>r.bottom)closeBook()});
