/**
 * Dashboard JavaScript
 * AI Answer Evaluation System
 *
 * Handles:
 * - Loading evaluation data from API
 * - Rendering score summary cards
 * - Creating Chart.js visualizations (bar, pie, radar, horizontal bar)
 * - Displaying question-wise analysis with score bars
 * - PDF export functionality
 */

// ============================================================
// CHART.JS GLOBAL DEFAULTS
// ============================================================
Chart.defaults.color = '#9CA3AF';
Chart.defaults.borderColor = 'rgba(255, 255, 255, 0.08)';
Chart.defaults.font.family = "'Inter', sans-serif";

// Chart color palette
const CHART_COLORS = {
    primary: '#6C63FF',
    accent: '#00D4AA',
    info: '#40C4FF',
    warning: '#FFB300',
    danger: '#FF5252',
    success: '#00C853',
    purple: '#AB47BC',
    pink: '#FF4081'
};

const CHART_GRADIENTS = [
    CHART_COLORS.primary,
    CHART_COLORS.accent,
    CHART_COLORS.info,
    CHART_COLORS.warning,
    CHART_COLORS.danger,
    CHART_COLORS.success,
    CHART_COLORS.purple,
    CHART_COLORS.pink
];

// ============================================================
// DATA LOADING
// ============================================================

let evaluationData = null;

/**
 * Load evaluation data from API and render everything
 */
async function loadDashboard() {
    try {
        const response = await fetch(`/api/evaluation/${EVALUATION_ID}`);
        const data = await response.json();

        if (data.success) {
            evaluationData = data.evaluation;
            renderDashboard(evaluationData);
        } else {
            showError('Failed to load evaluation data: ' + data.error);
        }
    } catch (error) {
        showError('Network error: ' + error.message);
    } finally {
        document.getElementById('loadingDashboard').style.display = 'none';
    }
}

function showError(message) {
    document.getElementById('dashboardTitle').textContent = 'Error';
    document.getElementById('dashboardSubtitle').textContent = message;
}

// ============================================================
// DASHBOARD RENDERING
// ============================================================

/**
 * Render all dashboard components
 */
function renderDashboard(data) {
    try {
        sessionStorage.setItem('lastDashboardContext', JSON.stringify({
            evaluationId: EVALUATION_ID,
            studentName: data.student_name || 'Anonymous',
            subject: data.subject || '',
            timestamp: Date.now()
        }));
    } catch (e) {
        // Ignore storage failures (private mode / browser restrictions).
    }

    // Update header
    document.getElementById('dashboardTitle').textContent =
        `Results: ${data.student_name}`;
    document.getElementById('dashboardSubtitle').textContent =
        `${data.subject || 'General'} | Evaluated on ${data.created_at}`;

    // Render components
    renderScoreSummary(data);
    renderMarksChart(data.questions);
    renderDistributionChart(data.questions);
    renderRadarChart(data.questions);
    renderComponentChart(data.questions);
    renderQuestionResults(data.questions);
}

// ============================================================
// SCORE SUMMARY CARDS
// ============================================================

function renderScoreSummary(data) {
    const container = document.getElementById('scoreSummary');
    const pct = data.percentage || 0;

    const scoreClass = pct >= 80 ? 'score-excellent' :
        pct >= 60 ? 'score-good' :
            pct >= 40 ? 'score-average' : 'score-poor';

    const gradeClass = data.grade && data.grade.startsWith('A') ? 'grade-A' :
        data.grade && data.grade.startsWith('B') ? 'grade-B' :
            data.grade && data.grade.startsWith('C') ? 'grade-C' : 'grade-F';

    container.innerHTML = `
        <div class="glass-card score-card stagger-item">
            <div class="grade-badge ${gradeClass}">${data.grade || 'F'}</div>
            <div class="score-card-label">Grade</div>
        </div>
        <div class="glass-card score-card stagger-item">
            <div class="score-card-value ${scoreClass}">
                ${(data.total_marks || 0).toFixed(1)}/${data.max_marks || 0}
            </div>
            <div class="score-card-label">Total Marks</div>
        </div>
        <div class="glass-card score-card stagger-item">
            <div class="score-card-value ${scoreClass}">${pct.toFixed(1)}%</div>
            <div class="score-card-label">Percentage</div>
        </div>
        <div class="glass-card score-card stagger-item">
            <div class="score-card-value" style="color: var(--text-primary);">
                ${data.questions ? data.questions.length : 0}
            </div>
            <div class="score-card-label">Questions</div>
        </div>
    `;
}

