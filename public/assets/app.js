(function () {
  'use strict';

  // 分类筛选：按 data-story-cat 过滤故事卡片
  var chips = Array.prototype.slice.call(document.querySelectorAll('[data-filter]'));
  var cards = Array.prototype.slice.call(document.querySelectorAll('[data-story-cat]'));
  var countEl = document.getElementById('filter-count');

  if (chips.length && cards.length) {
    chips.forEach(function (chip) {
      chip.addEventListener('click', function () {
        var filter = chip.getAttribute('data-filter') || '全部';
        chips.forEach(function (item) {
          var active = item === chip;
          item.classList.toggle('is-active', active);
          item.setAttribute('aria-pressed', active ? 'true' : 'false');
        });
        var visible = 0;
        cards.forEach(function (card) {
          var cats = (card.getAttribute('data-story-cat') || '').split(',');
          var show = filter === '全部' || cats.indexOf(filter) !== -1;
          card.hidden = !show;
          if (show) visible += 1;
        });
        if (countEl) countEl.textContent = '显示 ' + visible + ' 条';
      });
    });
  }

  // 复制本期链接
  var copyButtons = Array.prototype.slice.call(document.querySelectorAll('[data-copy-link]'));
  copyButtons.forEach(function (button) {
    var original = button.textContent;
    button.addEventListener('click', function () {
      var done = function () {
        button.textContent = '链接已复制';
        window.setTimeout(function () {
          button.textContent = original;
        }, 1800);
      };
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(window.location.href).then(done).catch(function () {
          fallbackCopy(done);
        });
      } else {
        fallbackCopy(done);
      }
    });
  });

  function fallbackCopy(callback) {
    var input = document.createElement('textarea');
    input.value = window.location.href;
    input.setAttribute('readonly', '');
    input.style.position = 'fixed';
    input.style.opacity = '0';
    document.body.appendChild(input);
    input.select();
    try {
      document.execCommand('copy');
      callback();
    } catch (error) {
      window.prompt('复制本期链接', window.location.href);
    }
    document.body.removeChild(input);
  }
})();
