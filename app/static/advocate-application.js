const form = document.getElementById('advocate-form');
const statusMessage = document.getElementById('advocate-status');
const submitButton = document.getElementById('advocate-submit');

function selectedValues(name) {
  return [...form.querySelectorAll(`input[name="${name}"]:checked`)].map((input) => input.value);
}

function numberOrNull(name) {
  const value = form.elements[name].value.trim();
  return value ? Number(value) : null;
}

async function submitApplication(event) {
  event.preventDefault();
  statusMessage.classList.remove('is-error');
  const groups = [
    ['case-types', 'Choose at least one issue type.'],
    ['support-services', 'Choose at least one type of support.'],
    ['formats', 'Choose at least one format.'],
    ['availability-days', 'Choose at least one available day.'],
    ['availability-times', 'Choose at least one available time.'],
  ];
  for (const [name, message] of groups) {
    if (!selectedValues(name).length) {
      statusMessage.textContent = message;
      statusMessage.classList.add('is-error');
      form.querySelector(`[name="${name}"]`).focus();
      return;
    }
  }

  submitButton.disabled = true;
  statusMessage.textContent = 'Submitting your interest…';
  const payload = {
    name: form.elements.name.value.trim(),
    email: form.elements.email.value.trim(),
    region: form.elements.region.value.trim(),
    timezone: form.elements.timezone.value.trim(),
    years_experience: Number(form.elements['years-experience'].value),
    credentials: form.elements.credentials.value.trim(),
    case_types: selectedValues('case-types'),
    support_services: selectedValues('support-services'),
    formats: selectedValues('formats'),
    availability_days: selectedValues('availability-days'),
    availability_times: selectedValues('availability-times'),
    monthly_capacity: Number(form.elements['monthly-capacity'].value),
    consultation_rate_usd: numberOrNull('consultation-rate'),
    document_review_rate_usd: numberOrNull('document-review-rate'),
    experience_summary: form.elements['experience-summary'].value.trim(),
    contact_consent: document.getElementById('advocate-contact-consent').checked,
  };

  try {
    const response = await fetch('/api/advocate-applications', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const result = await response.json().catch(() => ({}));
    if (!response.ok) {
      throw new Error(result.detail || 'Your application could not be submitted. Please try again.');
    }
    statusMessage.textContent = 'Thank you. Your interest has been recorded. We are exploring a pilot; submitting this form does not guarantee follow-up or paid work.';
    form.reset();
    form.querySelectorAll('input, textarea, button').forEach((control) => {
      control.disabled = true;
    });
    submitButton.textContent = 'Interest recorded';
  } catch (error) {
    statusMessage.textContent = error.message;
    statusMessage.classList.add('is-error');
    submitButton.disabled = false;
  }
}

form.addEventListener('submit', submitApplication);