// ============================================================
// CHART: MARKS PER QUESTION (Bar Chart)
// ============================================================

function renderMarksChart(questions) {
    const ctx = document.getElementById('marksChart').getContext('2d');

    const labels = questions.map((q, i) => `Q${q.question_number || i + 1}`);
    const obtained = questions.map(q => q.obtained_marks || 0);
    const maxMarks = questions.map(q => q.max_marks || 10);

    new Chart(ctx, {
        type: 'bar',
        data: {
            labels: labels,
            datasets: [
                {
                    label: 'Obtained Marks',
                    data: obtained,
                    backgroundColor: CHART_GRADIENTS.slice(0, questions.length),
                    borderColor: CHART_GRADIENTS.slice(0, questions.length),
                    borderWidth: 1,
                    borderRadius: 6,
                    barPercentage: 0.6
                },
                {
                    label: 'Maximum Marks',
                    data: maxMarks,
                    backgroundColor: 'rgba(255, 255, 255, 0.05)',
                    borderColor: 'rgba(255, 255, 255, 0.15)',
                    borderWidth: 1,
                    borderRadius: 6,
                    barPercentage: 0.6
                }
            ]
        },
        options: {
            responsive: true,
            plugins: {
                legend: {
                    position: 'top',
                    labels: { padding: 15 }
                }
            },
            scales: {
                y: {
                    beginAtZero: true,
                    grid: { color: 'rgba(255,255,255,0.04)' }
                },
                x: {
                    grid: { display: false }
                }
            }
        }
    });
}

// ============================================================
// CHART: SCORE DISTRIBUTION (Pie/Doughnut Chart)
// ============================================================

function renderDistributionChart(questions) {
    const ctx = document.getElementById('distributionChart').getContext('2d');

    // Categorize scores
    let excellent = 0, good = 0, average = 0, poor = 0;
    questions.forEach(q => {
        const score = q.final_score || 0;
        if (score >= 80) excellent++;
        else if (score >= 60) good++;
        else if (score >= 40) average++;
        else poor++;
    });

    new Chart(ctx, {
        type: 'doughnut',
        data: {
            labels: ['Excellent (80%+)', 'Good (60-79%)', 'Average (40-59%)', 'Poor (<40%)'],
            datasets: [{
                data: [excellent, good, average, poor],
                backgroundColor: [
                    CHART_COLORS.success,
                    CHART_COLORS.info,
                    CHART_COLORS.warning,
                    CHART_COLORS.danger
                ],
                borderColor: '#0A0E1A',
                borderWidth: 3,
                hoverOffset: 10
            }]
        },
        options: {
            responsive: true,
            cutout: '60%',
            plugins: {
                legend: {
                    position: 'bottom',
                    labels: {
                        padding: 15,
                        usePointStyle: true,
                        pointStyle: 'circle'
                    }
                }
            }
        }
    });
}

// ============================================================
// CHART: WRITING ANALYSIS (Radar Chart)
// ============================================================

