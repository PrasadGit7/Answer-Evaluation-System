/**
 * Upload Page JavaScript
 * AI Answer Evaluation System
 *
 * Handles:
 * - Mode switching (manual / file upload)
 * - Dynamic question addition/removal
 * - Form submission (manual and file modes)
 * - File drag & drop handling
 * - Demo data loading
 * - Toast notifications
 */

// ============================================================
// GLOBAL STATE
// ============================================================
let questionCount = 1;
let dashboardReturnContext = null;
let fileModeDirty = false;

// ============================================================
// MODE SWITCHING
// ============================================================

/**
 * Switch between manual input and file upload modes
 */
function switchMode(mode) {
    // Update tab active state
    document.querySelectorAll('.mode-tab').forEach(tab => {
        tab.classList.remove('active');
        if (tab.dataset.mode === mode) {
            tab.classList.add('active');
        }
    });

    // Show/hide appropriate forms
    document.getElementById('manualMode').style.display = mode === 'manual' ? 'block' : 'none';
    document.getElementById('fileMode').style.display = mode === 'file' ? 'block' : 'none';
}

// ============================================================
// DYNAMIC QUESTION MANAGEMENT
// ============================================================

/**
 * Add a new question block to the form
 */
function addQuestion() {
    questionCount++;

    const container = document.getElementById('questionsContainer');
    const questionHTML = `
        <div class="question-block animate-fade-in-up" data-question="${questionCount}">
            <div class="question-header">
                <span class="question-number">Question ${questionCount}</span>
                <button type="button" class="btn-remove-question" onclick="removeQuestion(this)">
                    <i class="bi bi-x-lg me-1"></i> Remove
                </button>
            </div>

            <div class="form-group">
                <label class="form-label-custom">Question Text</label>
                <input type="text" class="form-control-custom question-text"
                       placeholder="Enter the question">
            </div>

            <div class="row">
                <div class="col-md-6">
                    <div class="form-group">
                        <label class="form-label-custom">Model Answer (Expected)</label>
                        <textarea class="form-control-custom model-answer"
                                  placeholder="Enter the correct/expected answer..."></textarea>
                    </div>
                </div>
                <div class="col-md-6">
                    <div class="form-group">
                        <label class="form-label-custom">Student Answer</label>
                        <textarea class="form-control-custom student-answer"
                                  placeholder="Enter the student's answer..."></textarea>
                    </div>
                </div>
            </div>

            <div class="row">
                <div class="col-md-8">
                    <div class="form-group">
                        <label class="form-label-custom">
                            Keywords <span class="optional">(comma separated, optional)</span>
                        </label>
                        <input type="text" class="form-control-custom keywords"
                               placeholder="e.g., keyword1, keyword2, keyword3">
                    </div>
                </div>
                <div class="col-md-4">
                    <div class="form-group">
                        <label class="form-label-custom">Max Marks</label>
                        <input type="number" class="form-control-custom max-marks"
                               value="10" min="1" max="100">
                    </div>
                </div>
            </div>
        </div>
    `;

    container.insertAdjacentHTML('beforeend', questionHTML);
}

/**
 * Remove a question block
 */
function removeQuestion(btn) {
    const block = btn.closest('.question-block');
    block.style.opacity = '0';
    block.style.transform = 'translateX(-20px)';
    setTimeout(() => {
        block.remove();
        renumberQuestions();
    }, 300);
}

/**
 * Renumber all question blocks after removal
 */
function renumberQuestions() {
    const blocks = document.querySelectorAll('.question-block');
    blocks.forEach((block, index) => {
        block.dataset.question = index + 1;
        block.querySelector('.question-number').textContent = `Question ${index + 1}`;
    });
    questionCount = blocks.length;
}

// ============================================================
// FORM SUBMISSION - MANUAL MODE
// ============================================================

/**
 * Submit manual evaluation form
 */
async function submitManualEvaluation() {
    const studentName = document.getElementById('studentName').value.trim() || 'Anonymous';
    const subject = document.getElementById('subject').value.trim();

    // Collect all questions
    const questionBlocks = document.querySelectorAll('.question-block');
    const questions = [];

    let hasError = false;

    questionBlocks.forEach((block, index) => {
        const modelAnswer = block.querySelector('.model-answer').value.trim();
        const studentAnswer = block.querySelector('.student-answer').value.trim();
        const questionText = block.querySelector('.question-text').value.trim() || `Question ${index + 1}`;
        const keywordsStr = block.querySelector('.keywords').value.trim();
        const maxMarks = parseFloat(block.querySelector('.max-marks').value) || 10;

        if (!modelAnswer || !studentAnswer) {
            hasError = true;
            showToast('Please fill in both model answer and student answer for all questions.', 'error');
            return;
        }

        const keywords = keywordsStr ? keywordsStr.split(',').map(k => k.trim()).filter(k => k) : [];

        questions.push({
            question_number: index + 1,
            question_text: questionText,
            model_answer: modelAnswer,
            student_answer: studentAnswer,
            keywords: keywords,
            max_marks: maxMarks
        });
    });

    if (hasError || questions.length === 0) {
        if (questions.length === 0) showToast('Please add at least one question with answers.', 'error');
        return;
    }

    // Show loading
    showLoading(true);

    try {
        const response = await fetch('/api/evaluate', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                student_name: studentName,
                subject: subject,
                questions: questions
            })
        });

        const data = await response.json();

        if (data.success) {
            showToast('Evaluation completed successfully!', 'success');
            // Redirect to dashboard
            setTimeout(() => {
                window.location.href = `/dashboard/${data.evaluation_id}`;
            }, 1000);
        } else {
            showToast('Evaluation failed: ' + (data.error || 'Unknown error'), 'error');
            showLoading(false);
        }
    } catch (error) {
        showToast('Network error: ' + error.message, 'error');
        showLoading(false);
    }
}

