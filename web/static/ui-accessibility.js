/* Shared confirmation keeps focus and never inserts user text as HTML. */
function studioConfirm(title, message, action) {
  return new Promise(resolve => {
    const opener = document.activeElement;
    const dialog = document.createElement('dialog'); dialog.className = 'post-dialog';
    dialog.setAttribute('aria-modal', 'true'); dialog.setAttribute('aria-labelledby', 'studioConfirmTitle');
    dialog.innerHTML = '<h2 id="studioConfirmTitle"></h2><p></p><div class="btn-row"><button class="btn secondary" data-cancel>Hủy</button><button class="btn danger" data-go></button></div>';
    dialog.querySelector('h2').textContent = title; dialog.querySelector('p').textContent = message;
    dialog.querySelector('[data-go]').textContent = action;
    let confirmed = false;
    dialog.querySelector('[data-cancel]').onclick = () => dialog.close();
    dialog.querySelector('[data-go]').onclick = () => { confirmed = true; dialog.close(); };
    dialog.addEventListener('close', () => { dialog.remove(); opener?.focus(); resolve(confirmed); }, {once:true});
    document.body.append(dialog); dialog.showModal(); dialog.querySelector('[data-cancel]').focus();
  });
}

document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('dialog').forEach(el => el.setAttribute('aria-modal', 'true'));
  document.querySelectorAll('button.btn-icon').forEach(el => {
    if (!el.hasAttribute('aria-label')) el.setAttribute('aria-label', el.title || el.textContent.trim());
  });
  document.querySelectorAll('input:not([type=hidden]),textarea,select').forEach(el => {
    if (!el.id || el.labels?.length || el.hasAttribute('aria-label')) return;
    const label = el.previousElementSibling;
    if (label?.tagName === 'LABEL' && !label.htmlFor) label.htmlFor = el.id;
    else if (el.placeholder) {
      const visible = document.createElement('label'); visible.htmlFor = el.id;
      visible.className = 'field-label'; visible.textContent = el.placeholder.split('...')[0]; el.before(visible);
    }
  });
  document.addEventListener('invalid', event => {
    const input = event.target;
    if (!input.id) return;
    let hint = document.getElementById(input.id + '-validation');
    if (!hint) { hint = document.createElement('p'); hint.id = input.id + '-validation'; hint.className = 'post-error small'; hint.setAttribute('aria-live', 'polite'); input.after(hint); }
    input.setAttribute('aria-invalid', 'true');
    const described = new Set((input.getAttribute('aria-describedby') || '').split(' ').filter(Boolean));
    described.add(hint.id); input.setAttribute('aria-describedby', [...described].join(' '));
    hint.textContent = input.validationMessage;
  }, true);
  document.addEventListener('input', event => {
    const input = event.target;
    if (!input.validity?.valid) return;
    input.removeAttribute('aria-invalid');
    const hint = document.getElementById(input.id + '-validation'); if (hint) hint.textContent = '';
  });
});
