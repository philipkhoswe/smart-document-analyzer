const textInput = document.getElementById("textInput");
const fileInput = document.getElementById("fileInput");
const fileName = document.getElementById("fileName");
const analyzeBtn = document.getElementById("analyzeBtn");
const message = document.getElementById("message");
const results = document.getElementById("results");
const exportBtn = document.getElementById("exportBtn");

let lastAnalysis = null;
let lastSourceName = "Pasted text";

const HISTORY_KEY = "sda_analysis_history";
const HISTORY_LIMIT = 10;

const historyList = document.getElementById("historyList");
const clearHistoryBtn = document.getElementById("clearHistoryBtn");

fileInput.addEventListener("change", () => {
    fileName.textContent = fileInput.files.length
        ? fileInput.files[0].name
        : "No file selected";
});

analyzeBtn.addEventListener("click", analyzeDocument);
clearHistoryBtn.addEventListener("click", clearHistory);
exportBtn.addEventListener("click", exportReport);

loadHistory();

async function analyzeDocument() {
    const selectedFile = fileInput.files[0];
    const text = textInput.value.trim();

    if (!selectedFile && !text) {
        results.classList.add("hidden");
        showMessage("Enter text or select a TXT, PDF or DOCX file.", "error");
        return;
    }

    analyzeBtn.disabled = true;
    analyzeBtn.textContent = "Analyzing...";
    results.classList.add("hidden");
    showMessage("Processing document...", "loading");

    try {
        let response;

        if (selectedFile) {
            const formData = new FormData();
            formData.append("file", selectedFile);

            response = await fetch("/analyze", {
                method: "POST",
                body: formData
            });
        } else {
            response = await fetch("/analyze", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({ text })
            });
        }

        let data;

        try {
            data = await response.json();
        } catch {
            throw new Error(
                "The server returned an invalid response. Please try again."
            );
        }

        if (!response.ok) {
            throw new Error(
                data.error || `Request failed (HTTP ${response.status}).`
            );
        }

        if (!data.analysis) {
            throw new Error("The server response is missing analysis results.");
        }

        displayResults(data.analysis);

        const sourceName = selectedFile
            ? selectedFile.name
            : "Pasted text";

        lastAnalysis = data.analysis;
        lastSourceName = sourceName;

        try {
            saveHistory(data.analysis, sourceName);
        } catch (historyError) {
            console.error("Analysis succeeded, but history could not be updated:", historyError);
        }

        showMessage("Analysis completed successfully.", "success");

    } catch (error) {
        results.classList.add("hidden");

        if (error instanceof TypeError) {
            showMessage(
                "Cannot connect to the server. Check that Flask is running and try again.",
                "error"
            );
        } else {
            showMessage(error.message, "error");
        }

    } finally {
        analyzeBtn.disabled = false;
        analyzeBtn.textContent = "Analyze Document";
    }
}

function displayResults(data) {
    document.getElementById("wordCount").textContent = data.word_count;
    document.getElementById("charCount").textContent = data.character_count;
    document.getElementById("uniqueCount").textContent = data.unique_words;

    const keywordList = document.getElementById("keywordList");
    keywordList.innerHTML = "";

    if (!data.keywords || data.keywords.length === 0) {
        keywordList.textContent = "No meaningful keywords found.";
    } else {
        data.keywords.forEach(item => {
            const row = document.createElement("div");
            row.className = "keyword";

            const name = document.createElement("span");
            name.className = "keyword-name";
            name.textContent = item.word;

            const frequency = document.createElement("span");
            frequency.className = "keyword-frequency";
            frequency.textContent = item.frequency + " occurrence(s)";

            row.appendChild(name);
            row.appendChild(frequency);
            keywordList.appendChild(row);
        });
    }

    const phraseList = document.getElementById("phraseList");
    phraseList.innerHTML = "";

    if (!Array.isArray(data.key_phrases) || data.key_phrases.length === 0) {
        phraseList.textContent = "No repeated key phrases found.";
    } else {
        data.key_phrases.forEach(item => {
            const row = document.createElement("div");
            row.className = "keyword";

            const name = document.createElement("span");
            name.className = "keyword-name";
            name.textContent = item.phrase;

            const frequency = document.createElement("span");
            frequency.className = "keyword-frequency";
            frequency.textContent = item.frequency + " occurrence(s)";

            row.appendChild(name);
            row.appendChild(frequency);
            phraseList.appendChild(row);
        });
    }

    results.classList.remove("hidden");
}

