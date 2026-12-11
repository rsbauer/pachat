const messagesEl = document.getElementById('messages');
const emptyState = document.getElementById('empty-state');
const sessionLoading = document.getElementById('session-loading');
const homePanel = document.getElementById('home-panel');
const humanSupportPanel = document.getElementById('human-support-panel');
const chatPanel = document.querySelector('.chat-panel');
const guidedForm = document.getElementById('guided-form');
const guidedConversation = document.getElementById('guided-conversation');
const guidedTranscript = document.getElementById('guided-transcript');
const guidedThinking = document.getElementById('guided-thinking');
const guidedError = document.getElementById('guided-error');
const guidedAnswerForm = document.getElementById('guided-answer-form');
const guidedAnswerInput = document.getElementById('guided-answer-input');
const chatDocumentStatus = document.getElementById('chat-document-status');
const chatDocumentDetails = document.getElementById('chat-document-details');
const chatDocumentSummary = document.getElementById('chat-document-summary');
const chatForm = document.getElementById('chat-form');
const promptInput = document.getElementById('prompt');
const statusIndicator = document.getElementById('status-indicator');
const sendButton = document.getElementById('send-button');
const newChatButton = document.getElementById('new-chat');
const historyOpenButton = document.getElementById('history-open');
const uploadForm = document.getElementById('upload-form');
const uploadSection = document.getElementById('upload-section');
const documentFiles = document.getElementById('document-files');
const uploadStatus = document.getElementById('upload-status');
const uploadResults = document.getElementById('upload-results');
const uploadResultsDetails = document.getElementById('upload-results-details');
const uploadResultsSummary = document.getElementById('upload-results-summary');
const uploadButton = document.getElementById('upload-button');
const dropArea = document.getElementById('drop-area');
const authScreen = document.getElementById('auth-screen');
const appShell = document.getElementById('app-shell');
const authForm = document.getElementById('auth-form');
const authUsername = document.getElementById('auth-username');
const authPassword = document.getElementById('auth-password');
const authPasswordConfirm = document.getElementById('auth-password-confirm');
const confirmPasswordLabel = document.getElementById('confirm-password-label');
const authError = document.getElementById('auth-error');
const authSubmit = document.getElementById('auth-submit');
const authTitle = document.getElementById('auth-title');
const authDescription = document.getElementById('auth-description');
const showLoginButton = document.getElementById('show-login');
const showRegisterButton = document.getElementById('show-register');
const authTabs = document.querySelector('.auth-tabs');
const forgotPasswordButton = document.getElementById('forgot-password');
const recoveryForm = document.getElementById('recovery-form');
const recoveryUsername = document.getElementById('recovery-username');
const recoveryError = document.getElementById('recovery-error');
const recoverySubmit = document.getElementById('recovery-submit');
const passwordRequirement = document.getElementById('password-requirement');
const accountDisplayName = document.getElementById('account-display-name');
const profileDialog = document.getElementById('profile-dialog');
const filesDialog = document.getElementById('files-dialog');
const chatHistoryDialog = document.getElementById('chat-history-dialog');
const recoveryCodeDialog = document.getElementById('recovery-code-dialog');
const recoveryCodeValue = document.getElementById('recovery-code-value');
const managedFiles = document.getElementById('managed-files');
const deleteAllFilesButton = document.getElementById('delete-all-files');

const isPetHost = window.location.hostname.toLowerCase() === 'pet.mendly.care';
const isPetWorkspace = window.location.pathname.startsWith('/pet/') || isPetHost;
const petHomePath = isPetHost ? '/' : '/pet/';
const petChatPath = isPetHost ? '/chat/' : '/pet/chat/';
const petVetResourcesPath = isPetHost ? '/vet-resources/' : '/pet/vet-resources/';
const apiPrefix = isPetWorkspace ? '/api/pet' : '/api';
const sessionStorageKeys = isPetWorkspace
  ? {
      session: 'pachat.pet.sessionId',
      guidedSession: 'pachat.pet.guidedSessionId',
      guidedIssue: 'pachat.pet.guidedIssue',
      guidedDenial: 'pachat.pet.guidedDenial',
    }
  : {
      session: 'pachat.sessionId',
      guidedSession: 'pachat.guidedSessionId',
      guidedIssue: 'pachat.guidedIssue',
      guidedDenial: 'pachat.guidedDenial',
    };

const state = {
  messages: [],
  sessionId: null,
  documentIds: [],
  availableDocuments: [],
  user: null,
  authMode: 'login',
  guidedMode: false,
  guidedUploadPending: false,
  guidedIssue: null,
  guidedDenial: null,
  guidedSessionId: null,
  guidedBusy: false,
  guidedComplete: false,
  workspace: isPetWorkspace ? 'pets' : 'people',
};

const denialIssue = isPetWorkspace
  ? 'My pet insurance claim was denied'
  : 'My insurance denied a service or drug';

function workspaceApi(path) {
  return `${apiPrefix}${path}`;
}