// ============================================================
// FORM SUBMISSION - FILE MODE
// ============================================================

/**
 * Submit file upload evaluation
 */
async function submitFileEvaluation() {
    const modelFile = document.getElementById('modelFile').files[0];
    const studentFile = document.getElementById('studentFile').files[0];
    const studentName = document.getElementById('fileStudentName').value.trim() || 'Anonymous';
    const subject = document.getElementById('fileSubject').value.trim();
    const questionText = document.getElementById('fileQuestionText').value.trim();
    const keywords = document.getElementById('fileKeywords').value.trim();
    const totalMarks = document.getElementById('fileTotalMarks').value || 60;

    if (!modelFile || !studentFile) {
        showToast('Please upload both model answer and student answer files.', 'error');
        return;
    }

    // Create FormData for file upload
    const formData = new FormData();
    formData.append('model_answer_file', modelFile);
    formData.append('student_answer_file', studentFile);
    formData.append('student_name', studentName);
    formData.append('subject', subject);
    formData.append('question_text', questionText);
    formData.append('keywords', keywords);
    formData.append('total_marks', totalMarks);

    // Send paper structure if available (for attempt rules & marks)
    if (paperStructureData) {
        formData.append('paper_structure', JSON.stringify(paperStructureData));
    }
    // Send exam structure for precise marks/question info
    if (examStructureData) {
        formData.append('exam_structure', JSON.stringify(examStructureData));
    }

    // Show loading
    showLoading(true);

    try {
        const response = await fetch('/api/evaluate', {
            method: 'POST',
            body: formData
        });

        const data = await response.json();

        if (data.success) {
            storeLastFileEvaluationContext({
                evaluationId: data.evaluation_id,
                studentName,
                subject,
                questionText,
                keywords,
                totalMarks,
                modelFileName: modelFile ? modelFile.name : '',
                studentFileName: studentFile ? studentFile.name : '',
                paperFileName: document.getElementById('paperFile').files[0]?.name || ''
            });
            showToast('Evaluation completed successfully!', 'success');
            setTimeout(() => {
                window.location.href = `/dashboard/${data.evaluation_id}`;
            }, 1000);
        } else {
            showToast('Evaluation failed: ' + (data.error || 'Unknown error'), 'error');
            showLoading(false);
        }
    } catch (error) {
        showToast('Network error: ' + error.message, 'error');
        showLoading(false);
    }
}

// ============================================================
// FILE HANDLING
// ============================================================

/**
 * Handle file selection and display selected file name
 */
function handleFileSelect(input, type) {
    const file = input.files[0];
    if (file) {
        markFileModeDirty();

        const selectedDiv = document.getElementById(`${type}FileSelected`);
        const nameSpan = document.getElementById(`${type}FileName`);
        nameSpan.textContent = `${file.name} (${formatFileSize(file.size)})`;
        selectedDiv.style.display = 'flex';

        // Enable analyze button for question paper
        if (type === 'paper') {
            const btn = document.getElementById('analyzePaperBtn');
            if (btn) {
                btn.disabled = false;
                btn.classList.add('active');
            }
        }

        // Enable See Extracted Text button for student answer
        if (type === 'student') {
            const btn = document.getElementById('analyzeAnswerBtn');
            if (btn) {
                btn.disabled = false;
                btn.classList.add('active');
            }
        }

        // Enable See Extracted Text button for model answer
        if (type === 'model') {
            const btn = document.getElementById('analyzeModelBtn');
            if (btn) {
                btn.disabled = false;
                btn.classList.add('active');
            }
        }
    }
}

/**
 * Format file size in human-readable format
 */
function formatFileSize(bytes) {
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1048576) return (bytes / 1024).toFixed(1) + ' KB';
    return (bytes / 1048576).toFixed(1) + ' MB';
}

// Drag and drop support
document.addEventListener('DOMContentLoaded', () => {
    const dropZones = document.querySelectorAll('.drop-zone');

    dropZones.forEach(zone => {
        zone.addEventListener('dragover', (e) => {
            e.preventDefault();
            zone.classList.add('drag-over');
        });

        zone.addEventListener('dragleave', () => {
            zone.classList.remove('drag-over');
        });

        zone.addEventListener('drop', (e) => {
            e.preventDefault();
            zone.classList.remove('drag-over');
            const input = zone.querySelector('input[type="file"]');
            input.files = e.dataTransfer.files;
            const type = input.id === 'modelFile' ? 'model' :
                         input.id === 'paperFile' ? 'paper' : 'student';
            handleFileSelect(input, type);
        });
    });

    initializeDashboardReturnFlow();
    bindFileModeDirtyTracking();
});

function initializeDashboardReturnFlow() {
    const params = new URLSearchParams(window.location.search);
    const fromDashboard = params.get('from') === 'dashboard';
    const evaluationId = params.get('evaluation_id');
    const requestedMode = params.get('mode');

    if (requestedMode === 'file' || fromDashboard) {
        switchMode('file');
    }

    if (fromDashboard && evaluationId) {
        dashboardReturnContext = { evaluationId };
        updateDashboardReturnUI();
    }
}

