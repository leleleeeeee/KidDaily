/* KidDaily 前端：原生 JS，兼容 iOS 12 Safari（不使用 ?. ?? 等新语法） */
(function () {
  'use strict';

  var API = '/api';

  var state = {
    today: null,
    currentPageId: null,
    viewPageId: null,
    nextPageId: null,
    answers: {},
    locked: {},
    selectedMath: null,
    selectedSudoku: null,
    pagePassed: false,
    practicePage: null,
    practicePassed: false,
    curricula: [],
    weekdayCurriculum: null,
    modalChar: null,
    parentPin: null,
    kindMeta: null,
    calendarMonth: null,
    history: null
  };

  function $(id) {
    return document.getElementById(id);
  }

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) {
      node.className = className;
    }
    if (text !== undefined && text !== null) {
      node.textContent = String(text);
    }
    return node;
  }

  function pad(n) {
    return n < 10 ? '0' + n : String(n);
  }

  function api(method, path, payload, headers) {
    var opts = { method: method, headers: { 'Content-Type': 'application/json' } };
    if (headers) {
      for (var key in headers) {
        if (Object.prototype.hasOwnProperty.call(headers, key)) {
          opts.headers[key] = headers[key];
        }
      }
    }
    if (payload !== undefined && payload !== null) {
      opts.body = JSON.stringify(payload);
    }
    return fetch(API + path, opts).then(function (resp) {
      return resp.json().then(function (data) {
        if (!resp.ok) {
          var err = new Error(data && data.error ? data.error : 'HTTP ' + resp.status);
          err.status = resp.status;
          throw err;
        }
        return data;
      });
    });
  }

  function formatDate(iso) {
    var parts = iso.split('-');
    var d = new Date(parseInt(parts[0], 10), parseInt(parts[1], 10) - 1, parseInt(parts[2], 10));
    var weekdays = ['星期日', '星期一', '星期二', '星期三', '星期四', '星期五', '星期六'];
    return (d.getMonth() + 1) + '月' + d.getDate() + '日 ' + weekdays[d.getDay()];
  }

  // ------------------------------------------------------------ 今日任务

  function findPage(id) {
    var found = null;
    if (!state.today || id === null) {
      return null;
    }
    state.today.pages.forEach(function (page) {
      if (page.id === id) {
        found = page;
      }
    });
    return found;
  }

  function currentPage() {
    return findPage(state.currentPageId);
  }

  function viewedPage() {
    return findPage(state.viewPageId);
  }

  function findQuestion(id) {
    var found = null;
    if (state.today) {
      state.today.pages.forEach(function (page) {
        page.items.forEach(function (q) {
          if (q.id === id) {
            found = q;
          }
        });
      });
    }
    if (!found && state.practicePage) {
      state.practicePage.items.forEach(function (q) {
        if (q.id === id) {
          found = q;
        }
      });
    }
    return found;
  }

  // 草稿：未提交作答防抖保存到服务端，刷新后从 page.draft 恢复。
  var draftTimer = null;

  function applyDraft(page) {
    if (!page || !page.draft) {
      return;
    }
    page.items.forEach(function (q) {
      if (q.solved || state.locked[q.id]) {
        return;
      }
      var value = page.draft[q.id];
      if (value === undefined || value === null) {
        return;
      }
      if (q.kind === 'sudoku') {
        if (value.length === q.prompt.puzzle.length) {
          state.answers[q.id] = value.slice();
        }
      } else if (q.kind === 'math') {
        state.answers[q.id] = String(value);
      } else {
        state.answers[q.id] = value;
      }
    });
  }

  function scheduleDraftSave() {
    var page = state.practicePage || currentPage();
    if (!page) {
      return;
    }
    var editable = state.practicePage
      ? !state.practicePassed
      : page.id === state.currentPageId && !state.pagePassed;
    if (!editable) {
      return;
    }
    if (draftTimer) {
      clearTimeout(draftTimer);
    }
    var pageId = page.id;
    var snapshotPage = page;
    draftTimer = setTimeout(function () {
      var payload = {};
      snapshotPage.items.forEach(function (q) {
        if (!state.locked[q.id] && state.answers[q.id] !== undefined) {
          payload[q.id] = state.answers[q.id];
        }
      });
      api('POST', '/draft', { page_id: pageId, answers: payload }).catch(function () {
        // 草稿保存失败不打扰孩子，页面内存里的答案仍在
      });
    }, 700);
  }

  function loadToday() {
    return api('GET', '/today').then(function (data) {
      state.today = data;
      state.practicePage = null;
      state.practicePassed = false;
      state.currentPageId = data.current_page_id;
      state.viewPageId = data.current_page_id;
      state.nextPageId = data.current_page_id;
      state.pagePassed = false;
      state.selectedMath = null;
      state.selectedSudoku = null;
      data.pages.forEach(function (page) {
        page.items.forEach(function (q) {
          if (q.solved) {
            state.locked[q.id] = true;
          }
          if (q.kind === 'sudoku') {
            if (q.solved && q.solution) {
              state.answers[q.id] = q.solution.slice();
            } else if (!state.answers[q.id]) {
              state.answers[q.id] = q.prompt.puzzle.slice();
            }
          }
          if (q.kind === 'literacy' && q.solved && q.solved_answer) {
            state.answers[q.id] = q.solved_answer;
          }
        });
        applyDraft(page);
      });
      var page = currentPage();
      if (page && page.kind === 'math') {
        page.items.forEach(function (q) {
          if (!state.selectedMath && !state.locked[q.id]) {
            state.selectedMath = q.id;
          }
        });
      }
      renderAll();
    });
  }

  function refresh() {
    renderPage();
    renderActions();
    renderKeypadForPage();
    autoFit();
    scheduleDraftSave();
  }

  function renderAll() {
    if (!state.today) {
      return;
    }
    var dateText = formatDate(state.today.date);
    if (state.today.theme) {
      dateText += ' · ' + state.today.theme;
    }
    $('today-date').textContent = dateText;
    var streak = state.today.checkin.streak;
    $('streak-badge').textContent = streak > 0 ? '🔥 连续 ' + streak + ' 天' : '🌱 今天开始打卡';
    renderStrip();
    renderPage();
    renderActions();
    renderKeypadForPage();
    autoFit();
  }

  function renderStrip() {
    var strip = $('page-strip');
    strip.innerHTML = '';
    state.today.pages.forEach(function (page, index) {
      var chip = el('div', 'page-chip', String(index + 1));
      if (page.passed) {
        chip.classList.add('passed');
        chip.textContent = '✓';
      } else if (page.id === state.currentPageId) {
        chip.classList.add('current');
      }
      if (!page.unlocked) {
        chip.classList.add('locked');
      }
      addChip(page, chip);
      strip.appendChild(chip);
    });
    strip.appendChild(el(
      'div', 'page-count',
      '第 ' + state.today.progress.passed_pages + '/' + state.today.progress.total_pages + ' 页完成'
    ));
  }

  function addChip(page, chip) {
    if (page.id === state.viewPageId) {
      chip.classList.add('viewed');
    }
    chip.addEventListener('click', function () {
      state.viewPageId = page.id;
      refresh();
    });
  }

  function pageTitle(page) {
    if (page.kind === 'math') {
      var mathPages = state.today.pages.filter(function (p) {
        return p.kind === 'math';
      });
      return '数学 · 第 ' + (mathPages.indexOf(page) + 1) + '/' + mathPages.length + ' 页';
    }
    if (page.kind === 'sudoku') {
      var sudokuPages = state.today.pages.filter(function (p) {
        return p.kind === 'sudoku';
      });
      return '数独 · 第 ' + (sudokuPages.indexOf(page) + 1) + '/' + sudokuPages.length + ' 盘';
    }
    if (page.kind === 'poem') {
      return '语文 · 古诗抄写';
    }
    if (page.kind === 'pinyin' || page.kind === 'english') {
      var label = page.kind === 'pinyin' ? '拼音' : '英语';
      var sameKind = state.today.pages.filter(function (p) {
        return p.kind === page.kind;
      });
      return label + ' · 第 ' + (sameKind.indexOf(page) + 1) + '/' + sameKind.length + ' 页';
    }
    if (page.kind === 'literacy') {
      return '认字识字';
    }
    return '语文';
  }

  function appendCompanionHint(container, page) {
    var text = null;
    if (page.kind === 'poem') {
      text = '请家长陪着读一遍，再认真抄写';
    } else if (page.kind === 'literacy') {
      text = '请家长陪着认一认、写一写，写完再点按钮';
    } else if (page.kind === 'pinyin' || page.kind === 'english') {
      var needsCompanion = false;
      page.items.forEach(function (q) {
        if (q.prompt && (q.prompt.type === 'read' || q.prompt.type === 'write')) {
          needsCompanion = true;
        }
      });
      if (needsCompanion) {
        text = '这一页需要大声读、动手写，请家长陪着完成';
      }
    }
    if (text) {
      container.appendChild(el('div', 'companion-hint', text));
    }
  }

  function renderPage() {
    var container = $('page-container');
    container.innerHTML = '';
    if (state.practicePage) {
      var head = el('div', 'practice-head');
      head.appendChild(el('h2', 'section-title', (state.practicePage.review ? '错题复习 · ' : '自由练习 · ') + kindLabel(state.practicePage)));
      var backLink = el('button', 'back-link', '← 返回今日');
      backLink.type = 'button';
      backLink.addEventListener('click', exitPractice);
      head.appendChild(backLink);
      container.appendChild(head);
      appendCompanionHint(container, state.practicePage);
      renderKind(state.practicePage, !state.practicePassed);
      return;
    }
    var page = viewedPage();
    if (!page) {
      var done = el('div', 'done-card');
      done.appendChild(el('div', 'done-emoji', '🎉'));
      done.appendChild(el('div', 'done-title', '今天全部完成！'));
      if (state.today.checkin.passed) {
        done.appendChild(el('div', 'done-sub', '连续打卡 ' + state.today.checkin.streak + ' 天'));
      }
      var practice = el('button', 'btn-primary practice-btn', '自由练习');
      practice.type = 'button';
      practice.addEventListener('click', openPracticeModal);
      done.appendChild(practice);
      container.appendChild(done);
      return;
    }
    var editable = page.id === state.currentPageId && !state.pagePassed;
    container.appendChild(el('h2', 'section-title', pageTitle(page)));
    appendCompanionHint(container, page);
    renderKind(page, editable);
  }

  function renderKind(page, editable) {
    if (page.kind === 'math') {
      renderMathPage(page, editable);
    } else if (page.kind === 'sudoku') {
      renderSudokuPage(page, editable);
    } else if (page.kind === 'poem') {
      renderPoemPage(page);
    } else if (page.kind === 'pinyin') {
      renderLanguagePage(page, editable, 'pinyin');
    } else if (page.kind === 'english') {
      renderLanguagePage(page, editable, 'english');
    } else {
      renderLiteracyPage(page);
    }
  }

  function kindLabel(page) {
    var labels = {
      math: '数学',
      sudoku: '数独',
      poem: '古诗抄写',
      literacy: '识字',
      pinyin: '拼音',
      english: '英语'
    };
    return labels[page.kind] || '练习';
  }

  // ------------------------------------------------------------ 数学

  function renderMathPage(page, editable) {
    var grid = el('div', 'math-grid');
    page.items.forEach(function (q) {
      var locked = !!state.locked[q.id];
      var card = el('div', 'math-card');
      if (locked) {
        card.classList.add('solved');
      }
      if (!locked && state.selectedMath === q.id) {
        card.classList.add('selected');
      }
      card.appendChild(el('div', 'expr', q.prompt.a + ' ' + q.prompt.op + ' ' + q.prompt.b + ' ='));
      if (locked) {
        card.appendChild(el('div', 'mark', '✓'));
      } else {
        var value = state.answers[q.id];
        var slot = el('div', 'slot', value ? value : '?');
        if (value) {
          slot.classList.add('filled');
        }
        card.appendChild(slot);
      }
      card.addEventListener('click', function () {
        if (!editable || locked) {
          return;
        }
        state.selectedMath = q.id;
        state.selectedSudoku = null;
        refresh();
      });
      grid.appendChild(card);
    });
    $('page-container').appendChild(grid);
  }

  // ------------------------------------------------------------ 数独

  var SUDOKU_BOX = { 4: [2, 2], 6: [2, 3], 9: [3, 3] };

  function sudokuBox(size) {
    return SUDOKU_BOX[size] || SUDOKU_BOX[4];
  }

  function isPeer(a, b, size) {
    if (a === b) {
      return false;
    }
    var box = sudokuBox(size);
    var ra = Math.floor(a / size);
    var ca = a % size;
    var rb = Math.floor(b / size);
    var cb = b % size;
    if (ra === rb || ca === cb) {
      return true;
    }
    return Math.floor(ra / box[0]) === Math.floor(rb / box[0]) &&
      Math.floor(ca / box[1]) === Math.floor(cb / box[1]);
  }

  function findSudokuConflicts(values, size) {
    var conflicts = {};
    var units = [];
    var box = sudokuBox(size);
    var i;
    var j;
    for (i = 0; i < size; i++) {
      var row = [];
      var col = [];
      for (j = 0; j < size; j++) {
        row.push(i * size + j);
        col.push(j * size + i);
      }
      units.push(row, col);
    }
    for (var br = 0; br < size; br += box[0]) {
      for (var bc = 0; bc < size; bc += box[1]) {
        var cells = [];
        for (i = 0; i < box[0]; i++) {
          for (j = 0; j < box[1]; j++) {
            cells.push((br + i) * size + bc + j);
          }
        }
        units.push(cells);
      }
    }
    units.forEach(function (unit) {
      var seen = {};
      unit.forEach(function (pos) {
        var v = values[pos];
        if (!v) {
          return;
        }
        if (seen[v] !== undefined) {
          conflicts[pos] = true;
          conflicts[seen[v]] = true;
        } else {
          seen[v] = pos;
        }
      });
    });
    return conflicts;
  }

  function renderSudokuPage(page, editable) {
    var area = el('div', 'sudoku-area');
    page.items.forEach(function (q) {
      var size = q.prompt.size || 4;
      var box = sudokuBox(size);
      var locked = !!state.locked[q.id];
      var wrap = el('div', 'sudoku-wrap');
      if (locked) {
        wrap.classList.add('solved');
      }
      var grid = el('div', 'sudoku-grid size-' + size);
      var values = state.answers[q.id] || q.prompt.puzzle.slice();
      var conflicts = findSudokuConflicts(values, size);
      for (var i = 0; i < size * size; i++) {
        (function (index) {
          var row = Math.floor(index / size);
          var col = index % size;
          var cell = el('div', 'sudoku-cell');
          var given = q.prompt.puzzle[index] !== 0;
          if (given) {
            cell.classList.add('given');
          }
          if (values[index]) {
            cell.textContent = values[index];
          }
          if (state.selectedSudoku && state.selectedSudoku.qid === q.id) {
            if (state.selectedSudoku.index === index) {
              cell.classList.add('selected');
            } else if (isPeer(state.selectedSudoku.index, index, size)) {
              cell.classList.add('peer');
            }
          }
          if (conflicts[index]) {
            cell.classList.add('conflict');
          }
          if ((col + 1) % box[1] === 0 && col + 1 < size) {
            cell.classList.add('box-right');
          }
          if ((row + 1) % box[0] === 0 && row + 1 < size) {
            cell.classList.add('box-bottom');
          }
          if (col === size - 1) {
            cell.classList.add('edge-right');
          }
          if (row === size - 1) {
            cell.classList.add('edge-bottom');
          }
          cell.addEventListener('click', function () {
            if (!editable || locked || given) {
              return;
            }
            state.selectedSudoku = { qid: q.id, index: index };
            state.selectedMath = null;
            refresh();
          });
          grid.appendChild(cell);
        })(i);
      }
      wrap.appendChild(grid);
      area.appendChild(wrap);
    });
    $('page-container').appendChild(area);
  }

  // ------------------------------------------------------------ 古诗抄写

  function renderPoemPage(page) {
    var container = $('page-container');
    var canSpeak = !!(window.speechSynthesis && window.SpeechSynthesisUtterance);
    var mandarin = canSpeak ? findVoice(['zh-cn', 'zh-hans', 'cmn']) : null;
    var cantonese = canSpeak ? findVoice(['yue', 'zh-hk']) : null;
    page.items.forEach(function (q) {
      var card = el('div', 'poem-card');
      card.appendChild(el('div', 'poem-title', q.prompt.title));
      card.appendChild(el('div', 'poem-author', '【' + q.prompt.author + '】'));
      if (canSpeak) {
        var actions = el('div', 'poem-actions');
        actions.appendChild(speakerButton('普', function () {
          speak(q.prompt.lines.join(''), mandarin);
        }));
        var yueButton = speakerButton('粤', function () {
          speak(q.prompt.lines.join(''), cantonese);
        });
        if (!cantonese) {
          yueButton.disabled = true;
          yueButton.classList.add('disabled');
        }
        actions.appendChild(yueButton);
        card.appendChild(actions);
      }
      q.prompt.lines.forEach(function (line) {
        var row = el('div', 'poem-line');
        line.split('').forEach(function (char) {
          if ('，。！？、；：'.indexOf(char) >= 0) {
            row.appendChild(el('span', 'poem-punct', char));
          } else {
            var cell = el('div', 'poem-cell tappable', char);
            cell.addEventListener('click', function () {
              openCharModal(char);
            });
            row.appendChild(cell);
          }
        });
        card.appendChild(row);
      });
      card.appendChild(el('div', 'poem-hint', '先听一遍，点字看笔顺，再在练习本上抄写'));
      container.appendChild(card);
    });
  }

  // ------------------------------------------------------------ 识字

  function renderLiteracyPage(page) {
    var list = el('div', 'literacy-list');
    var canSpeak = !!(window.speechSynthesis && window.SpeechSynthesisUtterance);
    var mandarin = canSpeak ? findVoice(['zh-cn', 'zh-hans', 'cmn']) : null;
    var cantonese = canSpeak ? findVoice(['yue', 'zh-hk']) : null;
    page.items.forEach(function (q) {
      var char = q.prompt.char;
      var card = el('div', 'literacy-card');
      var head = el('div', 'literacy-head');
      var main = el('div', 'literacy-main');
      main.appendChild(el('div', 'literacy-char', char));
      if (canSpeak) {
        main.appendChild(speakerButton('普', function () {
          speakLiteracy(q.prompt, mandarin);
        }));
        var yueButton = speakerButton('粤', function () {
          speakLiteracy(q.prompt, cantonese);
        });
        if (!cantonese) {
          yueButton.disabled = true;
          yueButton.classList.add('disabled');
        }
        main.appendChild(yueButton);
      }
      head.appendChild(main);
      var data = window.HANZI_DATA && window.HANZI_DATA[char];
      head.appendChild(el('div', 'literacy-label', data ? data.strokes.length + ' 画' : ''));
      card.appendChild(head);

      var words = el('div', 'word-list');
      (q.prompt.words || []).forEach(function (word) {
        words.appendChild(el('span', 'word-chip', word));
      });
      if (words.children.length) {
        card.appendChild(words);
      }

      var box = el('div', 'stroke-box');
      card.appendChild(box);
      drawStrokeOrder(box, char);

      var replay = el('button', 'replay', '播放笔顺');
      replay.type = 'button';
      replay.addEventListener('click', function () {
        playStrokes(box);
      });
      card.appendChild(replay);
      list.appendChild(card);
    });
    if (canSpeak && !cantonese) {
      list.appendChild(el('div', 'voice-note', '本机未安装粤语语音，粤语发音暂不可用'));
    }
    $('page-container').appendChild(list);
    if (!window.HANZI_DATA) {
      ensureHanziData(function () {
        refresh();
      });
    }
  }

  function speakerButton(label, handler) {
    var btn = el('button', 'speaker');
    btn.type = 'button';
    btn.appendChild(el('span', 'speaker-icon', '🔊'));
    btn.appendChild(el('span', 'speaker-lang', label));
    btn.title = label === '粤' ? '粤语' : '普通话';
    btn.addEventListener('click', handler);
    return btn;
  }

  var voices = [];

  function refreshVoices() {
    if (!window.speechSynthesis) {
      return;
    }
    voices = window.speechSynthesis.getVoices() || [];
  }

  function findVoice(prefixes) {
    for (var i = 0; i < voices.length; i++) {
      var lang = (voices[i].lang || '').toLowerCase();
      for (var j = 0; j < prefixes.length; j++) {
        if (lang.indexOf(prefixes[j]) === 0) {
          return voices[i];
        }
      }
    }
    return null;
  }

  function speakLiteracy(prompt, voice) {
    var text = prompt.char + '。';
    if (prompt.words && prompt.words.length) {
      text += prompt.words.join('，');
    }
    speak(text, voice);
  }

  function speak(text, voice) {
    if (!window.speechSynthesis || !window.SpeechSynthesisUtterance) {
      return;
    }
    var utterance = new SpeechSynthesisUtterance(text);
    if (voice) {
      utterance.voice = voice;
      utterance.lang = voice.lang;
    } else {
      utterance.lang = 'zh-CN';
    }
    // 放慢语速，方便小朋友跟读
    utterance.rate = 0.65;
    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(utterance);
  }

  // ------------------------------------------------------------ 笔顺

  var hanziCallbacks = [];

  function ensureHanziData(callback) {
    if (window.HANZI_DATA) {
      callback();
      return;
    }
    hanziCallbacks.push(callback);
    if (document.getElementById('hanzi-data-script')) {
      return;
    }
    var script = document.createElement('script');
    script.id = 'hanzi-data-script';
    script.src = '/hanzi-data.js?v=1';
    script.onload = function () {
      var callbacks = hanziCallbacks;
      hanziCallbacks = [];
      callbacks.forEach(function (fn) {
        fn();
      });
    };
    script.onerror = function () {
      window.HANZI_DATA_ERROR = true;
      var callbacks = hanziCallbacks;
      hanziCallbacks = [];
      callbacks.forEach(function (fn) {
        fn();
      });
    };
    document.body.appendChild(script);
  }

  function drawStrokeOrder(box, char) {
    box.innerHTML = '';
    var data = window.HANZI_DATA && window.HANZI_DATA[char];
    if (!data) {
      box.appendChild(el('div', 'stroke-empty', window.HANZI_DATA_ERROR ? '笔顺数据不可用' : '笔顺加载中…'));
      return;
    }
    var NS = 'http://www.w3.org/2000/svg';
    var svg = document.createElementNS(NS, 'svg');
    svg.setAttribute('viewBox', '0 0 1024 1024');
    svg.setAttribute('class', 'stroke-svg');
    var group = document.createElementNS(NS, 'g');
    group.setAttribute('transform', 'translate(0, 900) scale(1, -1)');
    data.strokes.forEach(function (pathData) {
      var path = document.createElementNS(NS, 'path');
      path.setAttribute('d', pathData);
      path.setAttribute('class', 'stroke-path');
      group.appendChild(path);
    });
    svg.appendChild(group);
    box.appendChild(svg);
    // 不自动播放：点格子或按钮时才演示笔顺
    box.onclick = function () {
      playStrokes(box);
    };
  }

  function playStrokes(box) {
    var svg = box.querySelector('.stroke-svg');
    if (!svg) {
      return;
    }
    var paths = box.querySelectorAll('.stroke-path');
    for (var i = 0; i < paths.length; i++) {
      paths[i].classList.remove('played');
    }
    svg.classList.add('playing');
    box._playToken = (box._playToken || 0) + 1;
    var token = box._playToken;
    var index = 0;
    function step() {
      if (box._playToken !== token) {
        return;
      }
      if (index >= paths.length) {
        svg.classList.remove('playing');
        return;
      }
      paths[index].classList.add('played');
      index += 1;
      setTimeout(step, 450);
    }
    setTimeout(step, 150);
  }

  // 放大看字：循环演示笔顺
  var charModalToken = 0;

  function openCharModal(char) {
    state.modalChar = char;
    $('char-modal-char').textContent = char;
    $('char-modal').classList.remove('hidden');
    startModalStroke();
  }

  function startModalStroke() {
    var char = state.modalChar;
    if (!char) {
      return;
    }
    var box = $('char-modal-box');
    box.innerHTML = '';
    drawStrokeOrder(box, char);
    box.onclick = null;
    if (!window.HANZI_DATA) {
      ensureHanziData(function () {
        if (state.modalChar === char) {
          startModalStroke();
        }
      });
      return;
    }
    loopStrokes(box);
  }

  function loopStrokes(box) {
    var svg = box.querySelector('.stroke-svg');
    if (!svg) {
      return;
    }
    var paths = box.querySelectorAll('.stroke-path');
    charModalToken += 1;
    var token = charModalToken;
    function cycle() {
      if (token !== charModalToken) {
        return;
      }
      for (var i = 0; i < paths.length; i++) {
        paths[i].classList.remove('played');
      }
      svg.classList.add('playing');
      var index = 0;
      function step() {
        if (token !== charModalToken) {
          return;
        }
        if (index >= paths.length) {
          setTimeout(function () {
            if (token === charModalToken) {
              cycle();
            }
          }, 900);
          return;
        }
        paths[index].classList.add('played');
        index += 1;
        setTimeout(step, 600);
      }
      setTimeout(step, 200);
    }
    cycle();
  }

  function closeCharModal() {
    state.modalChar = null;
    charModalToken += 1;
    $('char-modal').classList.add('hidden');
    $('char-modal-box').innerHTML = '';
  }

  // ------------------------------------------------------------ 拼音 / 英语

  function renderLanguagePage(page, editable, subject) {
    var list = el('div', 'language-list');
    var canSpeak = !!(window.speechSynthesis && window.SpeechSynthesisUtterance);
    var voice = canSpeak
      ? findVoice(subject === 'english' ? ['en-us', 'en-gb', 'en'] : ['zh-cn', 'zh-hans', 'cmn'])
      : null;
    page.items.forEach(function (q) {
      var locked = !!state.locked[q.id];
      var card = el('div', 'language-card');
      if (locked) {
        card.classList.add('solved');
      }
      var prompt = q.prompt;
      if (prompt.type === 'read' || prompt.type === 'write') {
        renderPracticeItem(card, prompt, q, locked, editable, canSpeak, voice);
      } else {
        card.appendChild(languagePrompt(prompt, canSpeak, voice));
        var choices = el('div', 'choice-list');
        prompt.options.forEach(function (option) {
          var btn = el('button', 'choice', option);
          btn.type = 'button';
          if (state.answers[q.id] === option) {
            btn.classList.add('selected');
          }
          if (locked) {
            btn.disabled = true;
            if (state.answers[q.id] === option) {
              btn.classList.add('correct');
            }
          }
          btn.addEventListener('click', function () {
            if (locked || !editable) {
              return;
            }
            state.answers[q.id] = option;
            refresh();
          });
          choices.appendChild(btn);
        });
        card.appendChild(choices);
      }
      list.appendChild(card);
    });
    $('page-container').appendChild(list);
  }

  // 无语音时的兜底：家长按住才显示答案字母，松开即隐藏
  function revealButton(text) {
    var btn = el('button', 'speaker', '?');
    btn.type = 'button';
    function show(event) {
      if (event && event.preventDefault) {
        event.preventDefault();
      }
      btn.textContent = text;
    }
    function hide() {
      btn.textContent = '?';
    }
    btn.addEventListener('touchstart', show);
    btn.addEventListener('touchend', hide);
    btn.addEventListener('mousedown', show);
    btn.addEventListener('mouseup', hide);
    btn.addEventListener('mouseleave', hide);
    return btn;
  }

  function languagePrompt(prompt, canSpeak, voice) {
    var box = el('div', 'language-prompt');
    if (prompt.type === 'initial_sound' || prompt.type === 'final_sound') {
      if (canSpeak) {
        box.appendChild(soundButton(prompt.speech, voice));
      } else {
        box.appendChild(el('div', 'language-note', '请家长把选项读给孩子听，让孩子选'));
      }
      box.appendChild(el('div', 'language-note', '听一听，选出正确的字母'));
    } else if (prompt.type === 'final_name') {
      // 旧版本已生成的页面仍可能带这种题型，保留渲染
      box.appendChild(el('div', 'language-big', prompt.final));
      box.appendChild(el('div', 'language-note', '这个韵母怎么读？'));
    } else if (prompt.type === 'tone') {
      box.appendChild(el('div', 'language-big', prompt.syllable));
      box.appendChild(el('div', 'language-note', '这是第几声？'));
    } else if (prompt.type === 'blend') {
      box.appendChild(el('div', 'language-big', prompt.initial + ' + ' + prompt.final + ' = ?'));
      box.appendChild(el('div', 'language-note', '拼一拼，选出正确的音节'));
    } else if (prompt.type === 'match_case') {
      box.appendChild(el('div', 'language-big', prompt.letter));
      box.appendChild(el('div', 'language-note', '选出对应的小写字母'));
    } else if (prompt.type === 'missing_letter') {
      box.appendChild(el('div', 'language-big', prompt.sequence.join(' ')));
      box.appendChild(el('div', 'language-note', '缺的是哪个字母？'));
    } else if (prompt.type === 'listen_letter') {
      if (canSpeak) {
        box.appendChild(soundButton(prompt.speech, voice));
      } else {
        box.appendChild(revealButton(prompt.speech));
        box.appendChild(el('div', 'language-note', '请家长按住按钮看字母，再读给孩子听'));
      }
      box.appendChild(el('div', 'language-note', '听一听，选出正确的字母'));
    } else if (prompt.type === 'picture_word') {
      box.appendChild(el('div', 'language-emoji', prompt.emoji));
      box.appendChild(el('div', 'language-note', '选出对应的英语单词'));
    } else if (prompt.type === 'missing_word_letter') {
      box.appendChild(el('div', 'language-emoji', prompt.emoji));
      box.appendChild(el('div', 'language-big', prompt.word));
      box.appendChild(el('div', 'language-note', '缺的是哪个字母？'));
    }
    return box;
  }

  function renderPracticeItem(card, prompt, q, locked, editable, canSpeak, voice) {
    if (prompt.type === 'read') {
      var head = el('div', 'language-head');
      head.appendChild(el('div', 'language-big', prompt.text));
      if (canSpeak) {
        head.appendChild(soundButton(prompt.speech, voice));
      }
      card.appendChild(head);
      if (prompt.ipa) {
        card.appendChild(el('div', 'language-ipa', '/' + prompt.ipa + '/'));
      }
      if (prompt.chinese) {
        card.appendChild(el('div', 'language-chinese', prompt.chinese));
      }
      if (prompt.example) {
        card.appendChild(el('div', 'language-example', prompt.example));
      }
      card.appendChild(el('div', 'language-note', '大声读一遍'));
    } else {
      card.appendChild(el('div', 'language-note', '在四线三格里照着写一写'));
      var grid = el('div', 'write-grid');
      prompt.text.forEach(function (letter) {
        var cell = el('div', 'write-cell');
        cell.appendChild(el('span', 'write-ghost', letter));
        grid.appendChild(cell);
      });
      card.appendChild(grid);
    }
    var done = el('button', 'choice wide', prompt.type === 'read' ? '我读好了' : '我写完了');
    done.type = 'button';
    if (state.answers[q.id] === 'ok') {
      done.classList.add('selected');
    }
    if (locked || !editable) {
      done.disabled = true;
      if (locked) {
        done.classList.add('correct');
      }
    }
    done.addEventListener('click', function () {
      if (locked || !editable) {
        return;
      }
      state.answers[q.id] = 'ok';
      refresh();
    });
    card.appendChild(done);
  }

  function soundButton(text, voice) {
    var btn = el('button', 'speaker', '🔊');
    btn.type = 'button';
    btn.addEventListener('click', function () {
      speak(text, voice);
    });
    return btn;
  }

  // ------------------------------------------------------------ 作答状态

  function isAnswered(q) {
    if (state.locked[q.id]) {
      return true;
    }
    if (q.kind === 'literacy') {
      return true;
    }
    if (q.kind === 'math') {
      return !!state.answers[q.id];
    }
    if (q.kind === 'pinyin' || q.kind === 'english') {
      return !!state.answers[q.id];
    }
    var values = state.answers[q.id] || [];
    var puzzle = q.prompt.puzzle;
    for (var i = 0; i < puzzle.length; i++) {
      if (puzzle[i] === 0 && !values[i]) {
        return false;
      }
    }
    return true;
  }

  function renderActions() {
    var submit = $('submit-btn');
    var next = $('next-btn');
    var extra = $('extra-actions');
    var hint = $('submit-hint');
    var practice = state.practicePage;
    var page = practice || viewedPage();
    extra.innerHTML = '';
    if (!page) {
      submit.style.display = 'none';
      next.style.display = 'none';
      hint.textContent = '';
      return;
    }
    var passed = practice ? state.practicePassed : state.pagePassed;
    if (!practice && page.id !== state.currentPageId) {
      submit.style.display = 'none';
      next.style.display = 'none';
      var back = el('button', 'back-link', '回到当前页');
      back.type = 'button';
      back.addEventListener('click', function () {
        state.viewPageId = state.currentPageId;
        refresh();
      });
      extra.appendChild(back);
      hint.textContent = page.passed ? '这一页已完成，可以翻看' : '这一页还没解锁，先完成前面的页面';
      return;
    }
    if (passed) {
      submit.style.display = 'none';
      next.style.display = 'inline-block';
      if (practice) {
        next.textContent = '再来一页';
        hint.textContent = '练习完成！';
      } else {
        next.textContent = state.nextPageId === null ? '完成' : '下一页';
        hint.textContent = '本页全对，真棒！';
      }
      return;
    }
    if (page.kind === 'literacy' || page.kind === 'poem') {
      submit.style.display = 'inline-block';
      next.style.display = 'none';
      submit.textContent = page.kind === 'poem' ? '我抄完了 ✓' : '我写完了 ✓';
      submit.disabled = false;
      hint.textContent = page.kind === 'poem' ? '先读一遍，再认真抄写' : '照着笔顺描一描，写完点按钮';
      return;
    }
    submit.style.display = 'inline-block';
    next.style.display = 'none';
    submit.textContent = '提交检查';
    var remaining = page.items.filter(function (q) {
      return !isAnswered(q);
    }).length;
    submit.disabled = remaining > 0;
    hint.textContent = remaining > 0 ? '还有 ' + remaining + ' 题没完成' : '全部完成，可以提交啦';
  }

  // ------------------------------------------------------------ 数字键盘

  function renderKeypadForPage() {
    var page = state.practicePage || viewedPage();
    var editable = !!page && (state.practicePage
      ? !state.practicePassed
      : page.id === state.currentPageId && !state.pagePassed);
    var show = !!(editable && (page.kind === 'math' || page.kind === 'sudoku'));
    document.body.classList.toggle('hide-keypad', !show);
    if (!show) {
      $('keypad').innerHTML = '';
      return;
    }
    renderKeypad();
  }

  function renderKeypad() {
    var pad = $('keypad');
    pad.innerHTML = '';
    var page = state.practicePage || currentPage();
    var sudokuMode = !!(page && page.kind === 'sudoku');
    var sudokuSize = 4;
    if (sudokuMode && page.items.length && page.items[0].prompt.size) {
      sudokuSize = page.items[0].prompt.size;
    }
    var digits = [1, 2, 3, 4, 5, 6, 7, 8, 9, 0];
    digits.forEach(function (d) {
      var btn = el('button', 'key', d);
      btn.type = 'button';
      if (sudokuMode && (d === 0 || d > sudokuSize)) {
        btn.disabled = true;
      }
      btn.addEventListener('click', function () {
        pressDigit(d);
      });
      pad.appendChild(btn);
    });
    var del = el('button', 'key', '⌫');
    del.type = 'button';
    del.addEventListener('click', pressDelete);
    pad.appendChild(del);
  }

  function pressDigit(d) {
    if (state.selectedSudoku) {
      var sel = state.selectedSudoku;
      var q = findQuestion(sel.qid);
      var size = q && q.prompt.size ? q.prompt.size : 4;
      if (d < 1 || d > size) {
        return;
      }
      if (!q || state.locked[sel.qid] || q.prompt.puzzle[sel.index] !== 0) {
        return;
      }
      state.answers[sel.qid][sel.index] = d;
      refresh();
      return;
    }
    if (state.selectedMath) {
      var id = state.selectedMath;
      if (state.locked[id]) {
        return;
      }
      var current = state.answers[id] || '';
      if (current === '0') {
        current = '';
      }
      if (current.length >= 2) {
        return;
      }
      state.answers[id] = current + d;
      refresh();
    }
  }

  function pressDelete() {
    if (state.selectedSudoku) {
      var sel = state.selectedSudoku;
      var q = findQuestion(sel.qid);
      if (q && q.prompt.puzzle[sel.index] === 0) {
        state.answers[sel.qid][sel.index] = 0;
        refresh();
      }
      return;
    }
    if (state.selectedMath) {
      var id = state.selectedMath;
      var current = state.answers[id] || '';
      state.answers[id] = current.slice(0, -1);
      refresh();
    }
  }

  // ------------------------------------------------------------ 提交判分

  function submitPage() {
    var inPractice = !!state.practicePage;
    var page = state.practicePage || currentPage();
    if (!page || (inPractice ? state.practicePassed : state.pagePassed)) {
      return;
    }
    var payload = {};
    var missing = 0;
    if (page.kind !== 'literacy' && page.kind !== 'poem') {
      page.items.forEach(function (q) {
        if (!isAnswered(q)) {
          missing += 1;
          return;
        }
        if (state.locked[q.id]) {
          return;
        }
        if (q.kind === 'math') {
          payload[q.id] = parseInt(state.answers[q.id], 10);
        } else if (q.kind === 'sudoku') {
          payload[q.id] = state.answers[q.id].slice();
        } else {
          payload[q.id] = state.answers[q.id];
        }
      });
    }
    if (missing > 0) {
      toast('还有 ' + missing + ' 题没完成哦');
      return;
    }
    $('submit-btn').disabled = true;
    api('POST', '/submit', { page_id: page.id, answers: payload }).then(function (result) {
      applyResults(page, result, inPractice);
    }).catch(function (err) {
      toast(err.message || '提交失败，请再试一次');
      renderActions();
    });
  }

  // 每日页与练习页共用判分结果处理；差异：每日页更新打卡状态并庆祝，
  // 练习页不清掉语言题的已选答案（保留选择方便改），提示文案也不同。
  function applyResults(page, result, inPractice) {
    var wrong = 0;
    result.results.forEach(function (r) {
      if (r.correct) {
        state.locked[r.id] = true;
        return;
      }
      wrong += 1;
      var q = findQuestion(r.id);
      if (!q || r.missing) {
        return;
      }
      if (q.kind === 'math') {
        state.answers[r.id] = '';
      } else if (q.kind === 'sudoku') {
        state.answers[r.id] = q.prompt.puzzle.slice();
      } else if (!inPractice) {
        state.answers[r.id] = '';
      }
    });

    if (inPractice) {
      state.practicePassed = result.page_passed;
    } else {
      if (result.checkin) {
        state.today.checkin = result.checkin;
      }
      if (result.page_passed) {
        if (!page.passed) {
          page.passed = true;
          state.today.progress.passed_pages += 1;
        }
        state.pagePassed = true;
        state.nextPageId = result.next_page_id;
        var index = state.today.pages.indexOf(page);
        if (index >= 0 && state.today.pages[index + 1]) {
          state.today.pages[index + 1].unlocked = true;
        }
      }
    }

    state.selectedSudoku = null;
    var nextMath = null;
    page.items.forEach(function (q) {
      if (!nextMath && q.kind === 'math' && !state.locked[q.id]) {
        nextMath = q.id;
      }
    });
    state.selectedMath = nextMath;

    renderAll();
    scheduleDraftSave();
    if (!inPractice && result.checkin && result.checkin.newly_passed) {
      showCelebration(result.checkin);
    } else if (!inPractice && result.page_passed) {
      toast('本页全对！');
    } else if (wrong > 0) {
      toast(inPractice ? '还有 ' + wrong + ' 题要改' : '还有 ' + wrong + ' 题要重做');
    }
  }

  // ------------------------------------------------------------ 自由练习

  function openPracticeModal() {
    $('practice-modal').classList.remove('hidden');
    renderPracticeOptions();
  }

  function closePracticeModal() {
    $('practice-modal').classList.add('hidden');
  }

  // 题型选项的单一来源在服务端 kinds.py，经 /api/meta 拉取后缓存在这里。
  // meta 未到时先显示「随机难度」兜底，到齐后自动重渲染当前弹窗。
  var kindMetaPromise = null;

  function loadKindMeta() {
    if (state.kindMeta) {
      return Promise.resolve(state.kindMeta);
    }
    if (kindMetaPromise) {
      return kindMetaPromise;
    }
    kindMetaPromise = api('GET', '/meta').then(function (data) {
      state.kindMeta = data;
      kindMetaPromise = null;
      return data;
    }).catch(function () {
      kindMetaPromise = null;
      return null;
    });
    return kindMetaPromise;
  }

  function kindMetaFor(kind) {
    if (!state.kindMeta || !state.kindMeta.kinds) {
      return null;
    }
    var found = null;
    state.kindMeta.kinds.forEach(function (entry) {
      if (entry.kind === kind) {
        found = entry;
      }
    });
    return found;
  }

  function levelOptionsFor(kind) {
    if (kind === 'review') {
      return [['auto', '最近做错的题']];
    }
    var meta = kindMetaFor(kind);
    if (!meta) {
      var autoLabel = state.kindMeta ? state.kindMeta.auto_label : '随机难度';
      return [['auto', autoLabel]];
    }
    var options = [['auto', meta.auto_label]];
    (meta.levels || []).forEach(function (level) {
      options.push([level.value, level.label]);
    });
    return options;
  }

  // 题量分三档：短时间 / 中时间（默认）/ 长时间，约对应 3 / 5 / 8 分钟
  function countOptionsFor(kind, level) {
    if (kind === 'review') {
      return [['', '按最近错题出题']];
    }
    if (kind === 'chinese' && level === 'poem') {
      return [['', '固定 1 首']];
    }
    var meta = kindMetaFor(kind);
    if (!meta || !meta.tiers) {
      return [['', '默认']];
    }
    var unit = meta.unit || '题';
    return [
      [String(meta.tiers[0]), '短时间（' + meta.tiers[0] + ' ' + unit + '）'],
      [String(meta.tiers[1]), '中时间（' + meta.tiers[1] + ' ' + unit + '）'],
      [String(meta.tiers[2]), '长时间（' + meta.tiers[2] + ' ' + unit + '）']
    ];
  }

  function defaultCountValue(kind, level) {
    if (kind === 'chinese' && level === 'poem') {
      return '';
    }
    var meta = kindMetaFor(kind);
    return meta && meta.tiers ? String(meta.tiers[1]) : '';
  }

  function renderPracticeOptions() {
    var kind = $('practice-kind').value;
    var levelSelect = $('practice-level');
    var countSelect = $('practice-count');
    levelSelect.innerHTML = '';
    countSelect.innerHTML = '';
    fillSelect(levelSelect, levelOptionsFor(kind));
    fillSelect(countSelect, countOptionsFor(kind, levelSelect.value));
    countSelect.value = defaultCountValue(kind, levelSelect.value);
    if (!state.kindMeta) {
      loadKindMeta().then(function (data) {
        if (data) {
          renderPracticeOptions();
        }
      });
    }
  }

  function renderPracticeCounts() {
    var countSelect = $('practice-count');
    var kind = $('practice-kind').value;
    var level = $('practice-level').value;
    countSelect.innerHTML = '';
    fillSelect(countSelect, countOptionsFor(kind, level));
    countSelect.value = defaultCountValue(kind, level);
  }

  function fillSelect(select, options) {
    options.forEach(function (pair) {
      var option = el('option', null, pair[1]);
      option.value = pair[0];
      select.appendChild(option);
    });
  }

  function startPractice() {
    var countValue = $('practice-count').value;
    api('POST', '/practice', {
      kind: $('practice-kind').value,
      level: $('practice-level').value,
      count: countValue === '' ? null : parseInt(countValue, 10)
    }).then(function (data) {
      closePracticeModal();
      enterPractice(data.page);
    }).catch(function (err) {
      toast('练习生成失败：' + err.message);
    });
  }

  function enterPractice(page) {
    state.practicePage = page;
    state.practicePassed = false;
    state.selectedMath = null;
    state.selectedSudoku = null;
    page.items.forEach(function (q) {
      if (q.kind === 'sudoku' && !state.answers[q.id]) {
        state.answers[q.id] = q.prompt.puzzle.slice();
      }
    });
    applyDraft(page);
    if (page.kind === 'math') {
      page.items.forEach(function (q) {
        if (!state.selectedMath) {
          state.selectedMath = q.id;
        }
      });
    }
    renderAll();
  }

  function exitPractice() {
    state.practicePage = null;
    state.practicePassed = false;
    state.selectedMath = null;
    state.selectedSudoku = null;
    renderAll();
  }

  function showCelebration(checkin) {
    var stars = '';
    for (var i = 0; i < checkin.stars; i++) {
      stars += '★';
    }
    $('celebrate-stars').textContent = stars;
    $('celebrate-streak').textContent = '连续打卡 ' + checkin.streak + ' 天';
    var summary = $('celebrate-summary');
    if (summary && state.today) {
      var units = {
        math: ['数学', '题'], sudoku: ['数独', '盘'], literacy: ['识字', '个字'],
        poem: ['古诗', '首'], pinyin: ['拼音', '题'], english: ['英语', '题']
      };
      var counts = {};
      state.today.pages.forEach(function (page) {
        counts[page.kind] = (counts[page.kind] || 0) + page.items.length;
      });
      var parts = [];
      Object.keys(units).forEach(function (kind) {
        if (counts[kind]) {
          parts.push(units[kind][0] + ' ' + counts[kind] + ' ' + units[kind][1]);
        }
      });
      summary.textContent = parts.length ? '今天一起完成：' + parts.join(' · ') : '';
    }
    $('celebrate').classList.remove('hidden');
  }

  // ------------------------------------------------------------ 视图切换

  function switchView(name) {
    ['today', 'calendar', 'parent'].forEach(function (n) {
      var view = $('view-' + n);
      if (n === name) {
        view.classList.add('active');
      } else {
        view.classList.remove('active');
      }
    });
    var tabs = document.querySelectorAll('.tab');
    for (var i = 0; i < tabs.length; i++) {
      if (tabs[i].getAttribute('data-view') === name) {
        tabs[i].classList.add('active');
      } else {
        tabs[i].classList.remove('active');
      }
    }
    document.body.classList.toggle('today-view', name === 'today');
    document.body.classList.toggle('other-view', name !== 'today');
    if (name === 'calendar') {
      loadCalendar(state.calendarMonth);
    } else if (name === 'today') {
      renderKeypadForPage();
    }
  }

  function bindTabs() {
    var tabs = document.querySelectorAll('.tab');
    for (var i = 0; i < tabs.length; i++) {
      (function (tab) {
        tab.addEventListener('click', function () {
          switchView(tab.getAttribute('data-view'));
        });
      })(tabs[i]);
    }
  }

  // ------------------------------------------------------------ 日历

  function loadCalendar(month) {
    if (!month) {
      var now = new Date();
      month = now.getFullYear() + '-' + pad(now.getMonth() + 1);
    }
    state.calendarMonth = month;
    return api('GET', '/history?month=' + encodeURIComponent(month)).then(function (data) {
      state.history = data;
      renderCalendar();
    }).catch(function (err) {
      toast('日历加载失败：' + err.message);
    });
  }

  function renderCalendar() {
    var data = state.history;
    if (!data) {
      return;
    }
    $('cal-title').textContent = data.month.replace('-', ' 年 ') + ' 月';
    $('cal-streak').textContent = '🔥 连续 ' + data.streak + ' 天';
    $('cal-stars').textContent = '⭐ 累计 ' + data.total_stars + ' 颗星 · 共 ' + data.total_checkins + ' 次打卡';
    var grid = $('cal-grid');
    grid.innerHTML = '';
    ['日', '一', '二', '三', '四', '五', '六'].forEach(function (w) {
      grid.appendChild(el('div', 'cal-weekday', w));
    });
    var parts = data.month.split('-');
    var year = parseInt(parts[0], 10);
    var monthIndex = parseInt(parts[1], 10) - 1;
    var first = new Date(year, monthIndex, 1);
    var daysInMonth = new Date(year, monthIndex + 1, 0).getDate();
    for (var i = 0; i < first.getDay(); i++) {
      grid.appendChild(el('div', 'cal-day empty'));
    }
    for (var d = 1; d <= daysInMonth; d++) {
      var key = data.month + '-' + pad(d);
      var info = data.days[key];
      var cell = el('div', 'cal-day');
      if (info && info.passed) {
        cell.classList.add('passed');
      }
      cell.appendChild(document.createTextNode(String(d)));
      if (info && info.passed) {
        var stars = '';
        for (var s = 0; s < info.stars; s++) {
          stars += '★';
        }
        cell.appendChild(el('span', 'cal-stars', stars));
      }
      grid.appendChild(cell);
    }
  }

  function shiftMonth(delta) {
    var month = state.calendarMonth;
    if (!month) {
      var now = new Date();
      month = now.getFullYear() + '-' + pad(now.getMonth() + 1);
    }
    var parts = month.split('-');
    var d = new Date(parseInt(parts[0], 10), parseInt(parts[1], 10) - 1 + delta, 1);
    loadCalendar(d.getFullYear() + '-' + pad(d.getMonth() + 1));
  }

  function bindCalendar() {
    $('cal-prev').addEventListener('click', function () {
      shiftMonth(-1);
    });
    $('cal-next').addEventListener('click', function () {
      shiftMonth(1);
    });
  }

  // ------------------------------------------------------------ 家长设置

  function bindParent() {
    $('parent-login-btn').addEventListener('click', function () {
      var pin = $('parent-pin').value;
      if (!pin) {
        return;
      }
      api('GET', '/parent/settings', null, { 'X-Parent-Pin': pin }).then(function () {
        state.parentPin = pin;
        $('parent-gate').style.display = 'none';
        $('parent-panel').style.display = 'block';
        $('parent-pin').value = '';
        $('parent-msg').textContent = '';
        loadParentSettings();
      }).catch(function (err) {
        $('parent-msg').textContent = err.message;
      });
    });

    $('parent-save').addEventListener('click', function () {
      api('POST', '/parent/settings', {
        pin: state.parentPin,
        weekday_curriculum: state.weekdayCurriculum,
        weekend_plan: plans.weekend
      }).then(function () {
        $('parent-msg2').textContent = '已保存。对新生成的题目生效（今天的题目不变）。';
      }).catch(function (err) {
        $('parent-msg2').textContent = err.message;
      });
    });

    $('weekday-curriculum').addEventListener('change', function () {
      state.weekdayCurriculum = $('weekday-curriculum').value;
      renderCurriculumInfo();
    });

    $('weekend-add').addEventListener('click', function () {
      addPlanPage('weekend');
    });

    $('weekend-random').addEventListener('click', function () {
      plans.weekend = plans.weekend.map(function () {
        return { kind: 'auto', level: 'auto', count: null };
      });
      renderPlans();
    });

    $('weekend-light').addEventListener('click', function () {
      applyWeekendPreset('light');
    });
    $('weekend-standard').addEventListener('click', function () {
      applyWeekendPreset('standard');
    });
    $('weekend-challenge').addEventListener('click', function () {
      applyWeekendPreset('challenge');
    });

    $('parent-reset').addEventListener('click', function () {
      if (!window.confirm('重新生成今天的题目？今天的记录会被清除。')) {
        return;
      }
      api('POST', '/parent/reset-today', { pin: state.parentPin }).then(function () {
        $('parent-msg2').textContent = '已重新生成今天的题目。';
        state.answers = {};
        state.locked = {};
        state.selectedMath = null;
        state.selectedSudoku = null;
        return loadToday();
      }).catch(function (err) {
        $('parent-msg2').textContent = err.message;
      });
    });
  }

  function loadParentSettings() {
    api('GET', '/parent/settings', null, { 'X-Parent-Pin': state.parentPin }).then(function (data) {
      state.curricula = data.curricula;
      if (data.kind_meta) {
        state.kindMeta = data.kind_meta;
      }
      state.weekdayCurriculum = data.weekday_curriculum;
      plans.weekend = data.weekend_plan.slice();
      renderPlans();
      loadParentReport();
    });
  }

  function loadParentReport() {
    api('GET', '/parent/report', null, { 'X-Parent-Pin': state.parentPin }).then(function (data) {
      renderParentReport(data);
    }).catch(function (err) {
      var box = $('parent-report');
      if (box) {
        box.textContent = '本周报告加载失败：' + err.message;
      }
    });
  }

  function renderParentReport(report) {
    var box = $('parent-report');
    if (!box) {
      return;
    }
    box.innerHTML = '';
    function line(text) {
      box.appendChild(el('div', null, text));
    }
    line('本周（' + report.week_start + ' 至 ' + report.week_end + '）打卡 ' +
      report.passed_days.length + ' 天');
    var labels = { math: '数学', sudoku: '数独', pinyin: '拼音', english: '英语' };
    var kinds = Object.keys(report.by_kind || {});
    if (!kinds.length) {
      line('本周还没有做题记录');
    }
    kinds.forEach(function (kind) {
      var item = report.by_kind[kind];
      var text = (labels[kind] || kind) + '：答对 ' + item.correct + '/' + item.total;
      if (item.accuracy !== null && item.accuracy !== undefined) {
        text += '（正确率 ' + item.accuracy + '%）';
      }
      line(text);
    });
    if (report.literacy) {
      line('识字：本周见过 ' + report.literacy.week_distinct + ' 个字，其中新字 ' +
        report.literacy.week_new + ' 个；累计见过 ' + report.literacy.total_distinct +
        '/' + report.literacy.bank_size + ' 个');
    }
  }

  // 页面编排编辑器

  var plans = { weekend: [] };

  var KIND_OPTIONS = [
    ['auto', '随机'],
    ['math', '数学'],
    ['sudoku', '数独'],
    ['chinese', '语文'],
    ['pinyin', '拼音'],
    ['english', '英语']
  ];

  // 难度与题量选项见上方 levelOptionsFor / countOptionsFor，数据源为服务端 meta。


  function renderPlans() {
    renderCurriculum();
    renderPlan(plans.weekend, $('weekend-plan'));
    renderWeekendMinutes();
  }

  // 一键预设：数量用短/中/长三档的明确数值，不再逐项手配
  function applyWeekendPreset(name) {
    var presets = {
      light: [
        { kind: 'math', level: 'auto', count: 9 },
        { kind: 'sudoku', level: 'auto', count: 1 },
        { kind: 'chinese', level: 'literacy', count: 4 }
      ],
      standard: [
        { kind: 'math', level: '2', count: null },
        { kind: 'math', level: '2', count: null },
        { kind: 'sudoku', level: '1', count: null },
        { kind: 'sudoku', level: '1', count: null },
        { kind: 'chinese', level: 'auto', count: null }
      ],
      challenge: [
        { kind: 'math', level: '3', count: 15 },
        { kind: 'sudoku', level: '2', count: 3 },
        { kind: 'pinyin', level: 'auto', count: 15 },
        { kind: 'english', level: 'auto', count: 15 },
        { kind: 'chinese', level: 'poem', count: null }
      ]
    };
    plans.weekend = presets[name].map(function (spec) {
      return { kind: spec.kind, level: spec.level, count: spec.count };
    });
    renderPlans();
  }

  function specMinutes(spec) {
    if (spec.kind === 'chinese' && spec.level === 'poem') {
      return 5;
    }
    var meta = kindMetaFor(spec.kind);
    if (!meta || !meta.tiers) {
      return 5;
    }
    var count = spec.count === null || spec.count === undefined
      ? meta.tiers[1]
      : spec.count;
    var index = meta.tiers.indexOf(count);
    if (index < 0) {
      index = 1;
    }
    return [3, 5, 8][index];
  }

  function renderWeekendMinutes() {
    var node = $('weekend-minutes');
    if (!node) {
      return;
    }
    var minutes = 0;
    plans.weekend.forEach(function (spec) {
      minutes += specMinutes(spec);
    });
    node.textContent = plans.weekend.length
      ? '预计约 ' + minutes + ' 分钟 · ' + plans.weekend.length + ' 页（短档约 3 分钟、中档约 5 分钟、长档约 8 分钟一页）'
      : '';
  }

  function renderCurriculum() {
    var select = $('weekday-curriculum');
    select.innerHTML = '';
    (state.curricula || []).forEach(function (entry) {
      var option = el('option', null, entry.name + '（共 ' + entry.week_total + ' 个）');
      option.value = entry.key;
      if (entry.key === state.weekdayCurriculum) {
        option.selected = true;
      }
      select.appendChild(option);
    });
    renderCurriculumInfo();
  }

  function renderCurriculumInfo() {
    var entry = null;
    (state.curricula || []).forEach(function (item) {
      if (item.key === state.weekdayCurriculum) {
        entry = item;
      }
    });
    if (!entry) {
      $('curriculum-info').textContent = '';
      return;
    }
    var sizes = entry.per_day && entry.per_day.length === 5
      ? entry.per_day
      : distribute(entry.week_total, 5);
    var names = ['周一', '周二', '周三', '周四', '周五'];
    $('curriculum-info').textContent = '本周 ' + entry.week_total + ' 个 · ' +
      names.map(function (name, index) {
        return name + ' ' + sizes[index] + ' 个';
      }).join(' / ');
  }

  function distribute(total, days) {
    var base = Math.floor(total / days);
    var extra = total % days;
    var sizes = [];
    for (var i = 0; i < days; i++) {
      sizes.push(base + (i < extra ? 1 : 0));
    }
    return sizes;
  }

  function renderPlan(list, container) {
    container.innerHTML = '';
    list.forEach(function (spec, index) {
      var row = el('div', 'plan-row');

      var head = el('div', 'plan-line');
      head.appendChild(el('span', 'plan-index', String(index + 1)));
      var chips = el('div', 'plan-kinds');
      KIND_OPTIONS.forEach(function (pair) {
        var chip = el('button', 'kind-chip' + (spec.kind === pair[0] ? ' active' : ''), pair[1]);
        chip.type = 'button';
        chip.addEventListener('click', function () {
          spec.kind = pair[0];
          spec.level = 'auto';
          spec.count = null;
          renderPlans();
        });
        chips.appendChild(chip);
      });
      head.appendChild(chips);
      row.appendChild(head);

      var controls = el('div', 'plan-line plan-controls');
      var level = selectBox('plan-level', levelOptionsFor(spec.kind), spec.level);
      level.addEventListener('change', function () {
        spec.level = level.value;
        renderPlans();
      });
      controls.appendChild(level);

      var countValue = spec.count === null || spec.count === undefined
        ? defaultCountValue(spec.kind, spec.level)
        : String(spec.count);
      var count = selectBox('plan-count', countOptionsFor(spec.kind, spec.level), countValue);
      count.addEventListener('change', function () {
        spec.count = count.value === '' ? null : parseInt(count.value, 10);
      });
      controls.appendChild(count);

      var remove = el('button', 'plan-remove', '✕');
      remove.type = 'button';
      remove.addEventListener('click', function () {
        if (list.length <= 1) {
          list.splice(0, list.length, { kind: 'auto', level: 'auto', count: null });
        } else {
          list.splice(index, 1);
        }
        renderPlans();
      });
      controls.appendChild(remove);
      row.appendChild(controls);
      container.appendChild(row);
    });
  }

  function selectBox(className, options, value) {
    var select = el('select', 'plan-select ' + className);
    options.forEach(function (pair) {
      var option = el('option', null, pair[1]);
      option.value = pair[0];
      if (String(value) === pair[0]) {
        option.selected = true;
      }
      select.appendChild(option);
    });
    return select;
  }

  function addPlanPage(key) {
    var list = plans.weekend;
    if (list.length >= 10) {
      return;
    }
    list.push({ kind: 'auto', level: 'auto', count: null });
    renderPlans();
  }

  // ------------------------------------------------------------ 版本更新提示

  var updateBanner = null;
  var appVersion = null;

  function initVersionWatch() {
    var meta = document.querySelector('meta[name="app-version"]');
    if (!meta) {
      return;
    }
    appVersion = meta.getAttribute('content');
    setInterval(checkVersion, 60000);
    document.addEventListener('visibilitychange', function () {
      if (!document.hidden) {
        checkVersion();
      }
    });
  }

  function checkVersion() {
    if (!appVersion || document.hidden) {
      return;
    }
    fetch(API + '/version', { cache: 'no-store' }).then(function (resp) {
      return resp.json();
    }).then(function (data) {
      if (data && data.version && data.version !== appVersion) {
        showUpdateBanner();
      }
    }).catch(function () {
      // 网络波动时忽略
    });
  }

  function showUpdateBanner() {
    if (updateBanner) {
      return;
    }
    updateBanner = el('div', 'update-banner', '有新版本，点这里刷新');
    updateBanner.addEventListener('click', function () {
      window.location.reload();
    });
    document.body.appendChild(updateBanner);
  }

  // ------------------------------------------------------------ 自适应密度

  var fitKey = null;

  function autoFit() {
    if (!state.today || !document.body.classList.contains('today-view')) {
      return;
    }
    var key = (state.practicePage ? 'practice-' + state.practicePage.id : state.viewPageId) + ':' +
      window.innerWidth + 'x' + window.innerHeight + ':' + (window.HANZI_DATA ? 1 : 0);
    if (key === fitKey) {
      return;
    }
    fitKey = key;
    document.body.classList.remove('density-1', 'density-2');
    var doc = document.documentElement;
    if (doc.scrollHeight <= window.innerHeight) {
      return;
    }
    document.body.classList.add('density-1');
    if (doc.scrollHeight <= window.innerHeight) {
      return;
    }
    document.body.classList.add('density-2');
  }

  // ------------------------------------------------------------ 提示

  var toastTimer = null;

  function toast(message) {
    var node = $('toast');
    node.textContent = message;
    node.classList.add('show');
    if (toastTimer) {
      clearTimeout(toastTimer);
    }
    toastTimer = setTimeout(function () {
      node.classList.remove('show');
    }, 2600);
  }

  // ------------------------------------------------------------ 启动

  document.addEventListener('DOMContentLoaded', function () {
    bindTabs();
    bindCalendar();
    bindParent();
    initVersionWatch();
    loadKindMeta();
    refreshVoices();
    if (window.speechSynthesis) {
      window.speechSynthesis.onvoiceschanged = function () {
        refreshVoices();
        var page = currentPage();
        if (page && page.kind === 'literacy') {
          refresh();
        }
      };
    }
    $('submit-btn').addEventListener('click', submitPage);
    $('next-btn').addEventListener('click', function () {
      if (state.practicePage) {
        openPracticeModal();
        return;
      }
      loadToday().catch(function (err) {
        toast('加载失败：' + err.message);
      });
    });
    $('practice-kind').addEventListener('change', renderPracticeOptions);
    $('practice-level').addEventListener('change', renderPracticeCounts);
    $('practice-start').addEventListener('click', startPractice);
    $('practice-cancel').addEventListener('click', closePracticeModal);
    $('practice-modal').addEventListener('click', function (event) {
      if (event.target === $('practice-modal')) {
        closePracticeModal();
      }
    });
    $('celebrate-close').addEventListener('click', function () {
      $('celebrate').classList.add('hidden');
      loadToday().catch(function (err) {
        toast('加载失败：' + err.message);
      });
    });
    $('char-modal-close').addEventListener('click', closeCharModal);
    $('char-modal').addEventListener('click', function (event) {
      if (event.target === $('char-modal')) {
        closeCharModal();
      }
    });
    window.addEventListener('resize', function () {
      fitKey = null;
      autoFit();
    });
    window.addEventListener('orientationchange', function () {
      fitKey = null;
      setTimeout(autoFit, 200);
    });
    loadToday().catch(function (err) {
      toast('加载失败：' + err.message);
    });
  });
})();