function configurePetWorkspace() {
  if (!isPetWorkspace) return;

  document.body.classList.add('pet-workspace');
  document.body.dataset.workspace = 'pets';
  document.title = 'Mendly for pets | Pet care and insurance support';
  document.querySelector('.auth-eyebrow').textContent = 'Pet parent access';
  document.querySelector('.auth-intro h1').textContent = 'A calmer place to work through questions about your pet.';
  document.querySelector('.auth-intro-note').textContent = 'Sign in to continue to your pet conversations and care documents.';
  document.querySelector('.auth-disclaimer').textContent = 'For general information and help organizing next steps. Not for emergencies or a replacement for a veterinarian.';
  document.querySelector('.auth-content > .eyebrow').textContent = 'Pet parent access';
  document.querySelector('.brand p').textContent = 'For pets & their people';

  const homeLink = document.querySelector('[data-page-link="home"]');
  homeLink.href = petHomePath;
  const chatLink = document.querySelector('[data-page-link="chat"]');
  chatLink.href = petChatPath;
  const resourcesLink = document.querySelector('[data-page-link="human-support"]');
  resourcesLink.href = petVetResourcesPath;
  resourcesLink.textContent = 'Vet resources';
  document.getElementById('history-open').textContent = 'Pet chat history';
  document.getElementById('files-open').textContent = 'Pet files';
  document.querySelector('.primary-navigation').setAttribute('aria-label', 'Pet help');
  document.querySelector('.account-actions').setAttribute('aria-label', 'Pet account');
  document.querySelector('.sidebar').setAttribute('aria-label', 'Mendly pet navigation');

  document.querySelector('#home-panel .home-header .eyebrow').textContent = 'Support for pets & their people';
  document.getElementById('home-title').textContent = 'How can I help you and your pet?';
  document.querySelector('#home-panel .home-header > p:last-child').textContent = 'Choose a topic to get started. You can also upload a policy, vet bill, or care document if it would help.';
  document.getElementById('issue-title').textContent = 'What would you like help with?';

  const issueOptions = document.querySelector('.issue-options');
  const issueLegend = issueOptions.querySelector('legend');
  issueOptions.replaceChildren(issueLegend);
  issueLegend.textContent = 'Choose a pet health or insurance question';
  const issues = [
    denialIssue,
    "I don't understand my pet insurance coverage",
    'My vet bill or estimate is confusing',
    "I need help understanding my pet's test results or records",
    'I want to prepare questions for my veterinarian',
    "I'm concerned about my pet's symptoms",
    'Something else about my pet',
  ];
  for (const issue of issues) {
    const label = document.createElement('label');
    label.className = 'issue-option';
    const input = document.createElement('input');
    input.type = 'radio';
    input.name = 'issue';
    input.value = issue;
    const text = document.createElement('span');
    text.textContent = issue;
    label.append(input, text);
    issueOptions.append(label);
  }

  document.getElementById('denial-title').textContent = 'Do you have the claim denial notice?';
  document.querySelector('.denial-options legend').textContent = 'Do you have the claim denial notice?';
  document.querySelector('#denial-upload > label').textContent = 'Upload the claim denial notice';
  document.querySelector('#denial-upload > p').textContent = 'PDF, Office, image, and text files are accepted. You can add other records later if they would help.';
  document.querySelector('.guided-document-note').textContent = 'If more information is needed, the assistant can ask for specific documents such as a pet insurance policy, claim letter, vet bill, or test results. Upload only files you want it to use.';
  document.querySelector('.home-disclaimer').textContent = 'For general information and help organizing next steps. Not for emergencies or a replacement for a veterinarian.';
  document.querySelector('.chat-panel').setAttribute('aria-label', 'Pet health and insurance chat');
  document.querySelector('.chat-header .eyebrow').textContent = 'Pet-care support';
  document.querySelector('.chat-header h2').textContent = 'What would you like help with?';
  document.querySelector('.care-note').textContent = 'AI responses can be incomplete and are not a substitute for advice from your veterinarian.';
  document.querySelector('#upload-section summary').textContent = 'Add pet care or insurance documents';
  document.getElementById('upload-status').textContent = 'PDF, Office, image, and text files are accepted. ZIP archives are unpacked. New uploads are selected for this chat by default.';
  document.querySelector('#empty-state .empty-kicker').textContent = 'A good place to begin';
  document.querySelector('#empty-state h3').textContent = "Tell us what's on your mind about your pet.";
  document.querySelector('#empty-state > p:last-child').textContent = 'Ask about a pet insurance question, a veterinary document, or how to prepare for a conversation with your veterinarian.';

  document.getElementById('files-title').textContent = 'Pet files';
  document.querySelector('#files-dialog .files-note').textContent = 'These files are only available in your pet workspace.';
  document.getElementById('delete-all-files').textContent = 'Delete all my pet files';
  document.getElementById('chat-history-title').textContent = 'Pet chat history';
  document.querySelector('#chat-history-dialog .files-note').textContent = 'Select a pet conversation to view it and continue chatting.';
}

configurePetWorkspace();

async function apiFetch(url, options) {
  const response = await fetch(url, options);
  if (response.status === 401) {
    showAuthentication('login', 'Your session has ended. Sign in again to continue.');
    throw new Error('Please sign in again.');
  }
  return response;
}

function showAuthentication(mode, message = '') {
  state.user = null;
  sessionLoading.hidden = true;
  document.querySelectorAll('dialog[open]').forEach((dialog) => dialog.close());
  appShell.hidden = true;
  authScreen.hidden = false;
  setAuthMode(mode);
  authError.textContent = message;
  authError.hidden = !message;
}

function setAuthMode(mode) {
  state.authMode = mode;
  const registering = mode === 'register';
  const recovering = mode === 'recover';
  authTitle.textContent = registering ? 'Create your account' : 'Welcome back';
  authDescription.textContent = registering
    ? 'Choose a username and a strong password.'
    : 'Sign in with your username and password.';
  if (recovering) {
    authTitle.textContent = 'Recover your account';
    authDescription.textContent = 'Enter your username and recovery code to set a new password.';
  }
  authSubmit.textContent = registering ? 'Create account' : 'Sign in';
  authPassword.autocomplete = registering ? 'new-password' : 'current-password';
  authPassword.minLength = registering ? 10 : 1;
  authPasswordConfirm.hidden = !registering;
  authPasswordConfirm.required = registering;
  confirmPasswordLabel.hidden = !registering;
  passwordRequirement.hidden = !registering;
  showLoginButton.classList.toggle('is-active', !registering);
  showLoginButton.setAttribute('aria-pressed', String(!registering));
  showRegisterButton.classList.toggle('is-active', registering);
  showRegisterButton.setAttribute('aria-pressed', String(registering));
  authTabs.hidden = recovering;
  authForm.hidden = recovering;
  recoveryForm.hidden = !recovering;
  forgotPasswordButton.hidden = registering || recovering;
  document.querySelector('.auth-footnote').hidden = recovering;
  recoveryError.hidden = true;
  authError.hidden = true;
}

async function responseJson(response) {
  const result = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(result.detail || 'The request could not be completed.');
  return result;
}

async function enterApplication(user) {
  state.user = user;
  resetConversation(false);
  sessionLoading.hidden = true;
  authScreen.hidden = true;
  appShell.hidden = false;
  const path = window.location.pathname;
  const page = isPetWorkspace
    ? (path.startsWith('/chat') || path.startsWith('/pet/chat') ? 'chat' : 'home')
    : path.startsWith('/chat')
      ? 'chat'
      : path.startsWith('/human-support')
        ? 'human-support'
        : 'home';
  homePanel.hidden = page !== 'home';
  humanSupportPanel.hidden = isPetWorkspace || page !== 'human-support';
  chatPanel.hidden = page !== 'chat';
  newChatButton.hidden = page !== 'chat';
  document.querySelectorAll('[data-page-link]').forEach((link) => {
    if (link.dataset.pageLink === page) {
      link.setAttribute('aria-current', 'page');
    } else {
      link.removeAttribute('aria-current');
    }
  });
  accountDisplayName.textContent = user.display_name;
  if (page === 'chat') await restoreSession();
  else if (page === 'home') await restoreGuidedHome();
  else if (page === 'human-support') await loadHumanSupportInterest();
}

