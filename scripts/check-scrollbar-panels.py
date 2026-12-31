#!/usr/bin/env python3
"""Browser regression for panel scrollbars (agent-browser + Python Pillow).

Runs in an isolated browser session, without opening or changing an Obsidian vault.
Covers Obsidian 1.14.x baseline and 1.16.2 layout/hierarchy/padding/flex rules.
Screenshots and reports are written to a temporary directory, not the repository.
"""
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from PIL import Image, ImageChops


ROOT = Path(__file__).resolve().parents[1]
FIXTURE_URI = (ROOT / 'scripts/fixtures/scrollbar-panels.html').as_uri()
SESSION = f'oboro-panel-regression-{os.getpid()}'
OUT = Path(tempfile.mkdtemp(prefix='oboro-panel-scrollbars-'))


def browser_env():
    return {**os.environ, 'AGENT_BROWSER_ARGS': '--no-sandbox'}


def browser(*args, timeout=60):
    return subprocess.check_output(
        ['agent-browser', '--session', SESSION, *map(str, args)],
        text=True,
        timeout=timeout,
        env=browser_env(),
    ).strip()


def open_fixture(uri=FIXTURE_URI):
    browser('open', uri)
    count_panels = evaluate("document.querySelectorAll('#panels > .panel').length")
    assert count_panels > 0, f'Fixture failed to load in isolated session {SESSION}: href={evaluate("location.href")!r}'
    return count_panels


def close_session():
    subprocess.run(
        ['agent-browser', '--session', SESSION, 'close'],
        capture_output=True,
        text=True,
        timeout=20,
        env=browser_env(),
    )


def evaluate(code):
    return json.loads(browser('eval', code))


def screenshot(name):
    path = OUT / f'{name}.png'
    browser('screenshot', path)
    return Image.open(path).convert('RGB')


def mask(image, threshold=2):
    r, g, b = image.split()
    return ImageChops.lighter(ImageChops.lighter(r, g), b).point(
        lambda n: 255 if n > threshold else 0,
    )


def count(image):
    return image.width * image.height - image.histogram()[0]


# Explicit scrollports only; no wildcard leaf-content/view-content behavior.
SETUP = r"""
(async () => {
 // Wait for a frame with the new scroll offset and one paint before sampling the timeline.
 window.afterScrollPaint = () => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
 document.body.className = 'styled-scrollbars theme-' + MODE +
   (PHONE ? ' is-mobile is-phone' : (TABLET ? ' is-mobile is-tablet' : '')) +
   (NATIVE_CHROME ? ' has-native-chrome' : '') +
   (KEYBOARD_ANIMATING ? ' keyboard-animating' : '');
 document.body.style.setProperty('--safe-area-inset-bottom', SAFE + 'px');
 document.body.style.setProperty('--keyboard-height', KEYBOARD + 'px');
 document.body.style.setProperty('--mobile-toolbar-height', TOOLBAR + 'px');
 document.body.style.setProperty('--autoscroll-padding', AUTOSCROLL + 'px');
 document.body.style.setProperty('--test-height', HEIGHT + 'px');
 if (CLEARANCE === null) document.body.style.removeProperty('--native-toolbar-clearance');
 else document.body.style.setProperty('--native-toolbar-clearance', CLEARANCE + 'px');
 document.getElementById('panels').style.gridTemplateColumns = 'repeat(' + COLS + ',260px)';
 if (!PHONE && !TABLET) {
  for (const panel of document.querySelectorAll('[data-mobile-only],[data-docking-only]')) {
   panel.hidden = true;
   for (const s of panel.querySelectorAll('[data-scroll]')) s.removeAttribute('data-scroll');
  }
 }
 if (PHONE || TABLET) {
  document.getElementById('files').closest('.panel').classList.add('workspace-drawer-active-tab-content');
 }
 if (PHONE) {
  for (const e of document.querySelectorAll('.modal.mod-settings')) e.classList.add('mod-sidebar-layout');
  for (const e of document.querySelectorAll('.vertical-tab-header')) {
   e.dataset.scroll = ''; e.id ||= 'phone-search-header';
  }
  // The children are auto-height on phones, and must not get size containment.
  for (const id of ['settings-list','settings-search']) document.getElementById(id).removeAttribute('data-scroll');
 }
 if (HORIZONTAL) for (const e of document.querySelectorAll('[data-scroll]')) {
  if (e.id === 'short' || e.matches('.vertical-tab-header')) continue;
  const wide = document.createElement('div');wide.className='wide';e.append(wide);
 }
 // Chromium caches native pseudo-element painting when a stylesheet is toggled.
 // Recreate only fixture scrollbars (never user views), preserving native offsets.
 window.repaintScrollbars = () => {
  for (const e of document.querySelectorAll('[data-scroll]')) {
   const css=e.style.cssText, top=e.scrollTop, left=e.scrollLeft;
   e.style.setProperty('overflow','hidden','important');void e.offsetHeight;
   e.style.cssText=css;e.scrollTop=top;e.scrollLeft=left;
  }
 };
 const probe = document.createElement('style');probe.id='probe';
 probe.textContent = '[data-scroll]::-webkit-scrollbar-thumb {outline:solid transparent;outline-width:round(nearest,calc(100cqh + var(--ob-scrollbar-block-inset)),1px)}';
 document.head.append(probe);
 const reference = document.createElement('style');reference.id='reference';
 reference.textContent = '[data-scroll]::-webkit-scrollbar-thumb:vertical,[data-scroll]::-webkit-scrollbar-thumb:vertical:hover,[data-scroll]::-webkit-scrollbar-thumb:vertical:active{background-image:none!important;background-color:transparent!important;}';
 document.head.append(reference);reference.disabled=true;
 const noContain = document.createElement('style');noContain.id='no-contain';
 noContain.textContent = '[data-scroll]{container-type:normal!important}';
 document.head.append(noContain);noContain.disabled=true;
 await afterScrollPaint();
 return document.querySelectorAll('#panels > .panel:not([hidden])').length;
})()
"""