function bindFileModeDirtyTracking() {
    const trackInputIds = [
        'fileStudentName',
        'fileSubject',
        'fileQuestionText',
        'fileKeywords',
        'fileTotalMarks',
        'paperFile',
        'modelFile',
        'studentFile'
    ];

    trackInputIds.forEach((id) => {
        const el = document.getElementById(id);
        if (!el) return;
        el.addEventListener('input', markFileModeDirty);
        el.addEventListener('change', markFileModeDirty);
    });
}

function markFileModeDirty() {
    if (!dashboardReturnContext || fileModeDirty) return;
    fileModeDirty = true;
    updateDashboardReturnUI();
}

function updateDashboardReturnUI() {
    const panel = document.getElementById('dashboardReturnPanel');
    const status = document.getElementById('dashboardReturnStatus');
    const backBtn = document.getElementById('backToDashboardBtn');
    const previousFilesText = document.getElementById('previousFilesText');

    if (!panel || !status || !backBtn || !previousFilesText) return;

    if (!dashboardReturnContext) {
        panel.style.display = 'none';
        return;
    }

    panel.style.display = 'block';

    const lastContext = getLastFileEvaluationContext();
    if (lastContext && String(lastContext.evaluationId) === String(dashboardReturnContext.evaluationId)) {
        const files = [
            lastContext.paperFileName ? `Question paper: ${lastContext.paperFileName}` : null,
            lastContext.modelFileName ? `Model answer: ${lastContext.modelFileName}` : null,
            lastContext.studentFileName ? `Student answer: ${lastContext.studentFileName}` : null
        ].filter(Boolean);

        previousFilesText.textContent = files.length > 0
            ? `Previously evaluated files: ${files.join(' | ')}`
            : 'No previous file details found for this evaluation.';
    } else {
        previousFilesText.textContent = 'Re-check selected files here. If you make changes, run evaluation again.';
    }

    if (fileModeDirty) {
        status.textContent = 'Detected changes in upload inputs. Click "Upload & Evaluate" to evaluate again.';
        backBtn.disabled = true;
        backBtn.style.opacity = '0.6';
        backBtn.style.cursor = 'not-allowed';
    } else {
        status.textContent = 'No changes detected. You can return to the same evaluation dashboard.';
        backBtn.disabled = false;
        backBtn.style.opacity = '1';
        backBtn.style.cursor = 'pointer';
    }
}

function goBackToDashboard() {
    if (!dashboardReturnContext || fileModeDirty) {
        showToast('Inputs changed. Click Upload & Evaluate to re-run evaluation.', 'info');
        return;
    }
    window.location.href = `/dashboard/${dashboardReturnContext.evaluationId}`;
}

function storeLastFileEvaluationContext(context) {
    try {
        const payload = {
            ...context,
            timestamp: Date.now()
        };
        sessionStorage.setItem('lastFileEvaluationContext', JSON.stringify(payload));
    } catch (e) {
        // Ignore storage failures.
    }
}

function getLastFileEvaluationContext() {
    try {
        const raw = sessionStorage.getItem('lastFileEvaluationContext');
        return raw ? JSON.parse(raw) : null;
    } catch (e) {
        return null;
    }
}

// ============================================================
// DEMO DATA
// ============================================================

/**
 * Load demo data for quick testing
 */
function loadDemoData() {
    // Switch to manual mode
    switchMode('manual');

    // Fill in student info
    document.getElementById('studentName').value = 'John Doe';
    document.getElementById('subject').value = 'Biology';

    // Fill in Question 1
    const firstBlock = document.querySelector('.question-block[data-question="1"]');
    firstBlock.querySelector('.question-text').value = 'Explain the process of photosynthesis.';
    firstBlock.querySelector('.model-answer').value = 'Photosynthesis is the process by which green plants and some other organisms use sunlight to synthesize nutrients from carbon dioxide and water. Photosynthesis in plants generally involves the green pigment chlorophyll and generates oxygen as a by-product. The process takes place primarily in the leaves, within the chloroplasts. Light energy is absorbed by chlorophyll and used to convert carbon dioxide and water into glucose and oxygen. The overall equation is: 6CO2 + 6H2O + light energy → C6H12O6 + 6O2.';
    firstBlock.querySelector('.student-answer').value = 'Photosynthesis is how plants make their food. Plants use sunlight and water to create glucose. The process happens in the leaves where chlorophyll absorbs light. Carbon dioxide from the air is also used. Oxygen is released as a byproduct of this process.';
    firstBlock.querySelector('.keywords').value = 'sunlight, chlorophyll, carbon dioxide, glucose, oxygen, chloroplast, leaves, water';
    firstBlock.querySelector('.max-marks').value = '10';

    // Add Question 2
    addQuestion();
    const secondBlock = document.querySelector('.question-block[data-question="2"]');
    secondBlock.querySelector('.question-text').value = 'What is osmosis?';
    secondBlock.querySelector('.model-answer').value = 'Osmosis is the movement of water molecules through a selectively permeable membrane from a region of lower solute concentration to a region of higher solute concentration. This process is passive, meaning it does not require energy input. Osmosis is crucial for maintaining cell turgor pressure in plants and for the proper functioning of cells in all living organisms. Examples include water absorption by plant roots and the functioning of kidney tubules.';
    secondBlock.querySelector('.student-answer').value = 'Osmosis is when water moves through a membrane. It goes from where there is less salt to where there is more salt. Plants use osmosis to absorb water from the soil through their roots.';
    secondBlock.querySelector('.keywords').value = 'water, membrane, concentration, passive, selectively permeable, solute';
    secondBlock.querySelector('.max-marks').value = '10';

    // Add Question 3
    addQuestion();
    const thirdBlock = document.querySelector('.question-block[data-question="3"]');
    thirdBlock.querySelector('.question-text').value = 'Describe the structure of DNA.';
    thirdBlock.querySelector('.model-answer').value = 'DNA (Deoxyribonucleic Acid) is a double-stranded helix composed of nucleotides. Each nucleotide consists of a phosphate group, a deoxyribose sugar, and a nitrogenous base. The four nitrogenous bases are adenine (A), thymine (T), guanine (G), and cytosine (C). Adenine pairs with thymine through two hydrogen bonds, while guanine pairs with cytosine through three hydrogen bonds. The two strands run antiparallel to each other and are connected by these hydrogen bonds between complementary base pairs. The structure was discovered by Watson and Crick in 1953.';
    thirdBlock.querySelector('.student-answer').value = 'DNA looks like a twisted ladder called a double helix. It is made up of units called nucleotides. Each nucleotide has a sugar, phosphate, and a base. The bases are A, T, G, and C. A pairs with T and G pairs with C.';
    thirdBlock.querySelector('.keywords').value = 'double helix, nucleotide, adenine, thymine, guanine, cytosine, hydrogen bonds, deoxyribose, phosphate';
    thirdBlock.querySelector('.max-marks').value = '10';

    showToast('Demo data loaded! Click "Run AI Evaluation" to proceed.', 'info');
}

