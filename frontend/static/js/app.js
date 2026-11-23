/**
 * CodePulse AI  -  Professional Client Controller
 * Handles Code Analysis, Dynamic Sandboxed Execution, Interactive Issue Selection,
 * AI Fixation, Real Backend Verification, Side-by-Side Diff, and Report Comparisons.
 */
class CodePulseApp {
    constructor() {
        this.currentAnalysis = null;
        this.originalAnalysis = null;
        this.originalCode = '';
        this.candidateFixedCode = '';
        this.selectedIssueIds = new Set();
        this.executionResult = null;
        this.reportComparison = null;
        this.activeFilter = 'ALL';
        this.selectedExportFormat = 'pdf';
        this.isComparisonExport = false;

        // Platform Expansion State (Auth, Projects, GitHub, Repository Intelligence)
        this.currentUser = null;
        this.connectedAccounts = [];
        this.projectsList = [];
        this.githubRepos = [];
        this.selectedGhRepo = null;
        this.activeProjectDetail = null;
        this.activeAnalysisId = null;
        this.activeProjectFileFilter = null;
        this.pollTimer = null;

        this.initEditorEvents();
        this.initFontScale();
        this.initPlatformAuth();
    }

    // 1. Editor & Line Number Handlers
    initEditorEvents() {
        const textarea = document.getElementById('code-input');
        const lineNumbers = document.getElementById('line-numbers');
        const charCount = document.getElementById('char-count');
        const lineCount = document.getElementById('line-count');

        if (!textarea) return;

        const updateStats = () => {
            const val = textarea.value;
            const lines = val.split('\n');
            const numLines = lines.length;
            charCount.innerText = `${val.length} characters`;
            lineCount.innerText = `${numLines} line${numLines !== 1 ? 's' : ''}`;

            let numStr = '';
            for (let i = 1; i <= Math.max(numLines, 14); i++) {
                numStr += i + '<br>';
            }
            lineNumbers.innerHTML = numStr;

            // Live language detection if set to auto
            const langSelect = document.getElementById('language-select');
            if (langSelect && langSelect.value === 'auto') {
                const detected = this.detectLanguageClientSide(val);
                const liveTag = document.getElementById('live-lang-tag');
                const fileTag = document.getElementById('current-filename-tag');
                if (liveTag) liveTag.innerText = `Auto: ${detected.toUpperCase()}`;
                if (fileTag && fileTag.innerText.startsWith('snippet.')) {
                    fileTag.innerText = `snippet.${this.getExt(detected)}`;
                }
            }
        };

        textarea.addEventListener('input', updateStats);
        textarea.addEventListener('scroll', () => {
            lineNumbers.scrollTop = textarea.scrollTop;
        });

        // Tab key support
        textarea.addEventListener('keydown', (e) => {
            if (e.key === 'Tab') {
                e.preventDefault();
                const start = textarea.selectionStart;
                const end = textarea.selectionEnd;
                textarea.value = textarea.value.substring(0, start) + '    ' + textarea.value.substring(end);
                textarea.selectionStart = textarea.selectionEnd = start + 4;
                updateStats();
            }
        });

        updateStats();
    }

    // -------------------------------------------------------------------------
    // Font Scale & Accessibility Controller (Standardized to Size A)
    // -------------------------------------------------------------------------
    initFontScale() {
        const savedEditorSize = localStorage.getItem('codepulse_editor_font_size') || '16';
        this.setFontScale('md', false);
        this.setEditorFontSize(savedEditorSize, false);
    }

    setFontScale(scale = 'md', save = true) {
        document.documentElement.setAttribute('data-font-scale', 'md');

        // Maintain active class on size A toggle buttons
        document.querySelectorAll('.btn-font-toggle').forEach(btn => {
            if (btn.getAttribute('data-scale') === 'md') {
                btn.classList.add('active');
            } else {
                btn.classList.remove('active');
            }
        });

        if (save) {
            try {
                localStorage.setItem('codepulse_font_scale', 'md');
            } catch (e) {
                console.warn('Unable to persist font scale:', e);
            }
        }
    }

    setEditorFontSize(px, save = true) {
        let size = parseInt(px, 10);
        if (isNaN(size) || size < 12 || size > 26) size = 16;

        document.documentElement.style.setProperty('--editor-font-size', `${size}px`);

        // Synchronize both editor toolbar and profile page select dropdowns
        const editorSelect = document.getElementById('editor-font-size-select');
        const profileSelect = document.getElementById('profile-editor-font-size-select');
        if (editorSelect) editorSelect.value = String(size);
        if (profileSelect) profileSelect.value = String(size);

        if (save) {
            try {
                localStorage.setItem('codepulse_editor_font_size', String(size));
            } catch (e) {
                console.warn('Unable to persist editor font size:', e);
            }
        }
    }

