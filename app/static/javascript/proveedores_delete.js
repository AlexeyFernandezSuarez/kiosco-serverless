(function () {
  'use strict';
  const dialogs = document.querySelectorAll('.sup-delete-dialog');
  dialogs.forEach(function (dialog) {
    const trigger = dialog.closest('.sup-delete')?.querySelector('.sup-delete-open');
    const cancel = dialog.querySelector('.sup-delete-cancel');
    if (!trigger || !cancel) return;
    trigger.addEventListener('click', function () {
      if (dialog.open) return;
      dialog.showModal();
      document.body.classList.add('sup-delete-modal-open');
      trigger.setAttribute('aria-expanded', 'true');
      cancel.focus();
    });
    cancel.addEventListener('click', function () { dialog.close(); });
    dialog.addEventListener('click', function (event) {
      if (event.target !== dialog) return;
      const r = dialog.getBoundingClientRect();
      if (event.clientX < r.left || event.clientX > r.right || event.clientY < r.top || event.clientY > r.bottom) dialog.close();
    });
    dialog.addEventListener('close', function () {
      if (document.querySelector('.sup-delete-dialog[open]')) return;
      document.body.classList.remove('sup-delete-modal-open');
      trigger.setAttribute('aria-expanded', 'false');
      trigger.focus({preventScroll: true});
    });
  });
  // Solo el flash de una baja exitosa pasa a ser un aviso flotante.
  // Los errores y los avisos de alta siguen usando los estilos originales.
  const flash = Array.from(document.querySelectorAll('body.page-proveedores .flash-success')).find(function (node) {
    return node.textContent.trim() === 'Proveedor eliminado del listado. Su historial se conserva.';
  });
  if (flash) {
    const toast = document.createElement('div');
    toast.className = 'sup-delete-toast';
    toast.setAttribute('role', 'status');
    const message = document.createElement('span');
    message.textContent = flash.textContent.trim();
    const close = document.createElement('button');
    close.type = 'button';
    close.className = 'sup-toast-close';
    close.setAttribute('aria-label', 'Cerrar aviso');
    close.textContent = '×';
    close.addEventListener('click', function () { toast.remove(); });
    toast.append(message, close);
    flash.replaceWith(toast);
  }
})();