function renderRadarChart(questions) {
    const ctx = document.getElementById('radarChart').getContext('2d');

    // Average scores across descriptive questions only (MCQs don't have meaningful criteria)
    const descriptiveQs = questions.filter(q => q.question_type !== 'objective');
    const avgScores = {
        semantic: 0, keyword: 0, grammar: 0, writing: 0, relevance: 0
    };

    descriptiveQs.forEach(q => {
        avgScores.semantic += q.semantic_score || 0;
        avgScores.keyword += q.keyword_score || 0;
        avgScores.grammar += q.grammar_score || 0;
        avgScores.writing += q.writing_quality_score || 0;
        avgScores.relevance += q.relevance_score || 0;
    });

    const count = Math.max(descriptiveQs.length, 1);
    Object.keys(avgScores).forEach(key => {
        avgScores[key] = (avgScores[key] / count).toFixed(1);
    });

    new Chart(ctx, {
        type: 'radar',
        data: {
            labels: ['Semantic\nSimilarity', 'Keyword\nMatching', 'Grammar', 'Writing\nQuality', 'Relevance'],
            datasets: [{
                label: 'Average Score (%)',
                data: [avgScores.semantic, avgScores.keyword, avgScores.grammar,
                avgScores.writing, avgScores.relevance],
                borderColor: CHART_COLORS.primary,
                backgroundColor: 'rgba(108, 99, 255, 0.15)',
                borderWidth: 2,
                pointBackgroundColor: CHART_COLORS.primary,
                pointBorderColor: '#fff',
                pointBorderWidth: 1,
                pointRadius: 5,
                pointHoverRadius: 7
            }]
        },
        options: {
            responsive: true,
            scales: {
                r: {
                    beginAtZero: true,
                    max: 100,
                    ticks: {
                        stepSize: 20,
                        color: '#6B7280',
                        backdropColor: 'transparent'
                    },
                    grid: { color: 'rgba(255,255,255,0.06)' },
                    pointLabels: {
                        color: '#9CA3AF',
                        font: { size: 11 }
                    }
                }
            },
            plugins: {
                legend: {
                    position: 'top',
                    labels: { padding: 15 }
                }
            }
        }
    });
}

// ============================================================
// CHART: COMPONENT SCORES (Horizontal Bar)
// ============================================================

function renderComponentChart(questions) {
    const ctx = document.getElementById('componentChart').getContext('2d');

    // Average component scores (descriptive questions only)
    const descriptiveQs = questions.filter(q => q.question_type !== 'objective');
    const components = ['Semantic', 'Keyword', 'Grammar', 'Writing', 'Relevance'];
    const avgData = [0, 0, 0, 0, 0];

    descriptiveQs.forEach(q => {
        avgData[0] += q.semantic_score || 0;
        avgData[1] += q.keyword_score || 0;
        avgData[2] += q.grammar_score || 0;
        avgData[3] += q.writing_quality_score || 0;
        avgData[4] += q.relevance_score || 0;
    });

    const count = Math.max(descriptiveQs.length, 1);
    avgData.forEach((val, i) => avgData[i] = (val / count).toFixed(1));

    new Chart(ctx, {
        type: 'bar',
        data: {
            labels: components,
            datasets: [{
                label: 'Average Score (%)',
                data: avgData,
                backgroundColor: [
                    CHART_COLORS.primary,
                    CHART_COLORS.accent,
                    CHART_COLORS.info,
                    CHART_COLORS.warning,
                    CHART_COLORS.success
                ],
                borderWidth: 0,
                borderRadius: 6,
                barPercentage: 0.5
            }]
        },
        options: {
            indexAxis: 'y',
            responsive: true,
            plugins: {
                legend: { display: false }
            },
            scales: {
                x: {
                    beginAtZero: true,
                    max: 100,
                    grid: { color: 'rgba(255,255,255,0.04)' }
                },
                y: {
                    grid: { display: false }
                }
            }
        }
    });
}

// ============================================================
// QUESTION-WISE RESULTS
// ============================================================

