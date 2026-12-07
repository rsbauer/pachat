const recordList = document.getElementById('record-list');
const recordDetail = document.getElementById('record-detail');
const recordSearch = document.getElementById('record-search');
const pageStatus = document.getElementById('page-status');
const identity = document.getElementById('admin-identity');
const signOutButton = document.getElementById('admin-signout');
const interestTab = document.getElementById('interest-tab');
const advocatesTab = document.getElementById('advocates-tab');

const supportLabels = {
  conversation: 'One conversation',
  document_review: 'Document review',
  ongoing_guidance: 'Ongoing guidance',
};
const formatLabels = { phone: 'Phone', video: 'Video', messaging: 'Messaging', document_review: 'Document review' };
const priceLabels = {
  free_only: 'Free support only',
  under_25: 'Under $25',
  '25_49': '$25–$49',
  '50_99': '$50–$99',
  '100_plus': '$100 or more',
  unsure: 'Not sure',
};
const valueLabels = {
  insurance_denial: 'Insurance denials',
  billing: 'Medical billing',
  prior_authorization: 'Prior authorization',
  coverage: 'Coverage and benefits',
  other: 'Other patient advocacy',
  consultation: 'One-to-one consultation',
  appeal_guidance: 'Appeal guidance',
  ongoing_guidance: 'Ongoing guidance',
  weekday: 'Weekdays',
  weekend: 'Weekends',
  morning: 'Morning',
  afternoon: 'Afternoon',
  evening: 'Evening',
};
const statuses = ['new', 'reviewing', 'follow_up', 'accepted', 'closed'];

let activeView = 'interest';
let records = [];
let selectedRecordId = null;

function setStatus(message, isError = false) {
  pageStatus.textContent = message;
  pageStatus.classList.toggle('is-error', isError);
}

function makeElement(tag, className, text) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text !== undefined) element.textContent = text;
  return element;
}

function formatDate(value) {
  if (!value) return 'Not recorded';
  return new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(value));
}

function formatValues(values) {
  return (values || []).map((value) => valueLabels[value] || formatLabels[value] || value).join(', ') || 'Not provided';
}

async function request(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: { ...(options.body ? { 'Content-Type': 'application/json' } : {}), ...options.headers },
  });
  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try {
      const body = await response.json();
      message = body.detail || message;
    } catch {
      // Keep the HTTP status when the server does not return JSON.
    }
    throw new Error(message);
  }
  return response.status === 204 ? null : response.json();
}

function updateViewControls() {
  const isInterest = activeView === 'interest';
  interestTab.classList.toggle('is-active', isInterest);
  interestTab.setAttribute('aria-pressed', String(isInterest));
  advocatesTab.classList.toggle('is-active', !isInterest);
  advocatesTab.setAttribute('aria-pressed', String(!isInterest));
  document.getElementById('list-eyebrow').textContent = isInterest ? 'Patients' : 'Advocates';
  document.getElementById('research-list-heading').textContent = isInterest ? 'Interest responses' : 'Applications';
  document.getElementById('record-search').placeholder = isInterest ? 'Username or support type' : 'Name, email, or region';
  document.getElementById('record-search').setAttribute('aria-label', isInterest ? 'Search patient responses' : 'Search advocate applications');
}

function renderList() {
  const query = recordSearch.value.trim().toLocaleLowerCase();
  const visibleRecords = records.filter((record) => {
    const text = activeView === 'interest'
      ? `${record.username} ${record.support_level} ${record.preferred_format} ${record.price_band} ${record.contact_email || ''}`
      : `${record.name} ${record.email} ${record.region} ${record.status} ${record.case_types.join(' ')}`;
    return text.toLocaleLowerCase().includes(query);
  });
  recordList.replaceChildren();
  document.getElementById('record-count').textContent = `${visibleRecords.length}${visibleRecords.length !== records.length ? ` / ${records.length}` : ''}`;
  if (!visibleRecords.length) {
    recordList.append(makeElement('p', 'list-empty', records.length ? 'No matching responses.' : 'No responses yet.'));
    return;
  }

  for (const record of visibleRecords) {
    const isSelected = record.id === selectedRecordId;
    const button = makeElement('button', `user-row${isSelected ? ' is-selected' : ''}`);
    button.type = 'button';
    button.setAttribute('aria-pressed', String(isSelected));
    const heading = makeElement('span', 'user-row-heading');
    heading.append(makeElement('span', 'user-row-name', activeView === 'interest' ? `@${record.username}` : record.name));
    const metadata = activeView === 'interest'
      ? `${supportLabels[record.support_level]} · ${formatDate(record.updated_at)}`
      : `${record.status.replace('_', ' ')} · ${record.region} · ${formatDate(record.created_at)}`;
    button.append(heading, makeElement('span', 'user-row-meta', metadata));
    button.addEventListener('click', () => {
      selectedRecordId = record.id;
      renderList();
      renderDetail(record);
    });
    recordList.append(button);
  }
}

function appendDetailField(container, label, value) {
  const row = makeElement('div', 'research-detail-field');
  row.append(makeElement('dt', '', label), makeElement('dd', '', value || 'Not provided'));
  container.append(row);
}

function renderFields(fields) {
  const list = makeElement('dl', 'research-detail-list');
  for (const [label, value] of fields) appendDetailField(list, label, value);
  return list;
}

