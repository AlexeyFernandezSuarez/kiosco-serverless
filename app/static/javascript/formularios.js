/**
 * Estado de envío de los formularios.
 *
 * Dos problemas que resuelve:
 *
 * 1. Doble envío: un doble toque en "Crear producto" creaba dos productos. Al
 *    enviar, el botón se deshabilita y el formulario queda marcado como ocupado.
 * 2. Silencio: entre el toque y la respuesta no pasaba nada visible. El botón
 *    cambia su texto ("Guardando…") para que la persona sepa que el pedido salió.
 *
 * Los formularios que se envían por fetch (el buscador del escáner) cancelan el
 * envío normal y quedan fuera de este control.
 */

(function () {
  "use strict";

  function restore(form) {
    delete form.dataset.enviando;
    form.removeAttribute("aria-busy");
    const button = form.querySelector('[data-busy="1"]');
    if (!button) return;
    button.disabled = false;
    if (button.dataset.labelOriginal) button.textContent = button.dataset.labelOriginal;
    delete button.dataset.busy;
    delete button.dataset.labelOriginal;
  }

  document.querySelectorAll("form").forEach(function (form) {
    if ((form.getAttribute("method") || "").toLowerCase() !== "post") return;

    form.addEventListener("submit", function (event) {
      // Si otra parte ya canceló el envío (fetch), no hay nada que bloquear.
      if (event.defaultPrevented || form.dataset.enviando) return;
      if (typeof form.checkValidity === "function" && !form.checkValidity()) return;

      const button =
        event.submitter ||
        form.querySelector('button[type="submit"]') ||
        form.querySelector("button:not([type])");

      form.dataset.enviando = "1";
      form.setAttribute("aria-busy", "true");
      if (!button) return;

      button.dataset.labelOriginal = button.textContent.trim();
      button.dataset.busy = "1";
      button.textContent = form.dataset.busyLabel || button.dataset.busyLabel || "Guardando…";
      button.disabled = true;
    });
  });

  // Al volver con el botón Atrás, el navegador puede restaurar el DOM con el botón
  // deshabilitado y el texto de espera. Se deja como estaba.
  window.addEventListener("pageshow", function () {
    document.querySelectorAll("form[data-enviando]").forEach(restore);
  });

  // Marca de diagnóstico: permite saber que el control ya está activo.
  document.documentElement.dataset.formsReady = "1";
})();
