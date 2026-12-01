#!/usr/bin/env python3
"""Adds question-wise Answer Review + per-student PDF to Admin.html and Code.gs.
Usage: put this file next to Admin.html and Code.gs, then run: python3 apply_answer_review.py
Output: Admin.updated.html and Code.updated.gs (originals untouched)."""
import re, sys

def once(src, anchor, repl, regex=False):
    hits = len(re.findall(anchor, src)) if regex else src.count(anchor)
    if hits != 1:
        sys.exit("ABORTED: anchor found %d times (need 1): %s" % (hits, anchor[:70]))
    return re.sub(anchor, lambda m: repl(m), src) if regex else src.replace(anchor, repl(anchor))

# ------------------------------------------------------------------ Code.gs
GS_FUNCS = r'''// Admin: question-wise answer sheet of ONE candidate
function getStudentAnswerSheet(token, testId, responseId) {
  const test = assertTestAccess_(requireAdmin_(token), testId);
  const r = sheetToObjects(getSheet(SHEET_NAMES.RESPONSES)).filter(function (x) {
    return x.TestID === testId && String(x.ResponseID) === String(responseId); })[0];
  if (!r) return { success: false, message: 'Response not found' };
  const all = sheetToObjects(getSheet(SHEET_NAMES.QUESTIONS)).filter(function (x) { return x.TestID === testId; })
    .sort(function (a, b) { return a.QNo - b.QNo; });
  const sel = r.QuestionSelectionJSON ? JSON.parse(r.QuestionSelectionJSON) : null;
  const questions = sel ? all.filter(function (q) { return sel.indexOf(q.QNo) !== -1; }) : all;
  const answers = JSON.parse(r.AnswersJSON || '{}'), times = JSON.parse(r.TimePerQJSON || '{}');
  const neg = String(test.NegativeMarking) === 'true' ? Number(test.NegativeMarkValue || 0) : 0;
  const rows = questions.map(function (q) {
    const given = answers[q.QNo] ? String(answers[q.QNo]).toUpperCase() : null;
    const correct = String(q.CorrectOption).toUpperCase();
    const status = !given ? 'UNATTEMPTED' : (given === correct ? 'CORRECT' : 'WRONG');
    return { QNo: q.QNo, QuestionText: q.QuestionText, ImageURL: q.ImageURL, Topic: q.Topic || 'General',
      OptionA: q.OptionA, OptionB: q.OptionB, OptionC: q.OptionC, OptionD: q.OptionD,
      CorrectOption: correct, GivenOption: given, Status: status, Marks: Number(q.Marks || 1),
      Awarded: status === 'CORRECT' ? Number(q.Marks || 1) : (status === 'WRONG' ? -neg : 0),
      TimeSec: Number(times[q.QNo] || 0) };
  });
  return { success: true, name: r.Name, roll: r.RollNumber, status: r.Status,
    correct: r.CorrectCount, wrong: r.WrongCount, unattempted: r.UnattemptedCount, rawScore: r.RawScore,
    violations: r.ViolationCount, penalty: r.ViolationPenaltyTotal, finalScore: r.FinalScore, maxScore: r.MaxScore, rows: rows };
}

// Admin: PDF of ONE candidate's answer sheet
function generateAnswerSheetPdf(token, testId, responseId) {
  const test = assertTestAccess_(requireAdmin_(token), testId);
  const d = getStudentAnswerSheet(token, testId, responseId);
  if (!d.success) return d;
  const fmt = function (s) { return esc_(s).replace(/\n/g, '<br>'); };
  const qHtml = d.rows.map(function (q) {
    const color = q.Status === 'CORRECT' ? '#2fa86b' : (q.Status === 'WRONG' ? '#e04b4b' : '#f5a623');
    const label = q.Status === 'UNATTEMPTED' ? 'NOT ATTEMPTED' : q.Status;
    const opts = ['A', 'B', 'C', 'D'].filter(function (l) { return q['Option' + l] !== '' && q['Option' + l] != null; }).map(function (l) {
      const isC = l === q.CorrectOption, isG = l === q.GivenOption;
      const bg = isC ? '#dcf3e6' : (isG ? '#fdeaea' : '#ffffff');
      const tag = isC && isG ? 'Student answer / Correct' : isC ? 'Correct answer' : isG ? 'Student answer' : '';
      return '<tr><td style="width:22px;border:1px solid #ddd;background:' + bg + ';font-weight:bold">' + l + '</td>' +
        '<td style="border:1px solid #ddd;background:' + bg + '">' + fmt(q['Option' + l]) + '</td>' +
        '<td style="width:120px;border:1px solid #ddd;background:' + bg + ';font-size:9px;font-weight:bold">' + tag + '</td></tr>';
    }).join('');
    return '<div style="border:1px solid #ddd;border-left:5px solid ' + color + ';border-radius:6px;padding:10px;margin-bottom:10px;page-break-inside:avoid">' +
      '<div style="font-size:12px"><b>Q' + q.QNo + '.</b> ' + fmt(q.QuestionText) + '</div>' +
      (q.ImageURL ? '<div><img src="' + esc_(q.ImageURL) + '" style="max-width:300px;max-height:160px"></div>' : '') +
      '<table style="width:100%;border-collapse:collapse;margin-top:6px;font-size:11px">' + opts + '</table>' +
      '<div style="font-size:10px;margin-top:6px;color:#555"><b style="color:' + color + '">' + label + '</b> | Student: <b>' +
      (q.GivenOption || '-') + '</b> | Correct: <b>' + q.CorrectOption + '</b> | Marks: ' + q.Awarded + ' / ' + q.Marks +
      ' | Topic: ' + esc_(q.Topic) + ' | Time: ' + q.TimeSec + 's</div></div>';
  }).join('');
  const html = '<!DOCTYPE html><html><head><meta charset="utf-8"><style>body{font-family:Arial,sans-serif;margin:20px;color:#333}' +
    'h1{color:#4a86e8;border-bottom:3px solid #4a86e8;padding-bottom:8px}' +
    '.stat{display:inline-block;background:#f3f5fb;padding:8px 14px;border-radius:8px;margin:0 8px 8px 0;font-size:12px}' +
    '.f{margin-top:20px;font-size:10px;color:#999;text-align:center}</style></head><body>' +
    '<h1>Answer Sheet</h1><p><b>Test:</b> ' + esc_(test.Title) + ' | <b>ID:</b> ' + esc_(test.TestID) + ' | <b>Generated:</b> ' + new Date().toLocaleString() + '</p>' +
    '<p><b>Candidate:</b> ' + esc_(d.name) + ' | <b>Roll:</b> ' + esc_(d.roll) + ' | <b>Status:</b> ' + esc_(d.status) + '</p>' +
    '<div><span class="stat">Correct: <b>' + d.correct + '</b></span><span class="stat">Wrong: <b>' + d.wrong + '</b></span>' +
    '<span class="stat">Unattempted: <b>' + d.unattempted + '</b></span><span class="stat">Violations: <b>' + d.violations + '</b> (-' + d.penalty + ')</span>' +
    '<span class="stat">Final Score: <b>' + d.finalScore + ' / ' + d.maxScore + '</b></span></div><div style="margin-top:12px">' + qHtml + '</div>' +
    '<div class="f">' + esc_(getSetting_('AppName', 'Assessment Platform')) + ' | Confidential</div></body></html>';
  return { success: true, pdfUrl: convertHtmlToPdf(html, test.Title + '_' + d.roll + '_AnswerSheet').getUrl() };
}

'''

