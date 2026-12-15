(function () {
  "use strict";
  const trigger = document.getElementById("login-register");
  const dialog = document.getElementById("login-register-dialog");
  const close = document.getElementById("login-register-close");
  if (!trigger || !dialog || !close) return;
  trigger.addEventListener("click", function () {
    if (typeof dialog.showModal !== "function") {
      window.alert("Pedile al dueño del comercio que te cree un usuario. Solo el administrador puede registrar personal.");
      return;
    }
    if (!dialog.open) dialog.showModal();
  });
  close.addEventListener("click", function () { if (dialog.open) dialog.close(); });
  dialog.addEventListener("click", function (event) {
    if (event.target !== dialog) return;
    const rect = dialog.getBoundingClientRect();
    if (event.clientX < rect.left || event.clientX > rect.right || event.clientY < rect.top || event.clientY > rect.bottom) dialog.close();
  });
  dialog.addEventListener("close", function () { trigger.focus(); });
})();
