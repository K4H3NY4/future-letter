gsap.registerPlugin(ScrollTrigger);

/* ─── STATE ─────────────────────────────────────────────────────── */
let currentStep = 1;
const totalSteps = 7;

/* ─── ENTRANCE TIMELINE ──────────────────────────────────────────── */
const tl = gsap.timeline({ defaults: { ease: 'power3.out' } });

tl.to('#navbar', {
    y: 0, opacity: 1, duration: 0.75, clearProps: 'transform'
  }, 0)
  .to('.badge', {
    x: 0, opacity: 1, duration: 0.5
  }, 0.3)
  .to('#title-line-1', {
    y: 0, opacity: 1, duration: 0.65
  }, 0.42)
  .to('#title-line-2', {
    y: 0, opacity: 1, duration: 0.65
  }, 0.54)
  .to('#hero-sub', {
    y: 0, opacity: 1, duration: 0.55
  }, 0.7)
  .to('#hero-actions', {
    y: 0, opacity: 1, duration: 0.5
  }, 0.82)
  .to('#form-card-wrap', {
    x: 0, opacity: 1, duration: 0.95, ease: 'power4.out'
  }, 0.35)
  .to('.deco-circle', {
    opacity: 1, duration: 1.2, ease: 'power2.out'
  }, 0.5)
  .to('.deco-bolt', {
    opacity: 1, scale: 1, duration: 0.55, ease: 'back.out(1.7)'
  }, 0.85)
  .to('.deco-bolt-sm', {
    opacity: 1, scale: 1, duration: 0.45, ease: 'back.out(2)'
  }, 0.95)
  .to('.deco-tick', {
    opacity: 1, y: 0, duration: 0.45
  }, 1.0)
  .to('.deco-star', {
    opacity: 1, scale: 1, rotate: 0, duration: 0.6, ease: 'back.out(1.5)'
  }, 1.05)
  .to('.deco-squiggle', {
    opacity: 1, x: 0, duration: 0.5
  }, 1.1);

/* Set initial states for GSAP to animate FROM */
gsap.set('.deco-bolt',    { scale: 0 });
gsap.set('.deco-bolt-sm', { scale: 0 });
gsap.set('.deco-star',    { scale: 0, rotate: -20 });
gsap.set('.deco-squiggle',{ x: 20 });
gsap.set('.deco-tick',    { y: -12 });
gsap.set('#navbar',       { y: -60, opacity: 0 });
gsap.set('.badge',        { x: -30, opacity: 0 });
gsap.set('#hero-sub',     { y: 20, opacity: 0 });
gsap.set('#hero-actions', { y: 20, opacity: 0 });

/* ─── AMBIENT / LOOP ANIMATIONS ──────────────────────────────────── */
gsap.to('.deco-bolt', {
  y: -14, duration: 2.3, repeat: -1, yoyo: true, ease: 'sine.inOut', delay: 1.4
});

gsap.to('.deco-bolt-sm', {
  y: 10, duration: 1.9, repeat: -1, yoyo: true, ease: 'sine.inOut', delay: 1.7
});

gsap.to('.deco-star', {
  y: 12, rotate: 18, duration: 3.0, repeat: -1, yoyo: true, ease: 'sine.inOut', delay: 1.2
});

gsap.to('.deco-squiggle', {
  y: -8, duration: 2.6, repeat: -1, yoyo: true, ease: 'sine.inOut', delay: 1.5
});

gsap.to('.deco-circle', {
  rotate: 360, duration: 60, repeat: -1, ease: 'none', transformOrigin: 'center center'
});

gsap.to('#hand-emoji', {
  rotate: 18, duration: 1.6, repeat: -1, yoyo: true, ease: 'sine.inOut',
  transformOrigin: 'bottom center'
});

gsap.to('.hero-bg-text', {
  x: -25, duration: 9, repeat: -1, yoyo: true, ease: 'sine.inOut'
});

/* Subtle card float */
gsap.to('#form-card-wrap', {
  y: -8, duration: 4, repeat: -1, yoyo: true, ease: 'sine.inOut', delay: 1.5
});

/* ─── STEP TRANSITION ────────────────────────────────────────────── */
function showStep(n, dir) {
  const outEl = document.getElementById('step-' + currentStep);
  const inEl  = document.getElementById('step-' + n);
  const xOut  = dir === 'next' ? -28 : 28;
  const xIn   = dir === 'next' ?  28 : -28;

  gsap.to(outEl, {
    x: xOut, opacity: 0, duration: 0.22, ease: 'power2.in',
    onComplete: () => {
      outEl.classList.remove('active');
      outEl.style.display  = 'none';
      outEl.style.opacity  = '';
      outEl.style.transform = '';

      inEl.classList.add('active');
      inEl.style.display  = 'block';
      inEl.style.opacity  = 0;

      gsap.fromTo(inEl,
        { x: xIn,  opacity: 0 },
        { x: 0,    opacity: 1, duration: 0.32, ease: 'power3.out' }
      );

      currentStep = n;
      updateProgress();
    }
  });
}