gs = open('Code.gs', encoding='utf-8').read()
gs = once(gs, 'generateImpactPdfReport: generateImpactPdfReport,',
          lambda s: 'generateImpactPdfReport: generateImpactPdfReport,\n  getStudentAnswerSheet: getStudentAnswerSheet, generateAnswerSheetPdf: generateAnswerSheetPdf,')
gs = once(gs, 'return { name: r.Name, roll: r.RollNumber, status: r.Status, startTime',
          lambda s: 'return { responseId: r.ResponseID, name: r.Name, roll: r.RollNumber, status: r.Status, startTime')
gs = once(gs, 'function generateImpactPdfReport(token, testId, overallHtml, studentsHtml) {',
          lambda s: GS_FUNCS + 'function generateImpactPdfReport(token, testId, overallHtml, studentsHtml) {')
open('Code.updated.gs', 'w', encoding='utf-8').write(gs)

# --------------------------------------------------------------- Admin.html
CSS = '''.ans-q{border:1px solid var(--border);border-radius:10px;padding:12px;margin-bottom:10px;background:var(--card)}
.ans-q.CORRECT{border-left:5px solid var(--success)}
.ans-q.WRONG{border-left:5px solid var(--danger)}
.ans-q.UNATTEMPTED{border-left:5px solid #f5a623}
.ans-opt{display:flex;gap:8px;padding:5px 8px;margin-top:4px;border-radius:8px;border:1px solid var(--border);font-size:.9rem}
.ans-opt.correct{background:rgba(47,168,107,.15);border-color:var(--success)}
.ans-opt.wrongpick{background:rgba(224,75,75,.15);border-color:var(--danger)}
.ans-opt .tag{margin-left:auto;font-size:.75rem;font-weight:700;white-space:nowrap}
'''