GEOMETRY = r"""
[...document.querySelectorAll('[data-scroll]')].map(e=>{
 const r=e.getBoundingClientRect(), c=getComputedStyle(e), s=getComputedStyle(e,'::-webkit-scrollbar-thumb');
 const isNote = e.id.startsWith('docked-');
 const ancestorSizeContain = [];
 for (let p = e.parentElement; p && p !== document.body; p = p.parentElement) {
  const ct = getComputedStyle(p).containerType.split(/\s+/);
  if (isNote && p.matches('.markdown-reading-view, .cm-editor')) continue;
  if (ct.includes('size')) ancestorSizeContain.push((p.id || p.className || p.tagName) + ':' + ct.join(' '));
 }
 const descendantContain = [];
 for (const d of e.querySelectorAll('*')) {
  const ct = getComputedStyle(d).containerType.split(/\s+/);
  if (ct.includes('size') || ct.includes('scroll-state')) {
   descendantContain.push((d.id || d.className || d.tagName) + ':' + ct.join(' '));
  }
 }
 return {id:e.id,x:r.right-parseFloat(c.borderRightWidth)-18,y:r.top+parseFloat(c.borderTopWidth),
   borderBlock:parseFloat(c.borderTopWidth)+parseFloat(c.borderBottomWidth),
   borderInline:parseFloat(c.borderLeftWidth)+parseFloat(c.borderRightWidth),outerH:r.height,outerW:r.width,h:e.clientHeight,
   total:e.scrollHeight,top:e.scrollTop,w:e.clientWidth,scrollW:e.scrollWidth,
   container:c.containerType,paddingTop:parseFloat(c.paddingTop),paddingBottom:parseFloat(c.paddingBottom),
   padding:parseFloat(c.paddingTop)+parseFloat(c.paddingBottom),
   probe:parseFloat(s.outlineWidth),progress:parseFloat(c.getPropertyValue('--ob-scrollbar-progress'))||0,
   ancestorSizeContain,descendantContain};
})
"""


def render_setup(case):
    values = {'keyboard_animating': False, **case}
    setup = SETUP
    for name, value in sorted(values.items(), key=lambda item: -len(item[0])):
        setup = setup.replace(name.upper(), json.dumps(value))
    return setup