// ============================================================
// UI UTILITIES
// ============================================================

/**
 * Show/hide loading overlay
 */
function showLoading(show) {
    document.getElementById('loadingOverlay').style.display = show ? 'flex' : 'none';
}

/**
 * Show a toast notification
 */
function showToast(message, type = 'info') {
    const container = document.getElementById('toastContainer');
    const icons = {
        success: 'bi-check-circle-fill',
        error: 'bi-exclamation-triangle-fill',
        info: 'bi-info-circle-fill'
    };

    const toast = document.createElement('div');
    toast.className = `toast-notification toast-${type}`;
    toast.innerHTML = `
        <i class="bi ${icons[type] || icons.info}" style="font-size: 1.2rem;"></i>
        <span>${message}</span>
    `;

    container.appendChild(toast);

    // Auto-remove after 5 seconds
    setTimeout(() => {
        toast.style.opacity = '0';
        toast.style.transform = 'translateX(20px)';
        toast.style.transition = 'all 0.3s ease';
        setTimeout(() => toast.remove(), 300);
    }, 5000);
}

// ============================================================
// QUESTION PAPER ANALYZER
// ============================================================

let paperStructureData = null;
let examStructureData = null;

/**
 * Upload and analyze question paper
 */
async function analyzePaper() {
    const paperFile = document.getElementById('paperFile').files[0];
    if (!paperFile) {
        showToast('Please upload a question paper file first.', 'error');
        return;
    }

    const btn = document.getElementById('analyzePaperBtn');
    const originalHTML = btn.innerHTML;
    btn.innerHTML = '<i class="bi bi-hourglass-split me-1"></i> Analyzing...';
    btn.disabled = true;

    const formData = new FormData();
    formData.append('question_paper_file', paperFile);

    try {
        const response = await fetch('/api/analyze-paper', {
            method: 'POST',
            body: formData
        });

        const data = await response.json();

        if (data.success) {
            paperStructureData = data.structure;
            examStructureData = data.exam_structure || null;
            showToast('Question paper analyzed successfully!', 'success');
            showStructureModal(data.structure);

            // Enable Question Structure button
            const qsBtn = document.getElementById('questionStructureBtn');
            if (qsBtn) {
                qsBtn.disabled = false;
                qsBtn.classList.add('active');
            }

            // Enable Student Attempts button if answer is also available
            if (answerStructureData) {
                const saBtn = document.getElementById('studentAttemptsBtn');
                if (saBtn) {
                    saBtn.disabled = false;
                    saBtn.classList.add('active');
                }
            }

            // Auto-fill marks from structure
            _autoFillMarksFromStructure(data.structure);
        } else {
            showToast('Analysis failed: ' + (data.error || 'Unknown error'), 'error');
        }
    } catch (error) {
        showToast('Network error: ' + error.message, 'error');
    } finally {
        btn.innerHTML = originalHTML;
        btn.disabled = false;
        btn.classList.add('active');
    }
}

/**
 * Show the structure modal with parsed data — plain tree format
 * Handles both subjective and objective (MCQ) question types dynamically.
 */