CARD = '''<div class="card">
        <h2>📝 Question-wise Answer Review</h2>
        <p class="small">Generate the report above first, then choose a candidate to see every question they attended, their answer and the correct answer.</p>
        <div class="grid2">
          <div><label>Candidate</label><select id="ans-student"></select></div>
          <div><label>Show</label>
            <select id="ans-filter" onchange="renderAnswerSheet()">
              <option value="ALL">All questions</option><option value="WRONG">Wrong only</option>
              <option value="CORRECT">Correct only</option><option value="UNATTEMPTED">Unattempted only</option>
            </select></div>
        </div>
        <div style="margin-top:10px;display:flex;gap:8px;flex-wrap:wrap">
          <button class="btn-primary" onclick="loadStudentAnswers()">🔍 View Answers</button>
          <button class="btn-success" id="ans-pdf-btn" onclick="downloadAnswerPdf()">📄 Download PDF</button>
          <button class="btn-outline" onclick="downloadAnswerCsv()">📥 Download CSV</button>
        </div>
        <div id="ans-summary" style="margin-top:12px"></div>
        <div id="ans-list" style="margin-top:8px"></div>
      </div>
      '''

JS = r'''/* ===================== QUESTION-WISE ANSWER REVIEW ===================== */
let ANSWER_SHEET = null;
function populateAnswerStudents(rows){
  const sel = document.getElementById('ans-student');
  const done = rows.filter(r => r.status==='SUBMITTED' || r.status==='AUTO_SUBMITTED');
  sel.innerHTML = done.length
    ? done.map(r => '<option value="'+escapeHtml(r.responseId)+'">'+escapeHtml(r.name)+' ('+escapeHtml(r.roll)+') — '+r.finalScore+'/'+r.maxScore+'</option>').join('')
    : '<option value="">No submitted candidates</option>';
  ANSWER_SHEET = null;
  document.getElementById('ans-summary').innerHTML = '';
  document.getElementById('ans-list').innerHTML = '';
}
function loadStudentAnswers(){
  const testId = document.getElementById('rp-testid').value;
  const rid = document.getElementById('ans-student').value;
  if(!testId || !rid){ toast('Generate the report and select a candidate first.', 'error'); return; }
  const list = document.getElementById('ans-list');
  list.innerHTML = '<div class="skeleton" style="width:90%"></div><div class="skeleton" style="width:70%"></div>';
  google.script.run.withSuccessHandler(function(res){
    if(!res || !res.success){ list.innerHTML = '<div class="msg error">'+escapeHtml((res&&res.message)||'Failed')+'</div>'; return; }
    ANSWER_SHEET = res; renderAnswerSheet();
  }).withFailureHandler(function(err){
    list.innerHTML = '<div class="msg error">'+escapeHtml(err.message)+'</div>';
  }).getStudentAnswerSheet(TOKEN, testId, rid);
}
function renderAnswerSheet(){
  const d = ANSWER_SHEET; if(!d) return;
  const f = document.getElementById('ans-filter').value;
  document.getElementById('ans-summary').innerHTML =
    '<span class="stat-mini">👤 '+escapeHtml(d.name)+' ('+escapeHtml(d.roll)+')</span>'+
    '<span class="stat-mini">✅ Correct: '+d.correct+'</span><span class="stat-mini">❌ Wrong: '+d.wrong+'</span>'+
    '<span class="stat-mini">➖ Unattempted: '+d.unattempted+'</span>'+
    '<span class="stat-mini">⚠️ Violations: '+d.violations+' (−'+d.penalty+')</span>'+
    '<span class="stat-mini">⭐ Final: '+d.finalScore+'/'+d.maxScore+'</span>';
  const rows = d.rows.filter(q => f==='ALL' || q.Status===f);
  const list = document.getElementById('ans-list');
  if(!rows.length){ list.innerHTML = '<p class="small">No questions match this filter.</p>'; return; }
  list.innerHTML = rows.map(function(q){
    const icon = q.Status==='CORRECT' ? '✅' : q.Status==='WRONG' ? '❌' : '➖';
    const opts = ['A','B','C','D'].filter(l => q['Option'+l] !== '' && q['Option'+l] != null).map(function(l){
      const isCorrect = l===q.CorrectOption, isGiven = l===q.GivenOption;
      const cls = isCorrect ? 'correct' : (isGiven ? 'wrongpick' : '');
      const tag = isCorrect && isGiven ? '✓ Student answer · Correct' : isCorrect ? '✓ Correct answer' : isGiven ? '✗ Student answer' : '';
      return '<div class="ans-opt '+cls+'"><b>'+l+'.</b><span>'+renderRichText(String(q['Option'+l]))+'</span><span class="tag">'+tag+'</span></div>';
    }).join('');
    return '<div class="ans-q '+q.Status+'">'+
      '<b>'+icon+' Q'+q.QNo+'.</b> '+renderRichText(String(q.QuestionText))+
      (q.ImageURL ? '<div><img src="'+escapeHtml(q.ImageURL)+'" style="max-width:100%;max-height:140px;border-radius:6px;margin-top:6px" loading="lazy"></div>' : '')+
      opts+
      '<div class="small" style="margin-top:6px">Student: <b>'+(q.GivenOption||'Not attempted')+'</b> · Correct: <b>'+q.CorrectOption+'</b> · Marks: '+q.Awarded+' / '+q.Marks+
      ' · 📚 '+escapeHtml(q.Topic)+' · ⏱️ '+q.TimeSec+'s</div></div>';
  }).join('');
  renderMathInElement(list, {delimiters:[{left:'$$',right:'$$',display:true},{left:'$',right:'$',display:false}]});
}
function downloadAnswerPdf(){
  const testId = document.getElementById('rp-testid').value;
  const rid = document.getElementById('ans-student').value;
  if(!testId || !rid){ toast('Generate the report and select a candidate first.', 'error'); return; }
  const btn = document.getElementById('ans-pdf-btn');
  btn.disabled = true; btn.innerText = 'Generating PDF...';
  const done = function(){ btn.disabled = false; btn.innerText = '📄 Download PDF'; };
  google.script.run.withSuccessHandler(function(res){
    done();
    if(res && res.success){
      const a = document.createElement('a');
      a.href = res.pdfUrl; a.target = '_blank'; a.download = 'answer_sheet.pdf'; a.click();
      toast('Answer sheet PDF generated', 'success');
    } else toast('Error: '+((res&&res.message)||'Failed'), 'error');
  }).withFailureHandler(function(err){ done(); toast('Error: '+err.message, 'error'); })
    .generateAnswerSheetPdf(TOKEN, testId, rid);
}
function downloadAnswerCsv(){
  const d = ANSWER_SHEET;
  if(!d){ toast('Click View Answers first.', 'error'); return; }
  const q = v => '"'+String(v==null?'':v).replace(/"/g,'""')+'"';
  let csv = ['QNo','Question','Topic','OptionA','OptionB','OptionC','OptionD','StudentAnswer','CorrectAnswer','Result','MarksAwarded','MaxMarks','TimeSec'].join(',')+'\n';
  d.rows.forEach(r => { csv += [r.QNo,r.QuestionText,r.Topic,r.OptionA,r.OptionB,r.OptionC,r.OptionD,r.GivenOption||'',r.CorrectOption,r.Status,r.Awarded,r.Marks,r.TimeSec].map(q).join(',')+'\n'; });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([csv], {type:'text/csv;charset=utf-8;'}));
  a.download = 'answers_'+d.roll+'_'+document.getElementById('rp-testid').value+'.csv';
  a.click();
  toast('CSV exported', 'success');
}
/* =================== END ANSWER REVIEW =================== */

'''

h = open('Admin.html', encoding='utf-8').read()
h = once(h, '</style>', lambda s: CSS + '</style>')
h = once(h, r'<div class="card">\s*<h2>🧠 Overall Assessment Impact Analysis</h2>',
         lambda m: CARD + m.group(0), regex=True)
h = once(h, 'function generatePdfReport(){', lambda s: JS + 'function generatePdfReport(){')
h = once(h, 'reportRows = rows;', lambda s: 'reportRows = rows;\n    populateAnswerStudents(rows);')
open('Admin.updated.html', 'w', encoding='utf-8').write(h)

print('Done -> Admin.updated.html and Code.updated.gs')