def exercise_drag_and_keyboard(panel_id, case):
    drag = evaluate(
        "(async()=>{const e=document.getElementById(ID);e.scrollTop=(e.scrollHeight-e.clientHeight)/2;"
        "await afterScrollPaint();const b=e.getBoundingClientRect(),"
        "h=Math.max(64,Math.floor(e.clientHeight*e.clientHeight/e.scrollHeight));"
        "return {x:Math.round(b.right-9),y:Math.round(b.top+(e.clientHeight-h)*e.scrollTop/(e.scrollHeight-e.clientHeight)+h/2),top:e.scrollTop}})()"
        .replace('ID', json.dumps(panel_id)),
    )
    browser('mouse', 'move', drag['x'], drag['y'])
    browser('mouse', 'down')
    try:
        browser('mouse', 'move', drag['x'], drag['y'] + 30)
    finally:
        browser('mouse', 'up')
    assert evaluate(f"document.getElementById({json.dumps(panel_id)}).scrollTop") > drag['top'], (case, panel_id, 'native drag failed')
    evaluate(f"(()=>{{const e=document.getElementById({json.dumps(panel_id)});e.tabIndex=0;e.focus();e.scrollTop=0;return true}})()")
    browser('press', 'PageDown')
    browser('wait', '--fn', f"document.getElementById({json.dumps(panel_id)}).scrollTop > 0")


