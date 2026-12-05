// Minimal Markdown -> HTML. The briefing is model-written, so it is escaped
// first and only a small, known set of constructs is re-enabled.
function md(src) {
  if (!src) return '';
  const esc = s => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  const inline = s => s
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/`(.+?)`/g, '<code>$1</code>')
    .replace(/(?<![*\w])\*([^*\n]+)\*(?!\*)/g, '<em>$1</em>')
    .replace(/(?<![_\w])_([^_\n]+)_(?!\w)/g, '<em>$1</em>');
  const lines = esc(src).split('\n');
  let out = '', list = null;
  const closeList = () => { if (list) { out += `</${list}>`; list = null; } };
  for (const line of lines) {
    const heading = line.match(/^(#{1,4})\s+(.*)$/);
    const bullet = line.match(/^\s*[-*]\s+(.*)$/);
    const numbered = line.match(/^\s*\d+[.)]\s+(.*)$/);
    if (bullet || numbered) {
      const want = bullet ? 'ul' : 'ol';
      if (list !== want) { closeList(); out += `<${want}>`; list = want; }
      out += '<li>' + inline((bullet || numbered)[1]) + '</li>';
      continue;
    }
    closeList();
    if (heading) out += `<h3>${inline(heading[2])}</h3>`;
    else if (line.trim()) out += '<p>' + inline(line) + '</p>';
  }
  closeList();
  return out;
}

const $ = id => document.getElementById(id);
const text = (el, value) => { el.textContent = value; };
let lastUpdated = -1, asking = false;

function renderAlerts(alerts) {
  const box = $('alerts');
  if (!alerts || !alerts.length) {
    box.innerHTML = '<span class="empty">Nothing needs your attention.</span>';
    $('alertcount').textContent = '';
    return;
  }
  const high = alerts.filter(a => a.level === 'high').length;
  $('alertcount').textContent = high ? `${high} needing action` : `${alerts.length}`;
  box.innerHTML = alerts.map(a => {
    const why = a.why ? `<div class="why">${escapeText(a.why)}</div>` : '';
    return `<div class="alert ${a.level}"><div class="bar"></div><div class="body">` +
           `<div class="what">${escapeText(a.what)}</div>${why}</div></div>`;
  }).join('');
}

function escapeText(s) {
  return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
}

function renderResources(resources, deltas) {
  $('res').innerHTML = Object.entries(resources || {}).map(([name, value]) => {
    const change = (deltas || {})[name];
    const dir = change ? (change.delta > 0 ? 'up' : 'down') : '';
    const sign = change ? (change.delta > 0 ? '+' : '') + change.delta : '';
    return `<div class="${dir}"><span>${escapeText(name)}</span>` +
           `<b>${escapeText(value)}</b>` +
           (sign ? `<span class="delta">${sign}</span>` : '') + '</div>';
  }).join('');
}

function renderCouncil(councilors) {
  $('council').innerHTML = (councilors || []).map(c => {
    const mission = c.active_mission
      ? escapeText(c.active_mission.mission +
          (c.active_mission.target ? ' → ' + c.active_mission.target : ''))
      : '';
    const where = [c.location, c.nation].filter(Boolean).join(', ');
    return `<div class="c ${c.active_mission ? '' : 'idle'}">` +
      `<div class="top"><span class="name">${escapeText(c.name)}</span>` +
      `<span class="role">${escapeText(c.type || '')}</span></div>` +
      `<div class="line">${mission ? mission + ' · ' : ''}${escapeText(where)}</div></div>`;
  }).join('');
}

