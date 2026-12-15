(() => {
  'use strict';
  const root = document.getElementById('prices');
  if (!root) return;
  const sections = [...root.querySelectorAll('.pr-category-section')];
  const search = root.querySelector('#pr-search');
  const category = root.querySelector('#pr-category');
  const sort = root.querySelector('#pr-sort');
  const filter = root.querySelector('#pr-filter');
  const options = root.querySelector('#pr-options');
  const create = root.querySelector('#pr-create');
  const norm = s => String(s || '').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().trim();
  let previousOpen = null;
  function render() {
    const query = norm(search.value);
    if (query && !previousOpen) previousOpen = new Map([...root.querySelectorAll('.pr-category-section,.pr-group')].map(el => [el,el.open]));
    if (!query && previousOpen) { previousOpen.forEach((open,el) => { el.open = open; }); previousOpen = null; }
    let visible = 0;
    sections.forEach(section => {
      let anyCard = false;
      const categoryMatches = !category.value || category.value === section.dataset.category;
      section.querySelectorAll('.pr-card').forEach(card => {
        let any = false;
        card.querySelectorAll('.pr-variant').forEach(row => {
          row.hidden = !norm(row.dataset.search).includes(query);
          any ||= !row.hidden;
        });
        card.hidden = !any;
        if (any) { anyCard = true; if (query) card.querySelector('.pr-group').open = true; }
      });
      section.hidden = !anyCard || !categoryMatches;
      if (!section.hidden) { visible++; if (query || category.value) section.open = true; }
    });
    root.querySelector('#pr-empty').hidden = visible > 0;
  }
  search.addEventListener('input', render);
  category.addEventListener('change', render);
  sort.addEventListener('change', () => sections.forEach(section => {
    const container = section.querySelector('.pr-category-cards');
    const cards = [...container.querySelectorAll('.pr-card')];
    cards.sort((a,b) => sort.value === 'name' ? a.dataset.name.localeCompare(b.dataset.name,'es') : (Number(a.dataset.price)-Number(b.dataset.price))*(sort.value === 'price-desc' ? -1 : 1));
    cards.forEach(card => container.append(card));
  }));
  filter.addEventListener('click', () => { options.hidden = !options.hidden; filter.setAttribute('aria-expanded',String(!options.hidden)); });
  root.querySelectorAll('.pr-edit').forEach(edit => edit.addEventListener('toggle', () => {
    if (!edit.open) return;
    root.querySelectorAll('.pr-edit[open]').forEach(other => { if (other !== edit) other.open = false; });
  }));
  // Modal nativo: foco confinado, Escape, fondo inerte y restauración del foco.
  root.querySelectorAll('.pr-edit .pr-cancel').forEach(btn => btn.addEventListener('click', () => { btn.closest('form').reset(); btn.closest('details').open = false; }));
  const trigger = root.querySelector('#pr-create-trigger');
  const groupInput = root.querySelector('#product_type');
  const categoryInput = root.querySelector('#category');
  const newCategory = root.querySelector('#category-new');
  const newCategoryField = root.querySelector('#pr-new-category-field');
  const groupList = root.querySelector('#pr-group-names');
  const groupOptions = [...groupList.querySelectorAll('option')].map(o => ({name:o.value,category:o.dataset.category}));
  const sentinel = '__new_category__';
  let opener = null;
  function syncGroups() {
    const categoryName = norm(categoryInput.value === sentinel ? newCategory.value : categoryInput.value);
    const names = [...new Set(groupOptions.filter(o=>!categoryName || norm(o.category) === categoryName).map(o=>o.name))];
    groupList.replaceChildren(...names.map(name=>{const option=document.createElement('option');option.value=name;return option;}));
  }
  function syncCategory() {
    const adding = categoryInput.value === sentinel;
    newCategoryField.hidden = !adding;
    newCategory.disabled = !adding;
    newCategory.required = adding;
    if (adding) categoryInput.removeAttribute('name');
    else categoryInput.name = 'category';
    syncGroups();
  }
  function openCreate(button, focus) {
    opener = button;
    if (!create.open) create.showModal();
    document.body.classList.add('pr-modal-open');
    syncCategory();
    (focus || categoryInput).focus({preventScroll:true});
  }
  function stopCamera() {
    create.querySelectorAll('[data-camara]').forEach(btn => btn.dispatchEvent(new Event('kiosco:stop-camera')));
  }
  function closeCreate() { stopCamera(); if (create.open) create.close(); }
  trigger.addEventListener('click', () => openCreate(trigger));
  create.querySelectorAll('[data-modal-close]').forEach(btn => btn.addEventListener('click', closeCreate));
  create.addEventListener('cancel', event => { event.preventDefault(); closeCreate(); });
  create.addEventListener('close', () => {
    stopCamera();
    document.body.classList.remove('pr-modal-open');
    if (opener && opener.isConnected) opener.focus({preventScroll:true});
  });
  // Only a click that starts and ends on the backdrop closes the dialog.
  let backdropDown = false;
  create.addEventListener('pointerdown', e => { backdropDown = e.target === create; });
  create.addEventListener('click', e => { if (backdropDown && e.target === create) closeCreate(); backdropDown = false; });
  categoryInput.addEventListener('change', () => { syncCategory(); if(categoryInput.value === sentinel) newCategory.focus(); });
  newCategory.addEventListener('input', syncGroups);
  root.querySelectorAll('.pr-add-variant').forEach(btn => btn.addEventListener('click', () => {
    const option = [...categoryInput.options].find(o => o.value !== sentinel && norm(o.value) === norm(btn.dataset.category));
    categoryInput.value = option ? option.value : sentinel;
    if (!option) newCategory.value = btn.dataset.category;
    groupInput.value = btn.dataset.group;
    openCreate(btn, root.querySelector('#brand'));
  }));
  syncCategory();
  if (create.dataset.reopen === 'true') {
    openCreate(trigger, create.querySelector('[aria-invalid="true"]') || categoryInput);
  }
  // Alta iniciada desde el escáner: abrir el modal con el código ya leído.
  const incomingBarcode = new URLSearchParams(location.search).get('barcode');
  if (create.dataset.reopen !== 'true' && /^\d{8,14}$/.test(incomingBarcode || '')) {
    const barcodeField = create.querySelector('#barcode');
    if (barcodeField) {
      barcodeField.value = incomingBarcode;
      openCreate(trigger);
      const clean = new URL(location.href);
      clean.searchParams.delete('barcode');
      history.replaceState(history.state, '', clean);
    }
  }

})();
