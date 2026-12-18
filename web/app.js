/* K9 错题成长舱前端：无框架、无外部依赖，完全本地运行 */
const $ = (s) => document.querySelector(s);
const $$ = (s) => Array.from(document.querySelectorAll(s));
const esc = (v) => String(v ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const pageInfo = {
  overview: ['学习总览', '掌握情况、待复习任务与最近进步'],
  pet: ['宠物小窝', '每周来喂喂萌宠，一起慢慢成长'],
  entry: ['拍照录入', '选择年级学科 → 拍照 → 校对 → 入库'],
  book: ['错题本', '按年级、学科、掌握状态与知识点筛选'],
  weak: ['薄弱点分析', '找到最值得投入时间的知识点'],
  review: ['复习与练习', '间隔复习与同知识点变式题'],
  papers: ['试卷中心', '按年级薄弱点组卷，直接打印或导出 PDF'],
  settings: ['设置与备份', 'AI 配置、数据导出与迁移']
};
const GRADE_LABEL = (g) => (Number(g) <= 6 ? '小学' : '初中') + g + '年级';
const SUBJECTS_BY_STAGE = {
  primary: ['语文','数学','英语','科学','道德与法治'],
  junior: ['语文','数学','英语','物理','化学','生物','历史','地理','道德与法治']
};

let state = { page: 'overview', grade: 6, imagePath: '', meta: null, settings: {}, questions: [], aiReady: false };

async function api(path, options = {}) {
  const opt = { ...options };
  if (opt.body && typeof opt.body !== 'string' && !(opt.body instanceof FormData)) {
    opt.body = JSON.stringify(opt.body);
    opt.headers = { 'Content-Type': 'application/json', ...(opt.headers || {}) };
  }
  const res = await fetch(path, opt);
  const text = await res.text();
  let data;
  try { data = JSON.parse(text); } catch { data = { raw: text }; }
  if (!res.ok || data.error) throw new Error(data.error || `请求失败 ${res.status}`);
  return data;
}

function toast(msg) {
  const el = $('#toast'); el.textContent = msg; el.classList.remove('hidden');
  clearTimeout(toast._t); toast._t = setTimeout(() => el.classList.add('hidden'), 3000);
}
function openModal(title, html) {
  $('#modalTitle').textContent = title; $('#modalBody').innerHTML = html; $('#modal').classList.remove('hidden');
}
function closeModal() { $('#modal').classList.add('hidden'); }

function fillGrades(sel, all = false) {
  if (!sel) return;
  sel.innerHTML = (all ? '<option value="">全部年级</option>' : '') +
    Array.from({length: 9}, (_, i) => `<option value="${i+1}">${GRADE_LABEL(i+1)}</option>`).join('');
  sel.value = String(state.grade);
}
function subjectsOf(grade) {
  // 按当前年级即时计算，避免启动时按固定年级拉取的 meta 导致初中仍显示小学学科
  const g = Number(grade) || state.grade;
  return g <= 6 ? SUBJECTS_BY_STAGE.primary : SUBJECTS_BY_STAGE.junior;
}
function fillSubjects(sel, grade, all = false) {
  if (!sel) return;
  const list = subjectsOf(grade);
  sel.innerHTML = (all ? '<option value="">全部学科</option>' : '') +
    list.map(s => `<option>${esc(s)}</option>`).join('');
}
function syncGrade(grade) {
  state.grade = Math.max(1, Math.min(9, Number(grade) || 6));
  ['topGrade','entryGrade','bookGrade','weakGrade','variGrade','pGrade','sGrade'].forEach(id => {
    const el = $('#' + id); if (el) el.value = String(state.grade);
  });
  ['entrySubject','variSubject','pSubject'].forEach(id => fillSubjects($('#' + id), state.grade));
  const ov = $('#ovSubject'), bs = $('#bookSubject'), ws = $('#weakSubject');
  if (ov) fillSubjects(ov, state.grade, true);
  if (bs) fillSubjects(bs, state.grade, true);
  if (ws) fillSubjects(ws, state.grade, true);
}

function switchPage(page) {
  if (!pageInfo[page]) return;
  state.page = page;
  $$('#nav button').forEach(b => b.classList.toggle('active', b.dataset.page === page));
  $$('.page').forEach(p => p.classList.add('hidden'));
  $('#page-' + page).classList.remove('hidden');
  $('#pageTitle').textContent = pageInfo[page][0];
  $('#pageDesc').textContent = pageInfo[page][1];
  const loaders = { overview: renderOverview, pet: renderPet, book: renderBook, weak: renderWeak, review: renderReview, papers: renderPapers, settings: renderSettings };
  if (loaders[page]) loaders[page]().catch(e => toast(e.message));
}

/* ------------------------------------------------------------------ 宠物 */
async function renderPet() {
  let pet;
  try { pet = await api('/api/pet'); } catch (e) { return toast(e.message); }
  state.pet = pet;
  const main = $('#petMainCard');
  if (!pet.adopted) {
    main.innerHTML = `
      <h2>领养你的小伙伴 🐾</h2>
      <p class="muted">选一只喜欢的萌宠，给它起个名字。录入错题、做复习题、每周来看它一眼，它就会慢慢长大！</p>
      <div class="species-grid">${pet.species_list.map(s =>
        `<button class="species-btn" data-key="${s.key}" title="${esc(s.name)}"><span class="sp-art">${(PET_ART[s.key] || PET_ART.egg)()}</span><small>${esc(s.name)}</small></button>`).join('')}</div>
      <div class="row"><input id="petName" placeholder="给它起个名字（最多12字）" maxlength="12" style="flex:1"><button class="btn primary" id="adoptBtn">领养！</button></div>
      <p class="hint" id="petAdoptHint">放心，宠物永远不会生病或离开；哪怕几周没来，它也只是想你，不会有任何惩罚。</p>`;
    let chosen = '';
    $$('.species-btn').forEach(b => b.onclick = () => {
      $$('.species-btn').forEach(x => x.classList.remove('picked'));
      b.classList.add('picked'); chosen = b.dataset.key;
    });
    $('#adoptBtn').onclick = async () => {
      try {
        const r = await api('/api/pet/adopt', { method: 'POST', body: { species: chosen, name: $('#petName').value } });
        toast('领养成功！欢迎' + r.name + '！'); renderPet();
      } catch (e) { toast(e.message); }
    };
    updatePetWidget(pet);
    $('#petQuestCard').innerHTML = ''; $('#petShopCard').innerHTML = ''; $('#petAchCard').innerHTML = '';
    return;
  }
  const stageCls = 'pet-' + pet.stage_key;
  const art = (PET_ART[pet.stage_key === 'egg' ? 'egg' : (pet.species || 'egg')] || PET_ART.egg)();
  main.innerHTML = `
    <div class="pet-stage ${stageCls}">
      <div class="pet-bubble" id="petPhrase">${esc(pet.phrase)}</div>
      <div class="pet-avatar-wrap">${pet.hat && pet.stage_key !== 'egg' ? `<span class="pet-hat">${pet.hat}</span>` : ''}<span class="pet-avatar">${art}</span></div>
      <div class="pet-name">${esc(pet.name)} <small>${esc(pet.species_name)} · ${esc(pet.stage)}</small></div>
    </div>
    <div class="pet-stats">
      <div class="stat blue"><div class="num">Lv.${pet.level}</div><div class="lbl">等级</div></div>
      <div class="stat green"><div class="num">⭐${pet.coins}</div><div class="lbl">星光币</div></div>
      <div class="stat orange"><div class="num">🔥${pet.streak}周</div><div class="lbl">连续学习</div></div>
      <div class="stat"><div class="num">${pet.mood}%</div><div class="lbl">心情值</div></div>
    </div>
    <div class="bar"><i style="width:${Math.round(pet.stage_progress * 100)}%"></i></div>
    <p class="muted">${pet.next_stage_exp ? `距离进化到下一阶段还差 ${pet.next_stage_exp - pet.exp} 经验（做对复习题 +8 经验）` : '已经到达最高阶段，太厉害啦！'}</p>
    <p class="muted">经验 ${pet.exp} · 累计获得 ⭐${pet.total_coins}${pet.checked_in_this_week ? ' · 本周已打卡 ✓' : ''}</p>
    <div class="row" style="justify-content:center"><button class="btn ghost" id="petSwitch">🐾 更换宠物</button><button class="btn ghost" id="petRename">✏️ 改名字</button></div>`;
  const q = await api('/api/pet/quest');
  $('#petQuestCard').innerHTML = `
    <h2>本周任务</h2>
    <div class="quest-row"><span>📖 复习到期错题</span><span class="chip ${q.due_done >= q.due_total && q.due_total > 0 ? 'green' : 'orange'}">${q.due_done}/${q.due_total}</span></div>
    <div class="quest-row"><span>✏️ 录入新错题</span><span class="chip ${q.new_week >= q.new_goal ? 'green' : ''}">${q.new_week}/${q.new_goal} 道</span></div>
    <div class="quest-row"><span>💪 本周练习</span><span class="chip ${q.practice_week >= q.practice_goal ? 'green' : ''}">${q.practice_week}/${q.practice_goal} 次</span></div>
    <p class="muted">错题不用天天有——每周来一两次就足够啦。每周第一次学习有连续周奖励，复习、录入、练习都会喂饱宠物！</p>
    <div class="row"><button class="btn primary" id="petGoReview">去做复习</button></div>`;
  $('#petGoReview').onclick = () => switchPage('review');
  $('#petShopCard').innerHTML = `
    <h2>星光商店</h2>
    <p class="muted">用星光币喂养和打扮 ${esc(pet.name)}～</p>
    <div class="shop-grid">${pet.shop.map(i =>
      `<button class="shop-item" data-id="${i.id}" ${pet.coins < i.price ? 'disabled' : ''}>
        <span class="sp-emoji">${i.emoji}</span><b>${esc(i.name)}</b>
        <small>${i.kind === 'food' ? '+' + i.exp + ' 经验' : i.kind === 'toy' ? '心情 +' + i.mood : '装扮'}</small>
        <span class="chip">⭐${i.price}</span></button>`).join('')}</div>`;
  $$('.shop-item').forEach(b => b.onclick = async () => {
    try {
      const r = await api('/api/pet/buy', { method: 'POST', body: { item_id: b.dataset.id } });
      toast(`${r.emoji} ${r.item} 用上啦！` + (r.checkin ? ' ' + r.checkin : ''));
      announcePet(r);
      renderPet();
    } catch (e) { toast(e.message); }
  });
  $('#petSwitch').onclick = () => renderPetSwitch(pet);
  $('#petRename').onclick = () => renderPetSwitch(pet, true);
  const achHtml = pet.achievements.map(a => {
    const got = pet.unlocked.includes(a.key);
    return `<div class="ach ${got ? 'got' : ''}"><span class="ach-medal">${got ? '🏅' : '🔒'}</span><div><b>${esc(a.name)}</b><div class="muted">${esc(a.desc)}</div></div></div>`;
  }).join('');
  $('#petAchCard').innerHTML = `<h2>成就徽章（${pet.unlocked.length}/${pet.achievements.length}）</h2><div class="ach-grid">${achHtml}</div>`;
  updatePetWidget(pet);
}

/* 更换宠物 / 改名字：形象随时换，经验、星光币、连周、成就全部保留 */
function renderPetSwitch(pet, renameOnly = false) {
  const main = $('#petMainCard');
  main.innerHTML = `
    <h2>${renameOnly ? '✏️ 给 ' + esc(pet.name) + ' 改名字' : '🐾 换一只宠物'}</h2>
    <p class="muted">${renameOnly ? '换个喜欢的称呼吧。' : '想换就换！经验、星光币、连续周数和成就徽章都会完整保留，只是换一个形象。'}</p>
    ${renameOnly ? '' : `<div class="species-grid">${pet.species_list.map(s =>
      `<button class="species-btn ${s.key === pet.species ? 'picked' : ''}" data-key="${s.key}"><span class="sp-art">${(PET_ART[s.key] || PET_ART.egg)()}</span><small>${esc(s.name)}</small></button>`).join('')}</div>`}
    <div class="row"><label class="grow">名字<input id="swName" maxlength="12" value="${esc(pet.name)}"></label>
      <button class="btn primary" id="swConfirm">确定</button><button class="btn ghost" id="swCancel">取消</button></div>`;
  let chosen = renameOnly ? pet.species : pet.species;
  $$('#petMainCard .species-btn').forEach(b => b.onclick = () => {
    $$('#petMainCard .species-btn').forEach(x => x.classList.remove('picked'));
    b.classList.add('picked'); chosen = b.dataset.key;
  });
  $('#swCancel').onclick = () => renderPet();
  $('#swConfirm').onclick = async () => {
    try {
      const body = renameOnly ? { species: pet.species, name: $('#swName').value } : { species: chosen, name: $('#swName').value };
      const r = await api('/api/pet/switch', { method: 'POST', body });
      toast(renameOnly ? '改好啦，现在叫 ' + r.name : '变身成功！现在是 ' + r.species_name + r.name);
      updatePetWidget(r); renderPet();
    } catch (e) { toast(e.message); }
  };
}

function updatePetWidget(pet) {
  if (!pet) return;
  const key = pet.stage_key === 'egg' || !pet.species ? 'egg' : pet.species;
  $('#petWidgetEmoji').innerHTML = ((window.PET_ART && PET_ART[key]) || (() => '🥚'))();
  $('#petWidgetCoins').textContent = '⭐' + pet.coins;
}

/* 学习行为后的宠物播报：r 为后端返回的 pet 奖励对象 */
function announcePet(r) {
  if (!r || !r.pet) return;
  updatePetWidget(r.pet);
  const bits = [];
  if (r.hatched) bits.push('🐣 破壳而出啦！');
  if (r.checkin) bits.push(r.checkin);
  (r.new_achievements || []).forEach(k => {
    const a = (r.pet.achievements || []).find(x => x.key === k);
    if (a) bits.push('🏅 成就解锁：' + a.name);
  });
  if (r.pet.exp && bits.length === 0) bits.push(`宠物 +${r.exp} 经验 +${r.coins} 币`);
  if (bits.length) toast(bits.join('　'));
}

/* ------------------------------------------------------------------ 总览 */
async function renderOverview() {
  const params = new URLSearchParams({ grade: state.grade });
  if ($('#ovSubject').value) params.set('subject', $('#ovSubject').value);
  const [o, due, weak] = await Promise.all([
    api('/api/overview?' + params),
    api(`/api/due?limit=6&grade=${state.grade}`),
    api(`/api/weak?limit=5&grade=${state.grade}`)
  ]);
  const rate = Math.round(o.accuracy * 100);
  const subjectBars = o.by_subject.length ? o.by_subject.map(s => `
    <div><div style="display:flex;justify-content:space-between"><b>${esc(s.subject)}</b><span class="muted">${s.count} 题 · 掌握度 ${Math.round(s.avg_mastery * 100)}%</span></div>
    <div class="bar"><i style="width:${Math.round(s.avg_mastery * 100)}%"></i></div></div>`).join('') : `<p class="empty">${GRADE_LABEL(state.grade)}还没有错题，去“拍照录入”添加第一道题吧。</p>`;
  const gradeBars = o.by_grade.length ? o.by_grade.map(g => `<span class="chip">${GRADE_LABEL(g.grade)}：${g.count} 题</span>`).join(' ') : '';
  const dueHtml = due.items.length ? due.items.map(q => `
    <div class="item"><div class="item-title">${esc(q.stem.slice(0, 70))}</div>
    <div class="chips"><span class="chip orange">${esc(GRADE_LABEL(q.grade))} · ${esc(q.subject)}</span><span class="chip">下次复习 ${esc(q.next_review)}</span></div></div>`).join('') : '<p class="empty">当前年级今天没有到期复习任务。</p>';
  const weakHtml = weak.items.length ? weak.items.map(w => `
    <div class="weak-row" onclick="showWeakDetail(${esc(JSON.stringify(w.subject))},${esc(JSON.stringify(w.tag))},${w.grade})"><b>${esc(w.tag)}</b>
    <span class="muted"> · ${esc(w.subject)} · ${w.unresolved} 题未掌握${w.accuracy !== null ? ' · 正确率 ' + Math.round(w.accuracy * 100) + '%' : ''}</span></div>`).join('') : '<p class="empty">暂无统计数据。</p>';
  $('#ovContent').innerHTML = `
    <div class="stat-grid">
      <div class="stat blue"><div class="num">${o.total}</div><div class="lbl">当前年级错题</div></div>
      <div class="stat green"><div class="num">${o.mastered}</div><div class="lbl">已掌握</div></div>
      <div class="stat orange"><div class="num">${o.due}</div><div class="lbl">今日待复习</div></div>
      <div class="stat"><div class="num">${rate}%</div><div class="lbl">练习正确率（${o.practice} 次）</div></div>
    </div>
    <div class="chips">${gradeBars || '<span class="chip">全部年级暂无数据</span>'}</div>
    <div class="grid-2" style="margin-top:16px">
      <div class="card"><h2>学科掌握度</h2>${subjectBars}
        ${o.repeated.length ? '<h3>反复出错的题</h3>' + o.repeated.map(r => `<div class="item"><div class="item-title">${esc(r.stem)}</div><span class="chip red">错 ${r.wrong_times} 次</span></div>`).join('') : ''}
      </div>
      <div class="card"><h2>到期复习</h2>${dueHtml}<h3>最薄弱的知识点</h3>${weakHtml}</div>
    </div>`;
}

/* ------------------------------------------------------------------ 录入 */
async function runAnalyze(silent = false) {
  if (!state.imagePath) { if (!silent) toast('请先上传照片'); return false; }
  const btn = $('#aiAnalyze');
  btn.disabled = true; btn.textContent = '识别中…';
  const hint = $('#aiHint');
  const oldHint = hint.textContent;
  hint.textContent = '正在识别照片中的题目，请稍候…';
  try {
    const r = await api('/api/ai/analyze', { method: 'POST', body: {
      image_path: state.imagePath, subject: $('#entrySubject').value, grade: state.grade
    }});
    $('#fStem').value = r.stem || ''; $('#fStudent').value = r.student_answer || '';
    $('#fCorrect').value = r.correct_answer || ''; $('#fAnalysis').value = r.analysis || '';
    $('#fError').value = r.error_type || ''; $('#fTags').value = (r.tags || []).join(',');
    if (r.grade) syncGrade(r.grade);
    if (r.subject) $('#entrySubject').value = r.subject;
    if (r.difficulty) $('#fDifficulty').value = r.difficulty;
    toast(silent ? '照片已自动识别，请核对下方内容后保存' : '识别完成，请人工核对后保存');
    return true;
  } catch (e) {
    toast('识别失败：' + e.message + (silent ? '，请手动填写' : ''));
    return false;
  } finally {
    btn.disabled = false; btn.textContent = 'AI 识别并分析';
    hint.textContent = oldHint;
  }
}

async function uploadFile(file) {
  if (!file || !file.type.startsWith('image/')) { toast('请选择图片文件'); return; }
  const fd = new FormData(); fd.append('file', file);
  try {
    const res = await api('/api/upload-image', { method: 'POST', body: fd });
    state.imagePath = res.path; $('#previewImg').src = '/' + res.path;
    $('#preview').classList.remove('hidden');
    if (state.aiReady) {
      await runAnalyze(true);
    } else {
      toast('照片已保存在本机，请手动填写题目与答案');
    }
  } catch (e) { toast(e.message); }
}
function setupEntry() {
  const drop = $('#drop'), file = $('#file');
  drop.addEventListener('click', () => file.click());
  file.addEventListener('change', () => uploadFile(file.files[0]));
  ['dragenter','dragover'].forEach(e => drop.addEventListener(e, ev => { ev.preventDefault(); drop.style.borderColor = '#2f6fed'; }));
  ['dragleave','drop'].forEach(e => drop.addEventListener(e, ev => { ev.preventDefault(); drop.style.borderColor = ''; }));
  drop.addEventListener('drop', ev => uploadFile(ev.dataTransfer.files[0]));
  document.addEventListener('paste', ev => {
    if (state.page !== 'entry') return;
    const item = Array.from(ev.clipboardData?.items || []).find(i => i.type.startsWith('image/'));
    if (item) uploadFile(item.getAsFile());
  });
  $('#aiAnalyze').addEventListener('click', () => runAnalyze(false));
  $('#saveQuestion').addEventListener('click', async () => {
    const stem = $('#fStem').value.trim();
    if (!stem) return toast('请填写题目原文');
    const payload = {
      grade: state.grade, subject: $('#entrySubject').value, stem,
      student_answer: $('#fStudent').value.trim(), correct_answer: $('#fCorrect').value.trim(),
      analysis: $('#fAnalysis').value.trim(), source: $('#fSource').value.trim(),
      difficulty: Number($('#fDifficulty').value), image_path: state.imagePath,
      tags: $('#fTags').value.split(/[,，]/).map(s => s.trim()).filter(Boolean),
      error_type: $('#fError').value.trim()
    };
    try {
      const r = await api('/api/questions', { method: 'POST', body: payload });
      announcePet(r.pet);
      ['fStem','fStudent','fCorrect','fAnalysis','fTags','fError'].forEach(id => $('#' + id).value = '');
      state.imagePath = ''; $('#preview').classList.add('hidden');
      toast('已保存到错题本'); switchPage('book');
    } catch (e) { toast(e.message); }
  });
}

/* ------------------------------------------------------------------ 错题本 */
async function renderBook() {
  const params = new URLSearchParams({ grade: $('#bookGrade').value, limit: 300 });
  if ($('#bookSubject').value) params.set('subject', $('#bookSubject').value);
  if ($('#bookStatus').value) params.set('status', $('#bookStatus').value);
  if ($('#bookSearch').value.trim()) params.set('q', $('#bookSearch').value.trim());
  const data = await api('/api/questions?' + params);
  state.questions = data.items;
  const list = data.items.length ? data.items.map(q => {
    const cls = q.mastery >= .8 ? 'green' : q.mastery >= .4 ? 'orange' : 'red';
    return `<div class="item"><div class="item-head"><div class="item-title">#${q.id} ${esc(q.stem.slice(0, 110))}${q.stem.length > 110 ? '…' : ''}</div><span class="chip ${cls}">${esc(q.status)}</span></div>
      <div class="chips"><span class="chip">${esc(GRADE_LABEL(q.grade))}</span><span class="chip">${esc(q.subject)}</span><span class="chip">${esc(q.error_type || '未分析')}</span>${q.tags.map(t => `<span class="chip">${esc(t)}</span>`).join('')}${q.source ? `<span class="chip">${esc(q.source)}</span>` : ''}</div>
      <div class="item-actions"><button class="mini" onclick="openQuestion(${q.id})">详情 / 编辑</button>
      <button class="mini" onclick="quickPractice(${q.id},1)">做对了</button><button class="mini" onclick="quickPractice(${q.id},0)">做错了</button>
      <button class="mini" onclick="delQuestion(${q.id})">删除</button></div></div>`;
  }).join('') : '<p class="empty">没有符合条件的错题。</p>';
  $('#bookList').innerHTML = list;
}
async function openQuestion(id) {
  const q = await api('/api/question?id=' + id);
  const hist = q.history.map(h => `<div class="chip ${h.correct ? 'green' : 'red'}">${esc(h.created_at)} ${esc(h.kind)} ${h.correct ? '对' : '错'}</div>`).join('') || '<span class="muted">暂无作答记录</span>';
  openModal('题目 #' + q.id, `
    <div class="form">
      ${q.image_path ? `<img src="/${esc(q.image_path)}" style="max-width:100%;max-height:260px;border-radius:8px">` : ''}
      <div class="row"><label class="grow">年级<select id="edGrade" class="control">${Array.from({length:9},(_,i)=>`<option value="${i+1}" ${i+1===q.grade?'selected':''}>${GRADE_LABEL(i+1)}</option>`).join('')}</select></label><label class="grow">学科<select id="edSubject" class="control">${subjectsOf(q.grade).map(s=>`<option ${s===q.subject?'selected':''}>${esc(s)}</option>`).join('')}</select></label></div>
      <label>题干<textarea id="edStem" rows="4">${esc(q.stem)}</textarea></label>
      <div class="row"><label class="grow">学生答案<input id="edStudent" value="${esc(q.student_answer)}"></label><label class="grow">正确答案<input id="edCorrect" value="${esc(q.correct_answer)}"></label></div>
      <label>解析<textarea id="edAnalysis" rows="3">${esc(q.analysis)}</textarea></label>
      <div class="row"><label class="grow">知识点<input id="edTags" value="${esc(q.tags.join(','))}"></label><label class="grow">错因<input id="edError" value="${esc(q.error_type)}"></label></div>
      <label>掌握度：${Math.round(q.mastery * 100)}%（${esc(q.status)}）</label>
      <div><b>作答记录：</b><div class="chips">${hist}</div></div>
      <div class="row"><button class="btn ghost" id="aiAnimBtn">动画讲解</button><button class="btn ghost" id="aiVariBtn">AI 举一反三</button><select id="aiVariDiff" class="control" title="变式题难度"><option value="easy">简单</option><option value="medium" selected>中等</option><option value="hard">困难</option><option value="harder">挑战</option></select><button class="btn ghost" id="aiExplainBtn">AI 讲解</button><button class="btn ghost" id="variBtn">题库练习题</button><button class="btn primary" id="edSave">保存修改</button></div>
      <div id="animBox"></div><div id="aiVariBox"></div><div id="explainBox"></div><div id="variBox"></div>
    </div>`);
  $('#edGrade').onchange = () => fillSubjects($('#edSubject'), Number($('#edGrade').value));
  $('#edSave').onclick = async () => {
    try {
      await api('/api/question', { method: 'PUT', body: {
        id, grade: Number($('#edGrade').value), subject: $('#edSubject').value,
        stem: $('#edStem').value, student_answer: $('#edStudent').value,
        correct_answer: $('#edCorrect').value, analysis: $('#edAnalysis').value,
        error_type: $('#edError').value,
        tags: $('#edTags').value.split(/[,，]/).map(s => s.trim()).filter(Boolean)
      }});
      toast('已保存'); closeModal(); renderBook();
    } catch (e) { toast(e.message); }
  };
  $('#aiAnimBtn').onclick = () => openAnimation(id);
  $('#aiVariBtn').onclick = () => openAiVariants(id, q);
  $('#aiExplainBtn').onclick = async () => {
    try {
      const r = await api('/api/ai/explain', { method: 'POST', body: { id } });
      $('#explainBox').innerHTML = '<h3>针对性讲解</h3><div class="answer-box">' + esc(r.text) + '</div>';
    } catch (e) { $('#explainBox').innerHTML = '<h3>本地解析</h3><div class="answer-box">' + esc(q.analysis || '暂无解析，请补充正确答案与解析。') + '</div>'; }
  };
  $('#variBtn').onclick = async () => {
    const r = await api(`/api/variants?qid=${id}&count=3`);
    $('#variBox').innerHTML = '<h3>同知识点变式题</h3>' + r.items.map((v, i) => `<div class="item"><b>${i + 1}. ${esc(v.text)}</b><div class="chips"><span class="chip">答案：${esc(v.answer)}</span></div><div class="muted">${esc(v.analysis || '')}</div></div>`).join('');
  };
}
// ==================== 智能增强：AI 动画讲解 + 举一反三 ====================
let animTTSTimers = [];
let animSpeaking = false;
let animLoadSeq = 0;
let animBlobUrl = '';
let variLoadSeq = 0;

function stopSpeechOnly() {
  animTTSTimers.forEach(t => clearTimeout(t));
  animTTSTimers = [];
  animSpeaking = false;
  if (window.speechSynthesis) window.speechSynthesis.cancel();
}

function stopNarration() {
  stopSpeechOnly();
  if (animBlobUrl) { URL.revokeObjectURL(animBlobUrl); animBlobUrl = ''; }
}

function ensureAnimLayer() {
  let layer = document.getElementById('animLayer');
  if (layer) return layer;
  layer = document.createElement('div');
  layer.id = 'animLayer';
  layer.className = 'anim-layer hidden';
  layer.innerHTML = `
    <div class="anim-panel">
      <div class="anim-head">
        <h2>动画讲解</h2>
        <div class="row">
          <label class="anim-rate">语速<select id="animRate" class="control"><option value="1">正常</option><option value="0.8">稍慢</option><option value="1.2">稍快</option></select></label>
          <label class="anim-rate">语音<select id="animVoice" class="control"><option value="on">开启</option><option value="off">关闭</option></select></label>
          <button class="btn ghost" id="animReplay">重播</button>
          <button class="btn ghost" id="animRegen">重新生成</button>
          <button class="btn ghost" id="animClose">关闭</button>
        </div>
      </div>
      <div id="animStage" class="anim-stage"></div>
      <p class="hint" id="animStatus"></p>
    </div>`;
  document.body.appendChild(layer);
  $('#animClose').onclick = () => { animLoadSeq++; stopNarration(); layer.classList.add('hidden'); };
  layer.addEventListener('click', e => { if (e.target === layer) { animLoadSeq++; stopNarration(); layer.classList.add('hidden'); } });
  // 播放中改「语音=关闭」立即停止朗读；语速在下一次朗读时按新值生效
  $('#animVoice').onchange = () => { if ($('#animVoice').value === 'off') stopSpeechOnly(); };
  return layer;
}

function speakText(text, rate) {
  if (!window.speechSynthesis || !text) return 0;
  const u = new SpeechSynthesisUtterance(text);
  u.lang = 'zh-CN';
  u.rate = rate || 1;
  u.pitch = 1;
  const voices = window.speechSynthesis.getVoices();
  const zh = voices.find(v => /zh|cmn/i.test(v.lang));
  if (zh) u.voice = zh;
  window.speechSynthesis.speak(u);
  return text.length;
}

async function openAnimation(id, force) {
  const layer = ensureAnimLayer();
  const stage = $('#animStage');
  const status = $('#animStatus');
  const replay = $('#animReplay');
  const regen = $('#animRegen');
  const seq = ++animLoadSeq;
  layer.classList.remove('hidden');
  stopNarration();
  // 先声明再绑定，避免加载期间点击“重播”触发暂时性死区；旧请求结果也不会覆盖新题目
  let currentSVG = '', currentNarration = [];
  replay.disabled = true;
  regen.disabled = true;
  replay.onclick = () => playAnimation(currentSVG, currentNarration);
  regen.onclick = () => openAnimation(id, true);
  status.textContent = '正在加载动画讲解…';
  stage.innerHTML = '<div class="anim-loading">正在准备动画讲解，首次生成可能需要十几秒…</div>';
  try {
    let r = force ? { ok: false } : await api('/api/animation?qid=' + id);
    if (seq !== animLoadSeq) return;
    if (!r.ok) {
      status.textContent = '正在用 AI 生成动画讲解（约 10–30 秒）…';
      r = await api('/api/ai/animation', { method: 'POST', body: { id, force: !!force } });
    }
    if (seq !== animLoadSeq) return;
    if (!r.ok || !r.svg) throw new Error('动画生成失败');
    currentSVG = r.svg;
    currentNarration = r.narration || [];
    replay.disabled = false;
    regen.disabled = false;
    playAnimation(currentSVG, currentNarration);
    status.textContent = r.cached === true ? '已缓存的动画' : 'AI 新生成的动画';
  } catch (e) {
    if (seq !== animLoadSeq) return;
    currentSVG = '';
    currentNarration = [];
    replay.disabled = true;
    regen.disabled = false;
    const notEnabled = /AI 未启用/.test(e.message || '');
    stage.innerHTML = '<div class="anim-loading">' + (notEnabled
      ? '动画讲解需要启用 AI：请在「设置与备份」中配置 DeepSeek / 通义等接口。'
      : '动画生成失败：' + esc(e.message) + '。可点「重新生成」重试。') + '</div>';
    status.textContent = '';
  }
}

function playAnimation(svg, narration) {
  const stage = $('#animStage');
  if (!stage) return;
  if (!svg) return; // 失败态点重播时不再渲染裂图
  stopNarration();
  // 用 Blob URL 通过 <img> 加载 SVG：浏览器不会执行其中脚本，安全
  const blob = new Blob([svg], { type: 'image/svg+xml;charset=utf-8' });
  animBlobUrl = URL.createObjectURL(blob);
  stage.innerHTML = `<img class="anim-svg" src="${animBlobUrl}" alt="分步动画讲解">`;
  const img = stage.querySelector('img');
  if (img) {
    img.onerror = () => {
      stage.innerHTML = '<div class="anim-loading">动画无法渲染，可点「重新生成」重试。</div>';
      const rp = $('#animReplay'); if (rp) rp.disabled = true;
      const rg = $('#animRegen'); if (rg) rg.disabled = false;
    };
  }
  // 语音按 narration 的 begin 时间点触发；每段开始时取消上一段，语速在朗读时实时读取
  const voiceOn = $('#animVoice') && $('#animVoice').value !== 'off';
  if (voiceOn && narration && narration.length && window.speechSynthesis) {
    narration.forEach(seg => {
      const t = setTimeout(() => {
        if ($('#animVoice') && $('#animVoice').value === 'off') return;
        if (window.speechSynthesis) window.speechSynthesis.cancel();
        animSpeaking = true;
        speakText(seg.text, Number(($('#animRate') && $('#animRate').value) || 1));
      }, Math.max(0, Number(seg.begin || 0)) * 1000);
      animTTSTimers.push(t);
    });
  }
}

async function openAiVariants(id, q) {
  const box = $('#aiVariBox');
  if (!box) return;
  const seq = ++variLoadSeq;
  const diff = ($('#aiVariDiff') && $('#aiVariDiff').value) || 'medium';
  box.innerHTML = '<div class="anim-loading">AI 正在围绕知识点出变式题…</div>';
  try {
    const r = await api('/api/ai/variant', { method: 'POST', body: { id, difficulty: diff, focus: q.error_type || '' } });
    if (seq !== variLoadSeq) return; // 只认最后一次点击，避免显示成旧难度的题
    const v = r.item;
    box.innerHTML = `
      <div class="answer-box ai-variant-card">
        <h3>AI 举一反三（${esc(DIFF_LABEL[diff] || '中等')}）· 知识点：${esc(q.tags.join('、') || '本题考点')}</h3>
        <p style="white-space:pre-wrap">${esc(v.stem)}</p>
        <div class="row"><input id="aiVarAnswer" class="control grow" placeholder="让孩子写出答案"></div>
        <div class="row"><button class="btn primary" id="aiVarSubmit">提交作答</button><button class="btn ghost" id="aiVarReveal">直接看答案</button></div>
        <div id="aiVarResult"></div>
        <div id="aiVarHistory"></div>
      </div>`;
    let submitted = false;
    $('#aiVarSubmit').onclick = async () => {
      if (submitted) return; // 防止重复提交导致记录区重复插入
      const btn = $('#aiVarSubmit');
      const ans = $('#aiVarAnswer').value.trim();
      const correct = confirm('孩子做对了吗？\n点「确定」= 做对，点「取消」= 做错');
      submitted = true;
      btn.disabled = true;
      try {
        await api('/api/ai/variant/grade', { method: 'POST', body: { id: v.id, correct: !!correct, answer: ans } });
        const r2 = await api(`/api/variants/ai?qid=${id}`);
        toast(correct ? '答对了，宠物很开心！' : '没关系，错题才是宝贝！');
        showAiVariantHistory(r2.items);
      } catch (e) { submitted = false; btn.disabled = false; toast(e.message); }
    };
    $('#aiVarReveal').onclick = () => {
      $('#aiVarResult').innerHTML = '<p><b>正确答案：</b>' + esc(v.answer) + '</p><p><b>解析：</b>' + esc(v.analysis) + '</p>';
    };
  } catch (e) {
    if (seq !== variLoadSeq) return;
    const notEnabled = /AI 未启用/.test(e.message || '');
    box.innerHTML = '<div class="anim-loading">' + (notEnabled
      ? '出题需要启用 AI：请在「设置与备份」中配置接口。'
      : '出题失败：' + esc(e.message) + '，请重试。') + '</div>';
  }
}

const DIFF_LABEL = { easy: '简单', medium: '中等', hard: '困难', harder: '挑战' };

function showAiVariantHistory(items) {
  const box = $('#aiVarHistory') || $('#aiVariBox');
  if (!box || !items || !items.length) return;
  const recent = items.slice(0, 3);
  box.innerHTML = '<h3>本题出题记录</h3>' + recent.map(v => {
    const mark = v.correct === 1 ? '<span class="chip green">做对</span>' : v.correct === 0 ? '<span class="chip red">做错</span>' : '<span class="chip">未作答</span>';
    return `<div class="item"><div class="chips">${mark}<span class="chip">${esc(DIFF_LABEL[v.difficulty] || v.difficulty)}</span></div><div class="muted">${esc(v.stem).slice(0, 80)}</div><div>答案：${esc(v.answer)}</div></div>`;
  }).join('');
}

async function quickPractice(id, correct) {
  try { const r = await api('/api/practice', { method: 'POST', body: { id, correct: !!correct, kind: '手动复习' } });
    announcePet(r.pet);
    toast(correct ? '已记录：做对，掌握度提升' : '已记录：做错，已加入重点复习');
    renderBook(); renderReview(); }
  catch (e) { toast(e.message); }
}
async function delQuestion(id) {
  if (!confirm('确定删除这道错题？该操作不可撤销。')) return;
  try {
    await api('/api/question?id=' + id, { method: 'DELETE' });
    toast('已删除'); renderBook();
  } catch (e) { toast(e.message); }
}

/* ------------------------------------------------------------------ 薄弱点 */
async function renderWeak() {
  const params = new URLSearchParams({ grade: $('#weakGrade').value, limit: 12 });
  if ($('#weakSubject').value) params.set('subject', $('#weakSubject').value);
  const data = await api('/api/weak?' + params);
  $('#weakList').innerHTML = data.items.length ? data.items.map(w => `
    <div class="weak-row" onclick="showWeakDetail(${esc(JSON.stringify(w.subject))},${esc(JSON.stringify(w.tag))},${w.grade})">
      <div style="display:flex;justify-content:space-between"><b>${esc(w.tag)}</b><span class="chip ${w.unresolved >= 3 ? 'red' : 'orange'}">优先级 ${w.priority}</span></div>
      <div class="muted">${esc(GRADE_LABEL(w.grade))} · ${esc(w.subject)} · ${w.unresolved}/${w.total} 题未掌握 ${w.accuracy !== null ? '· 近 30 天正确率 ' + Math.round(w.accuracy * 100) + '%' : ''}</div>
      <div class="bar weak"><i style="width:${Math.round(w.unresolved / w.total * 100)}%"></i></div>
    </div>`).join('') : '<p class="empty">该年级还没有足够数据，先录入几道错题吧。</p>';
}
async function showWeakDetail(subject, tag, grade) {
  if (state.page !== 'weak') switchPage('weak');
  const [qs, variants] = await Promise.all([
    api(`/api/questions?grade=${grade}&subject=${encodeURIComponent(subject)}&limit=100`),
    api(`/api/variants?grade=${grade}&subject=${encodeURIComponent(subject)}&tags=${encodeURIComponent(tag)}&count=4`)
  ]);
  const related = qs.items.filter(q => q.tags.includes(tag)).slice(0, 5);
  $('#weakDetail').innerHTML = `
    <h3 style="margin-top:0">${esc(tag)} · 错题回顾</h3>
    ${related.length ? related.map(q => `<div class="item"><div class="item-title">${esc(q.stem.slice(0, 100))}</div><div class="answer-box">${esc(q.analysis || '（暂无解析）')}</div></div>`).join('') : '<p class="muted">该知识点暂无错题记录。</p>'}
    <h3>针对练习</h3>
    ${variants.items.length ? variants.items.map((v, i) => `<div class="item"><b>${i + 1}. ${esc(v.text)}</b><div class="chips"><span class="chip green">答案：${esc(v.answer)}</span>${v.tags.map(t => `<span class="chip">${esc(t)}</span>`).join('')}</div><div class="muted">${esc(v.analysis || '')}</div></div>`).join('') : '<p class="muted">题库中暂无该年级该知识点题目。</p>'}
    <div class="row"><button class="btn primary" onclick="makePaperFor(${grade},${esc(JSON.stringify(subject))},${esc(JSON.stringify(tag))})">生成这个知识点的打印试卷</button></div>`;
}
function makePaperFor(grade, subject, tag) {
  syncGrade(grade); $('#pSubject').value = subject; $('#pTags').value = tag;
  $('#pTitle').value = `${GRADE_LABEL(grade)}${tag}专项练习`;
  switchPage('papers'); toast('已填入组卷参数，请确认后生成');
}

/* ------------------------------------------------------------------ 复习 */
async function renderReview() {
  const [due, vari] = await Promise.all([
    api(`/api/due?limit=12&grade=${state.grade}`),
    api(`/api/variants?grade=${state.grade}&subject=${encodeURIComponent($('#variSubject').value)}&count=4`)
  ]);
  $('#dueList').innerHTML = due.items.length ? due.items.map(q => `
    <div class="item review-card"><div class="item-title">#${q.id} ${esc(q.stem.slice(0, 100))}</div>
    <div class="chips"><span class="chip">正确答案：${esc(q.correct_answer || '未填写')}</span><span class="chip orange">掌握度 ${Math.round(q.mastery * 100)}%</span></div>
    <div class="item-actions"><button class="mini" onclick="quickPractice(${q.id},1)">做对了</button><button class="mini" onclick="quickPractice(${q.id},0)">做错了</button><button class="mini" onclick="openQuestion(${q.id})">看解析</button></div></div>`).join('') : `<p class="empty">${GRADE_LABEL(state.grade)}今天没有到期任务。</p>`;
  renderVariantList(vari.items);
}
function renderVariantList(items) {
  $('#variantList').innerHTML = items.length ? items.map((v, i) => `<div class="item"><b>${i + 1}. ${esc(v.text)}</b>
    ${v.options && v.options.length ? `<div class="muted">${v.options.map((o, j) => String.fromCharCode(65 + j) + '. ' + esc(o)).join('　')}</div>` : ''}
    <div class="chips"><span class="chip">${esc(GRADE_LABEL(v.grade))} · ${esc(v.subject)}</span></div>
    <details><summary style="cursor:pointer;color:var(--brand);margin-top:6px">查看答案与解析</summary><div class="answer-box"><b>答案：</b>${esc(v.answer)}<br>${esc(v.analysis || '')}</div></details></div>`).join('') : '<p class="empty">该年级题库中没有可用题目。</p>';
}

/* ------------------------------------------------------------------ 试卷 */
async function renderPapers() {
  const data = await api('/api/papers');
  $('#paperList').innerHTML = data.items.length ? data.items.map(p => `
    <div class="item"><div class="item-head"><div class="item-title">${esc(p.title)}</div><span class="chip">${p.count} 题</span></div>
    <div class="muted">${esc(p.created_at)} · ${esc(GRADE_LABEL(p.grade || 6))} · ${esc(p.subject)}</div>
    <div class="item-actions">
      <button class="mini" onclick="window.open('/api/paper?id=${p.id}','_blank')">预览 / 打印</button>
      <button class="mini" onclick="window.open('/api/paper?id=${p.id}&answers=1','_blank')">含答案</button>
      <a class="mini" href="/api/paper?id=${p.id}&download=1" style="text-decoration:none">下载 HTML</a>
      <button class="mini" onclick="deletePaper(${p.id})">删除</button>
    </div></div>`).join('') : '<p class="empty">还没有试卷。左侧设置后点击“生成试卷”。</p>';
}
async function deletePaper(id) { if (!confirm('删除这份试卷？')) return; await api('/api/paper?id=' + id, { method: 'DELETE' }); renderPapers(); }

/* ------------------------------------------------------------------ 设置 */
async function renderSettings() {
  const [s, meta] = await Promise.all([api('/api/settings'), api(`/api/meta?grade=${state.grade}`)]);
  state.settings = s; state.meta = meta;
  $('#sName').value = s.student_name || ''; fillGrades($('#sGrade')); $('#sGrade').value = s.grade || String(state.grade);
  $('#sAiEnabled').checked = s.ai_enabled === '1';
  $('#sBase').value = s.ai_base_url || ''; $('#sKey').value = '';
  $('#sKey').placeholder = s.ai_api_key_set ? '已保存，留空则不修改' : '请输入 API Key';
  $('#sModel').value = s.ai_model || ''; $('#sVision').value = s.ai_vision_model || '';
  $('#avatar').textContent = (s.student_name || '孩').slice(0, 1);
  $('#aiHint').textContent = s.ai_enabled === '1' && s.ai_api_key_set ? 'AI 已启用：上传照片后会自动识别并预填；也可点“AI 识别并分析”重新识别。' : 'AI 未启用：程序完全离线，录入时自动用规则识别知识点与错因。';
  $('#backupInfo').textContent = '当前数据目录：程序目录/data（study.db、images、papers、banks）。';
}
function setupSettings() {
  $('#saveSettings').onclick = async () => {
    const body = {
      student_name: $('#sName').value.trim() || '孩子', grade: $('#sGrade').value,
      ai_enabled: $('#sAiEnabled').checked ? '1' : '0',
      ai_base_url: $('#sBase').value.trim(), ai_model: $('#sModel').value.trim(),
      ai_vision_model: $('#sVision').value.trim()
    };
    if ($('#sKey').value.trim()) body.ai_api_key = $('#sKey').value.trim();
    else if ($('#sKey').dataset.cleared === "1") body.ai_api_key = "";
    try {
      await api('/api/settings', { method: 'POST', body });
      state.aiReady = !!(await api('/api/ai/status')).ready;
      toast('设置已保存'); syncGrade(body.grade); renderSettings();
    }
    catch (e) { toast(e.message); }
  };
  $('#clearKey').onclick = () => {
    $('#sKey').value = ''; $('#sKey').placeholder = '已标记清除，保存后生效'; $('#sKey').dataset.cleared = "1";
  };
  $('#sKey').oninput = () => { if ($('#sKey').value.trim()) $('#sKey').dataset.cleared = ""; };
  $('#testAi').onclick = async () => {
    $('#aiStatus').textContent = '测试中…';
    try { const r = await api('/api/ai/test', { method: 'POST', body: {} }); $('#aiStatus').textContent = '连接成功：' + r.reply; }
    catch (e) { $('#aiStatus').textContent = '失败：' + e.message; }
  };
  $('#doBackup').onclick = async () => {
    try { const r = await api('/api/backup', { method: 'POST', body: {} }); toast('备份已生成：' + r.path); $('#backupInfo').textContent = '备份文件：' + r.path; }
    catch (e) { toast(e.message); }
  };
  $('#doRestore').onclick = () => $('#restoreFile').click();
  $('#restoreFile').onchange = async () => {
    const f = $('#restoreFile').files[0]; if (!f) return;
    if (!confirm('恢复备份会覆盖当前数据库（旧库会自动留副本），确定继续？')) return;
    const fd = new FormData(); fd.append('file', f);
    try { const r = await api('/api/restore', { method: 'POST', body: fd }); toast('恢复成功'); $('#backupInfo').textContent = '已恢复，旧库副本：' + r.rollback; }
    catch (e) { toast(e.message); }
  };
}

/* ------------------------------------------------------------------ 事件绑定 */
async function bind() {
  $('#nav').addEventListener('click', e => { const b = e.target.closest('button'); if (b) switchPage(b.dataset.page); });
  $('#petWidget').onclick = () => switchPage('pet');
  $('#modalClose').onclick = closeModal;
  $('#modal').addEventListener('click', e => { if (e.target === $('#modal')) closeModal(); });
  state.meta = await api('/api/meta?grade=6');
  const [settings, aiStatus] = await Promise.all([api('/api/settings'), api('/api/ai/status')]);
  state.aiReady = !!aiStatus.ready; state.grade = Number(settings.grade || 6);
  api('/api/pet').then(updatePetWidget).catch(() => {});
  ['topGrade','entryGrade','bookGrade','weakGrade','variGrade','pGrade','sGrade'].forEach(id => fillGrades($('#' + id)));
  syncGrade(state.grade);
  $('#topGrade').onchange = e => { syncGrade(e.target.value); switchPage(state.page); };
  ['entryGrade','bookGrade','weakGrade','variGrade','pGrade'].forEach(id => {
    $('#' + id).addEventListener('change', e => {
      const g = Number(e.target.value);
      if (id !== 'topGrade') { $('#topGrade').value = String(g); }
      syncGrade(g);
      if (id === 'entryGrade' || id === 'variGrade' || id === 'pGrade') return;
      switchPage(state.page);
    });
  });
  $('#ovRefresh').onclick = renderOverview;
  $('#ovSubject').onchange = renderOverview;
  $('#bookFilter').onclick = renderBook;
  $('#bookSearch').addEventListener('keydown', e => { if (e.key === 'Enter') renderBook(); });
  $('#weakRefresh').onclick = renderWeak;
  $('#weakSubject').onchange = renderWeak;
  $('#genVariants').onclick = async () => {
    try { const r = await api(`/api/variants?grade=${state.grade}&subject=${encodeURIComponent($('#variSubject').value)}&count=4`); renderVariantList(r.items); }
    catch (e) { toast(e.message); }
  };
  $('#variSubject').onchange = $('#genVariants').onclick;
  $('#makePaper').onclick = async () => {
    const body = {
      grade: Number($('#pGrade').value), title: $('#pTitle').value.trim(),
      subject: $('#pSubject').value, count: Number($('#pCount').value),
      tags: $('#pTags').value.split(/[,，]/).map(s => s.trim()).filter(Boolean),
      source: $('#pSource').value, include_answer: $('#pAnswers').checked
    };
    try { const r = await api('/api/paper', { method: 'POST', body }); toast('试卷已生成'); renderPapers(); setTimeout(() => window.open('/api/paper?id=' + r.id, '_blank'), 300); }
    catch (e) { toast(e.message); }
  };
  setupEntry(); setupSettings();
  $('#today').textContent = new Date().toLocaleDateString('zh-CN', { year: 'numeric', month: 'long', day: 'numeric', weekday: 'long' });
  const hash = (location.hash || '').replace('#', '');
  switchPage(pageInfo[hash] ? hash : 'overview');
}

bind();
