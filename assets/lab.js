/* DeepSeek-V2 KV-cache calculator (client-side, no dependencies). */
(function () {
  'use strict';
  if (document.body.dataset.page !== 'lab') return;

  const $ = function (id) { return document.getElementById(id); };
  const inputIds = ['labLayers', 'labHeads', 'labHeadDim', 'labGroups', 'labDC', 'labDRope', 'labSeq', 'labBatch', 'labBytes', 'labScheme'];
  if (!inputIds.every(function (id) { return $(id); })) return;

  function num(id, fallback) {
    const n = Number($(id).value);
    return Number.isFinite(n) && n > 0 ? Math.floor(n) : fallback;
  }

  function perLayerPerToken(scheme, c) {
    if (scheme === 'mha') return 2 * c.heads * c.headDim;
    if (scheme === 'gqa') return 2 * c.groups * c.headDim;
    if (scheme === 'mqa') return 2 * c.headDim;
    return c.dc + c.drope; // mla
  }

  function fmtElements(n) {
    return n.toLocaleString('en-US');
  }

  function sizeText(bytes) {
    if (bytes >= 1e9) return (bytes / 1e9).toFixed(2) + ' GB';
    if (bytes >= 1e6) return (bytes / 1e6).toFixed(1) + ' MB';
    if (bytes >= 1e3) return (bytes / 1e3).toFixed(1) + ' KB';
    return bytes.toFixed(0) + ' B';
  }

  function update() {
    const c = {
      layers: num('labLayers', 60),
      heads: num('labHeads', 128),
      headDim: num('labHeadDim', 128),
      groups: num('labGroups', 8),
      dc: num('labDC', 512),
      drope: Number($('labDRope').value) >= 0 ? Number($('labDRope').value) : 64,
      seq: num('labSeq', 131072),
      batch: num('labBatch', 1),
      bytes: num('labBytes', 2)
    };
    const scheme = $('labScheme').value;
    const schemes = ['mha', 'gqa', 'mqa', 'mla'];
    const names = { mha: 'MHA', gqa: 'GQA', mqa: 'MQA', mla: 'MLA' };
    const results = {};
    let maxTotal = 0;
    schemes.forEach(function (s) {
      const perLayer = perLayerPerToken(s, c);
      const perToken = perLayer * c.layers;
      const total = perToken * c.seq * c.batch;
      results[s] = { perLayer: perLayer, perToken: perToken, total: total };
      if (total > maxTotal) maxTotal = total;
    });
    const chosen = results[scheme];
    const chosenBytes = chosen.total * c.bytes;
    $('labSchemeName').textContent = names[scheme];
    $('labGB').textContent = sizeText(chosenBytes).replace(/ (GB|MB|KB|B)$/, '');
    const unitSpan = $('labGB').nextElementSibling;
    if (unitSpan) unitSpan.textContent = ' ' + sizeText(chosenBytes).split(' ').pop();
    $('labElements').textContent = fmtElements(chosen.perToken) + ' 个元素 / token · × ' + fmtElements(c.seq) + ' tokens · batch ' + c.batch;
    $('labBar').style.width = Math.max(2, Math.min(100, maxTotal ? chosen.total / maxTotal * 100 : 0)) + '%';

    $('labTableBody').innerHTML = schemes.map(function (s) {
      const r = results[s];
      const bytes = r.total * c.bytes;
      const rel = maxTotal ? (r.total / maxTotal * 100).toFixed(1) + '%' : '—';
      const style = s === scheme ? ' style="font-weight:700;color:var(--accent-strong)"' : '';
      return '<tr' + style + '><td>' + names[s] + '</td><td>' + fmtElements(r.perLayer) +
        '</td><td>' + sizeText(bytes) + '</td><td>' + rel + '</td></tr>';
    }).join('');
  }

  inputIds.forEach(function (id) {
    $(id).addEventListener(id === 'labScheme' || id === 'labBytes' ? 'change' : 'input', update);
  });
  update();
})();