function exportReport() {
    if (!lastAnalysis) {
        showMessage("Analyze a document before exporting.", "error");
        return;
    }

    const generatedAt = new Date().toLocaleString();
    const keywords = [...(lastAnalysis.keywords || [])]
        .sort((a, b) => b.frequency - a.frequency);
    const keyPhrases = [...(lastAnalysis.key_phrases || [])]
        .sort((a, b) => b.frequency - a.frequency);

    const sourceName = lastSourceName || "Unknown source";

    const fileType = sourceName === "Pasted text"
        ? "Pasted text"
        : (sourceName.split(".").pop() || "Unknown")
            .toUpperCase();

    const formatFrequency = frequency =>
        `${frequency} occurrence${frequency === 1 ? "" : "s"}`;

    const report = [
        "SMART DOCUMENT ANALYZER",
        "DOCUMENT ANALYSIS REPORT",
        "========================================",
        "",
        "REPORT INFORMATION",
        "----------------------------------------",
        `Source: ${sourceName}`,
        `Document type: ${fileType}`,
        `Generated: ${generatedAt}`,
        `Application version: 1.4.0`,
        "",
        "DOCUMENT STATISTICS",
        "----------------------------------------",
        `Total words: ${lastAnalysis.word_count}`,
        `Total characters: ${lastAnalysis.character_count}`,
        `Unique words: ${lastAnalysis.unique_words}`,
        "",
        "RANKED KEYWORDS",
        "----------------------------------------",
        ...(keywords.length
            ? keywords.map((item, index) =>
                `${index + 1}. ${item.word} — ${formatFrequency(item.frequency)}`
            )
            : ["No meaningful keywords were identified."]),
        "",
        "RANKED KEY PHRASES",
        "----------------------------------------",
        ...(keyPhrases.length
            ? keyPhrases.map((item, index) =>
                `${index + 1}. ${item.phrase} — ${formatFrequency(item.frequency)}`
            )
            : ["No repeated key phrases were identified."]),
        "",
        "----------------------------------------",
        "Report generated locally by Smart Document Analyzer.",
        "Version 1.4.0",
        "========================================"
    ].join("\n");

    const blob = new Blob([report], {
        type: "text/plain;charset=utf-8"
    });

    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");

    link.href = url;
    link.download = "smart-document-analysis-report.txt";

    document.body.appendChild(link);
    link.click();
    link.remove();

    setTimeout(() => {
        URL.revokeObjectURL(url);
    }, 1000);

    showMessage("Analysis report downloaded.", "success");
}

function saveHistory(analysis, sourceName) {
    try {
        const history = JSON.parse(
            localStorage.getItem(HISTORY_KEY) || "[]"
        );

        if (!Array.isArray(history)) {
            throw new Error("Invalid history data");
        }

        history.unshift({
            id: Date.now(),
            createdAt: new Date().toISOString(),
            sourceName: sourceName,
            wordCount: analysis.word_count,
            characterCount: analysis.character_count,
            uniqueWords: analysis.unique_words,
            keywords: (analysis.keywords || []).slice(0, 3),
            keyPhrases: (analysis.key_phrases || []).slice(0, 3)
        });

        localStorage.setItem(
            HISTORY_KEY,
            JSON.stringify(history.slice(0, HISTORY_LIMIT))
        );

        renderHistory();

    } catch (error) {
        console.error("Could not save analysis history:", error);
    }
}

function loadHistory() {
    renderHistory();
}

function renderHistory() {
    let history = [];

    try {
        const saved = localStorage.getItem(HISTORY_KEY);
        history = saved ? JSON.parse(saved) : [];

        if (!Array.isArray(history)) {
            history = [];
        }
    } catch (error) {
        console.error("Could not load analysis history:", error);
        history = [];
    }

    historyList.innerHTML = "";

    clearHistoryBtn.disabled = history.length === 0;

    if (history.length === 0) {
        const emptyMessage = document.createElement("p");
        emptyMessage.className = "empty-history";
        emptyMessage.textContent = "No analysis history yet.";
        historyList.appendChild(emptyMessage);
        return;
    }

    history.slice(0, HISTORY_LIMIT).forEach(entry => {
        const item = document.createElement("div");
        item.className = "history-item";

        const date = document.createElement("div");
        date.className = "history-date";

        const parsedDate = new Date(entry.createdAt);
        date.textContent = isNaN(parsedDate.getTime())
            ? "Date unavailable"
            : parsedDate.toLocaleString();

        const name = document.createElement("div");
        name.className = "history-stats";
        name.textContent = entry.sourceName || "Unnamed document";

        const stats = document.createElement("div");
        stats.className = "history-stats";
        stats.textContent =
            `Words: ${entry.wordCount} | ` +
            `Characters: ${entry.characterCount} | ` +
            `Unique words: ${entry.uniqueWords}`;

        const keywords = document.createElement("div");
        keywords.className = "history-keywords";

        const topKeywords = Array.isArray(entry.keywords)
            ? entry.keywords.map(keyword =>
                `${keyword.word} (${keyword.frequency})`
            ).join(", ")
            : "";

        keywords.textContent = topKeywords
            ? "Top keywords: " + topKeywords
            : "No keywords recorded";

        const phrases = document.createElement("div");
        phrases.className = "history-keywords";

        const topPhrases = Array.isArray(entry.keyPhrases)
            ? entry.keyPhrases.map(phrase =>
                `${phrase.phrase} (${phrase.frequency})`
            ).join(", ")
            : "";

        phrases.textContent = topPhrases
            ? "Key phrases: " + topPhrases
            : "No key phrases recorded";

        item.appendChild(date);
        item.appendChild(name);
        item.appendChild(stats);
        item.appendChild(keywords);
        item.appendChild(phrases);

        historyList.appendChild(item);
    });
}

function clearHistory() {
    try {
        localStorage.removeItem(HISTORY_KEY);
        renderHistory();
        showMessage("Analysis history cleared.", "success");
    } catch (error) {
        console.error("Could not clear history:", error);
        showMessage("Could not clear analysis history.", "error");
    }
}

function showMessage(text, type) {
    message.textContent = text;
    message.className = "message " + type;
}