    // Client-Side Fast Heuristic Detector
    detectLanguageClientSide(code) {
        if (!code || !code.trim()) return 'python';
        const str = code.trim();

        const scores = {
            python: 0,
            javascript: 0,
            java: 0,
            cpp: 0,
            c: 0,
            sql: 0
        };

        // SQL / PostgreSQL / MySQL / SQLite
        if (/\b(SELECT\s+.*?\s+FROM|INSERT\s+INTO\s+\w+|UPDATE\s+\w+\s+SET|DELETE\s+FROM\s+\w+)\b/i.test(str)) scores.sql += 60;
        if (/\b(CREATE\s+(TABLE|FUNCTION|PROCEDURE|VIEW|INDEX|DATABASE|TRIGGER)|ALTER\s+TABLE|DROP\s+(TABLE|DATABASE|VIEW|INDEX))\b/i.test(str)) scores.sql += 60;
        if (/\b(PRIMARY\s+KEY|FOREIGN\s+KEY|REFERENCES\s+\w+|VARCHAR|TIMESTAMPTZ|PLPGSQL|LANGUAGE\s+PLPGSQL|SERIAL\s+PRIMARY\s+KEY)\b/i.test(str)) scores.sql += 50;
        if (/^\s*--(.*?)$/m.test(str)) scores.sql += 35;
        if (/\b(BEGIN\s+TRANSACTION|COMMIT;|ROLLBACK;|RETURNS\s+(SETOF|TABLE|VOID|TRIGGER)|END;\s*\$\$\s*LANGUAGE)\b/i.test(str)) scores.sql += 50;

        // Python / Django / Flask / FastAPI
        if (/^\s*def\s+[a-zA-Z_]\w*\s*\(.*?\):/m.test(str)) scores.python += 50;
        if (/^\s*class\s+[a-zA-Z_]\w*(\(.*?\))?:/m.test(str) && !str.includes('{')) scores.python += 40;
        if (/^\s*(from\s+[\w.]+\s+import\s+[\w.*, ]+|import\s+[\w., ]+)/m.test(str)) scores.python += 40;
        if (/\b(elif|except|self|__init__|__name__|None|True|False)\b/.test(str)) scores.python += 30;
        if (/@(app\.(route|get|post|put|delete)|router\.|csrf_exempt|classmethod|staticmethod|property|login_required)\b/.test(str)) scores.python += 45;
        if (/\b(django|flask|fastapi|sqlalchemy|pymongo|pydantic|render_template_string|render_template|models\.Model|models\.CharField)\b/.test(str)) scores.python += 45;

        // JavaScript / TypeScript / React / Node.js / MongoDB
        if (/\b(const|let|var)\s+([a-zA-Z_$][\w$]*|\{[^}]+\}|\[[^\]]+\])\s*=/.test(str)) scores.javascript += 50;
        if (/function\s+[a-zA-Z_$][\w$]*\s*\(|=>\s*\{|=>/.test(str)) scores.javascript += 45;
        if (/\bimport\s+.*?from\s+['"][^'"]+['"]/.test(str)) scores.javascript += 45;
        if (/\b(document\.|window\.|console\.(log|warn|error)|addEventListener|querySelector|getElementById)\b/.test(str)) scores.javascript += 50;
        if (/\b(useState|useEffect|useContext|useReducer|useCallback|useMemo|useRef|dangerouslySetInnerHTML)\b/.test(str)) scores.javascript += 55;
        if (/\b(module\.exports|export\s+default|export\s+const|require\(["'])/.test(str)) scores.javascript += 45;
        if (/\b(express\(\)|app\.(use|get|post|put|delete)\(|mongoose\.model|mongoose\.Schema|jwt\.sign|\$where)\b/.test(str)) scores.javascript += 50;
        if (str.includes('===') || str.includes('!==')) scores.javascript += 35;
        if (/<\/?([A-Z]\w+|div|span|button|input|section|main|p|h[1-6])(\s+[^>]*)?>/.test(str) && str.includes('class')) scores.javascript += 35;

        // Java / Spring
        if (/\bpublic\s+(final\s+|abstract\s+)?class\s+\w+/.test(str)) scores.java += 60;
        if (/public\s+static\s+void\s+main\s*\(\s*String\s*(\[\s*\]|\.\.\.)\s*\w+\s*\)/.test(str)) scores.java += 65;
        if (/System\.out\.print|System\.err\.print/.test(str)) scores.java += 50;
        if (/^\s*package\s+[a-zA-Z0-9_.]+;/m.test(str)) scores.java += 50;
        if (/^\s*import\s+java\.|^\s*import\s+org\.springframework/m.test(str)) scores.java += 45;
        if (/@(SpringBootApplication|RestController|Service|Repository|Autowired|Override|GetMapping|PostMapping)\b/.test(str)) scores.java += 50;

        // C++
        if (/#include\s+<(iostream|vector|memory|string|map|algorithm|thread|mutex)>/.test(str)) scores.cpp += 60;
        if (/std::cout|std::cin|std::endl|std::string|std::make_unique|std::vector/.test(str)) scores.cpp += 55;
        if (/\b(namespace\s+\w+|template\s*<|nullptr|constexpr|std::|std::shared_ptr|std::unique_ptr)\b/.test(str)) scores.cpp += 50;
        if (/using namespace std;|cout\s*<<|cin\s*>>/.test(str)) scores.cpp += 50;

        // C
        if (/#include\s+<(stdio\.h|stdlib\.h|string\.h|unistd\.h|stdbool\.h|pthread\.h)>/.test(str)) scores.c += 55;
        if (/\b(printf|scanf|malloc|calloc|realloc|free|strcpy|strlen|strncpy|fopen|fgets)\s*\(/.test(str)) scores.c += 40;
        if (/\bint\s+main\s*\(\s*(void|int\s+argc)?/.test(str)) scores.c += 30;

        // Balance host vs embedded SQL
        const maxHost = Math.max(scores.python, scores.javascript, scores.java, scores.cpp, scores.c);
        if (maxHost >= 60 && scores.sql < 100) {
            if (scores.python >= 40) scores.sql = Math.min(scores.sql, scores.python - 10);
            else if (scores.javascript >= 40) scores.sql = Math.min(scores.sql, scores.javascript - 10);
            else if (scores.java >= 40) scores.sql = Math.min(scores.sql, scores.java - 10);
        }

        let bestLang = 'python';
        let maxScore = 0;
        for (const [lang, score] of Object.entries(scores)) {
            if (score > maxScore) {
                maxScore = score;
                bestLang = lang;
            }
        }

        return maxScore >= 20 ? bestLang : 'python';
    }

    onLanguageChange(lang) {
        const liveTag = document.getElementById('live-lang-tag');
        const fileTag = document.getElementById('current-filename-tag');
        const textarea = document.getElementById('code-input');

        if (lang === 'auto') {
            const detected = this.detectLanguageClientSide(textarea ? textarea.value : '');
            if (liveTag) liveTag.innerText = `Auto: ${detected.toUpperCase()}`;
            if (fileTag && fileTag.innerText.startsWith('snippet.')) {
                fileTag.innerText = `snippet.${this.getExt(detected)}`;
            }
        } else {
            if (liveTag) liveTag.innerText = lang.toUpperCase();
            if (fileTag && fileTag.innerText.startsWith('snippet.')) {
                fileTag.innerText = `snippet.${this.getExt(lang)}`;
            }
        }
    }

    // 2. Tab Switcher
    switchTab(tab) {
        const pasteBtn = document.getElementById('tab-paste');
        const uploadBtn = document.getElementById('tab-upload');
        const pasteArea = document.getElementById('paste-area');
        const uploadArea = document.getElementById('upload-area');

        if (tab === 'paste') {
            pasteBtn.classList.add('active');
            uploadBtn.classList.remove('active');
            pasteArea.classList.remove('hidden');
            uploadArea.classList.add('hidden');
        } else {
            uploadBtn.classList.add('active');
            pasteBtn.classList.remove('active');
            uploadArea.classList.remove('hidden');
            pasteArea.classList.add('hidden');
        }
    }

    // 3. Sample Code Loader
    async loadSample(sampleKey) {
        try {
            const res = await fetch(`/api/sample/${sampleKey}`);
            const data = await res.json();
            if (data.code) {
                const textarea = document.getElementById('code-input');
                textarea.value = data.code;
                
                const langMap = {
                    sql: 'sql',
                    react: 'javascript',
                    node_mongo: 'javascript',
                    django_flask: 'python',
                    python: 'python',
                    javascript: 'javascript',
                    java: 'java',
                    c: 'c',
                    cpp: 'cpp'
                };
                const targetLang = langMap[sampleKey] || sampleKey;
                const langSelect = document.getElementById('language-select');
                if (langSelect) langSelect.value = targetLang;

                const fileTag = document.getElementById('current-filename-tag');
                if (fileTag) fileTag.innerText = `sample_${sampleKey}.${this.getExt(sampleKey)}`;

                textarea.dispatchEvent(new Event('input'));
                this.showToast(`Loaded ${sampleKey.toUpperCase().replace(/_/g, ' ')} demonstration code.`);
            }
        } catch (err) {
            this.showToast('Failed to load sample code.', 'error');
        }
    }

    getExt(lang) {
        const map = {
            python: 'py',
            java: 'java',
            c: 'c',
            cpp: 'cpp',
            javascript: 'js',
            sql: 'sql',
            react: 'jsx',
            node_mongo: 'js',
            django_flask: 'py'
        };
        return map[lang] || 'txt';
    }

    // 4. File Upload Handler
    handleFileUpload(e) {
        const file = e.target.files[0];
        if (!file) return;

        if (file.size > 1024 * 1024) {
            this.showToast('File size exceeds 1MB limit.', 'error');
            return;
        }

        const reader = new FileReader();
        reader.onload = (event) => {
            const textarea = document.getElementById('code-input');
            textarea.value = event.target.result;
            document.getElementById('current-filename-tag').innerText = file.name;
            document.getElementById('upload-status').innerText = `Loaded: ${file.name} (${(file.size / 1024).toFixed(1)} KB)`;
            this.switchTab('paste');
            textarea.dispatchEvent(new Event('input'));
            this.showToast(`File ${file.name} uploaded successfully.`);
        };
        reader.readAsText(file);
    }

    // 5. Standalone Execute Code Action
    async executeCode() {
        const textarea = document.getElementById('code-input');
        const code = textarea.value.trim();
        let language = document.getElementById('language-select').value;
        const filename = document.getElementById('current-filename-tag').innerText || 'snippet.py';

        if (!code) {
            this.showToast('Please enter or upload source code to execute.', 'error');
            return;
        }

        if (language === 'auto') {
            language = this.detectLanguageClientSide(code);
        }

        this.showToast(` Initializing isolated sandboxed execution (${language.toUpperCase()})...`);
        try {
            const res = await fetch('/api/execute', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    source_code: code,
                    language: language,
                    filename: filename
                })
            });
            const data = await res.json();
            if (res.ok && data.status === 'success') {
                this.renderExecutionOutput(data.execution);
                this.showToast('Execution finished.');
            } else {
                throw new Error(data.message || 'Execution error');
            }
        } catch (err) {
            this.showToast(`Execution failed: ${err.message}`, 'error');
        }
    }

    // 6. Start Analysis Execution (Analyze or Analyze + Run)
    async startAnalysis(runCode = true) {
        const textarea = document.getElementById('code-input');
        const code = textarea.value.trim();
        const language = document.getElementById('language-select').value;
        const enableAi = document.getElementById('ai-toggle').checked;
        const filename = document.getElementById('current-filename-tag').innerText || 'snippet.py';

        if (!code) {
            this.showToast('Please enter or upload source code to analyze.', 'error');
            return;
        }

        this.originalCode = code;

        // Show clean loading state
        document.getElementById('input-card').classList.add('hidden');
        document.getElementById('loading-card').classList.remove('hidden');
        document.getElementById('results-container').classList.add('hidden');
        document.getElementById('execution-card').classList.add('hidden');
        document.getElementById('ai-fix-preview-card').classList.add('hidden');
        document.getElementById('comparison-dashboard-card').classList.add('hidden');

        this.runStepAnimation();

        const endpoint = runCode ? '/api/analyze-and-run' : '/api/analyze';

        try {
            const response = await fetch(endpoint, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    source_code: code,
                    filename: filename,
                    language: language,
                    enable_ai: enableAi
                })
            });

            const resultData = await response.json();

            if (response.ok && resultData.status === 'success') {
                this.currentAnalysis = resultData.analysis;
                this.originalAnalysis = resultData.analysis;
                
                // Automatically select all issues initially
                this.selectedIssueIds.clear();
                if (this.currentAnalysis.issues) {
                    this.currentAnalysis.issues.forEach(i => this.selectedIssueIds.add(i.id));
                }

                setTimeout(() => {
                    this.renderResults(this.currentAnalysis);
                }, 700);
            } else {
                throw new Error(resultData.message || 'Analysis failed');
            }
        } catch (err) {
            document.getElementById('loading-card').classList.add('hidden');
            document.getElementById('input-card').classList.remove('hidden');
            this.showToast(`Error: ${err.message}`, 'error');
        }
    }

    // Progress Animation
    runStepAnimation() {
        const steps = ['step-1', 'step-2', 'step-3', 'step-4', 'step-5'];
        const labels = [
            '1. Language identification & syntax validation...',
            '2. Multi-engine static analysis & heuristic scanning...',
            '3. Sandboxed compilation & dynamic execution...',
            '4. Complexity metrics & quality scoring...',
            '5. Machine learning & AI recommendation engine...'
        ];

        steps.forEach((id) => {
            const el = document.getElementById(id);
            if (el) el.className = 'step-row';
        });

        let idx = 0;
        const stepInterval = setInterval(() => {
            if (idx < steps.length) {
                const cur = document.getElementById(steps[idx]);
                if (cur) cur.classList.add('active');
                document.getElementById('loading-step-text').innerText = labels[idx];
                if (idx > 0) {
                    const prev = document.getElementById(steps[idx - 1]);
                    if (prev) {
                        prev.classList.remove('active');
                        prev.classList.add('done');
                    }
                }
                idx++;
            } else {
                clearInterval(stepInterval);
            }
        }, 300);
    }

    // 7. Render Execution Terminal Output
    renderExecutionOutput(exec) {
        if (!exec) return;
        const card = document.getElementById('execution-card');
        card.classList.remove('hidden');

        const statusBadge = document.getElementById('exec-status-badge');
        statusBadge.innerText = exec.status;
        statusBadge.className = 'status-badge';
        if (exec.status === 'SUCCESS') statusBadge.classList.add('success');
        else if (exec.status === 'TIMEOUT') statusBadge.classList.add('timeout');
        else statusBadge.classList.add('failed');

        document.getElementById('exec-time-badge').innerText = `${exec.execution_time}s`;
        document.getElementById('exec-code-badge').innerText = `Exit: ${exec.exit_code}`;

        document.getElementById('exec-stdout-content').innerText = exec.stdout || '// No standard output produced.';

        const stderrBlock = document.getElementById('exec-stderr-block');
        if (exec.stderr && exec.stderr.trim()) {
            stderrBlock.classList.remove('hidden');
            document.getElementById('exec-stderr-content').innerText = exec.stderr;
        } else {
            stderrBlock.classList.add('hidden');
        }

        const compileBlock = document.getElementById('exec-compile-block');
        if (exec.compilation_output && exec.compilation_output.trim() && exec.status === 'COMPILATION_ERROR') {
            compileBlock.classList.remove('hidden');
            document.getElementById('exec-compile-content').innerText = exec.compilation_output;
        } else {
            compileBlock.classList.add('hidden');
        }

        card.scrollIntoView({ behavior: 'smooth' });
    }

    // 8. Render Results Dashboard
    renderResults(data) {
        document.getElementById('loading-card').classList.add('hidden');
        document.getElementById('results-container').classList.remove('hidden');

        if (data.execution) {
            this.renderExecutionOutput(data.execution);
        }

        const summary = data.summary;
        const metrics = data.metrics;
        const issues = data.issues;

        // Quality Score & Donut Animation
        const score = summary.quality_score;
        this.animateCounter('score-val', score, 900);
        
        const circle = document.getElementById('score-circle-bar');
        const offset = 301.59 - (301.59 * score) / 100;
        circle.style.strokeDashoffset = offset;

        if (score >= 80) circle.style.stroke = '#10b981';
        else if (score >= 60) circle.style.stroke = '#0ea5e9';
        else if (score >= 40) circle.style.stroke = '#f59e0b';
        else circle.style.stroke = '#ef4444';

        const gradePill = document.getElementById('grade-pill');
        gradePill.innerText = `GRADE ${summary.score_grade}`;
        document.getElementById('verdict-text').innerText = summary.verdict;

        // Telemetry stats
        this.animateCounter('stat-loc', metrics.lines_of_code, 700);
        document.getElementById('stat-cc').innerText = metrics.cyclomatic_complexity || '1.0';
        document.getElementById('stat-mi').innerText = metrics.maintainability_index || '85.0';
        this.animateCounter('stat-total-issues', issues.length, 700);

        // Severity Distribution
        this.renderSeverityDistribution(summary);

        // ML Model Prediction Telemetry
        if (data.ml_prediction && data.ml_prediction.predicted_label) {
            const ml = data.ml_prediction;
            const labelEl = document.getElementById('ml-predicted-label');
            const pctEl = document.getElementById('ml-risk-pct');
            const barEl = document.getElementById('ml-risk-bar');
            
            labelEl.innerText = ml.predicted_label.replace(/_/g, ' ');
            const riskPct = Math.round((ml.risk_score || 0.1) * 100);
            pctEl.innerText = `${riskPct}%`;
            barEl.style.width = `${Math.max(5, riskPct)}%`;

            if (riskPct >= 60) {
                pctEl.style.color = '#ef4444';
                barEl.style.background = '#ef4444';
            } else if (riskPct >= 30) {
                pctEl.style.color = '#f59e0b';
                barEl.style.background = '#f59e0b';
            } else {
                pctEl.style.color = '#10b981';
                barEl.style.background = '#10b981';
            }
        }

        // Code Architecture & Purpose
        if (data.code_purpose) {
            const cp = data.code_purpose;
            const langBadge = document.getElementById('code-detected-lang-badge');
            if (langBadge) langBadge.innerText = (data.language || 'UNKNOWN').toUpperCase();

            const titleEl = document.getElementById('code-purpose-title');
            if (titleEl && cp.purpose_title) titleEl.innerText = cp.purpose_title;

            const subEl = document.getElementById('code-domain-runtime');
            if (subEl) subEl.innerText = `Domain: ${cp.domain || 'Software Engineering'} | Target Runtime: ${cp.target_runtime || 'Standard'}`;

            const descEl = document.getElementById('code-purpose-desc');
            if (descEl && cp.description) descEl.innerText = cp.description;

            const capBox = document.getElementById('code-capabilities-list');
            if (capBox && cp.capabilities && cp.capabilities.length > 0) {
                capBox.innerHTML = cp.capabilities.map(c => `<span class="cap-tag">${this.escapeHtml(c)}</span>`).join('');
            }
        }

        // Actionable Remediation & Refactoring Roadmap
        if (data.refactoring_roadmap) {
            const rm = data.refactoring_roadmap;
            const subEl = document.getElementById('roadmap-diagnostic-sub');
            if (subEl) subEl.innerText = `Diagnostic: ${rm.total_defects_count || 0} issues detected | Current Score: ${score}/100`;

            const urgencyBadge = document.getElementById('roadmap-urgency-badge');
            if (urgencyBadge) {
                const urg = (rm.action_urgency || '').toUpperCase();
                urgencyBadge.className = 'urgency-pill';
                if (urg.includes('LOW')) {
                    urgencyBadge.innerText = 'LOW RISK';
                    urgencyBadge.classList.add('low');
                } else if (urg.includes('URGENT')) {
                    urgencyBadge.innerText = 'CRITICAL URGENCY';
                    urgencyBadge.classList.add('urgent');
                } else {
                    urgencyBadge.innerText = 'ACTION RECOMMENDED';
                }
            }

            const gainPill = document.getElementById('roadmap-score-gain');
            if (gainPill) gainPill.innerText = `Target: ${rm.projected_score || 100}/100`;

            const diagText = document.getElementById('roadmap-diagnostic-text');
            if (diagText) diagText.innerText = rm.diagnostic_summary || 'Evaluating code health drivers.';

            const stepsContainer = document.getElementById('roadmap-steps-list');
            if (stepsContainer && rm.refactoring_steps) {
                stepsContainer.innerHTML = rm.refactoring_steps.map(s => `
                    <div class="step-card">
                        <div class="step-number">${s.step}</div>
                        <div class="step-main">
                            <div class="step-top-line">
                                <span class="step-title-text">${this.escapeHtml(s.title)}</span>
                                <span class="step-gain-badge">${this.escapeHtml(s.expected_gain)}</span>
                            </div>
                            <div class="step-problem"><strong>Problem / Root Cause:</strong> ${this.escapeHtml(s.problem)}</div>
                            <div class="step-solution"><strong>Required Change:</strong> ${this.escapeHtml(s.solution)} &bull; <em>Target: ${this.escapeHtml(s.target)}</em></div>
                        </div>
                    </div>
                `).join('');
            }
        }

        // AI Executive Summary
        if (data.ai_summary && data.ai_summary.executive_summary) {
            document.getElementById('ai-exec-summary').innerText = data.ai_summary.executive_summary;
        }

        // Render Issue Cards with Interactive Checkboxes
        this.renderIssues(issues);
        this.updateSelectedCountTag();

        document.getElementById('results-container').scrollIntoView({ behavior: 'smooth' });
    }

    renderSeverityDistribution(summary) {
        const total = Math.max(1, summary.total_issues);
        const setBar = (id, countId, count) => {
            const bar = document.getElementById(id);
            const countEl = document.getElementById(countId);
            countEl.innerText = count;
            const pct = Math.min(100, Math.round((count / total) * 100));
            bar.style.width = `${pct}%`;
        };

        setBar('bar-critical', 'count-critical', summary.critical);
        setBar('bar-high', 'count-high', summary.high);
        setBar('bar-medium', 'count-medium', summary.medium);
        setBar('bar-low', 'count-low', summary.low);
    }

    // 9. Render Interactive Issue Findings
    renderIssues(issues) {
        const container = document.getElementById('issues-list-container');
        container.innerHTML = '';
        document.getElementById('findings-count-tag').innerText = `${issues.length} finding${issues.length !== 1 ? 's' : ''}`;

        if (!issues || issues.length === 0) {
            container.innerHTML = `
                <div class="card" style="padding: 2rem; text-align: center; color: #10b981;">
                    <h4 style="margin-bottom: 4px; font-weight: 600;">Zero Deficiencies Detected</h4>
                    <p style="color: #94a3b8; font-size: 0.85rem;">Source code satisfies all static, security, and runtime checks.</p>
                </div>
            `;
            return;
        }

        issues.forEach((iss, index) => {
            const card = document.createElement('div');
            card.className = `issue-item issue-sev-${iss.severity}`;
            card.setAttribute('data-severity', iss.severity);
            card.setAttribute('data-category', iss.category);
            card.id = `issue-card-${iss.id}`;

            const isChecked = this.selectedIssueIds.has(iss.id);
            const ai = iss.ai_analysis || {};

            card.innerHTML = `
                <div class="issue-row-header" onclick="app.onIssueRowClick(event, ${index}, ${iss.line})">
                    <div class="issue-left-meta">
                        <div class="issue-cb-wrap" onclick="event.stopPropagation()">
                            <input type="checkbox" class="issue-cb" data-id="${iss.id}" ${isChecked ? 'checked' : ''} onchange="app.onIssueSelectionChange(event, '${iss.id}')">
                        </div>
                        <span class="badge-sev ${iss.severity}">${iss.severity}</span>
                        <span class="issue-msg-text">${this.escapeHtml(iss.message)}</span>
                    </div>
                    <div class="issue-right-meta">
                        <span>Line ${iss.line}</span>
                        <span>[${iss.tool}]</span>
                        <span class="chevron-icon" id="chevron-${index}">
                            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polyline points="6 9 12 15 18 9"></polyline></svg>
                        </span>
                    </div>
                </div>
                <div class="issue-detail-panel hidden" id="issue-body-${index}">
                    <div class="snippet-display" onclick="app.jumpToLine(${iss.line})">
                        <span class="snippet-line-ref">Line ${iss.line}:</span><span class="snippet-highlight">${this.escapeHtml(iss.source || '// Source context')}</span>
                    </div>
                    <div class="remediation-box">
                        <div class="remediation-title">AI Exact Diagnosis &amp; Remediation</div>
                        <div class="remediation-point"><strong>Why it matters:</strong> ${this.escapeHtml(ai.explanation || 'Code pattern exhibits maintainability or security risks.')}</div>
                        <div class="remediation-point"><strong>Potential Impact:</strong> ${this.escapeHtml(ai.impact || 'System reliability, unhandled exceptions, or exploit surface.')}</div>
                        <div class="remediation-point"><strong>Recommended Action:</strong> ${this.escapeHtml(ai.recommendation || iss.suggested_fix || 'Refactor according to standard language practices.')}</div>
                    </div>
                </div>
            `;
            container.appendChild(card);
        });
    }

    onIssueRowClick(event, index, line) {
        this.toggleIssueAccordion(index);
        this.jumpToLine(line);
    }

    toggleIssueAccordion(index) {
        const body = document.getElementById(`issue-body-${index}`);
        const chevron = document.getElementById(`chevron-${index}`);
        if (!body) return;
        const isHidden = body.classList.contains('hidden');
        body.classList.toggle('hidden', !isHidden);
        if (chevron) {
            chevron.classList.toggle('rotated', isHidden);
        }
    }

    jumpToLine(line) {
        const textarea = document.getElementById('code-input');
        if (!textarea) return;

        const lines = textarea.value.split('\n');
        if (line > lines.length) return;

        let charPos = 0;
        for (let i = 0; i < line - 1; i++) {
            charPos += lines[i].length + 1;
        }

        const lineEnd = charPos + (lines[line - 1] ? lines[line - 1].length : 0);
        textarea.focus();
        textarea.setSelectionRange(charPos, lineEnd);

        // Scroll editor
        const lineHeight = 21;
        textarea.scrollTop = Math.max(0, (line - 4) * lineHeight);
    }

    // 10. Issue Selection Management
    selectAllIssues() {
        if (!this.currentAnalysis || !this.currentAnalysis.issues) return;
        this.currentAnalysis.issues.forEach(i => this.selectedIssueIds.add(i.id));
        document.querySelectorAll('.issue-cb').forEach(cb => cb.checked = true);
        this.updateSelectedCountTag();
    }

    deselectAllIssues() {
        this.selectedIssueIds.clear();
        document.querySelectorAll('.issue-cb').forEach(cb => cb.checked = false);
        this.updateSelectedCountTag();
    }

    onIssueSelectionChange(event, issueId) {
        if (event.target.checked) {
            this.selectedIssueIds.add(issueId);
        } else {
            this.selectedIssueIds.delete(issueId);
        }
        this.updateSelectedCountTag();
    }

    updateSelectedCountTag() {
        const tag = document.getElementById('selected-count-tag');
        if (tag) {
            tag.innerText = `${this.selectedIssueIds.size} selected`;
        }
    }

    filterIssues(filter) {
        this.activeFilter = filter;
        document.querySelectorAll('.filter-group .filter-btn').forEach(c => c.classList.remove('active'));
        if (event && event.target) event.target.classList.add('active');

        const cards = document.querySelectorAll('.issue-item');
        cards.forEach(card => {
            const sev = card.getAttribute('data-severity');
            const cat = card.getAttribute('data-category');

            if (filter === 'ALL') {
                card.classList.remove('hidden');
            } else if (filter === 'security') {
                if (cat === 'security') card.classList.remove('hidden');
                else card.classList.add('hidden');
            } else {
                if (sev === filter) card.classList.remove('hidden');
                else card.classList.add('hidden');
            }
        });
    }

    // 11. AI Fix Actions
    async fixSelectedIssues() {
        if (this.selectedIssueIds.size === 0) {
            this.showToast('Please select at least one issue to fix.', 'error');
            return;
        }

        const textarea = document.getElementById('code-input');
        const code = textarea.value;
        const language = document.getElementById('language-select').value;
        const analysisId = this.currentAnalysis ? this.currentAnalysis.analysis_id : '';

        this.showToast(` Generating verified AI fix for ${this.selectedIssueIds.size} selected issue(s)...`);

        try {
            const res = await fetch('/api/ai/fix', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    source_code: code,
                    language: language,
                    analysis_id: analysisId,
                    selected_issue_ids: Array.from(this.selectedIssueIds),
                    fix_all: false
                })
            });

            const data = await res.json();
            if (res.ok && data.status === 'success') {
                this.renderAIFixPreview(data);
                this.showToast('AI Fix and verification complete.');
            } else {
                throw new Error(data.message || 'AI Fix generation failed');
            }
        } catch (err) {
            this.showToast(`AI Fix error: ${err.message}`, 'error');
        }
    }

    async fixAllIssues() {
        const textarea = document.getElementById('code-input');
        const code = textarea.value;
        const language = document.getElementById('language-select').value;
        const analysisId = this.currentAnalysis ? this.currentAnalysis.analysis_id : '';

        this.showToast(' Generating comprehensive verified AI fix for all issues...');

        try {
            const res = await fetch('/api/ai/fix-all', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    source_code: code,
                    language: language,
                    analysis_id: analysisId
                })
            });

            const data = await res.json();
            if (res.ok && data.status === 'success') {
                this.renderAIFixPreview(data);
                this.showToast('Comprehensive AI Fix generated and verified.');
            } else {
                throw new Error(data.message || 'Fix All failed');
            }
        } catch (err) {
            this.showToast(`AI Fix error: ${err.message}`, 'error');
        }
    }

    // 12. Render AI Fix Preview & Side-by-Side Diff
    renderAIFixPreview(fixData) {
        const card = document.getElementById('ai-fix-preview-card');
        card.classList.remove('hidden');

        const fixTab = document.getElementById('wnav-fix');
        if (fixTab) fixTab.classList.remove('hidden');

        this.candidateFixedCode = fixData.candidate_fixed_code;

        // Verification Badge
        const verif = fixData.verification || {};
        const vPill = document.getElementById('verification-status-pill');
        vPill.innerText = verif.status || 'VERIFIED';
        vPill.className = 'verification-pill';
        if (verif.status === 'FAILED_VERIFICATION') vPill.classList.add('failed');
        else if (verif.status === 'PARTIALLY_VERIFIED') vPill.classList.add('partial');

        document.getElementById('verification-summary-text').innerText = verif.summary || 'Fix candidate verified by backend execution.';

        // Explanations list
        const expList = document.getElementById('fix-explanations-list');
        expList.innerHTML = '';
        if (fixData.fix_results && fixData.fix_results.length > 0) {
            fixData.fix_results.forEach(f => {
                const item = document.createElement('div');
                item.className = 'fix-exp-item';
                item.innerHTML = `
                    <div class="fix-exp-title"> ${this.escapeHtml(f.problem)}</div>
                    <div class="fix-exp-grid">
                        <div><strong>Root Cause:</strong> ${this.escapeHtml(f.root_cause)}</div>
                        <div><strong>Action:</strong> ${this.escapeHtml(f.exact_fix)}</div>
                        <div><strong>Summary:</strong> ${this.escapeHtml(f.change_summary)}</div>
                    </div>
                `;
                expList.appendChild(item);
            });
        }

        // Render Side-by-Side Diff
        this.renderDiffGrid(fixData.code_comparison);

        this.showWorkspaceTab('fix');
    }

    renderDiffGrid(codeComp) {
        const container = document.getElementById('diff-body-grid');
        container.innerHTML = '';

        if (!codeComp || !codeComp.diff_lines) {
            container.innerHTML = `<div style="padding:12px;color:#94a3b8;">No code differences detected.</div>`;
            return;
        }

        codeComp.diff_lines.forEach(row => {
            const diffRow = document.createElement('div');
            diffRow.className = `diff-row row-${row.type}`;

            const origNum = row.line_orig !== null ? row.line_orig : '';
            const fixedNum = row.line_fixed !== null ? row.line_fixed : '';

            diffRow.innerHTML = `
                <div class="diff-cell">
                    <span class="diff-num">${origNum}</span>
                    <span class="diff-text">${this.escapeHtml(row.orig_text || '')}</span>
                </div>
                <div class="diff-cell">
                    <span class="diff-num">${fixedNum}</span>
                    <span class="diff-text">${this.escapeHtml(row.fixed_text || '')}</span>
                </div>
            `;
            container.appendChild(diffRow);
        });
    }

    // Workspace Tab & Mode Switcher
    showWorkspaceTab(tab) {
        const inputCard = document.getElementById('input-card');
        const resultsContainer = document.getElementById('results-container');
        const fixCard = document.getElementById('ai-fix-preview-card');
        const compCard = document.getElementById('comparison-dashboard-card');
        const execCard = document.getElementById('execution-card');

        // Nav tabs
        ['editor', 'report', 'fix', 'comp'].forEach(t => {
            const btn = document.getElementById(`wnav-${t}`);
            if (btn) {
                if (t === tab) btn.classList.add('active');
                else btn.classList.remove('active');
            }
        });

        if (tab === 'editor') {
            inputCard.classList.remove('hidden');
            window.scrollTo({ top: 0, behavior: 'smooth' });
        } else if (tab === 'report') {
            resultsContainer.classList.remove('hidden');
            resultsContainer.scrollIntoView({ behavior: 'smooth' });
        } else if (tab === 'fix') {
            fixCard.classList.remove('hidden');
            fixCard.scrollIntoView({ behavior: 'smooth' });
        } else if (tab === 'comp') {
            compCard.classList.remove('hidden');
            compCard.scrollIntoView({ behavior: 'smooth' });
        }
    }

    // 13. Run Fixed Code Independently
    async runFixedCode() {
        if (!this.candidateFixedCode) return;
        const language = document.getElementById('language-select').value;

        this.showToast(' Running candidate fixed code in sandbox...');
        try {
            const res = await fetch('/api/run-fixed', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    fixed_code: this.candidateFixedCode,
                    language: language
                })
            });
            const data = await res.json();
            if (res.ok && data.status === 'success') {
                const box = document.getElementById('fixed-exec-box');
                box.classList.remove('hidden');
                document.getElementById('fixed-exec-status').innerText = data.execution.status;
                document.getElementById('fixed-exec-stdout').innerText = data.execution.stdout || data.execution.stderr || '// Executed cleanly with no output.';
                this.showToast('Fixed code executed successfully.');
            }
        } catch (err) {
            this.showToast(`Fixed execution error: ${err.message}`, 'error');
        }
    }

    // 14. Apply Code to Main Editor (Manual or 1-Click Auto Re-Analyze)
    applyFixedCode() {
        if (!this.candidateFixedCode) return;
        const textarea = document.getElementById('code-input');
        textarea.value = this.candidateFixedCode;

        const banner = document.getElementById('editor-version-banner');
        if (banner) banner.classList.remove('hidden');

        const versionTag = document.getElementById('code-version-tag');
        if (versionTag) {
            versionTag.innerText = 'v2 (AI Fixed)';
            versionTag.classList.remove('hidden');
        }

        textarea.dispatchEvent(new Event('input'));
        this.showToast('[Connected] AI Fixed code applied to main editor (v2).');
        this.showWorkspaceTab('editor');
    }

    async applyAndAutoReanalyze() {
        if (!this.candidateFixedCode) return;
        const textarea = document.getElementById('code-input');
        textarea.value = this.candidateFixedCode;

        const banner = document.getElementById('editor-version-banner');
        if (banner) banner.classList.remove('hidden');

        const versionTag = document.getElementById('code-version-tag');
        if (versionTag) {
            versionTag.innerText = 'v2 (AI Fixed)';
            versionTag.classList.remove('hidden');
        }

        textarea.dispatchEvent(new Event('input'));
        this.showToast(' AI Fixed code applied! Running full re-analysis and generating comparison...');
        
        await this.reanalyzeAppliedCode();
    }

    revertToOriginal() {
        if (!this.originalCode) return;
        const textarea = document.getElementById('code-input');
        textarea.value = this.originalCode;

        const banner = document.getElementById('editor-version-banner');
        if (banner) banner.classList.add('hidden');

        const versionTag = document.getElementById('code-version-tag');
        if (versionTag) {
            versionTag.innerText = 'v1 (Original)';
        }

        textarea.dispatchEvent(new Event('input'));
        this.showToast(' Restored editor to original source code (v1).');
    }

    discardFix() {
        this.candidateFixedCode = '';
        document.getElementById('ai-fix-preview-card').classList.add('hidden');
        const fixTab = document.getElementById('wnav-fix');
        if (fixTab) fixTab.classList.add('hidden');
        this.showToast('Candidate AI fix discarded. Original code retained.');
    }

    // 15. Re-analyze Applied Code & Report Comparison
    async reanalyzeAppliedCode() {
        const textarea = document.getElementById('code-input');
        const code = textarea.value.trim();
        const language = document.getElementById('language-select').value;
        const origId = this.originalAnalysis ? this.originalAnalysis.analysis_id : '';

        if (!code) {
            this.showToast('Editor is empty.', 'error');
            return;
        }

        this.showToast(' Running comprehensive re-analysis and calculating comparison report...');

        try {
            const res = await fetch('/api/reanalyze', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    source_code: code,
                    original_analysis_id: origId,
                    original_code: this.originalCode,
                    language: language
                })
            });

            const data = await res.json();
            if (res.ok && data.status === 'success') {
                this.currentAnalysis = data.new_analysis;
                this.reportComparison = data.comparison;

                this.renderResults(data.new_analysis);
                if (data.comparison) {
                    this.renderReportComparison(data.comparison);
                    const compTab = document.getElementById('wnav-comp');
                    if (compTab) compTab.classList.remove('hidden');
                    this.showWorkspaceTab('comp');
                }
                this.showToast('[Connected] Re-analysis & Report Comparison complete!');
            } else {
                throw new Error(data.message || 'Re-analysis failed');
            }
        } catch (err) {
            this.showToast(`Re-analysis error: ${err.message}`, 'error');
        }
    }

    // 16. Render Report Comparison Dashboard
    renderReportComparison(comp) {
        const card = document.getElementById('comparison-dashboard-card');
        card.classList.remove('hidden');

        document.getElementById('comp-score-before').innerText = comp.score_before;
        document.getElementById('comp-grade-before').innerText = `Grade ${comp.grade_before}`;

        document.getElementById('comp-score-after').innerText = comp.score_after;
        document.getElementById('comp-grade-after').innerText = `Grade ${comp.grade_after}`;

        const deltaStr = comp.score_delta >= 0 ? `+${comp.score_delta} Points Gain` : `${comp.score_delta} Points`;
        document.getElementById('comp-score-delta').innerText = deltaStr;

        // Resolved issues list
        const resolvedList = document.getElementById('comp-resolved-list');
        resolvedList.innerHTML = '';
        document.getElementById('comp-resolved-count').innerText = comp.resolved_issues.length;
        if (comp.resolved_issues.length === 0) {
            resolvedList.innerHTML = '<li>No issues resolved yet.</li>';
        } else {
            comp.resolved_issues.forEach(i => {
                resolvedList.innerHTML += `<li><strong>[Connected] Line ${i.line}:</strong> ${this.escapeHtml(i.message)}</li>`;
            });
        }

        // Remaining issues list
        const remainingList = document.getElementById('comp-remaining-list');
        remainingList.innerHTML = '';
        document.getElementById('comp-remaining-count').innerText = comp.remaining_issues.length;
        if (comp.remaining_issues.length === 0) {
            remainingList.innerHTML = '<li> Zero remaining issues! Clean codebase.</li>';
        } else {
            comp.remaining_issues.forEach(i => {
                remainingList.innerHTML += `<li><strong>[Warning] Line ${i.line}:</strong> ${this.escapeHtml(i.message)}</li>`;
            });
        }

        // New issues list
        const newList = document.getElementById('comp-new-list');
        newList.innerHTML = '';
        document.getElementById('comp-new-count').innerText = comp.new_issues.length;
        if (comp.new_issues.length === 0) {
            newList.innerHTML = '<li> Zero regressions introduced by fix.</li>';
        } else {
            comp.new_issues.forEach(i => {
                newList.innerHTML += `<li style="color:#ef4444;"><strong>! Line ${i.line}:</strong> ${this.escapeHtml(i.message)}</li>`;
            });
        }

        // Metrics Table
        const tbody = document.getElementById('comp-metrics-tbody');
        tbody.innerHTML = '';
        if (comp.metrics_comparison) {
            for (const [key, row] of Object.entries(comp.metrics_comparison)) {
                const tr = document.createElement('tr');
                const dVal = row.delta;
                const dStr = dVal > 0 ? `+${dVal}` : `${dVal}`;
                const color = row.improved ? '#10b981' : '#ef4444';

                tr.innerHTML = `
                    <td style="font-weight:600;">${row.label || key}</td>
                    <td style="text-align:center;">${row.before}</td>
                    <td style="text-align:center;font-weight:bold;">${row.after}</td>
                    <td style="text-align:center;color:${color};font-weight:700;">${dStr}</td>
                `;
                tbody.appendChild(tr);
            }
        }

        card.scrollIntoView({ behavior: 'smooth' });
    }

    // 17. Comprehensive Download Actions: Original, Fixed, Comparison, Full ZIP Package
    downloadOriginalReport(format = 'html') {
        if (!this.originalAnalysis) {
            this.showToast('No original analysis found.', 'error');
            return;
        }
        const id = this.originalAnalysis.analysis_id;
        window.open(`/api/report/${id}?format=${format}&download=true`, '_blank');
        this.showToast(` Downloading Original Report (${format.toUpperCase()})...`);
    }

    downloadFixedReport(format = 'html') {
        if (!this.currentAnalysis) {
            this.showToast('No fixed analysis report found.', 'error');
            return;
        }
        const id = this.currentAnalysis.analysis_id;
        window.open(`/api/report/${id}?format=${format}&download=true`, '_blank');
        this.showToast(` Downloading Fixed Report (${format.toUpperCase()})...`);
    }

    downloadComparisonReport(format = 'html') {
        if (!this.reportComparison) {
            this.showToast('Please re-analyze code to generate comparison report first.', 'error');
            return;
        }
        const cmpId = this.reportComparison.comparison_id;
        window.open(`/api/report/comparison/${cmpId}?format=${format}&download=true`, '_blank');
        this.showToast(` Downloading Comparison Report (${format.toUpperCase()})...`);
    }

    downloadAllReportsPackage() {
        if (!this.reportComparison) {
            // Fallback to single analysis ZIP
            if (this.currentAnalysis) {
                const aid = this.currentAnalysis.analysis_id;
                window.open(`/api/report/${aid}?format=zip&download=true`, '_blank');
                this.showToast(' Downloading CodePulse Single Audit Report ZIP package...');
                return;
            }
            this.showToast('Please analyze or re-analyze code to generate full report package.', 'error');
            return;
        }
        const cmpId = this.reportComparison.comparison_id;
        window.open(`/api/report/download-all/${cmpId}`, '_blank');
        this.showToast(' Downloading complete CodePulse All-Reports ZIP Package (Original + Fixed + Comparison + Codes)...');
    }

    // 18. Share & Export Modal Management
    openShareModal() {
        if (!this.currentAnalysis) {
            this.showToast('Please perform an analysis before exporting.', 'error');
            return;
        }

        const id = this.currentAnalysis.analysis_id;
        const shareUrl = `${window.location.origin}/api/report/${id}?format=html`;
        
        const inputField = document.getElementById('share-link-input');
        if (inputField) {
            inputField.value = shareUrl;
        }

        this.selectExportFormat(this.selectedExportFormat || 'pdf');

        const modal = document.getElementById('share-export-modal');
        if (modal) {
            modal.classList.remove('hidden');
        }
    }

    closeShareModal() {
        const modal = document.getElementById('share-export-modal');
        if (modal) {
            modal.classList.add('hidden');
        }
    }

    handleModalOverlayClick(e) {
        if (!e.target) return;
        if (e.target.id === 'share-export-modal') {
            this.closeShareModal();
        } else if (e.target.id === 'github-connect-modal') {
            this.closeGitHubConnectModal();
        } else if (e.target.id === 'google-connect-modal') {
            this.closeGoogleConnectModal();
        } else if (e.target.id === 'delete-account-modal') {
            this.closeDeleteAccountModal();
        } else if (e.target.id === 'initial-password-modal') {
            this.closeInitialPasswordModal();
        } else if (e.target.id === 'change-password-modal') {
            this.closeChangePasswordModal();
        } else if (e.target.id === 'forgot-password-modal') {
            this.closeForgotPasswordModal();
        }
    }

    selectExportFormat(format) {
        this.selectedExportFormat = format;

        document.querySelectorAll('.format-card').forEach((card) => {
            if (card.getAttribute('data-format') === format) {
                card.classList.add('active');
            } else {
                card.classList.remove('active');
            }
        });

        const previewEl = document.getElementById('modal-filename-preview');
        if (previewEl && this.currentAnalysis) {
            if (format === 'zip') {
                previewEl.innerText = `CodePulse_Report_Package_${this.currentAnalysis.analysis_id}.zip`;
            } else {
                const extMap = { pdf: 'pdf', doc: 'doc', html: 'html', json: 'json', md: 'md' };
                const ext = extMap[format] || 'pdf';
                previewEl.innerText = `CodePulse_Report_${this.currentAnalysis.analysis_id}.${ext}`;
            }
        }
    }

    copyShareLink() {
        const inputField = document.getElementById('share-link-input');
        if (!inputField) return;

        navigator.clipboard.writeText(inputField.value).then(() => {
            this.showToast(' Web report link copied to clipboard!');
        }).catch(() => {
            inputField.select();
            document.execCommand('copy');
            this.showToast(' Web report link copied to clipboard!');
        });
    }

    openShareLink() {
        const inputField = document.getElementById('share-link-input');
        if (inputField && inputField.value) {
            window.open(inputField.value, '_blank');
        } else if (this.currentAnalysis) {
            window.open(`/api/report/${this.currentAnalysis.analysis_id}?format=html`, '_blank');
        }
    }

    async nativeShare() {
        if (!this.currentAnalysis) return;
        const id = this.currentAnalysis.analysis_id;
        const shareUrl = `${window.location.origin}/api/report/${id}?format=html`;
        const shareTitle = `CodePulse Audit: ${this.currentAnalysis.filename}`;
        const shareText = `Code Quality Score: ${this.currentAnalysis.summary.quality_score}/100 (Grade ${this.currentAnalysis.summary.score_grade}) - Findings: ${this.currentAnalysis.issues.length}`;

        if (navigator.share) {
            try {
                await navigator.share({
                    title: shareTitle,
                    text: shareText,
                    url: shareUrl
                });
                this.showToast('Report shared successfully.');
            } catch (err) {
                if (err.name !== 'AbortError') {
                    this.copyShareLink();
                }
            }
        } else {
            this.copyShareLink();
        }
    }

    downloadSelectedFormat() {
        if (!this.currentAnalysis) {
            this.showToast('No active analysis to download.', 'error');
            return;
        }

        const id = this.currentAnalysis.analysis_id;
        const format = this.selectedExportFormat || 'pdf';

        if (format === 'zip') {
            if (this.reportComparison) {
                this.downloadAllReportsPackage();
            } else {
                // Single download fallback
                window.open(`/api/report/${id}?format=json&download=true`, '_blank');
                this.showToast('Downloading report archive...');
            }
            this.closeShareModal();
            return;
        }

        if (format === 'pdf') {
            window.open(`/api/report/${id}?format=html`, '_blank');
            this.showToast('Opening print dialog to save as PDF on your PC...');
            setTimeout(() => {
                this.closeShareModal();
            }, 600);
            return;
        }

        const downloadUrl = `/api/report/${id}?format=${format}&download=true`;
        const a = document.createElement('a');
        a.href = downloadUrl;
        a.setAttribute('download', `CodePulse_Report_${id}.${format}`);
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);

        this.showToast(` Saving CodePulse_Report_${id}.${format} to your PC's Downloads folder...`);
        setTimeout(() => {
            this.closeShareModal();
        }, 800);
    }

    resetWorkspace() {
        document.getElementById('results-container').classList.add('hidden');
        document.getElementById('execution-card').classList.add('hidden');
        document.getElementById('ai-fix-preview-card').classList.add('hidden');
        document.getElementById('comparison-dashboard-card').classList.add('hidden');
        document.getElementById('input-card').classList.remove('hidden');
        window.scrollTo({ top: 0, behavior: 'smooth' });
    }

    showToast(message, type = 'info') {
        const container = document.getElementById('toast-container');
        if (!container) return;
        const toast = document.createElement('div');
        toast.className = 'toast-msg' + (type === 'error' ? ' toast-error' : '');
        const iconSvg = type === 'error'
            ? '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="#ef4444" stroke-width="2.5"><circle cx="12" cy="12" r="10"></circle><line x1="12" y1="8" x2="12" y2="12"></line><line x1="12" y1="16" x2="12.01" y2="16"></line></svg>'
            : '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="#3b82f6" stroke-width="2.5"><circle cx="12" cy="12" r="10"></circle><line x1="12" y1="16" x2="12" y2="12"></line><line x1="12" y1="8" x2="12.01" y2="8"></line></svg>';
        toast.innerHTML = `<span class="toast-icon">${iconSvg}</span> <span>${this.escapeHtml(message)}</span>`;
        container.appendChild(toast);
        setTimeout(() => {
            toast.remove();
        }, 3200);
    }

    animateCounter(id, target, duration) {
        const el = document.getElementById(id);
        if (!el) return;
        const startTime = performance.now();
        const update = (now) => {
            const elapsed = now - startTime;
            const progress = Math.min(elapsed / duration, 1);
            el.innerText = Math.floor(progress * target);
            if (progress < 1) requestAnimationFrame(update);
            else el.innerText = target;
        };
        requestAnimationFrame(update);
    }

    escapeHtml(text) {
        if (!text) return '';
        return String(text)
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#039;');
    }

    // =========================================================================
    // PLATFORM EXPANSION: AUTH, DASHBOARD, PROJECTS, GITHUB & REPO INTELLIGENCE
    // =========================================================================

    async initPlatformAuth() {
        try {
            const res = await fetch('/api/auth/me');
            if (res.ok) {
                const data = await res.json();
                this.currentUser = data.user;
                this.connectedAccounts = data.connected_accounts || [];
                this.passwordStatus = data.password_status || null;
                this.updateAuthNavbar();
            } else {
                this.currentUser = null;
                this.updateAuthNavbar();
            }
        } catch (e) {
            this.currentUser = null;
            this.updateAuthNavbar();
        }

        // Route based on current URL path and query parameters
        const path = window.location.pathname;
        const search = window.location.search;

        if (search.includes('first_login=true')) {
            window.history.replaceState({}, document.title, window.location.pathname);
            setTimeout(() => {
                this.promptInitialPasswordSetup();
            }, 300);
        }

        if (path === '/login' || path === '/signup') {
            this.navigatePlatform('auth', false);
            if (path === '/signup') {
                this.switchAuthMode('signup');
            }
            if (search.includes('open=github_connect')) {
                this.openGitHubConnectModal();
            } else if (search.includes('open=google_connect')) {
                this.openGoogleConnectModal();
            }
        } else if (path === '/dashboard') {
            this.navigatePlatform('dashboard', false);
        } else if (path.startsWith('/projects')) {
            this.navigatePlatform('projects', false);
        } else if (path === '/profile' || path === '/settings') {
            this.navigatePlatform('profile', false);
        } else if (path === '/privacy') {
            this.navigatePlatform('privacy', false);
        } else if (path === '/terms') {
            this.navigatePlatform('terms', false);
        }

        // Support browser Back/Forward navigation
        window.addEventListener('popstate', () => {
            const curPath = window.location.pathname;
            if (curPath === '/login' || curPath === '/signup') {
                this.navigatePlatform('auth', false);
            } else if (curPath === '/dashboard') {
                this.navigatePlatform('dashboard', false);
            } else if (curPath.startsWith('/projects')) {
                this.navigatePlatform('projects', false);
            } else if (curPath === '/profile' || curPath === '/settings') {
                this.navigatePlatform('profile', false);
            } else if (curPath === '/privacy') {
                this.navigatePlatform('privacy', false);
            } else if (curPath === '/terms') {
                this.navigatePlatform('terms', false);
            } else {
                this.navigatePlatform('single', false);
            }
        });

        this.fetchSystemInfo();
    }

    async fetchSystemInfo() {
        try {
            const res = await fetch('/api/system/info');
            if (!res.ok) return;
            const data = await res.json();
            if (data.custom_domain) {
                const footerDomain = document.getElementById('footer-custom-domain');
                if (footerDomain) footerDomain.innerText = data.custom_domain;
                const privDomain = document.getElementById('privacy-custom-domain');
                if (privDomain) privDomain.innerText = data.custom_domain;
                const termsDomain = document.getElementById('terms-custom-domain');
                if (termsDomain) termsDomain.innerText = data.custom_domain;
            }
        } catch (e) {}
    }

    updateAuthNavbar() {
        const loginBtn = document.getElementById('btn-nav-login');
        const userChip = document.getElementById('nav-user-chip');
        const userAvatar = document.getElementById('nav-user-avatar');
        const userName = document.getElementById('nav-user-name');

        if (this.currentUser) {
            if (loginBtn) loginBtn.classList.add('hidden');
            if (userChip) userChip.classList.remove('hidden');
            if (userAvatar) userAvatar.src = this.currentUser.avatar_url || '/static/avatar-default.svg';
            if (userName) userName.innerText = this.currentUser.full_name || this.currentUser.username || 'Developer';
        } else {
            if (loginBtn) loginBtn.classList.remove('hidden');
            if (userChip) userChip.classList.add('hidden');
        }
    }

    navigatePlatform(view, pushHistory = true) {
        if (this.pollTimer) {
            clearInterval(this.pollTimer);
            this.pollTimer = null;
        }

        // Frontend Route Guard for protected views
        const protectedViews = ['dashboard', 'projects', 'project-detail', 'profile'];
        if (protectedViews.includes(view) && !this.currentUser) {
            this.showToast('Please sign in to access your projects, dashboard, and repositories.');
            view = 'auth';
        }

        // Update active navbar link
        ['single', 'dashboard', 'projects', 'profile'].forEach(k => {
            const btn = document.getElementById(`pnav-${k}`);
            if (btn) btn.classList.toggle('active', k === view || (k === 'projects' && view === 'project-detail'));
        });

        // Toggle Single-File Workspace vs Platform Views
        const singleHero = document.getElementById('single-hero-header');
        const singleNav = document.getElementById('workspace-nav');
        const singleMain = document.getElementById('single-main-workspace');

        const isSingle = (view === 'single');
        if (singleHero) singleHero.classList.toggle('hidden', !isSingle);
        if (singleNav) singleNav.classList.toggle('hidden', !isSingle);
        if (singleMain) singleMain.classList.toggle('hidden', !isSingle);

        const viewIds = ['view-auth', 'view-dashboard', 'view-projects', 'view-project-detail', 'view-profile', 'view-privacy', 'view-terms'];
        viewIds.forEach(id => {
            const el = document.getElementById(id);
            if (el) el.classList.toggle('hidden', id !== `view-${view}`);
        });

        if (pushHistory) {
            const urlMap = {
                'single': '/',
                'auth': '/login',
                'dashboard': '/dashboard',
                'projects': '/projects',
                'profile': '/profile',
                'privacy': '/privacy',
                'terms': '/terms'
            };
            if (urlMap[view]) {
                window.history.pushState({}, '', urlMap[view]);
            }
        }

        // Scroll to top on view navigation
        window.scrollTo({ top: 0, behavior: 'instant' });

        // Trigger view data load
        if (view === 'dashboard') {
            this.loadDashboardData();
        } else if (view === 'projects') {
            this.loadAllProjects();
            this.loadGithubRepositories();
        } else if (view === 'profile') {
            this.loadProfileData();
        }
    }

    async mockLogin(userId) {
        try {
            const res = await fetch('/api/auth/mock-login', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ user_id: userId })
            });
            const data = await res.json();
            if (!res.ok) {
                this.showToast(data.error || 'Login failed', 'error');
                return;
            }
            this.currentUser = data.user;
            this.updateAuthNavbar();
            this.showToast(`Signed in as ${data.user.full_name}`);
            this.navigatePlatform('dashboard');
        } catch (err) {
            this.showToast('Authentication error: ' + err.message, 'error');
        }
    }

    switchAuthMode(mode) {
        const signinTab = document.getElementById('tab-auth-signin');
        const signupTab = document.getElementById('tab-auth-signup');
        const signinPane = document.getElementById('auth-signin-pane');
        const signupPane = document.getElementById('auth-signup-pane');
        const heading = document.getElementById('auth-heading');

        if (mode === 'signup') {
            if (signinTab) signinTab.classList.remove('active');
            if (signupTab) signupTab.classList.add('active');
            if (signinPane) signinPane.classList.add('hidden');
            if (signupPane) signupPane.classList.remove('hidden');
            if (heading) heading.innerText = 'Create Developer Account';
        } else {
            if (signinTab) signinTab.classList.add('active');
            if (signupTab) signupTab.classList.remove('active');
            if (signinPane) signinPane.classList.remove('hidden');
            if (signupPane) signupPane.classList.add('hidden');
            if (heading) heading.innerText = 'Developer Access';
        }
    }

    async submitSignIn() {
        const emailEl = document.getElementById('auth-signin-email');
        const passEl = document.getElementById('auth-signin-password');
        const errEl = document.getElementById('auth-signin-error');
        const btn = document.getElementById('btn-submit-signin');

        const email = emailEl ? emailEl.value.trim() : '';
        const password = passEl ? passEl.value : '';

        if (!email || !password) {
            if (errEl) {
                errEl.innerText = 'Please provide both email and password.';
                errEl.classList.remove('hidden');
            }
            return;
        }

        if (errEl) errEl.classList.add('hidden');
        if (btn) {
            btn.disabled = true;
            btn.innerText = 'Signing In...';
        }

        try {
            const res = await fetch('/api/auth/signin', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ email, password })
            });
            const data = await res.json();
            if (!res.ok) {
                if (errEl) {
                    errEl.innerText = data.error || 'Invalid email or password.';
                    errEl.classList.remove('hidden');
                }
                return;
            }

            this.currentUser = data.user;
            this.updateAuthNavbar();
            this.showToast(`Welcome back, ${data.user.full_name}!`);
            this.navigatePlatform('dashboard');
        } catch (err) {
            if (errEl) {
                errEl.innerText = 'Network error: ' + err.message;
                errEl.classList.remove('hidden');
            }
        } finally {
            if (btn) {
                btn.disabled = false;
                btn.innerText = 'Sign In to CodePulse';
            }
        }
    }

    async submitSignUp() {
        const nameEl = document.getElementById('auth-signup-name');
        const usernameEl = document.getElementById('auth-signup-username');
        const emailEl = document.getElementById('auth-signup-email');
        const passEl = document.getElementById('auth-signup-password');
        const errEl = document.getElementById('auth-signup-error');
        const btn = document.getElementById('btn-submit-signup');

        const full_name = nameEl ? nameEl.value.trim() : '';
        const username = usernameEl ? usernameEl.value.trim() : '';
        const email = emailEl ? emailEl.value.trim() : '';
        const password = passEl ? passEl.value : '';

        if (!email || !password) {
            if (errEl) {
                errEl.innerText = 'Email and password are required.';
                errEl.classList.remove('hidden');
            }
            return;
        }
        if (password.length < 6) {
            if (errEl) {
                errEl.innerText = 'Password must be at least 6 characters.';
                errEl.classList.remove('hidden');
            }
            return;
        }

        if (errEl) errEl.classList.add('hidden');
        if (btn) {
            btn.disabled = true;
            btn.innerText = 'Creating Account...';
        }

        try {
            const res = await fetch('/api/auth/signup', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ full_name, username, email, password })
            });
            const data = await res.json();
            if (!res.ok) {
                if (errEl) {
                    errEl.innerText = data.error || 'Failed to create account.';
                    errEl.classList.remove('hidden');
                }
                return;
            }

            this.currentUser = data.user;
            this.updateAuthNavbar();
            this.showToast(`Account created! Welcome, ${data.user.full_name}!`);
            this.navigatePlatform('dashboard');
        } catch (err) {
            if (errEl) {
                errEl.innerText = 'Network error: ' + err.message;
                errEl.classList.remove('hidden');
            }
        } finally {
            if (btn) {
                btn.disabled = false;
                btn.innerText = 'Create Developer Account';
            }
        }
    }

    openGitHubConnectModal() {
        const modal = document.getElementById('github-connect-modal');
        const alertBox = document.getElementById('gh-modal-alert');
        if (alertBox) alertBox.classList.add('hidden');
        const input = document.getElementById('gh-modal-input');
        if (input) input.value = '';
        if (modal) modal.classList.remove('hidden');
    }

    closeGitHubConnectModal() {
        const modal = document.getElementById('github-connect-modal');
        if (modal) modal.classList.add('hidden');
    }

    async submitGitHubConnect() {
        const input = document.getElementById('gh-modal-input');
        const alertBox = document.getElementById('gh-modal-alert');
        const submitBtn = document.getElementById('btn-submit-gh-connect');
        const val = input ? input.value.trim() : '';

        if (!val) {
            if (alertBox) {
                alertBox.innerText = 'Please enter your GitHub Personal Access Token or Username.';
                alertBox.classList.remove('hidden');
            }
            return;
        }

        if (submitBtn) {
            submitBtn.disabled = true;
            submitBtn.innerText = 'Connecting to GitHub...';
        }
        if (alertBox) alertBox.classList.add('hidden');

        try {
            const res = await fetch('/api/auth/connect-github', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ token: val, username: val })
            });
            const data = await res.json();
            if (!res.ok) {
                if (alertBox) {
                    alertBox.innerText = data.error || 'Failed to connect GitHub.';
                    alertBox.classList.remove('hidden');
                }
                return;
            }

            this.closeGitHubConnectModal();
            this.showToast(data.message || 'GitHub connected successfully!');

            if (data.user) {
                this.currentUser = data.user;
                this.updateAuthNavbar();
            }

            if (this.currentUser) {
                this.loadProfileData();
                this.loadGithubRepositories();
            }

            const curView = document.getElementById('view-auth');
            if (curView && !curView.classList.contains('hidden')) {
                this.navigatePlatform('dashboard');
            }

            if (data.is_first_login || (data.needs_password_setup && data.is_first_login)) {
                setTimeout(() => {
                    this.promptInitialPasswordSetup();
                }, 400);
            }
        } catch (err) {
            if (alertBox) {
                alertBox.innerText = 'Connection error: ' + err.message;
                alertBox.classList.remove('hidden');
            }
        } finally {
            if (submitBtn) {
                submitBtn.disabled = false;
                submitBtn.innerText = 'Connect & Load GitHub';
            }
        }
    }

    openGoogleConnectModal() {
        const modal = document.getElementById('google-connect-modal');
        const alertBox = document.getElementById('google-modal-alert');
        if (alertBox) alertBox.classList.add('hidden');
        if (modal) modal.classList.remove('hidden');
    }

    closeGoogleConnectModal() {
        const modal = document.getElementById('google-connect-modal');
        if (modal) modal.classList.add('hidden');
    }

    async submitGoogleConnect() {
        const emailInput = document.getElementById('google-modal-email');
        const nameInput = document.getElementById('google-modal-name');
        const alertBox = document.getElementById('google-modal-alert');
        const submitBtn = document.getElementById('btn-submit-google-connect');
        const email = emailInput ? emailInput.value.trim() : '';
        const name = nameInput ? nameInput.value.trim() : '';

        if (!email || !email.includes('@')) {
            if (alertBox) {
                alertBox.innerText = 'Please enter a valid Google email address.';
                alertBox.classList.remove('hidden');
            }
            return;
        }

        if (submitBtn) {
            submitBtn.disabled = true;
            submitBtn.innerText = 'Connecting...';
        }

        try {
            const res = await fetch('/api/auth/connect-google', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ email: email, full_name: name })
            });
            const data = await res.json();
            if (!res.ok) {
                if (alertBox) {
                    alertBox.innerText = data.error || 'Failed to connect Google.';
                    alertBox.classList.remove('hidden');
                }
                return;
            }

            this.closeGoogleConnectModal();
            this.showToast(data.message || 'Google connected successfully!');

            if (data.user) {
                this.currentUser = data.user;
                this.updateAuthNavbar();
            }

            if (this.currentUser) {
                this.loadProfileData();
            }

            const curView = document.getElementById('view-auth');
            if (curView && !curView.classList.contains('hidden')) {
                this.navigatePlatform('dashboard');
            }

            if (data.is_first_login || (data.needs_password_setup && data.is_first_login)) {
                setTimeout(() => {
                    this.promptInitialPasswordSetup();
                }, 400);
            }
        } catch (err) {
            if (alertBox) {
                alertBox.innerText = 'Connection error: ' + err.message;
                alertBox.classList.remove('hidden');
            }
        } finally {
            if (submitBtn) {
                submitBtn.disabled = false;
                submitBtn.innerText = 'Connect Google';
            }
        }
    }

    async logoutUser() {
        try {
            await fetch('/api/auth/logout', { method: 'POST' });
        } catch (e) {}
        this.currentUser = null;
        this.connectedAccounts = [];
        this.updateAuthNavbar();
        this.showToast('Signed out of CodePulse AI');
        this.navigatePlatform('auth');
    }

    // --- DASHBOARD ---
    async loadDashboardData() {
        try {
            const res = await fetch('/api/projects/dashboard/stats');
            if (!res.ok) return;
            const data = await res.json();
            const st = data.stats || {};

            const titleEl = document.getElementById('dash-welcome-title');
            if (titleEl && this.currentUser) {
                titleEl.innerText = `Welcome back, ${this.currentUser.full_name}.`;
            }

            document.getElementById('dash-kpi-projects').innerText = st.project_count || 0;
            document.getElementById('dash-kpi-analyses').innerText = st.analysis_count || 0;
            document.getElementById('dash-kpi-reports').innerText = st.reports_count || 0;
            document.getElementById('dash-kpi-issues').innerText = st.open_issues || 0;
            document.getElementById('dash-kpi-critical').innerText = st.critical_issues || 0;

            const container = document.getElementById('dash-recent-projects-list');
            container.innerHTML = this.renderProjectCardsHtml(st.recent_projects || []);
        } catch (e) {
            console.error(e);
        }
    }

    renderProjectCardsHtml(projects) {
        if (!projects || projects.length === 0) {
            return `<p class="muted-note">No projects yet. Click "+ New Project / Import Repo" to get started.</p>`;
        }
        return projects.map(p => {
            const score = p.latest_quality_score != null ? `${Math.round(p.latest_quality_score)}/100` : 'Pending';
            const status = (p.latest_status || 'ready').toUpperCase();
            return `
            <div class="project-item-card">
                <div>
                    <div class="project-item-top">
                        <span class="project-item-title">${this.escapeHtml(p.name)}</span>
                        <span class="meta-pill">${this.escapeHtml((p.source_type || 'repo').toUpperCase())}</span>
                    </div>
                    <p class="project-item-desc">${this.escapeHtml(p.description || 'Multi-language software project')}</p>
                </div>
                <div class="project-item-footer">
                    <span>Branch: <code>${this.escapeHtml(p.default_branch || 'main')}</code> &bull; Score: <strong>${score}</strong> (${status})</span>
                    <div style="display:flex; gap:6px;">
                        <button class="btn-secondary-action" style="padding:5px 10px; font-size:0.76rem;" onclick="app.openProjectDetail('${p.id}')">Open</button>
                        <button class="btn-nav-logout" onclick="app.deleteProject('${p.id}')">Delete</button>
                    </div>
                </div>
            </div>`;
        }).join('');
    }

    // --- PROJECTS & IMPORT FLOWS ---
    async loadAllProjects() {
        try {
            const res = await fetch('/api/projects/');
            if (!res.ok) return;
            const data = await res.json();
            this.projectsList = data.projects || [];
            const container = document.getElementById('all-projects-container');
            if (container) {
                container.innerHTML = this.renderProjectCardsHtml(this.projectsList);
            }
        } catch (e) {}
    }

    switchImportTab(tab) {
        ['demo', 'zip', 'github'].forEach(t => {
            const btn = document.getElementById(`imp-tab-${t}`);
            const pane = document.getElementById(`import-pane-${t}`);
            if (btn) btn.classList.toggle('active', t === tab);
            if (pane) pane.classList.toggle('hidden', t !== tab);
        });
        if (tab === 'github') {
            this.loadGithubRepositories();
        }
    }

    async importSampleRepository() {
        try {
            this.showToast('Importing multi-language repository and starting analysis...');
            const res = await fetch('/api/projects/import-sample-repo', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ name: 'Multi-Language Enterprise Demo' })
            });
            const data = await res.json();
            if (!res.ok) {
                this.showToast(data.error || 'Import failed', 'error');
                return;
            }
            this.showToast(data.message);
            this.openProjectDetail(data.project.id, data.analysis_id);
        } catch (e) {
            this.showToast('Import error: ' + e.message, 'error');
        }
    }

    async uploadZipProject() {
        const fileInput = document.getElementById('zip-file-input');
        const nameInput = document.getElementById('zip-project-name');
        const descInput = document.getElementById('zip-project-desc');

        if (!fileInput || !fileInput.files || fileInput.files.length === 0) {
            this.showToast('Please select a .zip archive to upload.', 'error');
            return;
        }

        const formData = new FormData();
        formData.append('file', fileInput.files[0]);
        if (nameInput && nameInput.value.trim()) formData.append('name', nameInput.value.trim());
        if (descInput && descInput.value.trim()) formData.append('description', descInput.value.trim());

        try {
            this.showToast('Uploading and verifying ZIP archive security...');
            const res = await fetch('/api/projects/upload-zip', {
                method: 'POST',
                body: formData
            });
            const data = await res.json();
            if (!res.ok) {
                this.showToast(data.error || 'ZIP upload failed', 'error');
                return;
            }
            this.showToast(data.message);
            this.openProjectDetail(data.project.id, data.analysis_id);
        } catch (e) {
            this.showToast('ZIP upload error: ' + e.message, 'error');
        }
    }

    async deleteProject(projectId) {
        try {
            const res = await fetch(`/api/projects/${projectId}`, { method: 'DELETE' });
            if (res.ok) {
                this.showToast('Project deleted');
                this.loadAllProjects();
                this.loadDashboardData();
            }
        } catch (e) {}
    }

    // --- GITHUB INTEGRATION ---
    async loadGithubRepositories() {
        const container = document.getElementById('gh-repos-container');
        const notConnBanner = document.getElementById('gh-not-connected-banner');
        try {
            const res = await fetch('/api/github/repositories');
            const data = await res.json();
            if (!res.ok) {
                if (data.github_connected === false && notConnBanner) {
                    notConnBanner.classList.remove('hidden');
                }
                if (container) {
                    container.innerHTML = `<p class="muted-note">${this.escapeHtml(data.message || data.error || 'Connect GitHub to view repositories.')}</p>`;
                }
                return;
            }
            if (notConnBanner) notConnBanner.classList.add('hidden');
            this.githubRepos = data.repositories || [];
            this.renderGithubRepoCards(this.githubRepos);
        } catch (e) {
            if (container) container.innerHTML = `<p class="muted-note">Could not load GitHub repositories.</p>`;
        }
    }

    filterGithubRepos(query) {
        const q = (query || '').toLowerCase().trim();
        if (!q) {
            this.renderGithubRepoCards(this.githubRepos);
            return;
        }
        const filtered = this.githubRepos.filter(r =>
            (r.full_name || '').toLowerCase().includes(q) ||
            (r.description || '').toLowerCase().includes(q) ||
            (r.language || '').toLowerCase().includes(q)
        );
        this.renderGithubRepoCards(filtered);
    }

    renderGithubRepoCards(repos) {
        const container = document.getElementById('gh-repos-container');
        if (!container) return;
        if (!repos || repos.length === 0) {
            container.innerHTML = `<p class="muted-note">No matching repositories found.</p>`;
            return;
        }
        container.innerHTML = repos.map(r => `
            <div class="project-item-card">
                <div>
                    <div class="project-item-top">
                        <span class="project-item-title">${this.escapeHtml(r.name)}</span>
                        <span class="meta-pill">${this.escapeHtml((r.visibility || 'public').toUpperCase())}</span>
                    </div>
                    <p class="project-item-desc">${this.escapeHtml(r.description || r.full_name)}</p>
                </div>
                <div class="project-item-footer">
                    <span>${this.escapeHtml(r.language || 'Multi-Language')} &bull; <code>${this.escapeHtml(r.default_branch || 'main')}</code></span>
                    <button class="btn-secondary-action" style="padding:5px 10px; font-size:0.76rem;" onclick="app.reviewGithubRepository('${this.escapeHtml(r.owner)}', '${this.escapeHtml(r.name)}')">
                        Review &amp; Select
                    </button>
                </div>
            </div>
        `).join('');
    }

    async reviewGithubRepository(owner, repo) {
        try {
            const res = await fetch(`/api/github/repositories/${owner}/${repo}`);
            const data = await res.json();
            if (!res.ok) {
                this.showToast(data.message || data.error || 'Could not inspect repository', 'error');
                return;
            }
            const r = data.repository;
            this.selectedGhRepo = r;

            const box = document.getElementById('gh-repo-review-box');
            if (box) box.classList.remove('hidden');

            document.getElementById('gh-review-title').innerText = r.full_name;
            document.getElementById('gh-review-meta').innerText = `Latest Commit: ${r.commit_sha || 'HEAD'} | Visibility: ${(r.visibility || 'public').toUpperCase()}`;

            const branchSelect = document.getElementById('gh-review-branch-select');
            branchSelect.innerHTML = (r.branches || ['main']).map(b => `<option value="${this.escapeHtml(b)}">${this.escapeHtml(b)}</option>`).join('');

            const treePre = document.getElementById('gh-review-tree-pre');
            treePre.innerText = `${r.name}/\n` + (r.tree_preview || []).join('\n');
        } catch (e) {
            this.showToast('Error loading repository preview: ' + e.message, 'error');
        }
    }

    async confirmImportGithubRepo() {
        if (!this.selectedGhRepo) return;
        const branchSelect = document.getElementById('gh-review-branch-select');
        const branch = branchSelect ? branchSelect.value : this.selectedGhRepo.branch;

        try {
            this.showToast(`Importing ${this.selectedGhRepo.full_name} (${branch})...`);
            const res = await fetch('/api/github/import', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    owner: this.selectedGhRepo.owner,
                    name: this.selectedGhRepo.name,
                    full_name: this.selectedGhRepo.full_name,
                    branch: branch,
                    visibility: this.selectedGhRepo.visibility
                })
            });
            const data = await res.json();
            if (!res.ok) {
                this.showToast(data.error || 'GitHub import failed', 'error');
                return;
            }
            this.showToast(data.message);
            this.openProjectDetail(data.project.id, data.analysis_id);
        } catch (e) {
            this.showToast('GitHub import error: ' + e.message, 'error');
        }
    }

    // --- PROJECT HEALTH & REPOSITORY INTELLIGENCE VIEW ---
    async openProjectDetail(projectId, analysisId = null) {
        this.navigatePlatform('project-detail', false);
        window.history.pushState({}, '', `/projects/${projectId}`);
        this.activeProjectFileFilter = null;

        try {
            const pRes = await fetch(`/api/projects/${projectId}`);
            if (!pRes.ok) {
                this.showToast('Project not found or access denied (IDOR Guard)', 'error');
                this.navigatePlatform('projects');
                return;
            }
            const pData = await pRes.json();
            const proj = pData.project;
            const analyses = pData.analyses || [];

            const targetAnaId = analysisId || (analyses[0] ? analyses[0].id : null);
            if (!targetAnaId) {
                this.showToast('No analysis runs found for this project.');
                return;
            }

            this.activeAnalysisId = targetAnaId;
            await this.fetchAndRenderAnalysisDetails(projectId, targetAnaId);
        } catch (e) {
            this.showToast('Failed to load project: ' + e.message, 'error');
        }
    }

    async fetchAndRenderAnalysisDetails(projectId, analysisId) {
        try {
            const res = await fetch(`/api/projects/${projectId}/analyses/${analysisId}`);
            if (!res.ok) return;
            const details = await res.json();
            this.activeProjectDetail = details;
            this.renderProjectDetailView(details);

            const status = details.analysis.status;
            const progCard = document.getElementById('pdet-progress-card');
            if (['queued', 'discovering', 'analyzing', 'aggregating', 'ai_analysis'].includes(status)) {
                if (progCard) progCard.classList.remove('hidden');
                document.getElementById('pdet-progress-status').innerText = status.toUpperCase();
                if (!this.pollTimer) {
                    this.pollTimer = setInterval(() => {
                        this.fetchAndRenderAnalysisDetails(projectId, analysisId);
                    }, 1500);
                }
            } else {
                if (progCard) progCard.classList.add('hidden');
                if (this.pollTimer) {
                    clearInterval(this.pollTimer);
                    this.pollTimer = null;
                }
            }
        } catch (e) {}
    }

    renderProjectDetailView(details) {
        const proj = details.project || {};
        const ana = details.analysis || {};
        const metrics = details.metrics || {};
        const files = details.files || [];
        const issues = details.issues || [];
        const aiList = details.ai_results || [];

        document.getElementById('pdet-title').innerText = proj.name || 'Project';
        document.getElementById('pdet-desc').innerText = proj.description || '';
        document.getElementById('pdet-source-badge').innerText = (proj.source_type || 'github').toUpperCase();
        document.getElementById('pdet-branch-badge').innerText = `branch: ${ana.branch || proj.default_branch || 'main'}`;
        document.getElementById('pdet-commit-badge').innerText = `commit: ${ana.commit_sha || 'HEAD'}`;

        const qScore = Math.round(ana.quality_score != null ? ana.quality_score : 100);
        const sScore = Math.round(ana.security_score != null ? ana.security_score : 100);
        const mScore = Math.round(ana.maintainability_score != null ? ana.maintainability_score : 100);

        document.getElementById('pdet-score-quality').innerText = `${qScore}/100`;
        document.getElementById('pdet-bar-quality').style.width = `${qScore}%`;
        document.getElementById('pdet-score-security').innerText = `${sScore}/100`;
        document.getElementById('pdet-bar-security').style.width = `${sScore}%`;
        document.getElementById('pdet-score-maint').innerText = `${mScore}/100`;
        document.getElementById('pdet-bar-maint').style.width = `${mScore}%`;
        document.getElementById('pdet-files-issues').innerText = `${files.length} / ${issues.length}`;
        document.getElementById('pdet-cc-sub').innerText = `Avg Complexity (CC): ${ana.cyclomatic_complexity || 1.0}`;

        // Language Distribution Chips
        const langDist = metrics.language_distribution || {};
        const langContainer = document.getElementById('pdet-lang-chips');
        const langKeys = Object.keys(langDist);
        if (langKeys.length > 0) {
            langContainer.innerHTML = langKeys.map(lg => {
                const info = langDist[lg];
                return `<div class="lang-chip-item"><strong>${this.escapeHtml(lg.toUpperCase())}</strong>: ${info.percentage}% (${info.file_count} files, ${info.lines_of_code} LOC)</div>`;
            }).join('');
        } else {
            langContainer.innerHTML = `<span class="muted-note">Language distribution pending completion...</span>`;
        }

        // AI Project Assessment
        const aiMap = {};
        aiList.forEach(r => { aiMap[r.result_type] = r; });
        document.getElementById('pdet-ai-overview').innerText = (aiMap.project_summary && aiMap.project_summary.explanation) || 'Static analysis summary ready.';
        document.getElementById('pdet-ai-arch').innerText = (aiMap.architecture_analysis && aiMap.architecture_analysis.explanation) || 'Modular hierarchy inspected.';
        document.getElementById('pdet-ai-integ').innerText = (aiMap.integration_analysis && aiMap.integration_analysis.explanation) || 'Cross-file boundaries inspected.';
        document.getElementById('pdet-ai-plan').innerText = (aiMap.project_summary && aiMap.project_summary.recommendation) || '1. Review high-severity findings.';

        // Files Table
        const filesTbody = document.getElementById('pdet-files-tbody');
        filesTbody.innerHTML = files.map(f => `
            <tr onclick="app.filterIssuesByFile('${this.escapeHtml(f.id)}', '${this.escapeHtml(f.file_path)}')">
                <td><code>${this.escapeHtml(f.file_path)}</code></td>
                <td>${this.escapeHtml(f.language.toUpperCase())}</td>
                <td>${f.lines_of_code}</td>
                <td>${f.cyclomatic_complexity}</td>
                <td>${f.maintainability_index}</td>
                <td><strong>${f.issue_count}</strong></td>
            </tr>
        `).join('');

        // Dependencies & Integration
        document.getElementById('pdet-dep-count').innerText = metrics.dependency_count || 0;
        document.getElementById('pdet-circ-count').innerText = metrics.circular_dependency_count || 0;
        document.getElementById('pdet-test-count').innerText = metrics.test_file_count || 0;

        const integIssues = issues.filter(i => i.category === 'integration');
        const integBox = document.getElementById('pdet-integration-findings');
        if (integIssues.length > 0) {
            integBox.innerHTML = integIssues.map(i => `
                <div class="project-item-card" style="margin-bottom:8px;">
                    <div><strong>[${this.escapeHtml(i.severity)}] ${this.escapeHtml(i.rule)}</strong></div>
                    <p style="font-size:0.83rem;">${this.escapeHtml(i.message)}</p>
                </div>
            `).join('');
        } else {
            integBox.innerHTML = `<p class="muted-note">Zero broken internal imports or cross-language API route mismatches detected.</p>`;
        }

        this.renderProjectIssues();
        this.loadProjectHistoryList(proj.id);
    }

    switchProjectTab(tab) {
        ['ai', 'files', 'issues', 'deps', 'history'].forEach(t => {
            const btn = document.getElementById(`ptab-btn-${t}`);
            const pane = document.getElementById(`ptab-pane-${t}`);
            if (btn) btn.classList.toggle('active', t === tab);
            if (pane) pane.classList.toggle('hidden', t !== tab);
        });
    }

    filterIssuesByFile(fileId, filePath) {
        this.activeProjectFileFilter = fileId;
        this.switchProjectTab('issues');
        this.showToast(`Filtered issues for ${filePath}`);
        this.renderProjectIssues();
    }

    renderProjectIssues() {
        if (!this.activeProjectDetail) return;
        const issues = this.activeProjectDetail.issues || [];
        const sevFilter = (document.getElementById('pdet-issue-sev-filter') || {}).value || 'ALL';
        const catFilter = (document.getElementById('pdet-issue-cat-filter') || {}).value || 'ALL';

        const filtered = issues.filter(i => {
            if (this.activeProjectFileFilter && i.analysis_file_id !== this.activeProjectFileFilter) return false;
            if (sevFilter !== 'ALL' && i.severity !== sevFilter) return false;
            if (catFilter !== 'ALL' && i.category !== catFilter) return false;
            return true;
        });

        const container = document.getElementById('pdet-issues-list');
        if (filtered.length === 0) {
            container.innerHTML = `<p class="muted-note">No issues match the current filter criteria.</p>`;
            return;
        }
        container.innerHTML = filtered.map(i => `
            <div class="project-item-card">
                <div class="project-item-top">
                    <div>
                        <span class="meta-pill">${this.escapeHtml(i.severity)}</span>
                        <strong>${this.escapeHtml(i.rule)}</strong>
                        <span class="muted-note">(${this.escapeHtml(i.tool)} &bull; Line ${i.line})</span>
                    </div>
                    <span class="meta-pill">${this.escapeHtml(i.category)}</span>
                </div>
                <p style="font-size:0.84rem; color:var(--text-primary);">${this.escapeHtml(i.message)}</p>
                ${i.suggested_fix ? `<div style="font-size:0.78rem; color:#34d399;"><strong>Recommendation:</strong> ${this.escapeHtml(i.suggested_fix)}</div>` : ''}
            </div>
        `).join('');
    }

    async loadProjectHistoryList(projectId) {
        try {
            const res = await fetch(`/api/projects/${projectId}/analyses`);
            if (!res.ok) return;
            const data = await res.json();
            const list = data.analyses || [];
            const container = document.getElementById('pdet-history-list');
            container.innerHTML = list.map(a => `
                <div class="project-item-card">
                    <div class="project-item-top">
                        <strong>Commit: <code>${this.escapeHtml(a.commit_sha || 'HEAD')}</code></strong>
                        <span class="meta-pill">${this.escapeHtml(a.status.toUpperCase())}</span>
                    </div>
                    <p class="project-item-desc">Branch: ${this.escapeHtml(a.branch || 'main')} &bull; Issues: ${a.total_issues} &bull; Score: ${a.quality_score != null ? a.quality_score : 'N/A'}</p>
                    <div class="project-item-footer">
                        <span>${this.escapeHtml(a.created_at)}</span>
                        <button class="btn-secondary-action" style="padding:4px 10px; font-size:0.75rem;" onclick="app.openProjectDetail('${projectId}', '${a.id}')">Load Snapshot</button>
                    </div>
                </div>
            `).join('');
        } catch (e) {}
    }

    async compareLatestProjectAnalyses() {
        if (!this.activeProjectDetail || !this.activeProjectDetail.project) return;
        const projectId = this.activeProjectDetail.project.id;
        try {
            const res = await fetch(`/api/projects/${projectId}/compare`);
            const data = await res.json();
            if (!res.ok) {
                this.showToast(data.error || 'Comparison requires at least 1 analysis', 'error');
                return;
            }
            const comp = data.comparison;
            const d = comp.deltas;
            const box = document.getElementById('pdet-comparison-box');
            box.classList.remove('hidden');
            box.innerHTML = `
                <div class="card" style="background:var(--bg-surface); border:1px solid var(--border-hover); padding:16px;">
                    <h4 style="color:var(--text-pure); margin-bottom:8px;">Historical Commit Comparison: <code>${this.escapeHtml(comp.baseline_analysis.commit_sha)}</code> &rarr; <code>${this.escapeHtml(comp.target_analysis.commit_sha)}</code></h4>
                    <div class="dash-kpi-grid" style="grid-template-columns: repeat(4, 1fr);">
                        <div class="stat-mini-box"><span class="kpi-label">Total Issues</span><div class="kpi-value" style="font-size:1.2rem;">${d.total_issues.before} &rarr; ${d.total_issues.after} (${d.total_issues.delta})</div></div>
                        <div class="stat-mini-box"><span class="kpi-label">High Issues</span><div class="kpi-value" style="font-size:1.2rem;">${d.high_issues.before} &rarr; ${d.high_issues.after} (${d.high_issues.delta})</div></div>
                        <div class="stat-mini-box"><span class="kpi-label">Security Findings</span><div class="kpi-value" style="font-size:1.2rem;">${d.security_issues.before} &rarr; ${d.security_issues.after} (${d.security_issues.delta})</div></div>
                        <div class="stat-mini-box"><span class="kpi-label">Quality Heuristic</span><div class="kpi-value" style="font-size:1.2rem;">${d.quality_score.before} &rarr; ${d.quality_score.after} (${d.quality_score.delta >= 0 ? '+' : ''}${d.quality_score.delta})</div></div>
                    </div>
                </div>
            `;
        } catch (e) {}
    }

    exportCurrentProjectReport(fmt) {
        if (!this.activeProjectDetail) return;
        const pId = this.activeProjectDetail.project.id;
        const aId = this.activeProjectDetail.analysis.id;
        const dl = fmt !== 'html';
        window.open(`/api/projects/${pId}/analyses/${aId}/report?format=${fmt}&download=${dl}`, '_blank');
    }

    async triggerProjectReanalysis() {
        if (!this.activeProjectDetail) return;
        const pId = this.activeProjectDetail.project.id;
        try {
            const res = await fetch(`/api/projects/${pId}/analyze`, { method: 'POST' });
            const data = await res.json();
            if (res.ok) {
                this.showToast('New repository analysis started!');
                this.openProjectDetail(pId, data.analysis_id);
            }
        } catch (e) {}
    }

    // --- PROFILE & OAUTH ACCOUNT LINKING ---
    async loadProfileData() {
        try {
            const res = await fetch('/api/profile/');
            if (!res.ok) return;
            const data = await res.json();
            const prof = data.profile;
            this.currentUser = prof;
            this.connectedAccounts = data.connected_accounts || [];
            this.passwordStatus = data.password_status || null;

            document.getElementById('prof-avatar-img').src = prof.avatar_url || '/static/avatar-default.svg';
            document.getElementById('prof-display-name').innerText = prof.full_name;
            document.getElementById('prof-display-email').innerText = prof.primary_email;
            document.getElementById('prof-display-id').innerText = `ID: ${prof.id}`;
            document.getElementById('prof-edit-name').value = prof.full_name || '';

            this.renderConnectedAccounts();
            this.renderProfileSecurity();
        } catch (e) {}
    }

    renderConnectedAccounts() {
        const container = document.getElementById('prof-accounts-list');
        if (!container) return;

        const providers = ['github', 'google'];
        let html = providers.map(prov => {
            const conn = this.connectedAccounts.find(a => a.provider === prov);
            const label = prov === 'github' ? 'GitHub' : 'Google';
            const actionFn = prov === 'github' ? 'app.openGitHubConnectModal()' : 'app.openGoogleConnectModal()';
            if (conn) {
                return `
                <div class="conn-account-row">
                    <div>
                        <strong style="color:var(--text-pure);">${label}</strong>
                        <span class="badge-dev-mode" style="margin-left:8px;">Connected</span>
                        <div class="muted-note" style="margin-top:4px;">Identity: <code>${this.escapeHtml(conn.provider_username || conn.provider_email)}</code> (${this.escapeHtml(conn.provider_user_id)})</div>
                    </div>
                    <button class="btn-nav-logout" onclick="app.unlinkOAuthProvider('${prov}')">Disconnect</button>
                </div>`;
            } else {
                return `
                <div class="conn-account-row">
                    <div>
                        <strong style="color:var(--text-pure);">${label}</strong>
                        <span class="meta-pill" style="margin-left:8px;">Not connected</span>
                        <div class="muted-note" style="margin-top:4px;">Connect your ${label} account to enable cross-provider authentication.</div>
                    </div>
                    <button class="btn-analyze" style="padding:6px 14px; font-size:0.8rem;" onclick="${actionFn}">Connect ${label}</button>
                </div>`;
            }
        }).join('');

        // Direct Account Deletion Action within the Connected Accounts Section
        html += `
        <div class="conn-danger-strip">
            <div class="conn-danger-info">
                <span class="conn-danger-badge">PERMANENT PURGE</span>
                <span class="conn-danger-text">Delete developer account and revoke all connected GitHub / Google identities</span>
            </div>
            <button class="btn-danger-action" onclick="app.openDeleteAccountModal()">
                <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><polyline points="3 6 5 6 21 6"></polyline><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"></path></svg>
                Delete Account
            </button>
        </div>`;

        container.innerHTML = html;
    }

    openDeleteAccountModal() {
        const modal = document.getElementById('delete-account-modal');
        const alertBox = document.getElementById('delete-modal-alert');
        const input = document.getElementById('delete-confirm-input');
        const btn = document.getElementById('btn-confirm-delete-account');
        if (alertBox) {
            alertBox.classList.add('hidden');
            alertBox.innerText = '';
        }
        if (input) {
            input.value = '';
        }
        if (btn) {
            btn.disabled = true;
            btn.innerText = 'Permanently Delete Account';
        }
        if (modal) {
            modal.classList.remove('hidden');
        }
    }

    closeDeleteAccountModal() {
        const modal = document.getElementById('delete-account-modal');
        if (modal) modal.classList.add('hidden');
    }

    validateDeleteInput() {
        const input = document.getElementById('delete-confirm-input');
        const btn = document.getElementById('btn-confirm-delete-account');
        if (!input || !btn) return;
        const val = input.value.trim();
        btn.disabled = (val !== 'DELETE');
    }

    async submitDeleteAccount() {
        const input = document.getElementById('delete-confirm-input');
        const alertBox = document.getElementById('delete-modal-alert');
        const btn = document.getElementById('btn-confirm-delete-account');

        if (!input || input.value.trim() !== 'DELETE') {
            if (alertBox) {
                alertBox.innerText = 'Please type DELETE exactly to confirm.';
                alertBox.classList.remove('hidden');
            }
            return;
        }

        if (btn) {
            btn.disabled = true;
            btn.innerText = 'Deleting Account...';
        }
        if (alertBox) alertBox.classList.add('hidden');

        try {
            const res = await fetch('/api/profile/delete', {
                method: 'DELETE',
                headers: { 'Content-Type': 'application/json' }
            });
            const data = await res.json();
            if (!res.ok) {
                if (alertBox) {
                    alertBox.innerText = data.error || 'Failed to delete account.';
                    alertBox.classList.remove('hidden');
                }
                if (btn) {
                    btn.disabled = false;
                    btn.innerText = 'Permanently Delete Account';
                }
                return;
            }

            this.closeDeleteAccountModal();
            this.showToast('Your account and all associated identities have been permanently deleted.');
            this.currentUser = null;
            this.connectedAccounts = [];
            this.updateAuthNavbar();
            this.navigatePlatform('auth');
        } catch (err) {
            if (alertBox) {
                alertBox.innerText = 'Deletion error: ' + err.message;
                alertBox.classList.remove('hidden');
            }
            if (btn) {
                btn.disabled = false;
                btn.innerText = 'Permanently Delete Account';
            }
        }
    }

    async saveProfileChanges() {
        const nameVal = document.getElementById('prof-edit-name').value.trim();
        if (!nameVal) return;
        try {
            const res = await fetch('/api/profile/', {
                method: 'PUT',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ full_name: nameVal })
            });
            const data = await res.json();
            if (res.ok) {
                this.currentUser = data.profile;
                this.updateAuthNavbar();
                this.loadProfileData();
                this.showToast('Profile updated!');
            }
        } catch (e) {}
    }

    async linkOAuthProvider(provider) {
        if (!this.currentUser) return;
        const uid = this.currentUser.id;
        const email = this.currentUser.primary_email;
        const uname = this.currentUser.username || 'dev_user';
        try {
            const res = await fetch('/api/profile/accounts/link', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    provider: provider,
                    provider_user_id: `${provider}_${uid}`,
                    provider_email: email,
                    provider_username: uname,
                    avatar_url: this.currentUser.avatar_url
                })
            });
            const data = await res.json();
            if (!res.ok) {
                this.showToast(data.error || 'Could not link account', 'error');
                return;
            }
            this.connectedAccounts = data.connected_accounts || [];
            this.renderConnectedAccounts();
            this.showToast(data.message);
        } catch (e) {}
    }

    async unlinkOAuthProvider(provider) {
        try {
            const res = await fetch('/api/profile/accounts/unlink', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ provider })
            });
            const data = await res.json();
            if (!res.ok) {
                this.showToast(data.error || 'Cannot unlink account', 'error');
                return;
            }
            this.connectedAccounts = data.connected_accounts || [];
            this.renderConnectedAccounts();
            this.showToast(data.message);
        } catch (e) {}
    }

    // --- ACCOUNT SECURITY & PASSWORD CREDENTIALS ---
    renderProfileSecurity() {
        const badge = document.getElementById('prof-pwd-status-badge');
        const container = document.getElementById('prof-pwd-content');
        if (!container) return;

        const ps = this.passwordStatus;
        if (!ps || !ps.has_password) {
            if (badge) {
                badge.innerText = 'OAuth Only (No Password)';
                badge.className = 'meta-pill';
            }
            container.innerHTML = `
                <div style="background: var(--bg-surface-subtle); border: 1px solid var(--border-card); border-radius: var(--radius-sm); padding: 18px;">
                    <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 14px;">
                        <div>
                            <strong style="color: var(--text-pure); font-size: 0.95rem;">Direct Password Not Configured</strong>
                            <p class="muted-note" style="margin-top: 4px; max-width: 600px; font-size: 0.84rem; line-height: 1.5;">
                                You are signed in via OAuth. Create an account password to enable standard email sign-in from any device.
                            </p>
                        </div>
                        <button type="button" class="btn-analyze" style="padding: 8px 16px; font-size: 0.85rem;" onclick="app.openSetPasswordModal()">
                            Set Account Password
                        </button>
                    </div>
                </div>
            `;
        } else {
            if (badge) {
                badge.innerText = 'Password Configured';
                badge.className = 'badge-dev-mode';
            }

            let cooldownNotice = '';
            if (!ps.can_change) {
                cooldownNotice = `
                    <div style="background: #fffbeb; border: 1px solid #fde68a; border-radius: var(--radius-sm); padding: 14px 16px; margin-bottom: 14px; display: flex; align-items: flex-start; gap: 10px;">
                        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#d97706" stroke-width="2.2" style="flex-shrink:0; margin-top:2px;"><circle cx="12" cy="12" r="10"></circle><polyline points="12 6 12 12 16 14"></polyline></svg>
                        <div style="font-size: 0.84rem; color: #92400e; line-height: 1.5;">
                            <strong>72-Hour Security Cooldown Active:</strong> Password was updated recently. Next change is permitted in <strong>${ps.cooldown_hours_remaining}h ${ps.cooldown_minutes_remaining}m</strong>.
                        </div>
                    </div>
                `;
            } else {
                cooldownNotice = `
                    <div style="background: var(--bg-surface-subtle); border: 1px solid var(--border-card); border-radius: var(--radius-sm); padding: 12px 14px; margin-bottom: 14px; font-size: 0.82rem; color: var(--text-secondary); line-height: 1.5;">
                        Direct email login is active. You are eligible to update your password. New password cannot match either of your previous 2 passwords.
                    </div>
                `;
            }

            const lastChangedText = ps.last_changed_at ? `Last updated: ${this.escapeHtml(ps.last_changed_at)} UTC` : 'Password active';

            container.innerHTML = `
                ${cooldownNotice}
                <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 14px; padding-top: 4px;">
                    <div>
                        <strong style="color: var(--text-pure); font-size: 0.92rem;">Direct Email Authentication</strong>
                        <div class="muted-note" style="margin-top: 2px; font-size: 0.82rem;">${lastChangedText}</div>
                    </div>
                    <button type="button" class="btn-secondary-action" style="padding: 8px 16px; font-size: 0.85rem;" onclick="app.openChangePasswordModal()">
                        Change Password
                    </button>
                </div>
            `;
        }
    }

    promptInitialPasswordSetup(title, desc) {
        const modal = document.getElementById('initial-password-modal');
        const alertBox = document.getElementById('init-pwd-alert');
        const titleEl = document.getElementById('init-pwd-modal-title');
        const descEl = document.getElementById('init-pwd-modal-desc');
        const p1 = document.getElementById('init-pwd-input');
        const p2 = document.getElementById('init-pwd-confirm');
        const btn = document.getElementById('btn-submit-init-pwd');

        if (alertBox) {
            alertBox.classList.add('hidden');
            alertBox.innerText = '';
        }
        if (titleEl && title) titleEl.innerText = title;
        if (descEl && desc) descEl.innerText = desc;
        if (p1) p1.value = '';
        if (p2) p2.value = '';
        if (btn) {
            btn.disabled = false;
            btn.innerText = 'Set Password';
        }
        if (modal) modal.classList.remove('hidden');
    }

    closeInitialPasswordModal() {
        const modal = document.getElementById('initial-password-modal');
        if (modal) modal.classList.add('hidden');
    }

    openSetPasswordModal() {
        this.promptInitialPasswordSetup(
            'Set Account Password',
            'Configure a password for your account to enable direct sign-in with your email address in addition to GitHub / Google.'
        );
    }

    async submitInitialPassword() {
        const p1 = document.getElementById('init-pwd-input');
        const p2 = document.getElementById('init-pwd-confirm');
        const alertBox = document.getElementById('init-pwd-alert');
        const btn = document.getElementById('btn-submit-init-pwd');

        const pass = p1 ? p1.value : '';
        const confirm = p2 ? p2.value : '';

        if (!pass || !confirm) {
            if (alertBox) {
                alertBox.innerText = 'Both password fields are required.';
                alertBox.classList.remove('hidden');
            }
            return;
        }
        if (pass.length < 6) {
            if (alertBox) {
                alertBox.innerText = 'Password must be at least 6 characters.';
                alertBox.classList.remove('hidden');
            }
            return;
        }
        if (pass !== confirm) {
            if (alertBox) {
                alertBox.innerText = 'Passwords do not match. Please re-enter.';
                alertBox.classList.remove('hidden');
            }
            return;
        }

        if (alertBox) alertBox.classList.add('hidden');
        if (btn) {
            btn.disabled = true;
            btn.innerText = 'Creating Password...';
        }

        try {
            const res = await fetch('/api/auth/set-initial-password', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ password: pass, confirm_password: confirm })
            });
            const data = await res.json();
            if (!res.ok) {
                if (alertBox) {
                    alertBox.innerText = data.error || 'Failed to set password.';
                    alertBox.classList.remove('hidden');
                }
                return;
            }

            this.closeInitialPasswordModal();
            this.showToast(data.message || 'Password created successfully! You can now sign in with email and password.');
            if (data.password_status) {
                this.passwordStatus = data.password_status;
                this.renderProfileSecurity();
            } else {
                this.loadProfileData();
            }
        } catch (err) {
            if (alertBox) {
                alertBox.innerText = 'Error: ' + err.message;
                alertBox.classList.remove('hidden');
            }
        } finally {
            if (btn) {
                btn.disabled = false;
                btn.innerText = 'Set Password';
            }
        }
    }

    openChangePasswordModal() {
        const modal = document.getElementById('change-password-modal');
        const alertBox = document.getElementById('chg-pwd-alert');
        const oldP = document.getElementById('chg-pwd-old');
        const otVal = document.getElementById('chg-pwd-otp');
        const newP = document.getElementById('chg-pwd-new');
        const confP = document.getElementById('chg-pwd-confirm');
        const btn = document.getElementById('btn-submit-chg-pwd');
        const sendOtpBtn = document.getElementById('btn-send-chg-otp');

        if (oldP) oldP.value = '';
        if (otVal) otVal.value = '';
        if (newP) newP.value = '';
        if (confP) confP.value = '';
        if (sendOtpBtn) {
            sendOtpBtn.innerText = 'Send Code';
            sendOtpBtn.disabled = false;
        }

        if (this.passwordStatus && !this.passwordStatus.can_change) {
            if (alertBox) {
                alertBox.innerText = `72-Hour Cooldown Active: Password cannot be changed for another ${this.passwordStatus.cooldown_hours_remaining}h ${this.passwordStatus.cooldown_minutes_remaining}m.`;
                alertBox.classList.remove('hidden');
            }
        } else {
            if (alertBox) alertBox.classList.add('hidden');
        }

        if (btn) {
            btn.disabled = false;
            btn.innerText = 'Update Password';
        }
        if (modal) modal.classList.remove('hidden');
    }

    async sendChangePasswordOtp() {
        const sendOtpBtn = document.getElementById('btn-send-chg-otp');
        const alertBox = document.getElementById('chg-pwd-alert');
        const otVal = document.getElementById('chg-pwd-otp');

        if (sendOtpBtn) {
            sendOtpBtn.disabled = true;
            sendOtpBtn.innerText = 'Sending...';
        }
        if (alertBox) alertBox.classList.add('hidden');

        try {
            const res = await fetch('/api/auth/change-password/send-otp', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' }
            });
            const data = await res.json();
            if (!res.ok) {
                if (alertBox) {
                    alertBox.innerText = data.error || 'Failed to send verification code.';
                    alertBox.classList.remove('hidden');
                }
                return;
            }

            this.showToast(data.message || 'Verification code sent to your registered email.');
            if (data.dev_otp && otVal) {
                otVal.value = data.dev_otp;
                this.showToast(`Dev Sandbox: Auto-filled OTP (${data.dev_otp})`);
            }
            if (otVal) otVal.focus();
            if (sendOtpBtn) sendOtpBtn.innerText = 'Resend Code';
        } catch (err) {
            if (alertBox) {
                alertBox.innerText = 'Error sending code: ' + err.message;
                alertBox.classList.remove('hidden');
            }
        } finally {
            if (sendOtpBtn) sendOtpBtn.disabled = false;
        }
    }

    closeChangePasswordModal() {
        const modal = document.getElementById('change-password-modal');
        if (modal) modal.classList.add('hidden');
    }

    async submitChangePassword() {
        const oldP = document.getElementById('chg-pwd-old');
        const otVal = document.getElementById('chg-pwd-otp');
        const newP = document.getElementById('chg-pwd-new');
        const confP = document.getElementById('chg-pwd-confirm');
        const alertBox = document.getElementById('chg-pwd-alert');
        const btn = document.getElementById('btn-submit-chg-pwd');

        const oldVal = oldP ? oldP.value : '';
        const otpCode = otVal ? otVal.value.trim() : '';
        const newVal = newP ? newP.value : '';
        const confVal = confP ? confP.value : '';

        if (!oldVal || !newVal || !confVal) {
            if (alertBox) {
                alertBox.innerText = 'All password fields are required.';
                alertBox.classList.remove('hidden');
            }
            return;
        }
        if (!otpCode) {
            if (alertBox) {
                alertBox.innerText = 'Email verification code is required. Click "Send Code" to receive an OTP.';
                alertBox.classList.remove('hidden');
            }
            return;
        }
        if (newVal.length < 6) {
            if (alertBox) {
                alertBox.innerText = 'New password must be at least 6 characters.';
                alertBox.classList.remove('hidden');
            }
            return;
        }
        if (newVal !== confVal) {
            if (alertBox) {
                alertBox.innerText = 'New password and confirmation do not match.';
                alertBox.classList.remove('hidden');
            }
            return;
        }
        if (oldVal === newVal) {
            if (alertBox) {
                alertBox.innerText = 'New password cannot be identical to current password.';
                alertBox.classList.remove('hidden');
            }
            return;
        }

        if (alertBox) alertBox.classList.add('hidden');
        if (btn) {
            btn.disabled = true;
            btn.innerText = 'Updating Password...';
        }

        try {
            const res = await fetch('/api/auth/change-password', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    old_password: oldVal,
                    otp: otpCode,
                    new_password: newVal,
                    confirm_password: confVal
                })
            });
            const data = await res.json();
            if (!res.ok) {
                if (alertBox) {
                    alertBox.innerText = data.error || 'Failed to change password.';
                    alertBox.classList.remove('hidden');
                }
                return;
            }

            this.closeChangePasswordModal();
            this.showToast(data.message || 'Password changed successfully!');
            if (data.password_status) {
                this.passwordStatus = data.password_status;
                this.renderProfileSecurity();
            } else {
                this.loadProfileData();
            }
        } catch (err) {
            if (alertBox) {
                alertBox.innerText = 'Error: ' + err.message;
                alertBox.classList.remove('hidden');
            }
        } finally {
            if (btn) {
                btn.disabled = false;
                btn.innerText = 'Update Password';
            }
        }
    }

    // --- FORGOT PASSWORD FLOW ---
    openForgotPasswordModal() {
        const modal = document.getElementById('forgot-password-modal');
        const alertBox = document.getElementById('forgot-pwd-alert');
        const emailInput = document.getElementById('forgot-pwd-email');
        const otpInput = document.getElementById('forgot-pwd-otp');
        const newP = document.getElementById('forgot-pwd-new');
        const confP = document.getElementById('forgot-pwd-confirm');
        const sendOtpBtn = document.getElementById('btn-forgot-send-otp');
        const resetBtn = document.getElementById('btn-submit-forgot-reset');

        if (alertBox) {
            alertBox.classList.add('hidden');
            alertBox.innerText = '';
        }

        // Auto-fill email if typed in sign-in form
        const signInEmail = document.getElementById('auth-signin-email');
        if (emailInput) {
            emailInput.value = (signInEmail && signInEmail.value.trim()) ? signInEmail.value.trim() : '';
        }
        if (otpInput) otpInput.value = '';
        if (newP) newP.value = '';
        if (confP) confP.value = '';
        if (sendOtpBtn) {
            sendOtpBtn.innerText = 'Send Verification Code';
            sendOtpBtn.disabled = false;
        }
        if (resetBtn) {
            resetBtn.disabled = false;
            resetBtn.innerText = 'Reset Password';
        }

        if (modal) modal.classList.remove('hidden');
    }

    closeForgotPasswordModal() {
        const modal = document.getElementById('forgot-password-modal');
        if (modal) modal.classList.add('hidden');
    }

    async submitForgotPasswordSendOtp() {
        const emailInput = document.getElementById('forgot-pwd-email');
        const alertBox = document.getElementById('forgot-pwd-alert');
        const sendOtpBtn = document.getElementById('btn-forgot-send-otp');
        const otpInput = document.getElementById('forgot-pwd-otp');
        const email = emailInput ? emailInput.value.trim() : '';

        if (!email || !email.includes('@')) {
            if (alertBox) {
                alertBox.innerText = 'Please enter a valid registered email address.';
                alertBox.classList.remove('hidden');
            }
            return;
        }

        if (sendOtpBtn) {
            sendOtpBtn.disabled = true;
            sendOtpBtn.innerText = 'Sending Code...';
        }
        if (alertBox) alertBox.classList.add('hidden');

        try {
            const res = await fetch('/api/auth/forgot-password/send-otp', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ email: email })
            });
            const data = await res.json();
            if (!res.ok) {
                if (alertBox) {
                    alertBox.innerText = data.error || 'Failed to send verification code.';
                    alertBox.classList.remove('hidden');
                }
                return;
            }

            this.showToast(data.message || 'Verification code sent to your email.');
            if (data.dev_otp && otpInput) {
                otpInput.value = data.dev_otp;
                this.showToast(`Dev Sandbox: Auto-filled OTP (${data.dev_otp})`);
            }
            if (otpInput) otpInput.focus();
            if (sendOtpBtn) sendOtpBtn.innerText = 'Resend Code';
        } catch (err) {
            if (alertBox) {
                alertBox.innerText = 'Error: ' + err.message;
                alertBox.classList.remove('hidden');
            }
        } finally {
            if (sendOtpBtn) sendOtpBtn.disabled = false;
        }
    }

    async submitForgotPasswordVerifyReset() {
        const emailInput = document.getElementById('forgot-pwd-email');
        const otpInput = document.getElementById('forgot-pwd-otp');
        const newP = document.getElementById('forgot-pwd-new');
        const confP = document.getElementById('forgot-pwd-confirm');
        const alertBox = document.getElementById('forgot-pwd-alert');
        const resetBtn = document.getElementById('btn-submit-forgot-reset');

        const email = emailInput ? emailInput.value.trim() : '';
        const otpCode = otpInput ? otpInput.value.trim() : '';
        const newVal = newP ? newP.value : '';
        const confVal = confP ? confP.value : '';

        if (!email || !email.includes('@')) {
            if (alertBox) {
                alertBox.innerText = 'Valid email address is required.';
                alertBox.classList.remove('hidden');
            }
            return;
        }
        if (!otpCode || otpCode.length < 6) {
            if (alertBox) {
                alertBox.innerText = 'Please enter the 6-digit verification code sent to your email.';
                alertBox.classList.remove('hidden');
            }
            return;
        }
        if (!newVal || newVal.length < 6) {
            if (alertBox) {
                alertBox.innerText = 'New password must be at least 6 characters.';
                alertBox.classList.remove('hidden');
            }
            return;
        }
        if (newVal !== confVal) {
            if (alertBox) {
                alertBox.innerText = 'Passwords do not match. Please verify confirmation.';
                alertBox.classList.remove('hidden');
            }
            return;
        }

        if (alertBox) alertBox.classList.add('hidden');
        if (resetBtn) {
            resetBtn.disabled = true;
            resetBtn.innerText = 'Resetting Password...';
        }

        try {
            const res = await fetch('/api/auth/forgot-password/verify-reset', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    email: email,
                    otp: otpCode,
                    new_password: newVal,
                    confirm_password: confVal
                })
            });
            const data = await res.json();
            if (!res.ok) {
                if (alertBox) {
                    alertBox.innerText = data.error || 'Failed to reset password.';
                    alertBox.classList.remove('hidden');
                }
                return;
            }

            this.closeForgotPasswordModal();
            this.showToast(data.message || 'Password reset successfully! You can now sign in.');

            // Pre-fill signin form
            const signInEmail = document.getElementById('auth-signin-email');
            const signInPass = document.getElementById('auth-signin-password');
            if (signInEmail) signInEmail.value = email;
            if (signInPass) signInPass.value = newVal;

            this.navigatePlatform('auth');
            this.switchAuthMode('signin');
        } catch (err) {
            if (alertBox) {
                alertBox.innerText = 'Error: ' + err.message;
                alertBox.classList.remove('hidden');
            }
        } finally {
            if (resetBtn) {
                resetBtn.disabled = false;
                resetBtn.innerText = 'Reset Password';
            }
        }
    }
}

// Initialize CodePulse singleton
window.app = new CodePulseApp();