function renderQuestionResults(questions) {
    const container = document.getElementById('questionResults');

    let html = '';
    questions.forEach((q, index) => {
        const score = q.final_score || 0;
        const scoreClass = score >= 80 ? 'score-excellent' :
            score >= 60 ? 'score-good' :
                score >= 40 ? 'score-average' : 'score-poor';

        const scoreBg = score >= 80 ? 'rgba(0, 200, 83, 0.15)' :
            score >= 60 ? 'rgba(64, 196, 255, 0.15)' :
                score >= 40 ? 'rgba(255, 179, 0, 0.15)' : 'rgba(255, 82, 82, 0.15)';

        const isMCQ = q.question_type === 'objective';
        const mcqCorrect = isMCQ && q.detailed_metrics && q.detailed_metrics.is_correct;

        html += `
        <div class="glass-card question-result-card stagger-item">
            <div class="question-result-header">
                <h3 class="question-result-title">
                    <i class="bi ${isMCQ ? 'bi-check-circle' : 'bi-chat-left-text'} me-2" style="color: var(--primary-light);"></i>
                    Question ${q.question_number || index + 1}
                    ${isMCQ ? '<span class="mcq-type-badge">MCQ</span>' : ''}
                </h3>
                <span class="question-result-score ${scoreClass}"
                      style="background: ${scoreBg}; border: 1px solid currentColor;">
                    ${(q.obtained_marks || 0).toFixed(1)}/${q.max_marks || 10} (${score.toFixed(1)}%)
                </span>
            </div>

            ${q.question_text && q.question_text !== `Question ${q.question_number}` ?
                `<p style="color: var(--text-secondary); font-style: italic; margin-bottom: 1rem;">
                    <strong>Q:</strong> ${q.question_text}
                </p>` : ''}

            ${isMCQ ? `
            <!-- MCQ Result: simple correct/wrong display -->
            <div class="mcq-result-box ${mcqCorrect ? 'mcq-correct' : 'mcq-incorrect'}">
                <div class="mcq-result-icon">${mcqCorrect ? '✓' : '✗'}</div>
                <div class="mcq-result-text">
                    <span class="mcq-result-label">${mcqCorrect ? 'Correct' : 'Incorrect'}</span>
                    <span class="mcq-result-detail">
                        Model: <strong>${q.detailed_metrics && q.detailed_metrics.model_option ? q.detailed_metrics.model_option.toUpperCase() : (q.model_answer || 'N/A')}</strong>
                        &nbsp;|&nbsp;
                        Student: <strong>${q.detailed_metrics && q.detailed_metrics.student_option ? q.detailed_metrics.student_option.toUpperCase() : (q.student_answer || 'N/A')}</strong>
                    </span>
                </div>
            </div>
            ` : `
            <!-- Score Bars (descriptive questions only) -->
            <div class="row">
                <div class="col-md-8 mx-auto">
                    ${renderScoreBar('Conceptual Knowledge', getConceptualKnowledgeScore(q))}
                </div>
            </div>
            <div class="row">
                <div class="col-md-6">
                    ${renderScoreBar('Semantic Similarity', q.semantic_score)}
                    ${renderScoreBar('Keyword Coverage', q.keyword_score)}
                    ${renderScoreBar('Relevance', q.relevance_score)}
                </div>
                <div class="col-md-6">
                    ${renderScoreBar('Grammar', q.grammar_score)}
                    ${renderScoreBar('Writing Quality', q.writing_quality_score)}
                    ${renderScoreBar('Originality', 100 - (q.plagiarism_score || 0))}
                </div>
            </div>

            <!-- Keywords Section -->
            ${renderKeywords(q.keywords, q.detailed_metrics)}
            `}

            <!-- Feedback Section -->
            ${q.feedback ? `
            <div class="feedback-box">
                <div class="feedback-title">
                    <i class="bi bi-lightbulb"></i> AI Feedback
                </div>
                <div class="feedback-text">${q.feedback}</div>
            </div>
            ` : ''}

            <!-- Expandable Answer Comparison -->
            <details style="margin-top: 1rem;">
                <summary style="cursor: pointer; color: var(--primary-light); font-weight: 600; font-size: 0.9rem;">
                    <i class="bi bi-eye me-1"></i> View Answer Comparison
                </summary>
                <div class="row mt-3">
                    <div class="col-md-6">
                        <div style="background: rgba(0,212,170,0.05); border: 1px solid rgba(0,212,170,0.15); border-radius: 8px; padding: 1rem;">
                            <strong style="color: var(--accent); font-size: 0.85rem;">Model Answer:</strong>
                            <p style="font-size: 0.85rem; color: var(--text-secondary); margin-top: 0.5rem; margin-bottom: 0;">
                                ${q.model_answer || 'N/A'}
                            </p>
                        </div>
                    </div>
                    <div class="col-md-6">
                        <div style="background: rgba(108,99,255,0.05); border: 1px solid rgba(108,99,255,0.15); border-radius: 8px; padding: 1rem;">
                            <strong style="color: var(--primary-light); font-size: 0.85rem;">Student Answer:</strong>
                            <p style="font-size: 0.85rem; color: var(--text-secondary); margin-top: 0.5rem; margin-bottom: 0;">
                                ${q.student_answer || 'N/A'}
                            </p>
                        </div>
                    </div>
                </div>
            </details>
        </div>
        `;
    });

    container.innerHTML = html;
}

