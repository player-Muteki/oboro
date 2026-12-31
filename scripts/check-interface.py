#!/usr/bin/env python3
"""Obsidian 1.16.2 interface/variable/editor/control browser regression checks.

Runs scripts/fixtures/interface.html in isolated per-PID agent-browser batches.
Never connects to user Chrome or Obsidian; dynamically reads theme.css values.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / 'scripts/fixtures/interface.html'
TIMEOUT = 30

JS_SUITE = r"""
((kind) => {
  const failures = [];
  let checks = 0;
  const check = (cond, msg) => { checks += 1; if (!cond) failures.push(msg); };
  const $ = id => document.getElementById(id);
  const px = (id, prop) => parseFloat(getComputedStyle($(id))[prop]) || 0;

  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = 1;
  const ctx = canvas.getContext('2d', { willReadFrequently: true });
  const probe = document.createElement('span');
  probe.style.cssText = 'display:none;forced-color-adjust:none';
  document.body.appendChild(probe);

  const parseColor = css => {
    if (!css || css === 'transparent' || css === 'none') return [0, 0, 0, 0];
    probe.style.color = '';
    probe.style.color = css;
    ctx.clearRect(0, 0, 1, 1);
    ctx.fillStyle = getComputedStyle(probe).color || css;
    ctx.fillRect(0, 0, 1, 1);
    const d = ctx.getImageData(0, 0, 1, 1).data;
    return [d[0], d[1], d[2], d[3] / 255];
  };
  const blend = (fg, bg) => {
    const a = fg[3], oa = a + bg[3] * (1 - a);
    return oa <= 0 ? [0, 0, 0, 0] : [0, 1, 2].map(i => (fg[i] * a + bg[i] * bg[3] * (1 - a)) / oa).concat(oa);
  };
  const lum = c => [0.2126, 0.7152, 0.0722].reduce((s, w, i) => {
    const v = c[i] / 255;
    return s + w * (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
  }, 0);
  const contrast = (a, b) => (Math.max(lum(a), lum(b)) + 0.05) / (Math.min(lum(a), lum(b)) + 0.05);
  const hostRgb = (mode, hc) => {
    if (!hc) return mode === 'dark' ? [28, 28, 28] : [255, 255, 255];
    const s = document.createElement('span');
    s.style.cssText = 'display:none;background-color:Canvas';
    document.body.appendChild(s);
    const c = parseColor(getComputedStyle(s).backgroundColor).slice(0, 3);
    s.remove();
    return c;
  };
  const effBg = (el, base) => {
    const layers = [];
    for (let cur = el; cur && cur.nodeType === 1; cur = cur.parentElement) {
      const c = parseColor(getComputedStyle(cur).backgroundColor);
      if (c[3] > 0) layers.push(c);
    }
    return layers.reverse().reduce((acc, c) => blend(c, acc), [...base, 1]);
  };
  const textContrast = (el, base) => {
    const bg = effBg(el, base);
    return contrast(blend(parseColor(getComputedStyle(el).color), bg), bg);
  };
  const resolveVar = (el, name) => {
    const raw = getComputedStyle(el).getPropertyValue(name).trim();
    if (!raw) return { raw: '', rgba: null };
    const s = document.createElement('span');
    s.style.cssText = `display:none;color:var(${name})`;
    el.appendChild(s);
    const rgba = parseColor(getComputedStyle(s).color);
    s.remove();
    return { raw, rgba };
  };
  const rgbaClose = (a, b) => a && b && [0, 1, 2].every(i => Math.abs(a[i] - b[i]) <= 2) && Math.abs(a[3] - b[3]) <= 0.03;
  const hidden = el => getComputedStyle(el).display === 'none' || getComputedStyle(el).visibility === 'hidden';
  const firstEdge = (el, rtl) => {
    const w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    for (let n; (n = w.nextNode()); ) {
      if (n.textContent && n.textContent.trim()) {
        const r = document.createRange();
        r.selectNodeContents(n);
        const rects = r.getClientRects();
        if (rects.length) return rtl ? rects[0].right : rects[0].left;
      }
    }
    const r = el.getBoundingClientRect();
    return rtl ? r.right : r.left;
  };
  const setBody = (cls, vars = {}) => {
    document.body.className = cls;
    for (const k of ['top', 'right', 'bottom', 'left']) document.body.style.removeProperty(`--safe-area-inset-${k}`);
    for (const [k, v] of Object.entries(vars)) document.body.style.setProperty(k, v);
    void document.body.offsetHeight;
  };

  const checkPopups = (ctxName, mode, { solid = false, hc = false } = {}) => {
    const base = hostRgb(mode, hc);
    const opp = mode === 'dark' ? [255, 255, 255, 1] : [0, 0, 0, 1];
    for (const [name, pid, primaryId, selectedId] of [
      ['date', 'date-popup', 'date-title', 'date-selected'],
      ['time', 'time-popup', 'time-item', 'time-selected'],
    ]) {
      const popup = $(pid), ps = getComputedStyle(popup), bg = parseColor(ps.backgroundColor);
      const bf = ps.backdropFilter || ps.webkitBackdropFilter || 'none';
      const pHost = effBg(popup, base), pOpp = blend(bg, opp);
      const ratio = (id, surf) => {
        const cs = getComputedStyle($(id)), eb = parseColor(cs.backgroundColor);
        const s = eb[3] > 0 ? blend(eb, surf) : surf;
        return contrast(blend(parseColor(cs.color), s), s);
      };
      if (hc) {
        check(ratio(primaryId, pHost) >= 4.5, `popup/${ctxName}/${mode}/${name}: unreadable in forced-colors`);
        check(px(pid, 'borderTopWidth') > 0 || px(pid, 'outlineWidth') > 0, `popup/${ctxName}/${mode}/${name}: missing forced-colors border`);
      } else if (solid) {
        check(bg[3] >= 0.99 && bf === 'none', `popup/${ctxName}/${mode}/${name}: expected solid without blur (alpha=${bg[3].toFixed(2)}, bf=${bf})`);
        check(ratio(primaryId, pHost) >= 4.5 && ratio(selectedId, pHost) >= 4.5, `popup/${ctxName}/${mode}/${name}: unreadable`);
      } else {
        check(bg[3] >= 0.99 || (bg[3] >= 0.75 && bf !== 'none'), `popup/${ctxName}/${mode}/${name}: needs opaque or >=0.75+blur (alpha=${bg[3].toFixed(2)}, bf=${bf})`);
        check(ratio(primaryId, pHost) >= 4.5 && ratio(primaryId, pOpp) >= 4.0, `popup/${ctxName}/${mode}/${name}: primary contrast opp=${ratio(primaryId, pOpp).toFixed(2)}`);
        check(ratio(selectedId, pHost) >= 4.5, `popup/${ctxName}/${mode}/${name}: selected contrast < 4.5`);
        if (name === 'date') {
          check(ratio('date-day', pHost) >= 4.5 && ratio('date-day', pOpp) >= 4.0, `popup/${ctxName}/${mode}/date: day unreadable`);
          check(ratio('date-weekday', pHost) >= 3.0 && ratio('date-today', pHost) >= 3.0, `popup/${ctxName}/${mode}/date: weekday/today < 3.0`);
        }
      }
    }
  };

  if (kind === 'reduced-transparency') {
    check(matchMedia('(prefers-reduced-transparency: reduce)').matches, 'prefers-reduced-transparency inactive');
    for (const mode of ['light', 'dark']) { setBody(`theme-${mode}`); checkPopups('reduced-transparency', mode, { solid: true }); }
    return { checks, failures };
  }
  if (kind === 'forced-colors') {
    check(matchMedia('(forced-colors: active)').matches, 'forced-colors inactive');
    for (const mode of ['light', 'dark']) {
      setBody(`theme-${mode}`);
      checkPopups('forced-colors', mode, { hc: true });
      for (const id of ['toggle-off', 'toggle-on']) check(px(id, 'outlineWidth') > 0, `toggle/forced-colors/${mode}/${id}: missing outline`);
    }
    return { checks, failures };
  }

  const palettePairs = [
    ['default', 'note'], ['info', 'info'], ['summary', 'summary'], ['tip', 'tip'],
    ['success', 'success'], ['question', 'question'], ['warning', 'warning'],
    ['fail', 'fail'], ['error', 'error'], ['example', 'example'], ['quote', 'quote'],
  ];
  const safeVars = {
    '--safe-area-inset-top': '47px', '--safe-area-inset-right': '12px',
    '--safe-area-inset-bottom': '34px', '--safe-area-inset-left': '12px',
  };
  const hasAnchor = CSS.supports('anchor-name', '--notice-front');

  for (const mode of ['light', 'dark']) {
    const base = hostRgb(mode, false);
    setBody(`theme-${mode}`);
    checkPopups('normal', mode);

    const tr = {};
    for (const st of ['off', 'on']) {
      const el = $(`toggle-${st}`), track = effBg(el, base), after = getComputedStyle(el, '::after');
      const ratio = contrast(blend(parseColor(after.backgroundColor), track), track);
      tr[st] = after.translate;
      check(ratio >= 3.0, `toggle/${mode}/${st}: thumb/track contrast ${ratio.toFixed(2)}:1 < 3:1`);
      check((parseFloat(after.width) || 0) > 0 && (parseFloat(after.width) || 0) < el.getBoundingClientRect().width, `toggle/${mode}/${st}: geometry`);
    }
    check(tr.off !== tr.on, `toggle/${mode}: thumb did not translate`);

    const sp = $('stepper'), sr = sp.getBoundingClientRect(), val = $('stepper-value');
    check(textContrast(val, base) >= 4.5 && val.scrollWidth <= val.clientWidth + 1, `stepper/${mode}: value unreadable or clipped`);
    check(sr.height >= 24 && parseColor(getComputedStyle($('stepper-inc'), '::before').backgroundColor)[3] > 0, `stepper/${mode}: height/divider`);
    const btns = ['stepper-dec', 'stepper-inc'].map($);
    for (const b of btns) {
      const br = b.getBoundingClientRect(), ir = b.querySelector('svg').getBoundingClientRect();
      check(textContrast(b, base) >= 4.5, `stepper/${mode}/${b.id}: contrast < 4.5`);
      check(b.scrollWidth <= b.clientWidth + 1 && b.scrollHeight <= b.clientHeight + 1
        && ir.width > 0 && ir.left >= br.left - 1 && ir.right <= br.right + 1 && ir.top >= br.top - 1 && ir.bottom <= br.bottom + 1
        && br.left >= sr.left - 1 && br.right <= sr.right + 1, `stepper/${mode}/${b.id}: clipped`);
    }
    check(getComputedStyle(btns[0]).borderTopRightRadius === '0px' && getComputedStyle(btns[1]).borderTopLeftRadius === '0px', `stepper/${mode}: inner seam not flush`);

    for (const box of document.querySelectorAll('#callout-align .callout')) {
      const id = box.id, rtl = box.dir === 'rtl';
      check(hidden(box.querySelector('.callout-icon')) === (id === 'callout-no-icon'), `callout-icon/${mode}/${id}: visibility`);
      const delta = Math.abs(firstEdge(box.querySelector('.callout-title-inner'), rtl) - firstEdge(box.querySelector('.callout-content p'), rtl));
      check(delta <= 1.0, `callout-align/${mode}/${id}: delta=${delta.toFixed(1)}px`);
    }
    for (const [varKey, dataType] of palettePairs) {
      const bCol = resolveVar(document.body, `--callout-${varKey}`);
      const nCol = resolveVar(document.querySelector(`#callout-palette .callout[data-callout="${dataType}"]`), '--callout-color');
      check(rgbaClose(bCol.rgba, nCol.rgba), `callout-palette/${mode}/--callout-${varKey}: body ${bCol.raw} != note ${nCol.raw}`);
    }

    const rFoot = $('reading-footnotes'), lFoot = $('lp-footnote');
    check(getComputedStyle(rFoot).color === getComputedStyle(lFoot).color, `footnote/${mode}: reading != LP color`);
    check(textContrast(rFoot, base) >= 4.5 && textContrast(lFoot, base) >= 4.5, `footnote/${mode}: body contrast < 4.5`);
    const ref = $('reading-footnote-link'), label = $('lp-footref');
    check(textContrast(ref, base) >= 4.5 && textContrast(label, base) >= 4.5, `footnote/${mode}: ref contrast < 4.5`);
    for (const prop of ['color', 'backgroundColor', 'borderRadius']) {
      check(getComputedStyle(ref)[prop] === getComputedStyle(label)[prop], `footnote/${mode}: LP label differs in ${prop}`);
    }

    const rInlineR = getComputedStyle($('reading-inline-code')).borderTopLeftRadius;
    const lInlineR = getComputedStyle($('lp-inline-code')).borderTopLeftRadius;
    check(rInlineR === lInlineR && rInlineR === '4px', `inline-code/${mode}: reading=${rInlineR}, LP=${lInlineR}, expected 4px`);
    check(getComputedStyle($('legacy-inline-code')).borderTopLeftRadius === rInlineR, `inline-code/${mode}: legacy LP radius`);
    check(getComputedStyle($('reading-codeblock-code')).borderTopLeftRadius === '0px', `inline-code/${mode}: pre>code radius not 0px`);

    const bc = $('lp-bold-code'), bcs = getComputedStyle(bc), bcBg = effBg(bc, base), fill = parseColor(bcs.webkitTextFillColor);
    check(fill[3] > 0.5 && contrast(blend(fill, bcBg), bcBg) >= 4.5, `lp-bold-code/${mode}: fill invisible/low contrast (${bcs.webkitTextFillColor})`);
    check(bcs.backgroundImage === 'none', `lp-bold-code/${mode}: unexpected gradient (${bcs.backgroundImage})`);
    check(bcs.borderTopLeftRadius === lInlineR && bcs.borderTopLeftRadius !== '0px', `lp-bold-code/${mode}: radius (${bcs.borderTopLeftRadius}) != LP (${lInlineR})`);

    const cbClear = id => {
      const b = getComputedStyle($(id), '::before'), band = b.content !== 'none' && b.content !== '' && b.display !== 'none';
      return { pt: px(id, 'paddingTop'), need: band ? (parseFloat(b.top) || 0) + (parseFloat(b.height) || 0) + 4 : 12 };
    };
    const rCb = cbClear('reading-codeblock-lang'), lCb = cbClear('lp-codeblock-begin');
    check(rCb.pt >= rCb.need && lCb.pt >= lCb.need && rCb.pt === 40 && lCb.pt === 40,
      `codeblock/${mode}: padding reading=${rCb.pt}/${rCb.need} lp=${lCb.pt}/${lCb.need}`);
    check(px('reading-codeblock-plain', 'paddingTop') >= 12, `codeblock/${mode}: plain pre padding collapsed`);

    setBody(`theme-${mode} ob-solid`);
    checkPopups('ob-solid', mode, { solid: true });

    const scenarios = [
      ['web-phone', `theme-${mode} is-mobile is-phone`, ['mobile-leaf-content', 'mobile-navbar', 'mobile-toolbar', 'mobile-menu', 'sheet-modal', 'notice-d0'],
        [], ['mobile-navbar', 'mobile-toolbar', 'mobile-menu', 'sheet-modal', 'notice-d0'],
        () => !hidden($('mobile-navbar')) && !hidden($('mobile-toolbar')) && px('mobile-root', 'paddingLeft') >= 12
          && px('mobile-root', 'paddingRight') >= 12 && px('notice-container', 'top') >= 47 && px('mobile-drawer-inner', 'paddingTop') >= 47, true],
      ['web-tablet', `theme-${mode} is-mobile is-tablet`, ['mobile-leaf-content', 'mobile-toolbar', 'sheet-modal'], [], ['mobile-toolbar', 'sheet-modal'],
        () => px('mobile-root', 'paddingTop') >= 47 && px('mobile-root', 'paddingLeft') >= 12 && px('mobile-root', 'paddingRight') >= 12, false],
      ['native-chrome-phone', `theme-${mode} is-mobile is-phone has-native-chrome`, ['mobile-leaf-content'],
        ['mobile-navbar', 'mobile-toolbar', 'phone-left-toggle', 'mobile-view-actions', 'mobile-drawer-header', 'mobile-drawer-tab-bar'], [],
        () => px('notice-container', 'top') >= 47 && px('mobile-drawer-inner', 'paddingTop') >= 47, true],
      ['native-chrome-tablet', `theme-${mode} is-mobile is-tablet has-native-chrome`, ['mobile-leaf-content'],
        ['mobile-toolbar', 'tablet-sidebar-toggle', 'tablet-new-tab', 'tablet-tab-list', 'tablet-nav-buttons', 'mobile-view-actions'], [], null, false],
      ['native-sheet', `theme-${mode} is-mobile is-phone is-native-sheet`, ['sheet-modal', 'sheet-settings-content'],
        ['sheet-back-btn', 'sheet-header-btn', 'sheet-nav-action', 'combobox-grabber', 'combobox-close', 'combobox-search'], [],
        () => getComputedStyle($('sheet-modal')).borderTopLeftRadius === '0px' && getComputedStyle($('sheet-modal')).boxShadow === 'none'
          && getComputedStyle(document.body).getPropertyValue('--safe-area-inset-top').trim() === '0px', false],
      ['native-sheet-android', `theme-${mode} is-mobile is-phone is-android is-native-sheet`, ['sheet-modal'], [], [], () => px('sheet-modal-header', 'paddingTop') >= 47, false],
      ['sidebar-web-view-ios', `theme-${mode} is-mobile is-phone has-native-chrome is-sidebar-web-view`, ['mobile-drawer-inner', 'drawer-leaf-content'],
        ['mobile-drawer-header', 'mobile-drawer-tab-bar'], [], () => px('mobile-drawer-inner', 'paddingTop') >= 47, false],
      ['sidebar-web-view-android', `theme-${mode} is-mobile is-phone is-android has-native-chrome is-sidebar-web-view`, ['mobile-drawer-inner', 'drawer-leaf-content'],
        ['mobile-drawer-header', 'mobile-drawer-tab-bar'], [], () => px('mobile-drawer-inner', 'paddingTop') >= 47, false],
    ];
    for (const [name, cls, readIds, hideIds, glassIds, safeFn, withNotices] of scenarios) {
      setBody(cls, safeVars);
      if (document.body.matches('.has-native-chrome, .is-native-sheet, .is-sidebar-web-view')) {
        const primary = resolveVar(document.body, '--background-primary').rgba;
        const text = resolveVar(document.body, '--text-normal').rgba;
        check(primary?.[3] === 1 && text && contrast(primary, text) >= 4.5, `${name}/${mode}: native body palette`);
      }
      for (const id of readIds) check(textContrast($(id), base) >= 4.5, `${name}/${mode}/${id}: contrast < 4.5`);
      for (const id of hideIds) check(hidden($(id)), `${name}/${mode}/${id}: native-hidden control forced visible`);
      for (const id of glassIds) {
        const cs = getComputedStyle($(id)), bf = cs.backdropFilter || cs.webkitBackdropFilter || 'none';
        check(bf.includes('blur(') && parseColor(cs.backgroundColor)[3] < 0.99, `${name}/${mode}/${id}: web glass lost`);
      }
      if (safeFn) check(safeFn(), `${name}/${mode}: safe area or geometry broken`);
      if (withNotices) {
        check(hidden($('notice-native')) && getComputedStyle($('notice-native')).pointerEvents === 'none', `notices/${name}/${mode}: mod-native visible`);
        check(!hidden($('notice-d0')) && textContrast($('notice-d0'), base) >= 4.5, `notices/${name}/${mode}: front notice broken`);
        check(hasAnchor ? (hidden($('notice-d1-child')) && hidden($('notice-d2-child'))) : (hidden($('notice-d1')) && hidden($('notice-d2'))),
          `notices/${name}/${mode}: stacked depth 1/2 forced visible`);
        check(hidden($('notice-d3')) && getComputedStyle($('notice-d3')).pointerEvents === 'none', `notices/${name}/${mode}: depth 3 visible`);
      }
    }
  }
  return { checks, failures };
})(__KIND__)
"""


def run_pass(tag, flags, kind):
    session = f'oboro-interface-{os.getpid()}-{tag}'
    env = {**os.environ, 'AGENT_BROWSER_ARGS': flags}
    commands = [
        ['set', 'viewport', '1280', '900'],
        ['open', FIXTURE.as_uri()],
        ['eval', JS_SUITE.replace('__KIND__', json.dumps(kind))],
    ]
    try:
        raw = subprocess.check_output(
            ['agent-browser', '--session', session, 'batch', '--bail', '--json'],
            input=json.dumps(commands), text=True, timeout=TIMEOUT, env=env,
        )
        res = json.loads(raw)
        for item in res:
            if not item.get('success'):
                raise RuntimeError(f'{session}: command failed: {item}')
        return res[2]['result']['result']
    finally:
        subprocess.run(['agent-browser', '--session', session, 'close'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10, env=env)


def main():
    assert shutil.which('agent-browser'), 'Install agent-browser before running this check'
    assert FIXTURE.is_file(), f'Missing fixture: {FIXTURE}'
    passes = [
        ('normal', '--no-sandbox', 'normal'),
        ('rt', '--no-sandbox,--blink-settings=prefersReducedTransparency=true', 'reduced-transparency'),
        ('hc', '--no-sandbox,--force-high-contrast', 'forced-colors'),
    ]
    total, failures = 0, []
    for tag, flags, kind in passes:
        out = run_pass(tag, flags, kind)
        total += out['checks']
        failures.extend(out['failures'])
    print(f'{total} checks completed ({len(failures)} failures)')
    if failures:
        raise SystemExit('\n'.join(f'FAIL: {f}' for f in failures))
    print('Interface regression passed')


if __name__ == '__main__':
    main()