function showStructureModal(structure) {
    const content = document.getElementById('structureContent');
    const infoText = document.getElementById('structureInfoText');

    const questionKeys = Object.keys(structure);
    let totalQuestions = questionKeys.length;
    let totalSub = 0;
    let totalMCQ = 0;

    let html = '<div class="structure-tree-output">';

    questionKeys.forEach((qKey, qIdx) => {
        const q = structure[qKey];

        if (qIdx > 0) html += '\n\n';

        if (q.type === 'objective') {
            // ── Objective / MCQ rendering ──
            const mcqList = q.questions || [];
            totalMCQ += mcqList.length;

            html += `<div class="tree-q-title">${escapeHtml(qKey)}</div>`;
            html += `<div class="tree-line"> \u251c\u2500 type: objective</div>`;
            html += `<div class="tree-line"> \u251c\u2500 compulsory: ${q.compulsory ? 'true' : 'false'}</div>`;
            html += `<div class="tree-line"> \u251c\u2500 total_questions: ${q.total_questions}</div>`;
            html += `<div class="tree-line"> \u251c\u2500 marks_per_question: ${q.marks_per_question !== null && q.marks_per_question !== undefined ? q.marks_per_question : 'N/A'}</div>`;
            html += `<div class="tree-line"> \u2514\u2500 questions</div>`;

            mcqList.forEach((mcq, mIdx) => {
                const isLastQ = mIdx === mcqList.length - 1;
                const qConn = isLastQ ? '\u2514\u2500' : '\u251c\u2500';
                const qPipe = isLastQ ? '    ' : '\u2502   ';

                html += `<div class="tree-line">     ${qConn} <span class="tree-sub-label">${escapeHtml(mcq.question_number)}</span></div>`;
                html += `<div class="tree-line">     ${qPipe} \u251c\u2500 question: ${escapeHtml(mcq.question || '')}</div>`;

                const opts = mcq.options || {};
                const optKeys = Object.keys(opts);
                if (optKeys.length > 0) {
                    html += `<div class="tree-line">     ${qPipe} \u251c\u2500 options: ${optKeys.join(',')}</div>`;
                    optKeys.forEach((oKey, oIdx) => {
                        const isLastOpt = oIdx === optKeys.length - 1;
                        const oConn = isLastOpt ? '\u2514\u2500' : '\u251c\u2500';
                        html += `<div class="tree-line">     ${qPipe} \u2502   ${oConn} ${escapeHtml(oKey)}: ${escapeHtml(opts[oKey])}</div>`;
                    });
                }

                html += `<div class="tree-line">     ${qPipe} \u2514\u2500 evaluation: ${escapeHtml(mcq.evaluation_method || 'option_matching')}</div>`;
            });
        } else {
            // ── Subjective / Theory rendering ──
            const subKeys = Object.keys(q.questions || {});
            totalSub += subKeys.length;

            html += `<div class="tree-q-title">${escapeHtml(qKey)}</div>`;
            html += `<div class="tree-line"> \u251c\u2500 Total Subquestions: ${q.total_subquestions}</div>`;

            let attemptText = `${q.attempt_required}`;
            if (q.compulsory && q.total_subquestions > 1) {
                attemptText += ' (All Compulsory)';
            } else if (q.compulsory) {
                attemptText += ' (Compulsory)';
            }
            html += `<div class="tree-line"> \u251c\u2500 Attempt Required: ${attemptText}</div>`;
            html += `<div class="tree-line"> \u251c\u2500 Marks per Question: ${q.marks_per_question !== null && q.marks_per_question !== undefined ? q.marks_per_question : 'N/A'}</div>`;

            subKeys.forEach((sKey, idx) => {
                const isLast = idx === subKeys.length - 1;
                const connector = isLast ? '\u2514\u2500' : '\u251c\u2500';
                html += `<div class="tree-line"> ${connector} <span class="tree-sub-label">${escapeHtml(sKey)}</span>  ${escapeHtml(q.questions[sKey])}</div>`;
            });
        }
    });

    if (questionKeys.length === 0) {
        html += '<div class="structure-empty"><p>Could not detect question structure. The paper format may be non-standard.</p></div>';
    }

    html += '</div>';
    content.innerHTML = html;

    // Build info summary
    let infoParts = [];
    infoParts.push(totalQuestions + ' question' + (totalQuestions !== 1 ? 's' : '') + ' detected');
    if (totalSub > 0) infoParts.push(totalSub + ' sub-question' + (totalSub !== 1 ? 's' : ''));
    if (totalMCQ > 0) infoParts.push(totalMCQ + ' MCQ' + (totalMCQ !== 1 ? 's' : ''));
    infoText.textContent = infoParts.join(' \u2022 ');

    document.getElementById('structureModal').style.display = 'flex';
    document.body.style.overflow = 'hidden';
}

/**
 * Close the structure modal
 */
function closeStructureModal(event) {
    if (event && event.target !== event.currentTarget) return;
    document.getElementById('structureModal').style.display = 'none';
    document.body.style.overflow = '';
}

/**
 * Escape HTML entities to prevent XSS
 */
function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

// ============================================================
// STUDENT ANSWER ANALYZER
// ============================================================

let answerStructureData = null;
let modelStructureData = null;

/**
 * Upload and analyze student answer file
 */
async function analyzeAnswer() {
    const studentFile = document.getElementById('studentFile').files[0];
    if (!studentFile) {
        showToast('Please upload a student answer file first.', 'error');
        return;
    }

    const btn = document.getElementById('analyzeAnswerBtn');
    const originalHTML = btn.innerHTML;
    btn.innerHTML = '<i class="bi bi-hourglass-split me-1"></i> Extracting...';
    btn.disabled = true;

    const formData = new FormData();
    formData.append('student_answer_file', studentFile);

    try {
        const response = await fetch('/api/analyze-answer', {
            method: 'POST',
            body: formData
        });

        const data = await response.json();

        if (data.success) {
            answerStructureData = data.structure;
            showToast('Student answer extracted successfully!', 'success');
            showAnswerTextModal(data.structure, data.summary);

            // Enable Student Attempts button if paper structure is also available
            if (paperStructureData) {
                const saBtn = document.getElementById('studentAttemptsBtn');
                if (saBtn) {
                    saBtn.disabled = false;
                    saBtn.classList.add('active');
                }
            }
        } else {
            showToast('Extraction failed: ' + (data.error || 'Unknown error'), 'error');
        }
    } catch (error) {
        showToast('Network error: ' + error.message, 'error');
    } finally {
        btn.innerHTML = originalHTML;
        btn.disabled = false;
        btn.classList.add('active');
    }
}

/**
 * Show the answer text modal with extracted structure — plain tree format
 */