function showRecoveryCode(code) {
  recoveryCodeValue.textContent = code;
  document.getElementById('recovery-copy-status').textContent = '';
  recoveryCodeDialog.showModal();
}

async function handleAuthentication(event) {
  event.preventDefault();
  authError.hidden = true;
  const isRegistering = state.authMode === 'register';
  if (isRegistering && authPassword.value !== authPasswordConfirm.value) {
    authError.textContent = 'Passwords do not match.';
    authError.hidden = false;
    return;
  }
  authSubmit.disabled = true;

  try {
    const response = await fetch(`/api/auth/${isRegistering ? 'register' : 'login'}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username: authUsername.value.trim(), password: authPassword.value }),
    });
    const user = await responseJson(response);
    const recoveryCode = isRegistering ? user.recovery_code : null;
    delete user.recovery_code;
    authForm.reset();
    await enterApplication(user);
    if (recoveryCode) showRecoveryCode(recoveryCode);
  } catch (error) {
    authError.textContent = error.message;
    authError.hidden = false;
  } finally {
    authSubmit.disabled = false;
  }
}

async function handlePasswordRecovery(event) {
  event.preventDefault();
  recoveryError.hidden = true;
  const newPassword = document.getElementById('recovery-password').value;
  const confirmedPassword = document.getElementById('recovery-password-confirm').value;
  if (newPassword !== confirmedPassword) {
    recoveryError.textContent = 'New passwords do not match.';
    recoveryError.hidden = false;
    return;
  }

  recoverySubmit.disabled = true;
  try {
    const response = await fetch('/api/auth/recover', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        username: recoveryUsername.value.trim(),
        recovery_code: document.getElementById('recovery-code').value.trim(),
        new_password: newPassword,
      }),
    });
    await responseJson(response);
    recoveryForm.reset();
    authForm.reset();
    setAuthMode('login');
    authError.textContent = 'Password updated. Sign in with your new password.';
    authError.hidden = false;
  } catch (error) {
    recoveryError.textContent = error.message;
    recoveryError.hidden = false;
  } finally {
    recoverySubmit.disabled = false;
  }
}

async function restoreAuthentication() {
  try {
    const response = await fetch('/api/auth/me');
    if (response.status === 401) {
      showAuthentication('login');
      return;
    }
    await enterApplication(await responseJson(response));
  } catch (error) {
    showAuthentication('login', 'Unable to connect. Please try again.');
  }
}

function addFeedbackControls(row, messageId, rating) {
  const controls = document.createElement('div');
  controls.className = 'message-feedback';
  controls.setAttribute('role', 'group');
  controls.setAttribute('aria-label', 'Rate this response');

  const options = [
    { rating: 'up', label: 'Helpful', icon: '👍' },
    { rating: 'down', label: 'Not helpful', icon: '👎' },
  ];
  const buttons = options.map(({ rating: optionRating, label, icon }) => {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'message-feedback-button';
    button.textContent = icon;
    button.title = label;
    button.setAttribute('aria-label', label);
    button.setAttribute('aria-pressed', String(rating === optionRating));
    button.classList.toggle('is-selected', rating === optionRating);
    button.addEventListener('click', async () => {
      buttons.forEach((option) => { option.disabled = true; });
      status.textContent = '';
      try {
        await responseJson(await apiFetch(
          workspaceApi(`/sessions/${encodeURIComponent(state.sessionId)}/messages/${messageId}/feedback`),
          {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ rating: optionRating }),
          },
        ));
        buttons.forEach((option, index) => {
          const selected = options[index].rating === optionRating;
          option.classList.toggle('is-selected', selected);
          option.setAttribute('aria-pressed', String(selected));
        });
        status.textContent = 'Feedback saved.';
      } catch (error) {
        status.textContent = `Feedback could not be saved. ${error.message}`;
      } finally {
        buttons.forEach((option) => { option.disabled = false; });
      }
    });
    controls.appendChild(button);
    return button;
  });

  const status = document.createElement('span');
  status.className = 'message-feedback-status';
  status.setAttribute('aria-live', 'polite');
  controls.appendChild(status);
  row.appendChild(controls);
}

function addMessage(role, text, messageId = null, feedback = null) {
  emptyState.hidden = true;
  const row = document.createElement('div');
  row.className = `message ${role}`;

  const bubble = document.createElement('div');
  bubble.className = 'bubble';
  bubble.textContent = text;

  row.appendChild(bubble);
  if (role === 'assistant' && messageId !== null) {
    addFeedbackControls(row, messageId, feedback);
  }
  messagesEl.appendChild(row);
  messagesEl.scrollTop = messagesEl.scrollHeight;
}

function setStatus(text) {
  statusIndicator.textContent = text;
}

function resetConversation(removeStoredSession) {
  state.messages = [];
  state.sessionId = null;
  state.documentIds = [];
  state.guidedMode = false;
  state.guidedSessionId = null;
  state.guidedBusy = false;
  state.guidedComplete = false;
  if (removeStoredSession) {
    localStorage.removeItem(sessionStorageKeys.session);
    localStorage.removeItem(sessionStorageKeys.guidedSession);
    localStorage.removeItem(sessionStorageKeys.guidedIssue);
    localStorage.removeItem(sessionStorageKeys.guidedDenial);
  }
  emptyState.hidden = false;
  messagesEl.replaceChildren(emptyState);
  updateChatDocumentStatus();
}

function updateChatDocumentStatus() {
  const selectedDocuments = state.availableDocuments.filter((file) => state.documentIds.includes(file.id));
  chatDocumentDetails.hidden = selectedDocuments.length === 0;
  chatDocumentSummary.textContent = `Using ${selectedDocuments.length} file(s) in this chat`;
  chatDocumentStatus.textContent = selectedDocuments.map((file) => file.filename).join(', ');
}

function createRequestBody(prompt) {
  return {
    message: prompt,
    session_id: state.sessionId,
    document_ids: state.documentIds,
    stream: true,
    temperature: 0.7,
    guided: state.guidedMode,
  };
}

function showGuidedConversation(issue, denial = null) {
  state.guidedIssue = issue;
  state.guidedDenial = denial;
  guidedForm.hidden = true;
  guidedConversation.hidden = false;
  document.getElementById('guided-conversation-title').textContent = issue;
  guidedTranscript.replaceChildren();
  guidedError.hidden = true;
  guidedAnswerForm.hidden = true;
  guidedThinking.hidden = true;
  document.getElementById('continue-in-chat').hidden = true;
}

function formatGuidedIntro(issue, denial) {
  return `I need help with: ${issue}.${denial ? ` Denial letter: ${denial}.` : ''}`;
}

function parseStoredGuidedResponse(content) {
  let text = content;
  let options = [];
  let inputMode = 'none';
  const optionsMarker = '\n\nOptions:\n';
  const optionsIndex = text.lastIndexOf(optionsMarker);
  if (optionsIndex >= 0) {
    options = text.slice(optionsIndex + optionsMarker.length)
      .split('\n')
      .map((line) => line.match(/^\d+\.\s+(.+)$/)?.[1])
      .filter(Boolean);
    text = text.slice(0, optionsIndex);
    inputMode = 'choice';
  }
  const bothMarker = '\n\nYou can also reply in your own words.';
  if (text.endsWith(bothMarker)) {
    text = text.slice(0, -bothMarker.length);
    inputMode = 'both';
  }
  const isQuestion = text.startsWith('Question: ');
  if (isQuestion) {
    text = text.slice('Question: '.length);
    if (!options.length && inputMode === 'none') inputMode = 'text';
  }
  return { kind: isQuestion ? 'question' : 'complete', input_mode: inputMode, text, options };
}

function renderGuidedTurn(role, text, options = [], isCurrent = false) {
  const turn = document.createElement('article');
  turn.className = `guided-turn ${role}`;
  const content = document.createElement('p');
  content.className = 'guided-turn-text';
  content.textContent = text;
  turn.appendChild(content);

  if (options.length) {
    const optionList = document.createElement('div');
    optionList.className = 'guided-option-list';
    optionList.dataset.current = String(isCurrent);
    optionList.setAttribute('role', 'group');
    optionList.setAttribute('aria-label', 'Choose an answer');
    options.forEach((option, index) => {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'guided-option-button';
      button.disabled = !isCurrent || state.guidedBusy;
      const number = document.createElement('span');
      number.className = 'guided-option-number';
      number.textContent = String(index + 1);
      const label = document.createElement('span');
      label.textContent = option;
      button.append(number, label);
      button.addEventListener('click', () => requestGuidedTurn(option));
      optionList.appendChild(button);
    });
    turn.appendChild(optionList);
  }

  guidedTranscript.appendChild(turn);
  guidedTranscript.scrollTop = guidedTranscript.scrollHeight;
}

function updateGuidedResultControls(result) {
  state.guidedComplete = result.kind === 'complete';
  guidedAnswerForm.hidden = result.kind !== 'question'
    || !['text', 'both'].includes(result.input_mode);
  document.getElementById('continue-in-chat').hidden = !state.guidedComplete;
  document.getElementById('guided-followup-upload-button').disabled = state.guidedComplete;
  document.getElementById('guided-followup-files').disabled = state.guidedComplete;
  if (result.input_mode === 'both') guidedAnswerInput.placeholder = 'Add a detail, or choose an option...';
  else guidedAnswerInput.placeholder = 'Type your answer...';
}

async function restoreGuidedHome() {
  const sessionId = localStorage.getItem(sessionStorageKeys.guidedSession);
  const issue = localStorage.getItem(sessionStorageKeys.guidedIssue);
  if (!sessionId || !issue) return false;

  try {
    const response = await apiFetch(workspaceApi(`/sessions/${encodeURIComponent(sessionId)}`));
    if (!response.ok) throw new Error('Could not restore guided session');
    const session = await response.json();
    state.guidedSessionId = session.id;
    state.guidedDenial = localStorage.getItem(sessionStorageKeys.guidedDenial);
    state.documentIds = (session.documents || []).map((file) => file.id);
    state.availableDocuments = session.documents || [];
    showGuidedConversation(issue, state.guidedDenial);
    renderGuidedTurn('user', formatGuidedIntro(issue, state.guidedDenial));

    const messages = session.messages || [];
    const lastIndex = messages.length - 1;
    let lastResult = null;
    messages.forEach((message, index) => {
      if (index === 0 && message.role === 'user') return;
      if (message.role === 'user') {
        renderGuidedTurn('user', message.content);
      } else {
        const result = parseStoredGuidedResponse(message.content);
        renderGuidedTurn('assistant', result.text, result.options, index === lastIndex && result.kind === 'question');
        if (index === lastIndex) lastResult = result;
      }
    });
    if (lastResult) updateGuidedResultControls(lastResult);
    else {
      guidedError.textContent = 'This guided session has no response to continue from. Start a new session to try again.';
      guidedError.hidden = false;
    }
    return true;
  } catch (error) {
    console.error('Could not restore guided session', error);
    return false;
  }
}

async function requestGuidedTurn(message, initial = false) {
  const answer = message.trim();
  if (!answer || state.guidedBusy || state.guidedComplete) return;
  if (!initial) {
    guidedTranscript.querySelectorAll('.guided-option-list[data-current="true"]').forEach((list) => {
      list.dataset.current = 'false';
      list.querySelectorAll('button').forEach((button) => { button.disabled = true; });
    });
    renderGuidedTurn('user', answer);
  }

  state.guidedBusy = true;
  guidedError.hidden = true;
  guidedThinking.hidden = false;
  guidedAnswerForm.hidden = true;
  try {
    const response = await apiFetch(workspaceApi('/guided-turn'), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        issue: state.guidedIssue,
        denial: state.guidedDenial,
        message: answer,
        session_id: state.guidedSessionId,
        document_ids: state.documentIds,
      }),
    });
    const result = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(result.detail || 'The guided response could not be generated.');
    state.guidedSessionId = result.session_id;
    localStorage.setItem(sessionStorageKeys.session, result.session_id);
    localStorage.setItem(sessionStorageKeys.guidedSession, result.session_id);
    localStorage.setItem(sessionStorageKeys.guidedIssue, state.guidedIssue);
    if (state.guidedDenial) localStorage.setItem(sessionStorageKeys.guidedDenial, state.guidedDenial);
    else localStorage.removeItem(sessionStorageKeys.guidedDenial);
    renderGuidedTurn('assistant', result.text, result.options || [], result.kind === 'question');
    updateGuidedResultControls(result);
  } catch (error) {
    guidedError.textContent = error.message || 'The guided response could not be generated.';
    guidedError.hidden = false;
    if (state.guidedSessionId) guidedAnswerForm.hidden = false;
  } finally {
    state.guidedBusy = false;
    guidedThinking.hidden = true;
    guidedTranscript.querySelectorAll('.guided-option-list[data-current="true"] button').forEach((button) => {
      button.disabled = state.guidedComplete;
    });
  }
}

async function restoreSession(sessionId = localStorage.getItem(sessionStorageKeys.session)) {
  if (!sessionId) return;

  try {
    const response = await apiFetch(workspaceApi(`/sessions/${encodeURIComponent(sessionId)}`));
    if (response.status === 404) {
      localStorage.removeItem(sessionStorageKeys.session);
      return;
    }
    if (!response.ok) throw new Error('Could not restore chat history');

    const session = await response.json();
    state.sessionId = session.id;
    state.guidedMode = localStorage.getItem(sessionStorageKeys.guidedSession) === session.id;
    state.availableDocuments = session.documents || [];
    state.documentIds = state.availableDocuments.map((file) => file.id);
    updateChatDocumentStatus();
    state.messages = session.messages.map(({ id, role, content, feedback }) => ({
      id,
      role,
      content,
      feedback,
    }));
    state.messages.forEach(({ id, role, content, feedback }) => addMessage(role, content, id, feedback));
  } catch (error) {
    console.error(error);
    setStatus('History unavailable');
  }
}

function startNewChat() {
  resetConversation(true);
  uploadSection.open = true;
  setStatus('Ready');
  promptInput.focus();
}

async function loadChatHistory() {
  const status = document.getElementById('chat-history-status');
  const historyList = document.getElementById('chat-history-list');
  status.textContent = 'Loading conversations…';
  historyList.replaceChildren();

  try {
    const response = await apiFetch(workspaceApi('/sessions'));
    const result = await responseJson(response);
    status.textContent = result.sessions.length ? '' : 'No conversations yet.';

    for (const session of result.sessions) {
      const item = document.createElement('li');
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'chat-history-item';
      const title = document.createElement('span');
      title.className = 'chat-history-title';
      title.textContent = session.title;
      const metadata = document.createElement('span');
      metadata.className = 'chat-history-meta';
      metadata.textContent = `${session.message_count} messages · updated ${new Date(session.updated_at).toLocaleString()}`;
      button.append(title, metadata);
      button.addEventListener('click', () => openSavedSession(session.id));
      item.append(button);
      historyList.append(item);
    }
  } catch (error) {
    status.textContent = error.message;
  }
}

async function openSavedSession(sessionId) {
  localStorage.setItem(sessionStorageKeys.session, sessionId);
  chatHistoryDialog.close();
  if (window.location.pathname.startsWith(isPetWorkspace && !isPetHost ? '/pet/chat' : '/chat')) {
    resetConversation(false);
    await restoreSession(sessionId);
    promptInput.focus();
    return;
  }
  window.location.assign(isPetWorkspace ? petChatPath : '/chat/');
}

async function sendPrompt(event) {
  event.preventDefault();

  const prompt = promptInput.value.trim();
  if (!prompt) return;

  state.messages.push({ role: 'user', content: prompt });
  addMessage('user', prompt);
  promptInput.value = '';
  promptInput.focus();
  setStatus('Generating…');
  sendButton.disabled = true;
  newChatButton.disabled = true;
  historyOpenButton.disabled = true;

  const assistantBubble = document.createElement('div');
  assistantBubble.className = 'message assistant';
  const bubble = document.createElement('div');
  bubble.className = 'bubble';
  bubble.textContent = '';
  assistantBubble.appendChild(bubble);
  messagesEl.appendChild(assistantBubble);
  let assistantMessageId = null;

  try {
    const response = await apiFetch(workspaceApi('/chat'), {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(createRequestBody(prompt)),
    });

    if (!response.ok) {
      const result = await response.json().catch(() => ({}));
      throw new Error(result.detail || 'Request failed');
    }
    if (!response.body) throw new Error('Request failed');

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });

      const chunks = buffer.split('\n\n');
      buffer = chunks.pop() || '';

      for (const chunk of chunks) {
        const data = chunk.trim();
        if (!data.startsWith('data:')) continue;

        const payload = data.replace(/^data:\s*/, '');
        if (payload === '[DONE]') {
          continue;
        }

        let parsed;
        try {
          parsed = JSON.parse(payload);
        } catch (error) {
          console.error('Invalid stream payload', error);
          continue;
        }

        if (parsed.session_id) {
          state.sessionId = parsed.session_id;
          localStorage.setItem(sessionStorageKeys.session, state.sessionId);
          if (state.guidedMode) localStorage.setItem(sessionStorageKeys.guidedSession, state.sessionId);
        }
        if (parsed.error) throw new Error(parsed.error);
        if (parsed.message_id) assistantMessageId = parsed.message_id;

        const text = parsed.content || '';
        if (text) {
          bubble.textContent += text;
          messagesEl.scrollTop = messagesEl.scrollHeight;
        }
      }
    }

    if (assistantMessageId !== null) {
      addFeedbackControls(assistantBubble, assistantMessageId, null);
      state.messages.push({
        id: assistantMessageId,
        role: 'assistant',
        content: bubble.textContent,
        feedback: null,
      });
    }
    uploadSection.open = false;
    setStatus('Ready');
  } catch (error) {
    bubble.textContent = error.message || 'The model request failed. Check the Ollama connection and worker logs.';
    console.error(error);
    setStatus('Error');
  } finally {
    sendButton.disabled = false;
    newChatButton.disabled = false;
    historyOpenButton.disabled = false;
  }
}

async function uploadDocuments(files) {
  if (!files.length) {
    uploadStatus.textContent = 'Select or drop one or more files first.';
    return;
  }

  const formData = new FormData();
  for (const file of files) formData.append('files', file);
  uploadButton.disabled = true;
  uploadStatus.textContent = `Scanning and saving ${files.length} file(s)…`;
  uploadResults.textContent = '';
  uploadResultsDetails.hidden = true;
  uploadResultsDetails.open = false;

  try {
    const response = await apiFetch(workspaceApi('/uploads'), { method: 'POST', body: formData });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || 'Upload failed');

    for (const file of result.uploaded) {
      const item = document.createElement('li');
      if (!state.availableDocuments.some((availableFile) => availableFile.id === file.id)) {
        state.availableDocuments.push({ ...file, created_at: new Date().toISOString() });
      }
      if (!state.documentIds.includes(file.id)) {
        state.documentIds.push(file.id);
      }
      item.textContent = `Saved and selected: ${file.filename}`;
      uploadResults.appendChild(item);
    }
    for (const file of result.rejected) {
      const item = document.createElement('li');
      item.textContent = `Not saved: ${file.filename} (${file.reason})`;
      uploadResults.appendChild(item);
    }
    if (uploadResults.childElementCount) {
      uploadResultsSummary.textContent = `Show upload results (${uploadResults.childElementCount})`;
      uploadResultsDetails.hidden = false;
    }
    uploadStatus.textContent = `${result.uploaded.length} file(s) saved and selected for this chat.`;
    updateChatDocumentStatus();
    documentFiles.value = '';
  } catch (error) {
    uploadStatus.textContent = error.message;
  } finally {
    uploadButton.disabled = false;
  }
}

async function uploadGuidedDocuments() {
  const filesInput = document.getElementById('guided-files');
  const files = filesInput.files;
  const status = document.getElementById('guided-upload-status');
  const results = document.getElementById('guided-upload-results');
  const uploadButton = document.getElementById('guided-upload-button');
  const continueButton = document.querySelector('#guided-step-2 button[type="submit"]');
  if (!files.length) {
    status.textContent = 'Choose one or more files first.';
    return;
  }

  const formData = new FormData();
  for (const file of files) formData.append('files', file);
  uploadButton.disabled = true;
  state.guidedUploadPending = true;
  continueButton.disabled = true;
  status.textContent = `Scanning and saving ${files.length} file(s)…`;
  results.replaceChildren();
  try {
    const response = await apiFetch(workspaceApi('/uploads'), { method: 'POST', body: formData });
    const result = await responseJson(response);
    for (const file of result.uploaded) {
      if (!state.availableDocuments.some((availableFile) => availableFile.id === file.id)) {
        state.availableDocuments.push({ ...file, created_at: new Date().toISOString() });
      }
      if (!state.documentIds.includes(file.id)) state.documentIds.push(file.id);
      const item = document.createElement('li');
      item.textContent = `Saved and selected: ${file.filename}`;
      results.appendChild(item);
    }
    for (const file of result.rejected) {
      const item = document.createElement('li');
      item.textContent = `Not saved: ${file.filename} (${file.reason})`;
      results.appendChild(item);
    }
    status.textContent = `${result.uploaded.length} file(s) saved and selected for guided help.`;
    filesInput.value = '';
  } catch (error) {
    status.textContent = error.message;
  } finally {
    uploadButton.disabled = false;
    state.guidedUploadPending = false;
    updateGuidedChoices();
  }
}

function showGuidedStep(step) {
  document.getElementById('guided-step-1').hidden = step !== 1;
  document.getElementById('guided-step-2').hidden = step !== 2;
  if (step === 1) document.getElementById('guided-next').focus();
  else document.querySelector('input[name="denial"]').focus();
}

function updateGuidedChoices() {
  const issueSelected = Boolean(document.querySelector('input[name="issue"]:checked'));
  const issue = document.querySelector('input[name="issue"]:checked')?.value;
  const denialSelected = Boolean(document.querySelector('input[name="denial"]:checked'));
  const denial = document.querySelector('input[name="denial"]:checked')?.value;
  const nextButton = document.getElementById('guided-next');
  nextButton.disabled = !issueSelected;
  nextButton.textContent = issue === denialIssue ? 'Continue' : 'Start guided help';
  const continueButton = document.querySelector('#guided-step-2 button[type="submit"]');
  continueButton.disabled = !denialSelected || state.guidedUploadPending;
  document.getElementById('denial-upload').hidden = denial !== 'Yes';
}

function beginGuidedConversation(issue, denial = null) {
  localStorage.removeItem(sessionStorageKeys.session);
  localStorage.removeItem(sessionStorageKeys.guidedSession);
  state.guidedSessionId = null;
  state.guidedComplete = false;
  state.guidedMode = true;
  localStorage.setItem(sessionStorageKeys.guidedIssue, issue);
  if (denial) localStorage.setItem(sessionStorageKeys.guidedDenial, denial);
  else localStorage.removeItem(sessionStorageKeys.guidedDenial);
  showGuidedConversation(issue, denial);
  renderGuidedTurn('user', formatGuidedIntro(issue, denial));
  requestGuidedTurn('Please help me work through this issue.', true);
}

function continueGuidedSelection() {
  const issue = document.querySelector('input[name="issue"]:checked')?.value;
  if (!issue) return;
  if (issue === denialIssue) {
    showGuidedStep(2);
    return;
  }
  beginGuidedConversation(issue);
}

function startGuidedChat(event) {
  event.preventDefault();
  const issue = document.querySelector('input[name="issue"]:checked')?.value;
  if (!issue) return;
  const denial = issue === denialIssue
    ? document.querySelector('input[name="denial"]:checked')?.value
    : null;
  if (issue === denialIssue && !denial) return;
  beginGuidedConversation(issue, denial);
}

async function submitGuidedAnswer(event) {
  event.preventDefault();
  const answer = guidedAnswerInput.value.trim();
  if (!answer || state.guidedBusy || state.guidedComplete) return;
  guidedAnswerInput.value = '';
  await requestGuidedTurn(answer);
  if (guidedError.hidden) guidedAnswerInput.value = '';
  else guidedAnswerInput.value = answer;
}

async function uploadGuidedFollowupDocuments() {
  const filesInput = document.getElementById('guided-followup-files');
  const files = filesInput.files;
  const status = document.getElementById('guided-followup-upload-status');
  const results = document.getElementById('guided-followup-upload-results');
  const button = document.getElementById('guided-followup-upload-button');
  if (!files.length) {
    status.textContent = 'Choose one or more files first.';
    return;
  }

  const formData = new FormData();
  for (const file of files) formData.append('files', file);
  button.disabled = true;
  status.textContent = `Scanning and saving ${files.length} file(s)…`;
  results.replaceChildren();
  try {
    const response = await apiFetch(workspaceApi('/uploads'), { method: 'POST', body: formData });
    const result = await responseJson(response);
    for (const file of result.uploaded) {
      if (!state.availableDocuments.some((availableFile) => availableFile.id === file.id)) {
        state.availableDocuments.push({ ...file, created_at: new Date().toISOString() });
      }
      if (!state.documentIds.includes(file.id)) state.documentIds.push(file.id);
      const item = document.createElement('li');
      item.textContent = `Saved: ${file.filename}`;
      results.appendChild(item);
    }
    for (const file of result.rejected) {
      const item = document.createElement('li');
      item.textContent = `Not saved: ${file.filename} (${file.reason})`;
      results.appendChild(item);
    }
    filesInput.value = '';
    if (result.uploaded.length) {
      status.textContent = 'Files saved. Sending them to the assistant…';
      await requestGuidedTurn('I uploaded the requested document. Please review it and continue guiding me.');
      if (guidedError.hidden) status.textContent = 'Files sent to the assistant.';
    } else {
      status.textContent = 'No files were saved. Check the rejected file details.';
    }
  } catch (error) {
    status.textContent = error.message;
  } finally {
    button.disabled = state.guidedBusy || state.guidedComplete;
  }
}

function startOverGuided() {
  if (state.guidedBusy || state.guidedUploadPending) return;
  localStorage.removeItem(sessionStorageKeys.session);
  localStorage.removeItem(sessionStorageKeys.guidedSession);
  localStorage.removeItem(sessionStorageKeys.guidedIssue);
  localStorage.removeItem(sessionStorageKeys.guidedDenial);
  state.guidedSessionId = null;
  state.guidedIssue = null;
  state.guidedDenial = null;
  state.guidedComplete = false;
  state.documentIds = [];
  state.availableDocuments = [];
  guidedConversation.hidden = true;
  guidedForm.hidden = false;
  guidedForm.reset();
  showGuidedStep(1);
  updateGuidedChoices();
}

function continueGuidedInChat() {
  if (!state.guidedSessionId || !state.guidedComplete) return;
  localStorage.setItem(sessionStorageKeys.session, state.guidedSessionId);
  localStorage.setItem(sessionStorageKeys.guidedSession, state.guidedSessionId);
  window.location.assign(isPetWorkspace ? petChatPath : '/chat/');
}

async function loadManagedFiles() {
  const filesStatus = document.getElementById('files-status');
  filesStatus.textContent = 'Loading files…';
  managedFiles.replaceChildren();
  deleteAllFilesButton.hidden = true;
  try {
    const response = await apiFetch(workspaceApi('/files'));
    const files = await responseJson(response);
    state.availableDocuments = files;
    deleteAllFilesButton.hidden = files.length === 0;
    filesStatus.textContent = files.length ? '' : 'No files have been added yet.';
    updateChatDocumentStatus();
    for (const file of files) {
      const item = document.createElement('li');
      const details = document.createElement('div');
      details.className = 'file-details';
      const filename = document.createElement('strong');
      filename.textContent = file.filename;
      const metadata = document.createElement('span');
      metadata.textContent = `${formatFileSize(file.size_bytes)} · ${new Date(file.created_at).toLocaleDateString()}`;
      const useInChatLabel = document.createElement('label');
      useInChatLabel.className = 'file-chat-select';
      const useInChat = document.createElement('input');
      useInChat.type = 'checkbox';
      useInChat.checked = state.documentIds.includes(file.id);
      useInChat.setAttribute('aria-label', `Use ${file.filename} in this chat`);
      useInChat.addEventListener('change', () => {
        if (useInChat.checked && !state.documentIds.includes(file.id)) {
          state.documentIds.push(file.id);
        } else {
          state.documentIds = state.documentIds.filter((documentId) => documentId !== file.id);
        }
        updateChatDocumentStatus();
      });
      useInChatLabel.append(useInChat, document.createTextNode('Use in this chat'));
      details.append(filename, metadata, useInChatLabel);

      const actions = document.createElement('div');
      actions.className = 'file-actions';
      const viewLink = document.createElement('a');
      viewLink.href = workspaceApi(`/files/${encodeURIComponent(file.id)}`);
      viewLink.target = '_blank';
      viewLink.rel = 'noopener';
      viewLink.textContent = 'View';
      const deleteButton = document.createElement('button');
      deleteButton.type = 'button';
      deleteButton.textContent = 'Delete';
      deleteButton.addEventListener('click', () => deleteManagedFile(file));
      actions.append(viewLink, deleteButton);
      item.append(details, actions);
      managedFiles.appendChild(item);
    }
  } catch (error) {
    filesStatus.textContent = error.message;
  }
}

function formatFileSize(size) {
  if (size < 1024) return `${size} B`;
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`;
  return `${(size / (1024 * 1024)).toFixed(1)} MB`;
}

async function deleteManagedFile(file) {
  if (!window.confirm(`Delete ${file.filename}? This cannot be undone.`)) return;
  try {
    const response = await apiFetch(workspaceApi(`/files/${encodeURIComponent(file.id)}`), { method: 'DELETE' });
    await responseJson(response);
    state.documentIds = state.documentIds.filter((documentId) => documentId !== file.id);
    updateChatDocumentStatus();
    await loadManagedFiles();
  } catch (error) {
    document.getElementById('files-status').textContent = error.message;
  }
}

async function deleteAllManagedFiles() {
  const fileCount = managedFiles.children.length;
  if (!fileCount || !window.confirm(`Delete all ${fileCount} files from your account? This cannot be undone.`)) return;
  deleteAllFilesButton.disabled = true;
  try {
    const response = await apiFetch(workspaceApi('/files'), { method: 'DELETE' });
    await responseJson(response);
    state.documentIds = [];
    updateChatDocumentStatus();
    await loadManagedFiles();
  } catch (error) {
    document.getElementById('files-status').textContent = error.message;
  } finally {
    deleteAllFilesButton.disabled = false;
  }
}

async function saveProfile(event) {
  event.preventDefault();
  const status = document.getElementById('profile-status');
  const displayName = document.getElementById('profile-display-name').value.trim();
  if (!displayName) {
    status.textContent = 'Enter a display name.';
    return;
  }
  try {
    const response = await apiFetch('/api/auth/profile', {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ display_name: displayName }),
    });
    state.user = await responseJson(response);
    accountDisplayName.textContent = state.user.display_name;
    status.textContent = 'Profile updated.';
  } catch (error) {
    status.textContent = error.message;
  }
}