function renderDetail(record) {
  recordDetail.replaceChildren();
  const heading = makeElement('header', 'profile-heading');
  const title = makeElement('div');
  const isInterest = activeView === 'interest';
  title.append(
    makeElement('p', 'eyebrow', isInterest ? `Patient survey · version ${record.survey_version}` : `Advocate application · ${record.status.replace('_', ' ')}`),
    makeElement('h2', '', isInterest ? `@${record.username}` : record.name),
    makeElement('p', 'profile-username', `Submitted ${formatDate(record.created_at)}`),
  );
  const deleteButton = makeElement('button', 'danger-button', 'Delete record');
  deleteButton.type = 'button';
  deleteButton.addEventListener('click', () => deleteRecord(record));
  heading.append(title, deleteButton);
  recordDetail.append(heading);

  if (isInterest) {
    recordDetail.append(renderFields([
      ['Support level', supportLabels[record.support_level]],
      ['Preferred format', formatLabels[record.preferred_format]],
      ['Price range', priceLabels[record.price_band]],
      ['Contact email', record.contact_email],
      ['Contact consent recorded', record.contact_consent_at ? formatDate(record.contact_consent_at) : 'No'],
      ['Last updated', formatDate(record.updated_at)],
    ]));
    return;
  }

  recordDetail.append(renderFields([
    ['Email', record.email],
    ['Region', record.region],
    ['Time zone', record.timezone],
    ['Relevant experience', `${record.years_experience} years`],
    ['Credentials or training', record.credentials],
    ['Issue types', formatValues(record.case_types)],
    ['Services offered', formatValues(record.support_services)],
    ['Formats', formatValues(record.formats)],
    ['Available days', formatValues(record.availability_days)],
    ['Available times', formatValues(record.availability_times)],
    ['Monthly capacity', String(record.monthly_capacity)],
    ['30-minute consultation rate', record.consultation_rate_usd ? `$${record.consultation_rate_usd} USD` : 'Not provided'],
    ['Document review rate', record.document_review_rate_usd ? `$${record.document_review_rate_usd} USD` : 'Not provided'],
    ['Experience summary', record.experience_summary],
    ['Contact consent recorded', formatDate(record.contact_consent_at)],
  ]));

  const statusControl = makeElement('section', 'research-status-control');
  statusControl.append(makeElement('h3', '', 'Application status'));
  const label = makeElement('label', '', 'Status');
  const select = document.createElement('select');
  select.id = 'application-status';
  for (const status of statuses) {
    const option = document.createElement('option');
    option.value = status;
    option.textContent = status.replace('_', ' ');
    option.selected = status === record.status;
    select.append(option);
  }
  label.htmlFor = select.id;
  const saveButton = makeElement('button', 'quiet-button', 'Save status');
  saveButton.type = 'button';
  saveButton.addEventListener('click', () => updateApplicationStatus(record, select.value, saveButton));
  statusControl.append(label, select, saveButton);
  recordDetail.append(statusControl);
}

async function updateApplicationStatus(record, status, button) {
  button.disabled = true;
  try {
    await request(`/api/admin/human-support/advocates/${encodeURIComponent(record.id)}`, {
      method: 'PATCH',
      body: JSON.stringify({ status }),
    });
    record.status = status;
    renderList();
    renderDetail(record);
    setStatus('Application status updated');
  } catch (error) {
    setStatus(error.message, true);
    button.disabled = false;
  }
}

async function deleteRecord(record) {
  const label = activeView === 'interest' ? `@${record.username}'s survey response` : `${record.name}'s application`;
  if (!window.confirm(`Permanently delete ${label} and its contact details?`)) return;
  try {
    const path = activeView === 'interest'
      ? `/api/admin/human-support/interest/${encodeURIComponent(record.id)}`
      : `/api/admin/human-support/advocates/${encodeURIComponent(record.id)}`;
    await request(path, { method: 'DELETE' });
    records = records.filter((item) => item.id !== record.id);
    selectedRecordId = null;
    renderList();
    setStatus('Record deleted');
    showEmptyDetail('Record deleted', 'The survey response and its contact details were removed.');
  } catch (error) {
    setStatus(error.message, true);
  }
}

function showEmptyDetail(title, message) {
  const empty = makeElement('div', 'empty-detail');
  empty.append(makeElement('span', 'empty-rule'), makeElement('h2', '', title), makeElement('p', '', message));
  recordDetail.replaceChildren(empty);
}

async function loadRecords() {
  selectedRecordId = null;
  recordList.replaceChildren(makeElement('p', 'list-empty', 'Loading responses...'));
  recordDetail.replaceChildren();
  updateViewControls();
  try {
    records = await request(activeView === 'interest'
      ? '/api/admin/human-support/interest'
      : '/api/admin/human-support/advocates');
    renderList();
    showEmptyDetail('Select a response', 'Details will appear here. Contact details are shown only to admins.');
    setStatus('Admin access active');
  } catch (error) {
    setStatus(error.message, true);
    showEmptyDetail('Could not load responses', error.message);
  }
}

async function setView(view) {
  activeView = view;
  recordSearch.value = '';
  await loadRecords();
}

interestTab.addEventListener('click', () => setView('interest'));
advocatesTab.addEventListener('click', () => setView('advocates'));
recordSearch.addEventListener('input', renderList);
signOutButton.addEventListener('click', async () => {
  try {
    await request('/api/auth/logout', { method: 'POST' });
  } finally {
    window.location.assign('/');
  }
});

async function initialize() {
  try {
    const user = await request('/api/auth/me');
    if (user.role !== 'admin') {
      showEmptyDetail('Admin access required', 'Sign in with an account that has the admin role.');
      setStatus('Access denied', true);
      return;
    }
    identity.textContent = user.display_name;
    signOutButton.hidden = false;
    await loadRecords();
  } catch (error) {
    showEmptyDetail('Sign in required', 'Sign in with an account that has the admin role to review submissions.');
    setStatus(error.message, true);
  }
}

initialize();