function showAnswerTextModal(structure, summary) {
    const content = document.getElementById('answerTextContent');
    const infoText = document.getElementById('answerTextInfoText');

    const questionKeys = Object.keys(structure);
    let totalQ = questionKeys.length;
    let totalAns = 0;

    let html = '<div class="structure-tree-output">';

    questionKeys.forEach((qKey, qIdx) => {
        const q = structure[qKey];
        const answers = q.answers || {};
        const ansKeys = Object.keys(answers);
        totalAns += ansKeys.length;

        if (qIdx > 0) html += '\n\n';
        html += `<div class="tree-q-title">${escapeHtml(qKey)}</div>`;
        html += `<div class="tree-line"> \u251c\u2500 Sub-answers: ${q.total_sub_answers}</div>`;

        ansKeys.forEach((aKey, idx) => {
            const isLast = idx === ansKeys.length - 1;
            const connector = isLast ? '\u2514\u2500' : '\u251c\u2500';
            const ansText = answers[aKey] || '';
            // Show full answer text (wrap long text in a scrollable block)
            html += `<div class="tree-line"> ${connector} <span class="tree-sub-label">${escapeHtml(aKey)}</span>  <span class="tree-answer-text">${escapeHtml(ansText)}</span></div>`;
        });
    });

    if (questionKeys.length === 0) {
        html += '<div class="structure-empty"><p>Could not detect answer structure. The file format may be non-standard.</p></div>';
    }

    html += '</div>';
    content.innerHTML = html;

    let infoParts = [];
    infoParts.push(totalQ + ' question' + (totalQ !== 1 ? 's' : '') + ' detected');
    infoParts.push(totalAns + ' answer' + (totalAns !== 1 ? 's' : '') + ' extracted');
    infoText.textContent = infoParts.join(' \u2022 ');

    document.getElementById('answerTextModal').style.display = 'flex';
    document.body.style.overflow = 'hidden';
}

/**
 * Close the answer text modal
 */
function closeAnswerTextModal(event) {
    if (event && event.target !== event.currentTarget) return;
    document.getElementById('answerTextModal').style.display = 'none';
    document.body.style.overflow = '';
}

// ============================================================
// MODEL ANSWER ANALYZER
// ============================================================

/**
 * Upload and analyze model answer file
 */
async function analyzeModelAnswer() {
    const modelFile = document.getElementById('modelFile').files[0];
    if (!modelFile) {
        showToast('Please upload a model answer file first.', 'error');
        return;
    }

    const btn = document.getElementById('analyzeModelBtn');
    const originalHTML = btn.innerHTML;
    btn.innerHTML = '<i class="bi bi-hourglass-split me-1"></i> Extracting...';
    btn.disabled = true;

    const formData = new FormData();
    formData.append('model_answer_file', modelFile);

    try {
        const response = await fetch('/api/analyze-model', {
            method: 'POST',
            body: formData
        });

        const data = await response.json();

        if (data.success) {
            modelStructureData = data.structure;
            showToast('Model answer extracted successfully!', 'success');
            showModelTextModal(data.structure, data.summary);
        } else {
            showToast('Extraction failed: ' + (data.error || 'Unknown error'), 'error');
        }
    } catch (error) {
        showToast('Network error: ' + error.message, 'error');
    } finally {
        btn.innerHTML = originalHTML;
        btn.disabled = false;
        btn.classList.add('active');
    }
}

/**
 * Show the model answer text modal with extracted structure
 */
function showModelTextModal(structure, summary) {
    const content = document.getElementById('modelTextContent');
    const infoText = document.getElementById('modelTextInfoText');

    const questionKeys = Object.keys(structure);
    let totalQ = questionKeys.length;
    let totalAns = 0;

    let html = '<div class="structure-tree-output">';

    questionKeys.forEach((qKey, qIdx) => {
        const q = structure[qKey];
        const answers = q.answers || {};
        const ansKeys = Object.keys(answers);
        totalAns += ansKeys.length;

        if (qIdx > 0) html += '\n\n';
        html += `<div class="tree-q-title">${escapeHtml(qKey)}</div>`;
        html += `<div class="tree-line"> \u251c\u2500 Sub-answers: ${q.total_sub_answers}</div>`;

        ansKeys.forEach((aKey, idx) => {
            const isLast = idx === ansKeys.length - 1;
            const connector = isLast ? '\u2514\u2500' : '\u251c\u2500';
            const ansText = answers[aKey] || '';
            html += `<div class="tree-line"> ${connector} <span class="tree-sub-label">${escapeHtml(aKey)}</span>  <span class="tree-answer-text">${escapeHtml(ansText)}</span></div>`;
        });
    });

    if (questionKeys.length === 0) {
        html += '<div class="structure-empty"><p>Could not detect answer structure. The file format may be non-standard.</p></div>';
    }

    html += '</div>';
    content.innerHTML = html;

    let infoParts = [];
    infoParts.push(totalQ + ' question' + (totalQ !== 1 ? 's' : '') + ' detected');
    infoParts.push(totalAns + ' answer' + (totalAns !== 1 ? 's' : '') + ' extracted');
    infoText.textContent = infoParts.join(' \u2022 ');

    document.getElementById('modelTextModal').style.display = 'flex';
    document.body.style.overflow = 'hidden';
}

function closeModelTextModal(event) {
    if (event && event.target !== event.currentTarget) return;
    document.getElementById('modelTextModal').style.display = 'none';
    document.body.style.overflow = '';
}

// ============================================================
// QUESTION STRUCTURE SUMMARY (Hierarchical View)
// ============================================================