/**
 * Render a single score bar
 */
function renderScoreBar(name, score) {
    score = score || 0;
    const barClass = score >= 80 ? 'excellent' :
        score >= 60 ? 'good' :
            score >= 40 ? 'average' : 'poor';

    return `
    <div class="score-bar-container">
        <div class="score-bar-label">
            <span class="score-bar-name">${name}</span>
            <span class="score-bar-value">${score.toFixed(1)}%</span>
        </div>
        <div class="score-bar">
            <div class="score-bar-fill ${barClass}" style="width: ${score}%;"></div>
        </div>
    </div>
    `;
}

/**
 * Conceptual knowledge is sourced from concept-priority signal when available.
 * Falls back to semantic score for older evaluations.
 */
function getConceptualKnowledgeScore(question) {
    const conceptSignal = question?.detailed_metrics?.concept_priority?.concept_signal;
    if (typeof conceptSignal === 'number' && !Number.isNaN(conceptSignal)) {
        return Math.max(0, Math.min(100, conceptSignal));
    }
    return question?.semantic_score || 0;
}

/**
 * Render keyword tags
 */
function renderKeywords(keywords, metrics) {
    if (!keywords || keywords.length === 0) return '';

    let matchedKeywords = [];
    let missedKeywords = [];
    let partialKeywords = [];

    if (metrics && metrics.keyword) {
        matchedKeywords = metrics.keyword.matched || [];
        missedKeywords = metrics.keyword.missed || [];
        partialKeywords = metrics.keyword.partial_matches || [];
    }

    if (matchedKeywords.length === 0 && missedKeywords.length === 0 && keywords.length > 0) {
        // Just show the keywords list
        return `
        <div style="margin-top: 0.8rem;">
            <span style="color: var(--text-muted); font-size: 0.8rem; font-weight: 600;">Keywords:</span>
            ${keywords.map(k => `<span class="tag-keyword tag-matched">${k}</span>`).join('')}
        </div>
        `;
    }

    return `
    <div style="margin-top: 0.8rem;">
        <span style="color: var(--text-muted); font-size: 0.8rem; font-weight: 600;">Keywords:</span>
        ${matchedKeywords.map(k => `<span class="tag-keyword tag-matched">✓ ${k}</span>`).join('')}
        ${partialKeywords.map(k => `<span class="tag-keyword tag-partial">~ ${k}</span>`).join('')}
        ${missedKeywords.map(k => `<span class="tag-keyword tag-missed">✗ ${k}</span>`).join('')}
    </div>
    `;
}

// ============================================================
// PDF EXPORT
// ============================================================

function exportPDF() {
    window.open(`/api/export-pdf/${EVALUATION_ID}`, '_blank');
}

function goToUploadReview() {
    const params = new URLSearchParams({
        from: 'dashboard',
        mode: 'file',
        evaluation_id: String(EVALUATION_ID)
    });
    window.location.href = `/upload?${params.toString()}`;
}

// ============================================================
// INITIALIZE
// ============================================================

document.addEventListener('DOMContentLoaded', loadDashboard);