async function savePassword(event) {
  event.preventDefault();
  const form = event.currentTarget;
  const status = document.getElementById('password-status');
  const currentPassword = document.getElementById('current-password').value;
  const newPassword = document.getElementById('new-password').value;
  const confirmedPassword = document.getElementById('confirm-new-password').value;
  if (newPassword !== confirmedPassword) {
    status.textContent = 'New passwords do not match.';
    return;
  }
  try {
    const response = await apiFetch('/api/auth/password', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
    });
    await responseJson(response);
    form.reset();
    status.textContent = 'Password updated.';
  } catch (error) {
    status.textContent = error.message;
  }
}

async function rotateRecoveryCode(event) {
  event.preventDefault();
  const form = event.currentTarget;
  const status = document.getElementById('recovery-code-status');
  const currentPassword = document.getElementById('recovery-code-current-password').value;
  try {
    const response = await apiFetch('/api/auth/recovery-code', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ current_password: currentPassword }),
    });
    const result = await responseJson(response);
    form.reset();
    status.textContent = '';
    showRecoveryCode(result.recovery_code);
  } catch (error) {
    status.textContent = error.message;
  }
}

async function copyRecoveryCode() {
  try {
    await navigator.clipboard.writeText(recoveryCodeValue.textContent);
    document.getElementById('recovery-copy-status').textContent = 'Code copied.';
  } catch (error) {
    document.getElementById('recovery-copy-status').textContent = 'Copy unavailable. Select the code to copy it.';
  }
}