/**
 * Show a concise hierarchical summary of the question paper structure.
 * Shows: main questions, sub-questions count, marks, attempt rules, MCQs.
 */
function showQuestionStructureSummary() {
    if (!examStructureData && !paperStructureData) {
        showToast('Please analyze the question paper first.', 'error');
        return;
    }

    const content = document.getElementById('questionStructureContent');
    const infoText = document.getElementById('questionStructureInfoText');
    const schema = examStructureData;

    if (!schema || !schema.questions || schema.questions.length === 0) {
        content.innerHTML = '<div class="structure-empty"><p>No structure detected.</p></div>';
        infoText.textContent = '';
        document.getElementById('questionStructureModal').style.display = 'flex';
        document.body.style.overflow = 'hidden';
        return;
    }

    let html = '<div class="qs-summary">';

    // Attempt rules banner
    const rules = schema.attempt_rules || {};
    if (rules.compulsory_questions && rules.compulsory_questions.length > 0 || rules.attempt_from_questions && rules.attempt_from_questions.length > 0) {
        html += '<div class="qs-rules-banner">';
        html += '<div class="qs-rules-title"><i class="bi bi-info-circle me-1"></i> Attempt Rules</div>';
        if (rules.compulsory_questions && rules.compulsory_questions.length > 0) {
            html += `<div class="qs-rules-item"><strong>Compulsory:</strong> ${rules.compulsory_questions.map(q => escapeHtml(q)).join(', ')}</div>`;
        }
        if (rules.attempt_required_from_section && rules.attempt_from_questions && rules.attempt_from_questions.length > 0) {
            html += `<div class="qs-rules-item"><strong>Attempt any ${escapeHtml(rules.attempt_required_from_section)}</strong> from ${rules.attempt_from_questions.map(q => escapeHtml(q)).join(', ')}</div>`;
        }
        html += '</div>';
    }

    let totalMCQ = 0;
    let totalSubQ = 0;

    schema.questions.forEach(q => {
        html += '<div class="qs-card">';
        html += '<div class="qs-card-header">';
        html += `<span class="qs-q-label">${escapeHtml(q.question_number)}</span>`;

        if (q.question_type === 'objective') {
            html += '<span class="qs-badge qs-badge-mcq">MCQ</span>';
            totalMCQ += q.total_subquestions || 0;
        } else {
            html += '<span class="qs-badge qs-badge-desc">Descriptive</span>';
            totalSubQ += q.total_subquestions || 0;
        }

        html += `<span class="qs-marks">${q.total_marks || 'N/A'} marks</span>`;
        html += '</div>';

        html += '<div class="qs-card-body">';

        if (q.question_type === 'objective') {
            html += `<div class="qs-detail"><i class="bi bi-list-ol"></i> ${q.total_subquestions} MCQs</div>`;
            html += `<div class="qs-detail"><i class="bi bi-award"></i> ${q.marks_per_subquestion || 1} mark${(q.marks_per_subquestion || 1) !== 1 ? 's' : ''} each</div>`;
            if (q.attempt_required === q.total_subquestions) {
                html += '<div class="qs-detail qs-rule"><i class="bi bi-exclamation-circle"></i> <span class="qs-badge qs-badge-compulsory">All Compulsory</span></div>';
            }
        } else {
            html += `<div class="qs-detail"><i class="bi bi-list-nested"></i> ${q.total_subquestions} sub-question${q.total_subquestions !== 1 ? 's' : ''}</div>`;

            if (q.attempt_required < q.total_subquestions) {
                html += `<div class="qs-detail qs-rule"><i class="bi bi-exclamation-circle"></i> Attempt any <strong>${q.attempt_required}</strong> of ${q.total_subquestions}</div>`;
            } else if (q.total_subquestions > 1) {
                html += '<div class="qs-detail qs-rule"><i class="bi bi-exclamation-circle"></i> <span class="qs-badge qs-badge-compulsory">All Compulsory</span></div>';
            }

            if (q.marks_per_subquestion) {
                html += `<div class="qs-detail"><i class="bi bi-award"></i> ${q.marks_per_subquestion} mark${q.marks_per_subquestion !== 1 ? 's' : ''} per sub-question</div>`;
            }
        }

        // List sub-questions
        const subs = q.subquestions || [];
        if (subs.length > 0 && q.question_type !== 'objective') {
            html += '<div class="qs-subs">';
            subs.forEach(s => {
                const text = s.question_text || '';
                const preview = text.length > 80 ? text.substring(0, 80) + '...' : text;
                html += `<div class="qs-sub-item"><span class="qs-sub-label">${escapeHtml(s.subquestion_label)}</span> ${escapeHtml(preview)}</div>`;
            });
            html += '</div>';
        }

        html += '</div></div>';
    });

    html += '</div>';
    content.innerHTML = html;

    const qCount = schema.questions.length;
    let infoParts = [`${qCount} main question${qCount !== 1 ? 's' : ''}`];
    if (totalSubQ > 0) infoParts.push(`${totalSubQ} sub-questions`);
    if (totalMCQ > 0) infoParts.push(`${totalMCQ} MCQs`);
    if (schema.total_marks) infoParts.push(`Total: ${schema.total_marks} marks`);
    infoText.textContent = infoParts.join(' \u2022 ');

    document.getElementById('questionStructureModal').style.display = 'flex';
    document.body.style.overflow = 'hidden';
}

function closeQuestionStructureModal(event) {
    if (event && event.target !== event.currentTarget) return;
    document.getElementById('questionStructureModal').style.display = 'none';
    document.body.style.overflow = '';
}

