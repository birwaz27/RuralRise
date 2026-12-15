// These checks improve the interface. Flask also validates every submitted form.
const registrationForm = document.querySelector('[data-password-check]');
if (registrationForm) {
  const password = registrationForm.querySelector('#password');
  const confirmation = registrationForm.querySelector('#confirm_password');
  function checkPasswords() {
    confirmation.setCustomValidity(password.value === confirmation.value ? '' : 'Passwords do not match.');
  }
  password.addEventListener('input', checkPasswords);
  confirmation.addEventListener('input', checkPasswords);
}
// Prevent accidental deletion.
document.querySelectorAll('form[data-confirm]').forEach(function (form) {
  form.addEventListener('submit', function (event) {
    if (!window.confirm(form.dataset.confirm)) event.preventDefault();
  });
});
// Registration deadline cannot be after event date.
const eventForm = document.querySelector('[data-event-form]');
if (eventForm) {
  const eventDate = eventForm.querySelector('#event_date');
  const deadline = eventForm.querySelector('#deadline');
  function checkDates() {
    deadline.max = eventDate.value;
    deadline.setCustomValidity(deadline.value && eventDate.value && deadline.value > eventDate.value ? 'Deadline must be on or before the event date.' : '');
  }
  eventDate.addEventListener('change', checkDates);
  deadline.addEventListener('change', checkDates);
  checkDates();
}

// Password visibility: no form submission and hidden by default.
document.querySelectorAll('.password-toggle').forEach(button => {
  button.addEventListener('click', () => {
    const input = button.parentElement.querySelector('input');
    const visible = input.type === 'password';
    input.type = visible ? 'text' : 'password';
    button.setAttribute('aria-pressed', String(visible));
    button.setAttribute('aria-label', visible ? 'Hide password' : 'Show password');
  });
});
