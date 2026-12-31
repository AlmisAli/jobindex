import Collapse from 'flowbite/lib/esm/components/collapse/index.js';

// Only class-based Collapse is bundled: no Popper, inline styles or duplicate
// modal/menu ownership. Without JavaScript the help remains readable.
for (const trigger of document.querySelectorAll('[data-flowbite-collapse]')) {
  const target = document.getElementById(trigger.dataset.flowbiteCollapse);
  if (!target) continue;
  target.classList.add('hidden');
  new Collapse(target, trigger);
}
