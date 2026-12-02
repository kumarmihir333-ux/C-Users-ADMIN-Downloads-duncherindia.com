const menuButton = document.querySelector('.menu-toggle');
const nav = document.querySelector('.site-nav');
menuButton.addEventListener('click', () => {
  const open = menuButton.getAttribute('aria-expanded') === 'true';
  menuButton.setAttribute('aria-expanded', String(!open));
  menuButton.setAttribute('aria-label', open ? 'Open navigation' : 'Close navigation');
  nav.classList.toggle('open', !open);
});

const motionToggle = document.querySelector('.motion-toggle');
const heroVideo = document.querySelector('#hero-video');
const soundToggle = document.querySelector('.sound-toggle');
function updatePlaybackControl() {
  const paused = heroVideo.paused;
  motionToggle.setAttribute('aria-pressed', String(paused));
  motionToggle.setAttribute('aria-label', paused ? 'Play background film' : 'Pause background film');
  motionToggle.textContent = paused ? '>' : '||';
}
heroVideo.addEventListener('loadeddata', () => document.querySelector('.hero').classList.add('video-ready'));
heroVideo.addEventListener('play', updatePlaybackControl);
heroVideo.addEventListener('pause', updatePlaybackControl);
heroVideo.addEventListener('error', () => document.querySelector('.hero').classList.remove('video-ready'));
motionToggle.addEventListener('click', async () => {
  if (heroVideo.paused) {
    try { await heroVideo.play(); } catch { /* Keep the animated SVG fallback visible. */ }
  } else heroVideo.pause();
  updatePlaybackControl();
});
soundToggle.addEventListener('click', () => {
  heroVideo.muted = !heroVideo.muted;
  soundToggle.setAttribute('aria-pressed', String(!heroVideo.muted));
  soundToggle.setAttribute('aria-label', heroVideo.muted ? 'Unmute background film' : 'Mute background film');
  soundToggle.textContent = heroVideo.muted ? '×' : '♪';
});
nav.addEventListener('click', (event) => {
  if (event.target.closest('a')) {
    nav.classList.remove('open');
    menuButton.setAttribute('aria-expanded', 'false');
    menuButton.setAttribute('aria-label', 'Open navigation');
  }
});

document.querySelectorAll('.select-plot').forEach((button) => {
  button.addEventListener('click', () => {
    const selected = button.closest('.plot-card');
    document.querySelectorAll('.plot-card').forEach((card) => card.classList.remove('selected'));
    selected.classList.add('selected');
    const select = document.querySelector('#plot-choice');
    select.value = `${button.dataset.name} — ${selected.dataset.plot} sq ft`;
    document.querySelector('#enquiry').scrollIntoView({ behavior: 'smooth' });
  });
});

const form = document.querySelector('#enquiry-form');
form.addEventListener('submit', (event) => {
  event.preventDefault();
  const data = new FormData(form);
  const name = String(data.get('name') || '').trim();
  document.querySelector('#form-result').textContent = `Thanks${name ? `, ${name}` : ''}. This preview is not connected to an enquiry service yet.`;
});

document.documentElement.classList.add('motion-ready');
const revealItems = document.querySelectorAll('.reveal');
if ('IntersectionObserver' in window && !window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
  const observer = new IntersectionObserver((entries) => {
    entries.forEach((entry) => {
      if (entry.isIntersecting) {
        entry.target.classList.add('is-visible');
        observer.unobserve(entry.target);
      }
    });
  }, { threshold: 0.12 });
  revealItems.forEach((item) => observer.observe(item));
} else {
  revealItems.forEach((item) => item.classList.add('is-visible'));
}