async function poll() {
  let s;
  try { s = await (await fetch('/api/state')).json(); } catch (e) { return; }

  const status = $('status');
  status.className = 'status' + (s.busy ? ' busy' : '');
  text($('statustext'), s.busy ? 'thinking'
    : (s.assistant.available ? `${s.assistant.backend} · ${s.assistant.model}`
       : `assistant off — ${s.assistant.error || 'not configured'}`));

  if (s.updated === lastUpdated) return;
  lastUpdated = s.updated;

  text($('faction'), s.faction || '—');
  text($('date'), s.date || '');
  text($('meta'), [s.day != null ? `day ${s.day}` : null,
                   s.snapshots ? `${s.snapshots} snapshot${s.snapshots === 1 ? '' : 's'}` : null,
                   s.save].filter(Boolean).join('  ·  '));

  $('briefing').innerHTML = md(s.briefing) ||
    '<span class="empty">No briefing yet.</span>';
  text($('btime'), s.briefing_at ? s.briefing_at.replace('T', ' ') : '');

  renderAlerts(s.alerts);
  renderResources(s.resources, s.resource_deltas);
  renderCouncil(s.councilors);

  $('events').innerHTML = (s.events || []).map(e => {
    const m = e.match(/^(\d{2} \w+ \d{4}):\s*(.*)$/);
    return m ? `<li><span class="d">${escapeText(m[1])}</span>${escapeText(m[2])}</li>`
             : `<li>${escapeText(e)}</li>`;
  }).join('');

  text($('changes'), s.changes || '');
  text($('digest'), s.digest || '');
  text($('err'), s.error || '');

  $('qa').innerHTML = (s.history || []).filter(h => h.kind === 'question').map(h =>
    `<div class="qa"><div class="q">${escapeText(h.question)}</div>` +
    `<div class="md">${md(h.text)}</div></div>`).join('');
}

$('askform').addEventListener('submit', async event => {
  event.preventDefault();
  const box = $('q');
  if (!box.value.trim() || asking) return;
  asking = true; $('ask').disabled = true;
  const question = box.value; box.value = '';
  await fetch('/api/ask', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question }),
  });
  asking = false; $('ask').disabled = false;
  lastUpdated = -1; poll();
});

$('rebrief').addEventListener('click', async () => {
  await fetch('/api/brief', { method: 'POST' });
  lastUpdated = -1; poll();
});

poll();
setInterval(poll, 2000);


// ---- staged actions: the player's approval surface ----
function fmtChance(x) { return (typeof x === 'number') ? Math.round(x * 100) + '%' : ''; }

function renderProposals(items) {
  const box = $('proposals');
  const pending = items.filter(p => p.status === 'pending');
  const recent = items.filter(p => p.status !== 'pending').slice(0, 6);
  $('propcount').textContent = pending.length ? String(pending.length) : '';
  if (!items.length) { box.innerHTML = '<span class="empty">Nothing staged.</span>'; return; }
  const row = p => {
    const pv = p.preview || {};
    const odds = pv.chance !== undefined ? `<span class="odds">${fmtChance(pv.chance)}</span>` : '';
    const when = new Date(p.created * 1000).toLocaleTimeString([], {hour: '2-digit', minute: '2-digit'});
    const result = p.status === 'failed' ? `<div class="pres err">${escapeText(typeof p.result === 'string' ? p.result : JSON.stringify(p.result))}</div>`
                 : p.status === 'executed' && p.result && p.result.display ? `<div class="pres">landed at ${escapeText(p.result.display)}</div>` : '';
    const buttons = p.status === 'pending'
      ? `<div class="pbtns"><button data-id="${p.id}" data-verb="approve">Approve</button><button class="ghost" data-id="${p.id}" data-verb="reject">Reject</button></div>` : '';
    return `<div class="prop ${p.status}"><div class="pline"><span class="pstatus">${p.status}</span> ${escapeText(p.summary)} ${odds}<span class="pwhen">${when}</span></div>${result}${buttons}</div>`;
  };
  box.innerHTML = pending.map(row).join('') + (recent.length ? '<div class="psep">recent</div>' + recent.map(row).join('') : '');
  box.querySelectorAll('button[data-id]').forEach(b => b.addEventListener('click', async () => {
    b.disabled = true;
    await fetch(`/api/proposals/${b.dataset.id}/${b.dataset.verb}`, { method: 'POST' });
    pollProposals();
  }));
}

async function pollProposals() {
  let items;
  try { items = await (await fetch('/api/proposals')).json(); } catch (e) { return; }
  if (Array.isArray(items)) renderProposals(items);
}
pollProposals();
setInterval(pollProposals, 3000);
