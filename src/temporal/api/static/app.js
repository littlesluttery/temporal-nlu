(function () {
  'use strict';

  var DEFAULTS = {
    text: '本周工作日里，把穿棕色上衣的人给我筛出来，一次拉20条。',
    anchor: '2026-12-23T10:30:00+08:00',
    timezone: 'Asia/Shanghai',
    country: 'CN',
    language_hint: '',
    calendar_mode: 'none',
    granularity: 'auto',
    week_start_day: 'monday',
    max_results: 5,
    include_past_candidates: false,
    min_confidence: 0.5
  };

  var SAMPLES = [
    { label: '本周工作日', text: DEFAULTS.text, calendar_mode: 'workday_only' },
    { label: '昨天早上', text: '帮我查一下昨天早上的日志' },
    { label: '9点到5点', text: '上午9点到下午5点开会，请提前十分钟到' },
    {
      label: '秒级区间',
      text: '今天八点十分30秒到下午2点30分，把穿棕色上衣的人给我筛出来，一次拉20条。'
    },
    { label: '上上周末', text: '上上周末去了公园，拍了很多照片' },
    { label: '模糊量对比', text: '前几天和近几天有什么区别？' },
    { label: '开放区间', text: '从下周开始执行新的排班' },
    { label: '春节假期', text: '春节前要准备年货', anchor: '2026-01-10T10:00:00+08:00' },
    {
      label: '跨假期工作日',
      text: '2026年2月13日到2026年2月25日',
      anchor: '2026-02-10T10:00:00+08:00',
      calendar_mode: 'workday_only'
    },
    {
      label: 'English',
      text: "Let's meet from 9 AM to 5 PM tomorrow",
      language_hint: 'en'
    },
    { label: 'Christmas · CN', text: 'Christmas', language_hint: 'en', country: 'CN' },
    {
      label: 'Thanksgiving · US',
      text: 'Thanksgiving',
      language_hint: 'en',
      country: 'US',
      timezone: 'America/New_York',
      anchor: '2026-11-01T10:00:00-05:00'
    }
  ];

  var requestSeq = 0;

  function el(id) {
    return document.getElementById(id);
  }

  function escapeHtml(value) {
    return String(value === null || value === undefined ? '' : value)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function nowMilliseconds() {
    if (window.performance && typeof window.performance.now === 'function') {
      return window.performance.now();
    }
    return Date.now();
  }

  function pad2(value) {
    return value < 10 ? '0' + value : String(value);
  }

  function renderResultCard(item, index) {
    var type = String(item.type || '');
    var confidence = Number(item.confidence);
    if (!isFinite(confidence)) {
      confidence = 0;
    }
    confidence = Math.max(0, Math.min(1, confidence));
    var percent = Math.round(confidence * 100);
    var isOpen = item.end === null || item.end === undefined;

    var segmentsHtml = '';
    if (type === 'set' && Array.isArray(item.segments) && item.segments.length) {
      segmentsHtml =
        '<div class="sub-box">' +
        '<div class="segments-head"><span class="mini-label">segments · 连续区段</span></div>' +
        '<div class="segment-list">' +
        item.segments
          .map(function (segment) {
            return (
              '<span class="segment-chip">' +
              escapeHtml(segment.start) +
              ' → ' +
              escapeHtml(segment.end) +
              '</span>'
            );
          })
          .join('') +
        '</div>' +
        '</div>';
    }

    var calendarHtml = '';
    if (item.calendar_applied) {
      var applied = item.calendar_applied;
      var excluded = Array.isArray(applied.excluded_dates) ? applied.excluded_dates : [];
      var excludedHtml = excluded.length
        ? '<div class="date-chips">' +
          excluded
            .map(function (day) {
              return '<span class="date-chip">' + escapeHtml(day) + '</span>';
            })
            .join('') +
          '</div>'
        : '';
      calendarHtml =
        '<div class="sub-box">' +
        '<div class="sub-box-head">' +
        '<span class="mini-label">calendar_applied</span>' +
        '<span class="mini-tag">' +
        escapeHtml(applied.mode) +
        '</span>' +
        '<span class="mini-tag">' +
        escapeHtml(applied.country) +
        '</span>' +
        '</div>' +
        '<p class="calendar-note">' +
        escapeHtml(applied.note || '') +
        '</p>' +
        excludedHtml +
        '</div>';
    }

    return (
      '<article class="result-card" style="animation-delay:' +
      index * 55 +
      'ms">' +
      '<div class="result-top">' +
      '<div class="match-block">' +
      '<span class="match-label">命中片段 ' +
      (index + 1) +
      '</span>' +
      '<span class="match-text">「' +
      escapeHtml(item.matched_text) +
      '」</span>' +
      '</div>' +
      '<span class="type-badge type-' +
      escapeHtml(type) +
      '">' +
      escapeHtml(type.toUpperCase()) +
      '</span>' +
      '</div>' +
      '<div class="range-line">' +
      '<div class="bound"><span class="bound-label">start</span><strong>' +
      escapeHtml(item.start) +
      '</strong></div>' +
      '<div class="range-arrow" aria-hidden="true">→</div>' +
      '<div class="bound"><span class="bound-label">end</span>' +
      (isOpen
        ? '<span class="bound-open">未指定（开放区间）</span>'
        : '<strong>' + escapeHtml(item.end) + '</strong>') +
      '</div>' +
      '</div>' +
      '<div class="meta-grid">' +
      '<div class="meta-cell"><span>granularity</span><strong>' +
      escapeHtml(item.granularity) +
      '</strong></div>' +
      '<div class="meta-cell"><span>confidence</span><strong>' +
      escapeHtml(confidence.toFixed(2)) +
      '</strong></div>' +
      '<div class="meta-cell"><span>source</span><strong>' +
      escapeHtml(item.source) +
      '</strong></div>' +
      '</div>' +
      '<div class="confidence-track" aria-hidden="true"><span class="confidence-fill" style="width:' +
      percent +
      '%"></span></div>' +
      calendarHtml +
      segmentsHtml +
      '</article>'
    );
  }

  function renderWarnings(warnings) {
    if (!warnings || !warnings.length) {
      return '';
    }
    var items = warnings
      .map(function (warning) {
        var contextBits = [];
        if (warning.matched_text) {
          contextBits.push('matched_text: ' + warning.matched_text);
        }
        if (warning.result_index !== null && warning.result_index !== undefined) {
          contextBits.push('result_index: ' + warning.result_index);
        }
        return (
          '<li class="warning-item">' +
          '<span class="warning-code">' +
          escapeHtml(warning.code) +
          '</span>' +
          '<span class="warning-message">' +
          escapeHtml(warning.message || '') +
          '</span>' +
          (contextBits.length
            ? '<span class="warning-context">' + escapeHtml(contextBits.join(' · ')) + '</span>'
            : '') +
          '</li>'
        );
      })
      .join('');
    return (
      '<section class="warnings-section" aria-label="警告">' +
      '<div class="warnings-head">警告 <span class="warning-count">' +
      warnings.length +
      '</span></div>' +
      '<ul class="warning-list">' +
      items +
      '</ul>' +
      '</section>'
    );
  }

  function renderSuccess(data, elapsedMs) {
    var metaStrip = el('result-meta');
    var errorBox = el('error-box');
    var resultsContainer = el('results-container');
    var warningsContainer = el('warnings-container');
    var rawJson = el('raw-json');
    var rawJsonContent = el('raw-json-content');

    errorBox.hidden = true;
    errorBox.innerHTML = '';

    metaStrip.hidden = false;
    metaStrip.innerHTML =
      '<div class="meta-chip"><span>request_id</span><code>' +
      escapeHtml(data.request_id) +
      '</code></div>' +
      '<div class="meta-chip"><span>anchor_used</span><code>' +
      escapeHtml(data.anchor_used) +
      '</code></div>' +
      '<div class="meta-chip"><span>timezone</span><code>' +
      escapeHtml(data.timezone) +
      '</code></div>' +
      '<div class="meta-chip"><span>耗时</span><code>' +
      elapsedMs.toFixed(1) +
      ' ms</code></div>';
    el('elapsed-hint').textContent = '耗时 ' + elapsedMs.toFixed(1) + ' ms';

    var results = Array.isArray(data.results) ? data.results : [];
    if (!results.length) {
      resultsContainer.innerHTML =
        '<div class="empty-state">' +
        '<div class="empty-icon" aria-hidden="true">' +
        '<svg viewBox="0 0 24 24" width="28" height="28" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">' +
        '<circle cx="12" cy="12" r="8.5"></circle><path d="M8.5 12h7"></path>' +
        '</svg>' +
        '</div>' +
        '<p class="empty-title">未识别到时间表达</p>' +
        '<p class="empty-desc">可以调整文本、锚点或解析选项后重试；也请查看下方警告信息。</p>' +
        '</div>';
    } else {
      resultsContainer.innerHTML =
        '<div class="result-list">' + results.map(renderResultCard).join('') + '</div>';
    }

    warningsContainer.innerHTML = renderWarnings(data.warnings);

    rawJson.hidden = false;
    rawJson.open = false;
    rawJsonContent.textContent = JSON.stringify(data, null, 2);
  }

  function renderError(error, elapsedMs) {
    var metaStrip = el('result-meta');
    var errorBox = el('error-box');
    var resultsContainer = el('results-container');
    var warningsContainer = el('warnings-container');
    var rawJson = el('raw-json');

    metaStrip.hidden = true;
    metaStrip.innerHTML = '';
    rawJson.hidden = true;
    warningsContainer.innerHTML = '';
    el('elapsed-hint').textContent =
      typeof elapsedMs === 'number' ? '耗时 ' + elapsedMs.toFixed(1) + ' ms' : '';

    var code = error && error.code ? error.code : 'REQUEST_FAILED';
    var message = error && error.message ? error.message : '解析请求失败';
    var field = error && error.field ? error.field : '';

    errorBox.hidden = false;
    errorBox.innerHTML =
      '<div class="error-title">请求失败</div>' +
      '<div><span class="error-code">' +
      escapeHtml(code) +
      '</span>' +
      escapeHtml(message) +
      '</div>' +
      (field
        ? '<div class="warning-context" style="margin-top:6px">field: ' +
          escapeHtml(field) +
          '</div>'
        : '');

    resultsContainer.innerHTML =
      '<div class="empty-state">' +
      '<p class="empty-title">暂无可展示的结果</p>' +
      '<p class="empty-desc">请修正输入后重新解析。</p>' +
      '</div>';
  }

  function showFormError(message) {
    var formError = el('form-error');
    formError.textContent = message;
    formError.hidden = false;
  }

  function clearFormError() {
    var formError = el('form-error');
    formError.textContent = '';
    formError.hidden = true;
  }

  function validateForm() {
    if (!el('text-input').value.trim()) {
      return '请输入待解析文本。';
    }
    var maxResults = Number(el('max-results').value);
    if (
      !isFinite(maxResults) ||
      Math.floor(maxResults) !== maxResults ||
      maxResults < 1 ||
      maxResults > 50
    ) {
      return 'max_results 需为 1–50 的整数。';
    }
    if (!el('timezone-input').value.trim()) {
      return '请填写 timezone（IANA 时区名，如 Asia/Shanghai）。';
    }
    return '';
  }

  function buildPayload() {
    var options = {
      calendar_mode: el('calendar-mode').value,
      include_past_candidates: el('include-past').checked,
      max_results: Number(el('max-results').value),
      granularity: el('granularity-select').value,
      week_start_day: el('week-start-select').value,
      min_confidence: Number(el('min-confidence').value)
    };
    var payload = {
      text: el('text-input').value,
      country: el('country-select').value,
      timezone: el('timezone-input').value.trim() || 'Asia/Shanghai',
      options: options
    };
    var anchor = el('anchor-input').value.trim();
    if (anchor) {
      payload.anchor = anchor;
    }
    var language = el('language-select').value;
    if (language) {
      payload.language_hint = language;
    }
    return payload;
  }

  function setLoading(loading) {
    var button = el('submit-btn');
    button.disabled = loading;
    button.classList.toggle('is-loading', loading);
    button.querySelector('.btn-label').textContent = loading ? '解析中…' : '解析文本';
  }

  function runParse() {
    var clientError = validateForm();
    if (clientError) {
      showFormError(clientError);
      return;
    }
    clearFormError();

    var payload = buildPayload();
    var seq = ++requestSeq;
    var startedAt = nowMilliseconds();
    setLoading(true);

    fetch('/v1/temporal/parse', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    })
      .then(function (response) {
        return response
          .json()
          .catch(function () {
            return {};
          })
          .then(function (body) {
            return { ok: response.ok, status: response.status, body: body };
          });
      })
      .then(function (result) {
        if (seq !== requestSeq) {
          return;
        }
        var elapsed = nowMilliseconds() - startedAt;
        if (!result.ok) {
          var errorInfo =
            result.body && result.body.error
              ? result.body.error
              : { code: 'HTTP_' + result.status, message: '服务返回 HTTP ' + result.status };
          renderError(errorInfo, elapsed);
          return;
        }
        renderSuccess(result.body, elapsed);
      })
      .catch(function () {
        if (seq !== requestSeq) {
          return;
        }
        renderError(
          { code: 'NETWORK_ERROR', message: '无法连接解析服务，请确认本地服务已启动。' },
          nowMilliseconds() - startedAt
        );
      })
      .then(function () {
        if (seq === requestSeq) {
          setLoading(false);
        }
      });
  }

  function applyValues(values) {
    el('text-input').value = values.text || '';
    el('anchor-input').value = values.anchor || '';
    el('timezone-input').value = values.timezone || 'Asia/Shanghai';
    el('country-select').value = values.country || 'CN';
    el('language-select').value = values.language_hint || '';
    el('calendar-mode').value = values.calendar_mode || 'none';
    el('granularity-select').value = values.granularity || 'auto';
    el('week-start-select').value = values.week_start_day || 'monday';
    el('max-results').value = values.max_results || 5;
    el('min-confidence').value =
      values.min_confidence === undefined ? 0.5 : values.min_confidence;
    el('min-confidence-value').textContent = Number(el('min-confidence').value).toFixed(2);
    el('include-past').checked = Boolean(values.include_past_candidates);
  }

  function mergeSample(sample) {
    var merged = {};
    Object.keys(DEFAULTS).forEach(function (key) {
      merged[key] = DEFAULTS[key];
    });
    Object.keys(sample).forEach(function (key) {
      merged[key] = sample[key];
    });
    return merged;
  }

  function renderSamples() {
    var container = el('samples');
    container.innerHTML = '';
    SAMPLES.forEach(function (sample) {
      var button = document.createElement('button');
      button.type = 'button';
      button.className = 'chip';
      button.textContent = sample.label;
      button.addEventListener('click', function () {
        applyValues(mergeSample(sample));
        clearFormError();
        runParse();
      });
      container.appendChild(button);
    });
  }

  function fillNow() {
    var now = new Date();
    var offsetMinutes = -now.getTimezoneOffset();
    var sign = offsetMinutes >= 0 ? '+' : '-';
    var absolute = Math.abs(offsetMinutes);
    var iso =
      now.getFullYear() +
      '-' +
      pad2(now.getMonth() + 1) +
      '-' +
      pad2(now.getDate()) +
      'T' +
      pad2(now.getHours()) +
      ':' +
      pad2(now.getMinutes()) +
      ':' +
      pad2(now.getSeconds()) +
      sign +
      pad2(Math.floor(absolute / 60)) +
      ':' +
      pad2(absolute % 60);
    el('anchor-input').value = iso;
    try {
      var zone = Intl.DateTimeFormat().resolvedOptions().timeZone;
      if (zone) {
        el('timezone-input').value = zone;
      }
    } catch (error) {
      /* keep the current timezone when Intl is unavailable */
    }
    clearFormError();
  }

  function init() {
    renderSamples();

    el('parse-form').addEventListener('submit', function (event) {
      event.preventDefault();
      runParse();
    });

    el('reset-btn').addEventListener('click', function () {
      applyValues(DEFAULTS);
      clearFormError();
      runParse();
    });

    el('min-confidence').addEventListener('input', function () {
      el('min-confidence-value').textContent = Number(el('min-confidence').value).toFixed(2);
    });

    el('now-btn').addEventListener('click', fillNow);

    applyValues(DEFAULTS);
    runParse();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