// ============================================================
// STUDENT ATTEMPTS MATCHING
// ============================================================

/**
 * Show which questions the student attempted, mapped to question paper structure.
 */
async function showStudentAttempts() {
    if (!paperStructureData) {
        showToast('Please analyze the question paper first (View Structure).', 'error');
        return;
    }
    if (!answerStructureData) {
        showToast('Please extract the student answer first (See Extracted Text).', 'error');
        return;
    }

    const btn = document.getElementById('studentAttemptsBtn');
    const originalHTML = btn.innerHTML;
    btn.innerHTML = '<i class="bi bi-hourglass-split me-1"></i> Matching...';
    btn.disabled = true;

    try {
        const formData = new FormData();
        formData.append('paper_structure', JSON.stringify(paperStructureData));
        formData.append('answer_structure', JSON.stringify(answerStructureData));

        const response = await fetch('/api/match-attempts', {
            method: 'POST',
            body: formData
        });

        const data = await response.json();

        if (data.success) {
            showStudentAttemptsModal(data.matched);
        } else {
            showToast('Matching failed: ' + (data.error || 'Unknown error'), 'error');
        }
    } catch (error) {
        showToast('Network error: ' + error.message, 'error');
    } finally {
        btn.innerHTML = originalHTML;
        btn.disabled = false;
        btn.classList.add('active');
    }
}

/**
 * Render the Student Attempts modal.
 */
function showStudentAttemptsModal(matched) {
    const content = document.getElementById('studentAttemptsContent');
    const infoText = document.getElementById('studentAttemptsInfoText');

    const questions = matched.questions || [];
    let html = '<div class="qs-summary">';

    questions.forEach(q => {
        html += '<div class="qs-card">';
        html += '<div class="qs-card-header">';
        html += `<span class="qs-q-label">${escapeHtml(q.question_key)}</span>`;

        if (q.type === 'objective') {
            html += `<span class="qs-badge qs-badge-mcq">MCQ</span>`;
        }

        const statusClass = q.attempted_count >= q.attempt_required ? 'qs-badge-ok' : 'qs-badge-warn';
        html += `<span class="qs-badge ${statusClass}">${q.attempted_count}/${q.attempt_required} attempted</span>`;

        if (q.max_marks_for_question) {
            html += `<span class="qs-marks">${q.max_marks_for_question} marks</span>`;
        }
        html += '</div>';

        html += '<div class="qs-card-body">';

        // Show attempt rule
        if (q.attempt_rule) {
            html += `<div class="qs-detail qs-rule"><i class="bi bi-exclamation-circle"></i> Rule: <strong>${escapeHtml(q.attempt_rule)}</strong></div>`;
        }

        // Sub-attempts
        const subs = q.sub_attempts || [];
        if (subs.length > 0) {
            html += '<div class="qs-subs">';
            subs.forEach(s => {
                const icon = s.attempted
                    ? '<i class="bi bi-check-circle-fill text-success"></i>'
                    : '<i class="bi bi-x-circle text-danger"></i>';
                const qText = s.question_text || '';
                const preview = qText.length > 80 ? qText.substring(0, 80) + '...' : qText;
                html += `<div class="qs-sub-item">${icon} <span class="qs-sub-label">${escapeHtml(s.sub_label)}</span> ${escapeHtml(preview)}`;
                if (s.marks) html += ` <span class="qs-sub-marks">[${s.marks}m]</span>`;
                html += '</div>';
            });
            html += '</div>';
        }

        html += '</div></div>';
    });

    if (questions.length === 0) {
        html += '<div class="structure-empty"><p>No matching attempts found.</p></div>';
    }

    html += '</div>';
    content.innerHTML = html;

    infoText.textContent = `${matched.total_attempted || 0} sub-questions attempted \u2022 ${matched.total_marks_possible || 0} marks possible`;

    document.getElementById('studentAttemptsModal').style.display = 'flex';
    document.body.style.overflow = 'hidden';
}

function closeStudentAttemptsModal(event) {
    if (event && event.target !== event.currentTarget) return;
    document.getElementById('studentAttemptsModal').style.display = 'none';
    document.body.style.overflow = '';
}

// ============================================================
// AUTO-FILL MARKS FROM STRUCTURE
// ============================================================

/**
 * Auto-fill the max marks field based on paper structure.
 */
function _autoFillMarksFromStructure(structure) {
    // Use examStructureData if available for total marks calculation
    if (examStructureData && examStructureData.total_marks) {
        const marksInput = document.getElementById('fileTotalMarks');
        marksInput.value = examStructureData.total_marks;

        const hint = document.getElementById('marksAutoHint');
        if (hint) hint.style.display = 'inline';
        return;
    }

    // Fallback: sum up marks from raw structure
    const questionKeys = Object.keys(structure).filter(k => k !== '_meta');
    if (questionKeys.length === 0) return;

    let totalMarks = 0;
    for (const qKey of questionKeys) {
        const q = structure[qKey];
        if (q.type === 'objective') {
            const count = q.total_questions || 0;
            const per = q.marks_per_question || 1;
            totalMarks += count * per;
        } else {
            const attemptReq = q.attempt_required || q.total_subquestions || 1;
            const perMark = q.marks_per_question || 0;
            totalMarks += attemptReq * perMark;
        }
    }

    if (totalMarks > 0) {
        const marksInput = document.getElementById('fileTotalMarks');
        marksInput.value = totalMarks;

        const hint = document.getElementById('marksAutoHint');
        if (hint) hint.style.display = 'inline';
    }
}