async function signOut() {
  try {
    await fetch('/api/auth/logout', { method: 'POST' });
  } finally {
    resetConversation(true);
    authForm.reset();
    showAuthentication('login', 'You have signed out.');
  }
}

function handleDragOver(event) {
  event.preventDefault();
  dropArea.classList.add('is-dragging');
}

function handleDragLeave(event) {
  event.preventDefault();
  if (!dropArea.contains(event.relatedTarget)) {
    dropArea.classList.remove('is-dragging');
  }
}

async function loadHumanSupportInterest() {
  const form = document.getElementById('human-support-form');
  const status = document.getElementById('human-support-status');
  const submitButton = document.getElementById('human-support-submit');
  status.classList.remove('is-error');
  status.textContent = 'Loading your saved response…';
  try {
    const response = await apiFetch('/api/human-support/interest');
    const result = await responseJson(response);
    if (!result.response) {
      status.textContent = '';
      return;
    }

    const saved = result.response;
    form.querySelector(`[name="support-level"][value="${saved.support_level}"]`).checked = true;
    form.querySelector(`[name="support-format"][value="${saved.preferred_format}"]`).checked = true;
    form.querySelector(`[name="price-band"][value="${saved.price_band}"]`).checked = true;
    const wantsContact = Boolean(saved.contact_email);
    document.getElementById('human-support-contact-consent').checked = wantsContact;
    const emailField = document.getElementById('human-support-email-field');
    const emailInput = document.getElementById('human-support-email');
    emailField.hidden = !wantsContact;
    emailInput.required = wantsContact;
    emailInput.value = saved.contact_email || '';
    submitButton.textContent = 'Update my responses';
    status.textContent = 'Your saved response is loaded. You can change your answers or withdraw email contact consent.';
  } catch (error) {
    status.textContent = error.message;
    status.classList.add('is-error');
  }
}

