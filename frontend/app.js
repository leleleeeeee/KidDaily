/* KidDaily 前端：原生 JS，兼容 iOS 12 Safari（不使用 ?. ?? 等新语法） */
(function () {
  'use strict';

  var API = '/api';

  var state = {
    today: null,
    answers: {},
    locked: {},
    selectedMath: null,
    selectedSudoku: null,
    parentPin: null,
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

  function todayQuestions(kind) {
    if (!state.today) {
      return [];
    }
    return state.today.questions.filter(function (q) {
      return q.kind === kind;
    });
  }

  function findQuestion(id) {
    var found = null;
    if (!state.today) {
      return null;
    }
    state.today.questions.forEach(function (q) {
      if (q.id === id) {
        found = q;
      }
    });
    return found;
  }

  function loadToday() {
    return api('GET', '/today').then(function (data) {
      state.today = data;
      data.questions.forEach(function (q) {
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
      });
      var first = null;
      data.questions.forEach(function (q) {
        if (!first && q.kind === 'math' && !state.locked[q.id]) {
          first = q.id;
        }
      });
      state.selectedMath = first;
      state.selectedSudoku = null;
      renderToday();
      renderKeypad();
    });
  }

  function renderToday() {
    if (!state.today) {
      return;
    }
    $('today-date').textContent = formatDate(state.today.date);
    var streak = state.today.checkin.streak;
    $('streak-badge').textContent = streak > 0 ? '🔥 连续 ' + streak + ' 天' : '🌱 今天开始打卡';
    renderMath();
    renderSudoku();
    renderProgress();
    renderSubmitState();
  }

  function renderMath() {
    var grid = $('math-grid');
    grid.innerHTML = '';
    todayQuestions('math').forEach(function (q) {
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
        if (locked) {
          return;
        }
        state.selectedMath = q.id;
        state.selectedSudoku = null;
        renderMath();
        renderSudoku();
        renderKeypad();
      });
      grid.appendChild(card);
    });
  }

  function isPeer(a, b) {
    if (a === b) {
      return false;
    }
    var ra = Math.floor(a / 4);
    var ca = a % 4;
    var rb = Math.floor(b / 4);
    var cb = b % 4;
    if (ra === rb || ca === cb) {
      return true;
    }
    return Math.floor(ra / 2) === Math.floor(rb / 2) && Math.floor(ca / 2) === Math.floor(cb / 2);
  }

  function findSudokuConflicts(values) {
    var conflicts = {};
    var units = [];
    var r;
    var c;
    for (r = 0; r < 4; r++) {
      units.push([r * 4, r * 4 + 1, r * 4 + 2, r * 4 + 3]);
    }
    for (c = 0; c < 4; c++) {
      units.push([c, c + 4, c + 8, c + 12]);
    }
    units.push([0, 1, 4, 5], [2, 3, 6, 7], [8, 9, 12, 13], [10, 11, 14, 15]);
    units.forEach(function (unit) {
      var seen = {};
      unit.forEach(function (i) {
        var v = values[i];
        if (!v) {
          return;
        }
        if (seen[v] !== undefined) {
          conflicts[i] = true;
          conflicts[seen[v]] = true;
        } else {
          seen[v] = i;
        }
      });
    });
    return conflicts;
  }

  function renderSudoku() {
    var area = $('sudoku-area');
    area.innerHTML = '';
    todayQuestions('sudoku').forEach(function (q, index) {
      var locked = !!state.locked[q.id];
      var wrap = el('div', 'sudoku-wrap');
      if (locked) {
        wrap.classList.add('solved');
      }
      wrap.appendChild(el('div', 'sudoku-title', '第 ' + (index + 1) + ' 盘'));
      var grid = el('div', 'sudoku-grid');
      var values = state.answers[q.id] || q.prompt.puzzle.slice();
      var conflicts = findSudokuConflicts(values);
      for (var i = 0; i < 16; i++) {
        var cell = el('div', 'sudoku-cell');
        var given = q.prompt.puzzle[i] !== 0;
        if (given) {
          cell.classList.add('given');
        }
        if (values[i]) {
          cell.textContent = values[i];
        }
        if (state.selectedSudoku && state.selectedSudoku.qid === q.id) {
          if (state.selectedSudoku.index === i) {
            cell.classList.add('selected');
          } else if (isPeer(state.selectedSudoku.index, i)) {
            cell.classList.add('peer');
          }
        }
        if (conflicts[i]) {
          cell.classList.add('conflict');
        }
        if (locked) {
          cell.classList.add('locked-cell');
        }
        (function (cellIndex, isGiven) {
          cell.addEventListener('click', function () {
            if (locked || isGiven) {
              return;
            }
            state.selectedSudoku = { qid: q.id, index: cellIndex };
            state.selectedMath = null;
            renderMath();
            renderSudoku();
            renderKeypad();
          });
        })(i, given);
        grid.appendChild(cell);
      }
      wrap.appendChild(grid);
      area.appendChild(wrap);
    });
  }

  function isAnswered(q) {
    if (state.locked[q.id]) {
      return true;
    }
    if (q.kind === 'math') {
      return !!state.answers[q.id];
    }
    var values = state.answers[q.id] || [];
    for (var i = 0; i < 16; i++) {
      if (q.prompt.puzzle[i] === 0 && !values[i]) {
        return false;
      }
    }
    return true;
  }

  function renderProgress() {
    if (!state.today) {
      return;
    }
    var math = todayQuestions('math');
    var sudokuQs = todayQuestions('sudoku');
    var mathSolved = math.filter(function (q) {
      return state.locked[q.id];
    }).length;
    var sudokuSolved = sudokuQs.filter(function (q) {
      return state.locked[q.id];
    }).length;
    $('math-progress').textContent = '✓ ' + mathSolved + '/' + math.length;
    $('sudoku-progress').textContent = '✓ ' + sudokuSolved + '/' + sudokuQs.length;
  }

  function renderSubmitState() {
    if (!state.today) {
      return;
    }
    var btn = $('submit-btn');
    var hint = $('submit-hint');
    if (state.today.checkin.passed) {
      btn.disabled = true;
      btn.textContent = '已打卡 ✓';
      hint.textContent = '今天完成啦，明天再来！';
      return;
    }
    btn.textContent = '提交检查';
    var remaining = state.today.questions.filter(function (q) {
      return !isAnswered(q);
    }).length;
    btn.disabled = remaining > 0;
    hint.textContent = remaining > 0 ? '还有 ' + remaining + ' 题没完成' : '全部完成，可以提交啦';
  }

  // ------------------------------------------------------------ 键盘输入

  function renderKeypad() {
    var pad = $('keypad');
    pad.innerHTML = '';
    var sudokuMode = !!state.selectedSudoku;
    var digits = [1, 2, 3, 4, 5, 6, 7, 8, 9, 0];
    digits.forEach(function (d) {
      var btn = el('button', 'key', d);
      btn.type = 'button';
      if (sudokuMode && (d === 0 || d > 4)) {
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
      if (d < 1 || d > 4) {
        return;
      }
      var sel = state.selectedSudoku;
      var q = findQuestion(sel.qid);
      if (!q || state.locked[sel.qid] || q.prompt.puzzle[sel.index] !== 0) {
        return;
      }
      state.answers[sel.qid][sel.index] = d;
      renderSudoku();
      renderSubmitState();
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
      renderMath();
      renderSubmitState();
    }
  }

  function pressDelete() {
    if (state.selectedSudoku) {
      var sel = state.selectedSudoku;
      var q = findQuestion(sel.qid);
      if (q && q.prompt.puzzle[sel.index] === 0) {
        state.answers[sel.qid][sel.index] = 0;
        renderSudoku();
        renderSubmitState();
      }
      return;
    }
    if (state.selectedMath) {
      var id = state.selectedMath;
      var current = state.answers[id] || '';
      state.answers[id] = current.slice(0, -1);
      renderMath();
      renderSubmitState();
    }
  }

  // ------------------------------------------------------------ 提交判分

  function submitAnswers() {
    if (!state.today || state.today.checkin.passed) {
      return;
    }
    var payload = {};
    var missing = 0;
    state.today.questions.forEach(function (q) {
      if (!isAnswered(q)) {
        missing += 1;
        return;
      }
      if (state.locked[q.id]) {
        return;
      }
      if (q.kind === 'math') {
        payload[q.id] = parseInt(state.answers[q.id], 10);
      } else {
        payload[q.id] = state.answers[q.id].slice();
      }
    });
    if (missing > 0) {
      toast('还有 ' + missing + ' 题没完成哦');
      return;
    }
    $('submit-btn').disabled = true;
    api('POST', '/submit', { answers: payload }).then(applyResults).catch(function (err) {
      toast(err.message || '提交失败，请再试一次');
      renderSubmitState();
    });
  }

  function applyResults(result) {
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
      } else {
        state.answers[r.id] = q.prompt.puzzle.slice();
      }
    });
    if (result.checkin) {
      state.today.checkin = result.checkin;
    }
    var nextMath = null;
    state.today.questions.forEach(function (q) {
      if (!nextMath && q.kind === 'math' && !state.locked[q.id]) {
        nextMath = q.id;
      }
    });
    state.selectedMath = nextMath;
    state.selectedSudoku = null;
    renderToday();
    renderKeypad();
    if (result.checkin && result.checkin.newly_passed) {
      showCelebration(result.checkin);
    } else if (wrong > 0) {
      toast('还有 ' + wrong + ' 题要重做');
    } else {
      toast('全部正确！');
    }
  }

  function showCelebration(checkin) {
    var stars = '';
    for (var i = 0; i < checkin.stars; i++) {
      stars += '★';
    }
    $('celebrate-stars').textContent = stars;
    $('celebrate-streak').textContent = '连续打卡 ' + checkin.streak + ' 天';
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
        math_level: parseInt($('math-level').value, 10),
        sudoku_level: parseInt($('sudoku-level').value, 10)
      }).then(function () {
        $('parent-msg2').textContent = '已保存。明天起生效（今天的题目不变）。';
      }).catch(function (err) {
        $('parent-msg2').textContent = err.message;
      });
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
      $('math-level').value = String(data.math_level);
      $('sudoku-level').value = String(data.sudoku_level);
    });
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
    $('submit-btn').addEventListener('click', submitAnswers);
    $('celebrate-close').addEventListener('click', function () {
      $('celebrate').classList.add('hidden');
    });
    renderKeypad();
    loadToday().catch(function (err) {
      toast('加载失败：' + err.message);
    });
  });
})();
