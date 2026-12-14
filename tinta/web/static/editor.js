(() => {
  const editor = document.querySelector('[data-editor]');
  const salida = document.querySelector('textarea[name="cuerpo_html"]');
  if (!editor || !salida) return;
  salida.hidden = true;
  editor.innerHTML = salida.value || '<p>Escribe aquí el contenido de la noticia…</p>';
  document.querySelectorAll('[data-comando]').forEach((boton) => {
    boton.addEventListener('click', () => {
      const comando = boton.dataset.comando;
      if (comando === 'insertImage') {
        const url = window.prompt('URL pública de la imagen (https://…)');
        if (url && /^https:\/\//i.test(url)) document.execCommand('insertImage', false, url);
      } else {
        document.execCommand(comando, false, null);
      }
      editor.focus();
    });
  });
  editor.closest('form').addEventListener('submit', () => { salida.value = editor.innerHTML; });
})();