function updateProgress() {
  const pct = (currentStep / totalSteps) * 100;
  gsap.to('#progress-fill', { width: pct + '%', duration: 0.42, ease: 'power2.out' });
}

/* ─── PUBLIC STEP FUNCTIONS ──────────────────────────────────────── */
function nextStep(from) {
  if (from < totalSteps) showStep(from + 1, 'next');
}

function prevStep(from) {
  if (from > 1) showStep(from - 1, 'prev');
}

/* ─── CHIPS ──────────────────────────────────────────────────────── */
function toggleChip(el) {
  const val       = el.getAttribute('data-val');
  const kidsChip  = document.querySelector('#chip-group-4 [data-val="kids"]');
  const noneChip  = document.querySelector('#chip-group-4 [data-val="none"]');
  const kidsRow   = document.getElementById('kids-count-row');

  if (val === 'none') {
    document.querySelectorAll('#chip-group-4 .chip').forEach(c => c.classList.remove('selected'));
    el.classList.add('selected');
    kidsRow.classList.remove('visible');
  } else {
    if (noneChip) noneChip.classList.remove('selected');
    el.classList.toggle('selected');

    if (kidsChip && kidsChip.classList.contains('selected')) {
      kidsRow.classList.add('visible');
    } else {
      kidsRow.classList.remove('visible');
    }
  }

  gsap.from(el, { scale: 0.88, duration: 0.25, ease: 'back.out(2.5)' });
}

/* ─── TOGGLE ─────────────────────────────────────────────────────── */
function selectToggle(val) {
  const el10 = document.getElementById('toggle-10');
  const el20 = document.getElementById('toggle-20');

  el10.classList.toggle('selected', val === '10');
  el20.classList.toggle('selected', val === '20');

  const target = document.getElementById('toggle-' + val);
  gsap.from(target, { scale: 0.93, duration: 0.3, ease: 'back.out(2)' });
}

/* ─── SUBMIT ─────────────────────────────────────────────────────── */
function submitForm() {
  const name     = (document.getElementById('field-name').value || 'friend').trim().split(' ')[0];
  const stepsEl  = document.getElementById('form-steps');
  const successEl = document.getElementById('form-success');
  const titleEl  = document.getElementById('success-title');

  titleEl.textContent = `Your letter is being written for you, ${name}…`;

  gsap.to(stepsEl, {
    opacity: 0, y: -18, duration: 0.38, ease: 'power2.in',
    onComplete: () => {
      stepsEl.style.display = 'none';
      successEl.style.display = 'block';

      gsap.to('#progress-fill', { width: '100%', duration: 0.5, ease: 'power2.out' });

      const tls = gsap.timeline();
      tls.from('.success-icon',  { scale: 0, duration: 0.55, ease: 'back.out(2)' })
         .from('.success-title', { y: 18, opacity: 0, duration: 0.4, ease: 'power3.out' }, '-=0.25')
         .from('.success-sub',   { y: 12, opacity: 0, duration: 0.4, ease: 'power3.out' }, '-=0.25');
    }
  });
}

/* ─── KEYBOARD ───────────────────────────────────────────────────── */
document.addEventListener('keydown', e => {
  const tag = document.activeElement.tagName;
  if (e.key === 'Enter' && tag !== 'TEXTAREA' && tag !== 'BUTTON' && currentStep < totalSteps) {
    nextStep(currentStep);
  }
});

/* ─── BUTTON MAGNETIC EFFECT ──────────────────────────────────────── */
document.querySelectorAll('.btn-primary').forEach(btn => {
  btn.addEventListener('mousemove', e => {
    const rect = btn.getBoundingClientRect();
    const x = e.clientX - rect.left - rect.width  / 2;
    const y = e.clientY - rect.top  - rect.height / 2;
    gsap.to(btn, { x: x * 0.25, y: y * 0.25, duration: 0.3, ease: 'power2.out' });
  });

  btn.addEventListener('mouseleave', () => {
    gsap.to(btn, { x: 0, y: 0, duration: 0.5, ease: 'elastic.out(1, 0.4)' });
  });
});

/* ─── STEP 1 AUTO FOCUS ──────────────────────────────────────────── */
window.addEventListener('load', () => {
  setTimeout(() => {
    const f = document.getElementById('field-name');
    if (f) f.focus();
  }, 900);
});
