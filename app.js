document.addEventListener("DOMContentLoaded", () => {
    // Cache UI elements
    const uploadZone = document.getElementById("upload-zone");
    const fileInput = document.getElementById("file-input");
    const resultZone = document.getElementById("result-zone");
    
    // Settings elements
    const settingTopN = document.getElementById("setting-top-n");
    const topNVal = document.getElementById("top-n-val");
    const settingOcr = document.getElementById("setting-ocr");

    // Workspace elements
    const filesQueueList = document.getElementById("files-queue-list");
    const queueProgressPercent = document.getElementById("queue-progress-percent");
    const queueProgressBar = document.getElementById("queue-progress-bar");
    
    // Views
    const dashboardView = document.getElementById("dashboard-view");
    const singleFileView = document.getElementById("single-file-view");
    
    // Dashboard elements
    const dashTotalFiles = document.getElementById("dash-total-files");
    const dashSuccessRate = document.getElementById("dash-success-rate");
    const dashAvgTime = document.getElementById("dash-avg-time");
    const dashTotalKeywords = document.getElementById("dash-total-keywords");
    const aggregatedKeywordsContainer = document.getElementById("aggregated-keywords-container");
    const papersTableBody = document.getElementById("papers-table-body");

    // Single File Detail elements
    const btnBack = document.getElementById("btn-back");
    const btnBackToDash = document.getElementById("btn-back-to-dash");
    const resFilename = document.getElementById("res-filename");
    const resTitle = document.getElementById("res-title");
    const statMethod = document.getElementById("stat-method");
    const statQuality = document.getElementById("stat-quality");
    const statQualityBar = document.getElementById("stat-quality-bar");
    const statOcr = document.getElementById("stat-ocr");
    const statTime = document.getElementById("stat-time");
    
    const abstractCard = document.getElementById("abstract-card");
    const resAbstract = document.getElementById("res-abstract");
    const summaryCard = document.getElementById("summary-card");
    const resSummary = document.getElementById("res-summary");
    const gapsCard = document.getElementById("gaps-card");
    const gapsList = document.getElementById("gaps-list");
    const domainsCard = document.getElementById("domains-card");
    const domainsContainer = document.getElementById("domains-container");
    const keywordsContainer = document.getElementById("keywords-container");
    const warningsCard = document.getElementById("warnings-card");
    const warningsList = document.getElementById("warnings-list");
    const errorsCard = document.getElementById("errors-card");
    const errorsList = document.getElementById("errors-list");

    // State Variables
    let uploadQueue = []; // array of { id, file, status, data, error }
    let isProcessing = false;
    let activeFileId = null; // null means viewing dashboard

    // Initialize Settings from API
    fetch("/api/config")
        .then(res => res.json())
        .then(config => {
            // Fixed standard: 5 keywords per paper
            settingTopN.value = 5;
            topNVal.textContent = 5;
            settingOcr.checked = config.enable_ocr || false;
        })
        .catch(err => console.error("Could not load backend config:", err));

    // Reset and return to upload mode
    btnBack.addEventListener("click", () => {
        resultZone.classList.add("hidden");
        uploadZone.classList.remove("hidden");
        fileInput.value = ""; // Clear file choice
        uploadQueue = [];
        activeFileId = null;
        isProcessing = false;
        queueProgressPercent.textContent = "0%";
        queueProgressBar.style.width = "0%";
    });

    // View dashboard click
    btnBackToDash.addEventListener("click", () => {
        showDashboard();
    });

    // Click on Dropzone triggers hidden file input
    uploadZone.addEventListener("click", () => {
        fileInput.click();
    });

    fileInput.addEventListener("change", (e) => {
        if (e.target.files.length > 0) {
            handleMultipleFiles(e.target.files);
        }
    });

    // Drag and drop event listeners
    ["dragenter", "dragover"].forEach(eventName => {
        uploadZone.addEventListener(eventName, (e) => {
            e.preventDefault();
            e.stopPropagation();
            uploadZone.classList.add("dragover");
        }, false);
    });

    ["dragleave", "drop"].forEach(eventName => {
        uploadZone.addEventListener(eventName, (e) => {
            e.preventDefault();
            e.stopPropagation();
            uploadZone.classList.remove("dragover");
        }, false);
    });

    uploadZone.addEventListener("drop", (e) => {
        const dt = e.dataTransfer;
        const files = dt.files;
        if (files.length > 0) {
            const pdfFiles = Array.from(files).filter(f => f.name.toLowerCase().endsWith(".pdf"));
            if (pdfFiles.length === 0) {
                alert("Please upload PDF documents.");
                return;
            }
            handleMultipleFiles(pdfFiles);
        }
    });

    // Batch File orchestration
    function handleMultipleFiles(files) {
        // Show Workspace Zone
        uploadZone.classList.add("hidden");
        resultZone.classList.remove("hidden");
        
        // Default to showing Dashboard first
        showDashboard();

        // Convert files to queue items
        const startIndex = uploadQueue.length;
        for (let i = 0; i < files.length; i++) {
            const file = files[i];
            const fileId = `file-${startIndex + i}-${Date.now()}`;
            uploadQueue.push({
                id: fileId,
                file: file,
                status: "queued",
                data: null,
                error: null
            });
        }

        renderQueueList();
        updateQueueProgressBar();
        updateDashboard();

        // Start sequential pipeline processing
        if (!isProcessing) {
            processNextInQueue();
        }
    }

    // Process next item in queue sequentially
    async function processNextInQueue() {
        const nextItem = uploadQueue.find(item => item.status === "queued");
        if (!nextItem) {
            isProcessing = false;
            updateQueueProgressBar();
            return;
        }

        isProcessing = true;
        nextItem.status = "processing";
        renderQueueList();
        updateQueueProgressBar();
        updateDashboard();

        // If currently viewing this file, update detail view to show loading state
        if (activeFileId === nextItem.id) {
            displaySingleFileResult(nextItem);
        }

        // Build FormData
        const formData = new FormData();
        formData.append("file", nextItem.file);
        formData.append("top_n", settingTopN.value);
        formData.append("enable_ocr", settingOcr.checked);

        try {
            const res = await fetch("/api/extract", {
                method: "POST",
                body: formData
            });
            const data = await res.json();

            if (res.ok && data.success) {
                nextItem.status = "completed";
                nextItem.data = data;
            } else {
                nextItem.status = "failed";
                nextItem.error = (data.errors && data.errors.join(", ")) || `HTTP error ${res.status}`;
            }
        } catch (err) {
            nextItem.status = "failed";
            nextItem.error = err.message || "Network error: Could not reach backend extractor service.";
        }

        renderQueueList();
        updateQueueProgressBar();
        updateDashboard();

        // Auto-navigate to this file's detail view to show summary, domains, gaps
        if (nextItem.status === "completed" || nextItem.status === "failed") {
            selectQueueItem(nextItem.id);
        }

        // Process next item
        processNextInQueue();
    }

    // Update Overall Progress Bar
    function updateQueueProgressBar() {
        if (uploadQueue.length === 0) {
            queueProgressPercent.textContent = "0%";
            queueProgressBar.style.width = "0%";
            return;
        }

        const finishedCount = uploadQueue.filter(item => item.status === "completed" || item.status === "failed").length;
        const percent = Math.round((finishedCount / uploadQueue.length) * 100);
        queueProgressPercent.textContent = `${percent}%`;
        queueProgressBar.style.width = `${percent}%`;
    }

    // Render files list in sidebar queue
    function renderQueueList() {
        filesQueueList.innerHTML = "";
        uploadQueue.forEach(item => {
            const div = document.createElement("div");
            div.className = `queue-item ${activeFileId === item.id ? "active" : ""}`;

            const metaDiv = document.createElement("div");
            metaDiv.className = "queue-item-left";

            const nameSpan = document.createElement("span");
            nameSpan.className = "queue-item-name";
            nameSpan.textContent = item.file.name;
            nameSpan.title = item.file.name;

            const sizeSpan = document.createElement("span");
            sizeSpan.className = "queue-item-size";
            sizeSpan.textContent = formatBytes(item.file.size);

            metaDiv.appendChild(nameSpan);
            metaDiv.appendChild(sizeSpan);

            const rightDiv = document.createElement("div");
            rightDiv.className = "queue-item-right";

            const statusIndicator = document.createElement("span");
            statusIndicator.className = `status-indicator ${item.status}`;

            if (item.status === "queued") {
                statusIndicator.textContent = "Queued";
            } else if (item.status === "processing") {
                statusIndicator.textContent = "Extracting";
            } else if (item.status === "completed") {
                statusIndicator.textContent = "Done";
            } else if (item.status === "failed") {
                statusIndicator.textContent = "Failed";
            }

            rightDiv.appendChild(statusIndicator);

            div.appendChild(metaDiv);
            div.appendChild(rightDiv);

            div.addEventListener("click", () => {
                selectQueueItem(item.id);
            });

            filesQueueList.appendChild(div);
        });
    }

    // Select and display details for specific file in workspace
    function selectQueueItem(id) {
        activeFileId = id;
        renderQueueList();
        
        const item = uploadQueue.find(item => item.id === id);
        if (item) {
            displaySingleFileResult(item);
        }
    }

    // Show Batch Summary Dashboard
    function showDashboard() {
        activeFileId = null;
        renderQueueList();
        singleFileView.classList.add("hidden");
        dashboardView.classList.remove("hidden");
        updateDashboard();
    }

    // Update dynamic statistics and aggregated keywords cloud on Dashboard
    function updateDashboard() {
        dashTotalFiles.textContent = uploadQueue.length;
        
        const completed = uploadQueue.filter(item => item.status === "completed");
        const failed = uploadQueue.filter(item => item.status === "failed");
        const totalProcessed = completed.length + failed.length;

        // Success Rate
        if (totalProcessed === 0) {
            dashSuccessRate.textContent = "0%";
        } else {
            const rate = Math.round((completed.length / totalProcessed) * 100);
            dashSuccessRate.textContent = `${rate}%`;
        }

        // Average Processing Time
        if (completed.length === 0) {
            dashAvgTime.textContent = "0.0s";
        } else {
            const totalTime = completed.reduce((sum, item) => sum + (item.data.processing_time_seconds || 0), 0);
            const avgTime = totalTime / completed.length;
            dashAvgTime.textContent = `${avgTime.toFixed(2)}s`;
        }

        // Aggregate keywords across all successfully processed papers
        const keywordMap = {};
        completed.forEach(item => {
            if (item.data && item.data.keywords) {
                item.data.keywords.forEach(kw => {
                    const normTerm = kw.term.trim().toLowerCase();
                    if (!keywordMap[normTerm]) {
                        keywordMap[normTerm] = {
                            term: kw.term, // Keep original casing
                            count: 0,
                            totalScore: 0,
                            sources: new Set()
                        };
                    }
                    keywordMap[normTerm].count += 1;
                    keywordMap[normTerm].totalScore += kw.score;
                    kw.sources.forEach(src => keywordMap[normTerm].sources.add(src));
                });
            }
        });

        const aggKeywords = Object.values(keywordMap).map(k => ({
            term: k.term,
            count: k.count,
            avgScore: k.totalScore / k.count,
            sources: Array.from(k.sources)
        }));

        // Sort: primary key = frequency (descending), secondary key = average relevance score (descending)
        aggKeywords.sort((a, b) => {
            if (b.count !== a.count) {
                return b.count - a.count;
            }
            return b.avgScore - a.avgScore;
        });

        dashTotalKeywords.textContent = aggKeywords.length;

        // Render aggregated keywords
        aggregatedKeywordsContainer.innerHTML = "";
        if (aggKeywords.length === 0) {
            aggregatedKeywordsContainer.innerHTML = `
                <div style="grid-column: 1/-1; text-align: center; padding: 2rem; color: var(--text-muted);">
                    Waiting for keyword extraction to complete...
                </div>`;
        } else {
            aggKeywords.slice(0, 15).forEach(kw => {
                const card = document.createElement("div");
                card.className = "keyword-tag-card";

                const topRow = document.createElement("div");
                topRow.className = "keyword-top-row";

                const termSpan = document.createElement("span");
                termSpan.className = "keyword-term";
                termSpan.textContent = kw.term;

                const freqBadge = document.createElement("span");
                freqBadge.className = "keyword-frequency-tag";
                freqBadge.textContent = `${kw.count} ${kw.count === 1 ? 'paper' : 'papers'}`;
                termSpan.appendChild(freqBadge);

                const scoreSpan = document.createElement("span");
                scoreSpan.className = "keyword-score";
                scoreSpan.textContent = `Avg: ${kw.avgScore.toFixed(3)}`;

                topRow.appendChild(termSpan);
                topRow.appendChild(scoreSpan);

                const sourcesRow = document.createElement("div");
                sourcesRow.className = "keyword-sources-row";

                kw.sources.forEach(src => {
                    const badge = document.createElement("span");
                    badge.className = `source-badge ${src}`;
                    badge.textContent = src.replace("_", " ");
                    sourcesRow.appendChild(badge);
                });

                card.appendChild(topRow);
                card.appendChild(sourcesRow);
                aggregatedKeywordsContainer.appendChild(card);
            });
        }

        // Render Index Table rows
        papersTableBody.innerHTML = "";
        if (uploadQueue.length === 0) {
            papersTableBody.innerHTML = `<tr><td colspan="5" style="text-align: center; padding: 2rem; color: var(--text-muted);">No documents added to workspace yet.</td></tr>`;
        } else {
            uploadQueue.forEach(item => {
                const tr = document.createElement("tr");
                tr.style.cursor = "pointer";
                tr.addEventListener("click", (e) => {
                    e.stopPropagation();
                    selectQueueItem(item.id);
                });

                const tdName = document.createElement("td");
                tdName.className = "paper-row-title";
                tdName.textContent = item.file.name;

                const tdMethod = document.createElement("td");
                tdMethod.textContent = (item.data && item.data.text_extraction && item.data.text_extraction.method.toUpperCase()) || "-";

                const tdQuality = document.createElement("td");
                if (item.data && item.data.text_extraction && item.data.text_extraction.quality_score !== null) {
                    const pct = Math.round(item.data.text_extraction.quality_score * 100);
                    tdQuality.textContent = `${pct}%`;
                } else {
                    tdQuality.textContent = "-";
                }

                const tdKeywords = document.createElement("td");
                tdKeywords.textContent = (item.data && item.data.keywords && item.data.keywords.length) || 0;

                const tdStatus = document.createElement("td");
                const badge = document.createElement("span");
                if (item.status === "completed") {
                    badge.className = "table-badge success";
                    badge.textContent = "SUCCESS";
                } else if (item.status === "failed") {
                    badge.className = "table-badge error";
                    badge.textContent = "FAILED";
                } else if (item.status === "processing") {
                    badge.className = "table-badge";
                    badge.style.background = "rgba(129, 140, 248, 0.1)";
                    badge.style.color = "var(--color-primary)";
                    badge.textContent = "EXTRACTING";
                } else {
                    badge.className = "table-badge";
                    badge.style.background = "rgba(255, 255, 255, 0.05)";
                    badge.style.color = "var(--text-muted)";
                    badge.textContent = "QUEUED";
                }
                tdStatus.appendChild(badge);

                tr.appendChild(tdName);
                tr.appendChild(tdMethod);
                tr.appendChild(tdQuality);
                tr.appendChild(tdKeywords);
                tr.appendChild(tdStatus);

                papersTableBody.appendChild(tr);
            });
        }
    }

    // Display Detail View of single selected file
    function displaySingleFileResult(queueItem) {
        dashboardView.classList.add("hidden");
        singleFileView.classList.remove("hidden");
        
        resFilename.textContent = queueItem.file.name;
        
        if (queueItem.status === "queued" || queueItem.status === "processing") {
            resTitle.textContent = queueItem.status === "queued" ? "Waiting in Queue..." : "Extracting Knowledge...";
            
            document.querySelector(".single-file-view .stats-grid").style.opacity = "0.2";
            abstractCard.classList.add("hidden");
            summaryCard.classList.add("hidden");
            gapsCard.classList.add("hidden");
            domainsCard.classList.add("hidden");
            keywordsContainer.innerHTML = `
                <div style="text-align: center; padding: 3rem; grid-column: 1/-1; color: var(--text-secondary);">
                    <div class="spinner" style="width: 40px; height: 40px; margin: 0 auto 1.5rem; position: relative;"></div>
                    <p class="abstract-text">Running machine learning & NLP extraction pipeline...</p>
                </div>`;
            warningsCard.classList.add("hidden");
            errorsCard.classList.add("hidden");

            statMethod.textContent = "-";
            statQuality.textContent = "-";
            statQualityBar.style.width = "0%";
            statOcr.textContent = "-";
            statTime.textContent = "-";
            return;
        }

        if (queueItem.status === "failed") {
            resTitle.textContent = "Pipeline Failed";
            document.querySelector(".single-file-view .stats-grid").style.opacity = "0.2";
            abstractCard.classList.add("hidden");
            summaryCard.classList.add("hidden");
            gapsCard.classList.add("hidden");
            domainsCard.classList.add("hidden");
            keywordsContainer.innerHTML = "";
            warningsCard.classList.add("hidden");

            errorsCard.classList.remove("hidden");
            errorsList.innerHTML = `<li>${queueItem.error || "An unknown error occurred during extraction."}</li>`;

            statMethod.textContent = "-";
            statQuality.textContent = "-";
            statQualityBar.style.width = "0%";
            statOcr.textContent = "-";
            statTime.textContent = "-";
            return;
        }

        // status === 'completed'
        const data = queueItem.data;
        document.querySelector(".single-file-view .stats-grid").style.opacity = "1";
        errorsCard.classList.add("hidden");

        resTitle.textContent = data.title || queueItem.file.name.replace(".pdf", "").replace(/[-_]+/g, " ");

        // Set Stats
        const method = data.text_extraction.method;
        statMethod.textContent = method ? method.toUpperCase() : "N/A";
        
        const score = data.text_extraction.quality_score;
        if (score !== null) {
            const percent = Math.round(score * 100);
            statQuality.textContent = `${percent}%`;
            statQualityBar.style.width = `${percent}%`;
        } else {
            statQuality.textContent = "N/A";
            statQualityBar.style.width = "0%";
        }

        statOcr.textContent = data.text_extraction.ocr_used ? "Enabled (Fallback)" : "Disabled";
        statTime.textContent = `${data.processing_time_seconds.toFixed(2)}s`;

        // Set Abstract
        if (data.abstract) {
            abstractCard.classList.remove("hidden");
            resAbstract.textContent = data.abstract;
        } else {
            abstractCard.classList.add("hidden");
        }

        // Set Summary
        if (data.summary) {
            summaryCard.classList.remove("hidden");
            resSummary.textContent = data.summary;
        } else {
            summaryCard.classList.add("hidden");
        }

        // Set Gaps
        gapsList.innerHTML = "";
        if (data.gaps && data.gaps.length > 0) {
            gapsCard.classList.remove("hidden");
            data.gaps.forEach(gap => {
                const li = document.createElement("li");
                li.textContent = gap;
                gapsList.appendChild(li);
            });
        } else {
            gapsCard.classList.add("hidden");
        }

        // Set Domains
        domainsContainer.innerHTML = "";
        if (data.domains && data.domains.length > 0) {
            domainsCard.classList.remove("hidden");
            data.domains.forEach(domain => {
                const badge = document.createElement("span");
                badge.className = "domain-badge";
                badge.textContent = domain;
                domainsContainer.appendChild(badge);
            });
        } else {
            domainsCard.classList.add("hidden");
        }

        // Render Keywords
        keywordsContainer.innerHTML = "";
        if (data.keywords && data.keywords.length > 0) {
            data.keywords.forEach(kw => {
                const card = document.createElement("div");
                card.className = "keyword-tag-card";

                const topRow = document.createElement("div");
                topRow.className = "keyword-top-row";

                const termSpan = document.createElement("span");
                termSpan.className = "keyword-term";
                termSpan.textContent = kw.term;

                const scoreSpan = document.createElement("span");
                scoreSpan.className = "keyword-score";
                scoreSpan.textContent = kw.score.toFixed(3);

                topRow.appendChild(termSpan);
                topRow.appendChild(scoreSpan);

                const sourcesRow = document.createElement("div");
                sourcesRow.className = "keyword-sources-row";

                kw.sources.forEach(src => {
                    const badge = document.createElement("span");
                    badge.className = `source-badge ${src}`;
                    badge.textContent = src.replace("_", " ");
                    sourcesRow.appendChild(badge);
                });

                card.appendChild(topRow);
                card.appendChild(sourcesRow);
                keywordsContainer.appendChild(card);
            });
        } else {
            keywordsContainer.innerHTML = `<p class="abstract-text">No keywords could be extracted.</p>`;
        }

        // Render Warnings
        warningsList.innerHTML = "";
        if (data.warnings && data.warnings.length > 0) {
            warningsCard.classList.remove("hidden");
            data.warnings.forEach(warn => {
                const li = document.createElement("li");
                li.textContent = warn;
                warningsList.appendChild(li);
            });
        } else {
            warningsCard.classList.add("hidden");
        }
    }

    // Helper: format bytes
    function formatBytes(bytes, decimals = 2) {
        if (bytes === 0) return '0 Bytes';
        const k = 1024;
        const dm = decimals < 0 ? 0 : decimals;
        const sizes = ['Bytes', 'KB', 'MB', 'GB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return parseFloat((bytes / Math.pow(k, i)).toFixed(dm)) + ' ' + sizes[i];
    }
});
