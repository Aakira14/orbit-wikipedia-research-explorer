const $ = (selector) => document.querySelector(selector);
const form = $('#search-form');
const queryInput = $('#query');
const resultsNode = $('#results');
const resultsHeading = $('#results-heading');
const resultsSubtitle = $('#results-subtitle');
const resultCount = $('#result-count');
const readerBackdrop = $('#reader-backdrop');
const readerContent = $('#reader-content');
let toastTimer;
let lastFocusedElement = null;

function showToast(message) {
  const toast = $('#toast');
  toast.textContent = message;
  toast.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.remove('show'), 3200);
}

function create(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

async function getJSON(url) {
  const response = await fetch(url, { headers: { Accept: 'application/json' } });
  const data = await response.json();
  if (!response.ok) {
    const error = new Error(data.error || 'The request could not be completed.');
    error.status = response.status;
    error.options = data.options || [];
    throw error;
  }
  return data;
}

function renderLoading(message) {
  resultsNode.replaceChildren();
  const loading = create('div', 'loading-card');
  loading.append(create('span', 'spinner'), create('strong', '', message), create('small', '', 'Contacting Wikipedia…'));
  resultsNode.append(loading);
}

function renderError(message, detail = 'Check your internet connection and try again.') {
  resultsNode.replaceChildren();
  const card = create('div', 'message-card error-card');
  card.append(create('span', 'message-symbol', '!'), create('strong', '', message), create('p', '', detail));
  const retry = create('button', 'retry-button', 'Try again');
  retry.addEventListener('click', () => form.requestSubmit());
  card.append(retry);
  resultsNode.append(card);
}

function renderResults(data) {
  resultsNode.replaceChildren();
  resultCount.textContent = `${data.count} ${data.count === 1 ? 'ARTICLE' : 'ARTICLES'} FOUND`;
  if (!data.results.length) {
    const empty = create('div', 'message-card');
    empty.append(create('span', 'message-symbol', '⌕'), create('strong', '', 'No articles found'), create('p', '', 'Try a different phrase, add a specific subject, or check the spelling.'));
    resultsNode.append(empty);
    return;
  }

  data.results.forEach((item, index) => {
    const card = create('article', 'article-card');
    const top = create('div', 'article-card-top');
    top.append(create('span', 'article-index', String(index + 1).padStart(2, '0')));
    top.append(create('span', 'source-tag', 'WIKIPEDIA'));
    card.append(top);
    const title = create('h3', '', item.title);
    card.append(title, create('p', 'article-summary', item.summary));
    if (item.options && item.options.length) {
      const note = create('p', 'ambiguity-note', 'This topic has multiple meanings. Open the article to choose a specific subject.');
      card.append(note);
    }
    const actions = create('div', 'article-actions');
    const read = create('button', 'read-button', 'Read article');
    read.addEventListener('click', () => openArticle(item.title));
    const source = create('a', 'source-link', 'Wikipedia source ↗');
    source.href = item.url;
    source.target = '_blank';
    source.rel = 'noopener noreferrer';
    actions.append(read, source);
    card.append(actions);
    resultsNode.append(card);
  });
}

async function performSearch(query) {
  const clean = query.trim();
  if (!clean) { showToast('Enter a topic to explore.'); queryInput.focus(); return; }
  if (clean.length > 160) { showToast('Search is limited to 160 characters.'); return; }
  resultsHeading.textContent = `Exploring “${clean}”`;
  resultsSubtitle.textContent = 'Finding relevant articles and preparing summaries.';
  resultCount.textContent = 'SEARCHING';
  renderLoading('Searching the encyclopedia');
  $('#search-button').disabled = true;
  try {
    const params = new URLSearchParams({ q: clean, limit: '7' });
    const data = await getJSON(`/api/search?${params.toString()}`);
    resultsSubtitle.textContent = `Wikipedia results for ${clean}. Open an article to read more.`;
    renderResults(data);
  } catch (error) {
    resultCount.textContent = 'SEARCH UNAVAILABLE';
    resultsSubtitle.textContent = 'ORBIT could not complete this search.';
    renderError(error.message, 'Make sure the computer is online and that the Wikipedia package is installed.');
  } finally {
    $('#search-button').disabled = false;
  }
}

function addArticleText(parent, content) {
  const lines = content.split(/\n+/).map((line) => line.trim()).filter(Boolean);
  lines.forEach((line) => parent.append(create('p', '', line)));
}

function renderArticle(article) {
  readerContent.replaceChildren();
  const eyebrow = create('div', 'reader-eyebrow', 'WIKIPEDIA ARTICLE');
  const title = create('h1', '', article.title);
  title.id = 'reader-title';
  const lead = create('p', 'reader-lead', article.summary || 'Explore the article below.');
  const source = create('a', 'reader-source', 'Open original Wikipedia page ↗');
  source.href = article.url;
  source.target = '_blank';
  source.rel = 'noopener noreferrer';
  const intro = create('div', 'reader-intro');
  intro.append(eyebrow, title, lead, source);
  readerContent.append(intro);

  if (article.categories && article.categories.length) {
    const categoryRow = create('div', 'category-row');
    article.categories.forEach((category) => categoryRow.append(create('span', 'category-chip', category)));
    readerContent.append(categoryRow);
  }

  (article.sections || []).forEach((section, index) => {
    const sectionNode = create('section', 'reader-section');
    sectionNode.append(create('h2', '', section.title || (index === 0 ? 'Overview' : 'More')));
    addArticleText(sectionNode, section.content || '');
    readerContent.append(sectionNode);
  });
  if (article.truncated) {
    readerContent.append(create('p', 'truncation-note', 'This in-app reading copy is shortened for performance. Open the original Wikipedia page for the complete article.'));
  }
  const notice = create('p', 'reader-notice', 'Wikipedia is collaboratively edited. Use the source page and its references to verify important information.');
  readerContent.append(notice);
}

function renderDisambiguation(title, options) {
  readerContent.replaceChildren();
  const heading = create('div', 'reader-eyebrow', 'CHOOSE A TOPIC');
  const titleNode = create('h1', '', `Which “${title}” do you mean?`);
  titleNode.id = 'reader-title';
  const intro = create('p', 'reader-lead', 'Wikipedia has several articles with this title. Choose the subject you want to explore.');
  readerContent.append(heading, titleNode, intro);
  const list = create('div', 'disambiguation-list');
  options.forEach((option) => {
    const button = create('button', 'disambiguation-option', option);
    button.addEventListener('click', () => openArticle(option));
    list.append(button);
  });
  readerContent.append(list);
}

async function openArticle(title) {
  lastFocusedElement = document.activeElement;
  readerBackdrop.hidden = false;
  document.body.classList.add('reader-open');
  readerContent.replaceChildren();
  readerContent.append(create('div', 'loading-card reader-loading', 'Loading article…'));
  $('#close-reader').focus();
  try {
    const params = new URLSearchParams({ title });
    const article = await getJSON(`/api/article?${params.toString()}`);
    renderArticle(article);
  } catch (error) {
    if (error.status === 409 && error.options.length) {
      renderDisambiguation(title, error.options);
    } else {
      readerContent.replaceChildren();
      const message = create('div', 'message-card error-card');
      message.append(create('strong', '', error.message), create('p', '', 'Try another search or open the Wikipedia source link from the result card.'), create('button', 'retry-button', 'Close article'));
      message.querySelector('button').addEventListener('click', closeArticle);
      readerContent.append(message);
    }
  }
}

function closeArticle() {
  readerBackdrop.hidden = true;
  document.body.classList.remove('reader-open');
  if (lastFocusedElement && typeof lastFocusedElement.focus === 'function') lastFocusedElement.focus();
}

form.addEventListener('submit', (event) => {
  event.preventDefault();
  performSearch(queryInput.value);
});

document.querySelectorAll('[data-query]').forEach((button) => {
  button.addEventListener('click', () => {
    queryInput.value = button.dataset.query;
    performSearch(button.dataset.query);
  });
});

$('#close-reader').addEventListener('click', closeArticle);
readerBackdrop.addEventListener('click', (event) => {
  if (event.target === readerBackdrop) closeArticle();
});
document.addEventListener('keydown', (event) => {
  if (event.key === 'Escape' && !readerBackdrop.hidden) closeArticle();
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
    event.preventDefault();
    queryInput.focus();
  }
});

fetch('/api/health').catch(() => showToast('Could not connect to the ORBIT server. Start it from the terminal.'));