async function submitHumanSupportInterest(event) {
  event.preventDefault();
  const form = event.currentTarget;
  const submitButton = document.getElementById('human-support-submit');
  const status = document.getElementById('human-support-status');
  const wantsContact = document.getElementById('human-support-contact-consent').checked;
  status.classList.remove('is-error');
  submitButton.disabled = true;
  status.textContent = 'Saving your response…';
  try {
    const response = await apiFetch('/api/human-support/interest', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        support_level: form.querySelector('[name="support-level"]:checked').value,
        preferred_format: form.querySelector('[name="support-format"]:checked').value,
        price_band: form.querySelector('[name="price-band"]:checked').value,
        wants_contact: wantsContact,
        contact_email: wantsContact ? document.getElementById('human-support-email').value.trim() : null,
      }),
    });
    await responseJson(response);
    status.textContent = 'Thank you. Your responses have been saved.';
    submitButton.textContent = 'Update my responses';
  } catch (error) {
    status.textContent = error.message;
    status.classList.add('is-error');
  } finally {
    submitButton.disabled = false;
  }
}

chatForm.addEventListener('submit', sendPrompt);
guidedAnswerForm.addEventListener('submit', submitGuidedAnswer);
guidedForm.addEventListener('submit', startGuidedChat);
document.getElementById('guided-next').addEventListener('click', continueGuidedSelection);
document.getElementById('guided-back').addEventListener('click', () => showGuidedStep(1));
guidedForm.addEventListener('change', updateGuidedChoices);
document.getElementById('guided-upload-button').addEventListener('click', uploadGuidedDocuments);
document.getElementById('guided-followup-upload-button').addEventListener('click', uploadGuidedFollowupDocuments);
document.getElementById('guided-start-over').addEventListener('click', startOverGuided);
document.getElementById('continue-in-chat').addEventListener('click', continueGuidedInChat);
authForm.addEventListener('submit', handleAuthentication);
recoveryForm.addEventListener('submit', handlePasswordRecovery);
showLoginButton.addEventListener('click', () => setAuthMode('login'));
showRegisterButton.addEventListener('click', () => setAuthMode('register'));
forgotPasswordButton.addEventListener('click', () => setAuthMode('recover'));
document.getElementById('return-to-login').addEventListener('click', () => setAuthMode('login'));
document.getElementById('recovery-code-form').addEventListener('submit', rotateRecoveryCode);
document.getElementById('recovery-code-copy').addEventListener('click', copyRecoveryCode);
recoveryCodeDialog.addEventListener('close', () => {
  recoveryCodeValue.textContent = '';
});
document.getElementById('recovery-code-done').addEventListener('click', () => recoveryCodeDialog.close());
uploadForm.addEventListener('submit', (event) => {
  event.preventDefault();
  uploadDocuments(documentFiles.files);
});
dropArea.addEventListener('dragenter', handleDragOver);
dropArea.addEventListener('dragover', handleDragOver);
dropArea.addEventListener('dragleave', handleDragLeave);
dropArea.addEventListener('drop', (event) => {
  event.preventDefault();
  dropArea.classList.remove('is-dragging');
  if (!event.dataTransfer.files.length) {
    uploadStatus.textContent = 'No files detected. Try again or use the file picker.';
    return;
  }
  uploadDocuments(event.dataTransfer.files);
});
newChatButton.addEventListener('click', startNewChat);
historyOpenButton.addEventListener('click', () => {
  chatHistoryDialog.showModal();
  loadChatHistory();
});
document.getElementById('profile-open').addEventListener('click', () => {
  document.getElementById('profile-username').value = state.user.username;
  document.getElementById('profile-display-name').value = state.user.display_name;
  document.getElementById('profile-status').textContent = '';
  document.getElementById('password-status').textContent = '';
  document.getElementById('recovery-code-status').textContent = '';
  profileDialog.showModal();
});
document.getElementById('files-open').addEventListener('click', () => {
  filesDialog.showModal();
  loadManagedFiles();
});
deleteAllFilesButton.addEventListener('click', deleteAllManagedFiles);
document.getElementById('logout').addEventListener('click', signOut);
document.getElementById('profile-form').addEventListener('submit', saveProfile);
document.getElementById('password-form').addEventListener('submit', savePassword);
document.getElementById('human-support-form').addEventListener('submit', submitHumanSupportInterest);
document.getElementById('human-support-contact-consent').addEventListener('change', (event) => {
  const emailField = document.getElementById('human-support-email-field');
  const emailInput = document.getElementById('human-support-email');
  emailField.hidden = !event.currentTarget.checked;
  emailInput.required = event.currentTarget.checked;
  if (!event.currentTarget.checked) emailInput.value = '';
});
document.querySelectorAll('[data-close-dialog]').forEach((button) => {
  button.addEventListener('click', () => document.getElementById(button.dataset.closeDialog).close());
});
restoreAuthentication();