def main():
    assert shutil.which('agent-browser'), 'Install agent-browser before running this check'
    total_panels = open_fixture()
    reports = []
    cases = [
        # Both palettes, fractional viewport heights, horizontal overflow, safe area, keyboard,
        # 1.16.2 phone settings, mobile/tablet .mod-community-page, and native-chrome docking.
        dict(mode='light', phone=False, tablet=False, native_chrome=False, width=1440, cols=4, height=370.375, horizontal=False, safe=0, keyboard=0, toolbar=0, autoscroll=0, clearance=None),
        dict(mode='dark', phone=False, tablet=False, native_chrome=False, width=1440, cols=4, height=493.7375, horizontal=True, safe=0, keyboard=0, toolbar=0, autoscroll=0, clearance=None),
        dict(mode='light', phone=False, tablet=True, native_chrome=False, width=834, cols=2, height=310.375, horizontal=True, safe=34, keyboard=0, toolbar=48, autoscroll=16, clearance=None),
        dict(mode='dark', phone=False, tablet=True, native_chrome=True, width=834, cols=2, height=370.375, horizontal=False, safe=34, keyboard=120, toolbar=48, autoscroll=16, clearance=None),
        dict(mode='light', phone=True, tablet=False, native_chrome=True, width=390, cols=1, height=390.375, horizontal=True, safe=34, keyboard=160, toolbar=48, autoscroll=16, clearance=None),
        dict(mode='dark', phone=True, tablet=False, native_chrome=True, width=390, cols=1, height=370.375, horizontal=False, safe=34, keyboard=0, toolbar=64, autoscroll=20, clearance=92),
        dict(mode='dark', phone=True, tablet=False, native_chrome=True, keyboard_animating=True, width=390, cols=1, height=390.375, horizontal=False, safe=34, keyboard=160, toolbar=48, autoscroll=16, clearance=None),
        dict(mode='light', phone=True, tablet=False, native_chrome=False, width=390, cols=1, height=390.375, horizontal=False, safe=34, keyboard=160, toolbar=64, autoscroll=20, clearance=None),
    ]
    for index, case in enumerate(cases):
        est_rows = math.ceil(total_panels / case['cols'])
        browser('set', 'viewport', case['width'], est_rows * (math.ceil(case['height']) + 16) + 120)
        open_fixture()
        evaluate(render_setup(case))
        actual = evaluate(GEOMETRY)
        evaluate("document.getElementById('no-contain').disabled=false")
        baseline = evaluate(GEOMETRY)
        evaluate("(async()=>{document.getElementById('no-contain').disabled=true;repaintScrollbars();await afterScrollPaint();return true})()")
        assert len(actual) == len(baseline)
        by_id = {a['id']: a for a in actual}
        for a, b in zip(actual, baseline):
            assert a['h'] > 0, (case, a, 'scroller collapsed to zero clientHeight')
            if a['id'] != 'short':
                assert a['total'] > a['h'], (case, a, 'scrollable fixture stopped overflowing')
            for key in ('outerH', 'outerW', 'h', 'total'):
                assert a[key] == b[key], (case, a['id'], key, a[key], b[key], 'containment changed native layout')
            # Both wrapper and self size containers include the horizontal gutter; subtract it once.
            is_note = a['id'].startswith('docked-')
            gutter = round(a['outerH']) - a['h'] - a['borderBlock']
            assert a['probe'] - gutter == a['h'], (case, a, 'viewport compensation mismatch')
            assert not a['ancestorSizeContain'], (case, a['id'], a['ancestorSizeContain'], 'duplicate parent size containment')
            assert not a['descendantContain'], (case, a['id'], a['descendantContain'], 'duplicate child containment')
            if not is_note:
                assert a['container'] == 'size scroll-state', (case, a, 'missing self size/scroll-state')
            else:
                assert a['container'] == 'scroll-state', (case, a, 'note scroller should only have scroll-state')
            assert a['outerW'] - a['w'] - a['borderInline'] == (0 if a['id'] == 'short' else 18), (case, a, 'native vertical width changed')

        # Verify 1.14.x / 1.13.4-1.15.1 / 1.16.2 real padding & flex preconditions (no fixture distortion).
        assert by_id['tags']['paddingTop'] == 4, (case, by_id['tags'])
        assert by_id['tags']['paddingBottom'] == max(case['safe'], 32), (case, by_id['tags'])
        assert by_id['tags-legacy']['paddingTop'] == 12, (case, by_id['tags-legacy'])
        assert by_id['tags-legacy']['paddingBottom'] == max(case['safe'], 32), (case, by_id['tags-legacy'])
        assert by_id['tags-legacy']['h'] > 100, (case, by_id['tags-legacy'], 'legacy tag-container collapsed under size containment')
        assert by_id['tags-1162']['paddingTop'] == 12, (case, by_id['tags-1162'])
        assert by_id['tags-1162']['paddingBottom'] == max(case['safe'], 32), (case, by_id['tags-1162'])
        if case['phone']:
            expected_phone_bottom = max(100, case['safe'], case['keyboard'] + case['toolbar'] + case['autoscroll'])
            assert by_id['phone-settings']['paddingTop'] == 0, (case, by_id['phone-settings'])
            assert by_id['settings']['paddingTop'] == 60, (case, by_id['settings'])
            assert by_id['settings']['paddingBottom'] == expected_phone_bottom, (case, by_id['settings'])
            assert by_id['setting-page']['paddingTop'] == 0, (case, by_id['setting-page'])
            assert by_id['setting-page']['paddingBottom'] == expected_phone_bottom, (case, by_id['setting-page'])
            assert by_id['legacy-setting-page']['paddingTop'] == 60, (case, by_id['legacy-setting-page'])
            assert by_id['legacy-setting-page']['paddingBottom'] == max(100, case['safe']), (case, by_id['legacy-setting-page'])
        if case['phone'] or case['tablet']:
            for market in ('plugin', 'theme'):
                assert by_id[f'mobile-market-{market}-list']['paddingTop'] == 0, (case, market)
                assert by_id[f'mobile-market-{market}-list']['paddingBottom'] == case['keyboard'], (case, market)
                assert by_id[f'mobile-market-{market}-details']['paddingTop'] == 0, (case, market)
            if case['native_chrome']:
                expected_docking_bottom = (76 if case['clearance'] is None else case['clearance']) + 12
                if case.get('keyboard_animating'):
                    expected_docking_bottom = max(expected_docking_bottom, case['keyboard'] + case['toolbar'] + case['autoscroll'])
                for did in ('docking-files', 'docking-tags', 'docking-search', 'docking-backlinks', 'docking-outgoing', 'docking-outline', 'docking-bookmarks'):
                    assert by_id[did]['paddingBottom'] == expected_docking_bottom, (case, did, by_id[did])
            else:
                assert by_id['docking-files']['paddingBottom'] == max(case['safe'], 24), (case, by_id['docking-files'])

        # Non-scroller wrappers must stay free of size containment and duplicate scrollbars.
        wrappers = evaluate(
            "['files-1162','tags-1162','search-1162','backlinks','outgoing'].map(id=>{"
            "const p=document.getElementById(id).parentElement,c=getComputedStyle(p);"
            "return {id:id+':parent',container:c.containerType,w:p.offsetWidth-p.clientWidth};})"
            ".concat([...document.querySelectorAll('#panels > .panel:not([hidden]) .workspace-drawer-active-tab-content')].map((p,i)=>({"
            "id:'drawer-content-'+i,container:getComputedStyle(p).containerType,w:p.offsetWidth-p.clientWidth})))",
        )
        for item in wrappers:
            assert item['container'] == 'normal', (case, item, 'wrapper got unexpected containment')
            assert item['w'] == 0, (case, item, 'wrapper got unexpected scrollbar')

        # Untouched / embedded / third-party plugin scrollports must remain native.
        untouched_ids = ['embedded-query', 'code-scroll', 'embedded-backlinks', 'plugin-view', 'plugin-readme-code', 'theme-readme-code']
        if case['phone'] or case['tablet']:
            untouched_ids.extend(['mobile-plugin-readme-code', 'mobile-theme-readme-code'])
        untouched = evaluate(
            "(async()=>{const ids=IDS;const out=[];for(const id of ids){const e=document.getElementById(id);"
            "e.scrollTop=40;await afterScrollPaint();const c=getComputedStyle(e);"
            "out.push({id,container:c.containerType,w:e.offsetWidth-e.clientWidth,p:parseFloat(c.getPropertyValue('--ob-scrollbar-progress'))||0});"
            "e.scrollTop=0;}const eb=document.querySelector('#embedded-backlinks .backlink-pane');"
            "const ebc=getComputedStyle(eb);out.push({id:'embedded-backlinks-pane',container:ebc.containerType,w:eb.offsetWidth-eb.clientWidth,p:parseFloat(ebc.getPropertyValue('--ob-scrollbar-progress'))||0});"
            "return out;})()".replace('IDS', json.dumps(untouched_ids)),
        )
        for e in untouched:
            assert e['container'] == 'normal', (case, e, 'untouched/embedded content was size-contained')
            assert e['w'] in (0, 12), (case, e, 'untouched/embedded scrollbar was restyled')
            assert e['p'] == 0, (case, e, 'untouched/embedded scrollbar got progress timeline')

        if case['phone']:
            phone_children = evaluate(
                "['settings-list','settings-search'].map(id=>{const e=document.getElementById(id);"
                "return {id,container:getComputedStyle(e).containerType,w:e.offsetWidth-e.clientWidth,h:e.clientHeight};})",
            )
            for item in phone_children:
                assert item['container'] == 'normal', (case, 'phone settings child collapsed', item)
                assert item['w'] == 0 and item['h'] > 1000, (case, 'phone settings child not auto-height', item)

        if case['phone'] or case['tablet']:
            market_check = evaluate(
                "['plugin','theme'].flatMap(m=>{"
                "const page=document.getElementById('mobile-market-'+m+'-list-page'),pc=getComputedStyle(page);"
                "const info=document.getElementById('mobile-market-'+m+'-info'),ic=getComputedStyle(info);"
                "return [{kind:'list-page',id:page.id,container:pc.containerType,overflowY:pc.overflowY,w:page.offsetWidth-page.clientWidth},"
                "{kind:'details-info',id:info.id,container:ic.containerType,overflowY:ic.overflowY,w:info.offsetWidth-info.clientWidth,h:info.clientHeight}];})",
            )
            for item in market_check:
                tokens = item['container'].split()
                assert 'size' not in tokens and 'scroll-state' not in tokens, (case, item, 'mobile market got illegal containment')
                assert item['w'] == 0, (case, item, 'mobile market non-scroller got scrollbar')
                if item['kind'] == 'list-page':
                    assert item['overflowY'] == 'hidden', (case, item, 'mobile market list outer must be overflow:hidden')
                else:
                    assert item['overflowY'] == 'visible' and item['h'] > 1000, (case, item, 'mobile market details info must auto-size')

        # Each panel has its own progress, even when all panels are visible simultaneously.
        reference_at_start = None
        for fraction in (0, .137, .5, .837, 1):
            geometry = evaluate(
                '''(async()=>{for(const e of document.querySelectorAll('[data-scroll]'))e.scrollTop=(e.scrollHeight-e.clientHeight)*F;await afterScrollPaint();return G})()'''
                .replace('*F', '*' + str(fraction)).replace('return G', 'return (' + GEOMETRY + ')'),
            )
            new = screenshot(f'{index}-{fraction}-active')
            evaluate("(async()=>{document.getElementById('reference').disabled=false;repaintScrollbars();await afterScrollPaint();return true})()")
            reference = screenshot(f'{index}-{fraction}-track')
            evaluate("(async()=>{document.getElementById('reference').disabled=true;repaintScrollbars();await afterScrollPaint();return true})()")
            if fraction == 0:
                reference_at_start = reference
            for g in geometry:
                rect = tuple(round(n) for n in (g['x'], g['y'], g['x'] + 18, g['y'] + g['h']))
                # Native track must stay stationary while content and thumb move.
                # Fractional bordered scrollports can differ by 1/255 during compositing.
                # Use the same paint tolerance as the highlight/motion checks, not exact RGB.
                track_changes = mask(ImageChops.difference(reference_at_start.crop(rect), reference.crop(rect)))
                assert track_changes.getbbox() is None, (case, fraction, g['id'], 'track moved')
                changes = mask(ImageChops.difference(new.crop(rect), reference.crop(rect)))
                if g['total'] <= g['h']:
                    assert changes.getbbox() is None, (case, g, 'short content got a fake thumb')
                    continue
                assert abs(g['progress'] - g['top'] / (g['total'] - g['h'])) < .00001, (case, g, 'shared progress leaked')
                thumb_height = max(64, math.floor(g['h'] * g['h'] / g['total']))
                thumb_top = math.floor(g['progress'] * (g['h'] - thumb_height))
                bounds = changes.getbbox()
                assert bounds is not None and count(changes) > 12, (case, fraction, g, 'missing visible art highlight')
                assert bounds[1] >= thumb_top - 1 and bounds[3] <= thumb_top + thumb_height + 1, (case, fraction, g, bounds, thumb_top, thumb_height, 'highlight outside native thumb')
                # No opaque strip: the selected area must still contain transparent gaps.
                area = changes.crop((0, thumb_top, 18, min(g['h'], thumb_top + thumb_height)))
                assert count(area) < area.width * area.height * .75, (case, fraction, g['id'], 'rectangular wash')
                reports.append(dict(case=index, fraction=fraction, id=g['id'], pixels=count(changes)))

        # Verify progress isolation by scrolling just one panel after resetting the others.
        iso_targets = [('files', .73), ('mobile-market-plugin-list' if (case['phone'] or case['tablet']) else 'files-1162', .61)]
        for target_id, target_frac in iso_targets:
            isolated = evaluate(
                "(async()=>{for(const e of document.querySelectorAll('[data-scroll]'))e.scrollTop=0;"
                "let f=document.getElementById(ID);f.scrollTop=(f.scrollHeight-f.clientHeight)*FRAC;"
                "await afterScrollPaint();"
                "return [...document.querySelectorAll('[data-scroll]')].map(e=>({id:e.id,p:parseFloat(getComputedStyle(e).getPropertyValue('--ob-scrollbar-progress'))||0}))})()"
                .replace('ID', json.dumps(target_id)).replace('FRAC', str(target_frac)),
            )
            hit = [e for e in isolated if e['id'] == target_id][0]
            assert target_frac - 0.01 < hit['p'] < target_frac + 0.01, (case, target_id, hit)
            assert all(e['p'] == 0 for e in isolated if e['id'] != target_id), ('panels inherited each other progress', target_id, isolated)

        # Exercise the real native thumb drag and keyboard PageDown on 1.14.x + 1.16.2 scrollers.
        exercise_drag_and_keyboard('files', case)
        exercise_drag_and_keyboard('files-1162', case)
        if case['phone'] or case['tablet']:
            exercise_drag_and_keyboard('mobile-market-plugin-list', case)
            exercise_drag_and_keyboard('docking-files', case)
        print(
            f"case {index}: {case['mode']}, {case['width']}px, phone={case['phone']}, "
            f"tablet={case['tablet']}, native_chrome={case['native_chrome']}; "
            f"native layout/phase/progress/drag/keyboard passed",
            flush=True,
        )
    (OUT / 'report.json').write_text(json.dumps(reports, indent=2))
    print(f'{len(reports)} highlighted thumbs verified; screenshots/report: {OUT}')


if __name__ == '__main__':
    try:
        main()
    finally:
        close_session()
