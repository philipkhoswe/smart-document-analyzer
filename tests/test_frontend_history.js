"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");

const source = fs.readFileSync(
    path.join(__dirname, "../frontend/script.js"),
    "utf8"
);

function createElement() {
    const element = {
        children: [],
        listeners: {},
        disabled: false,
        files: [],
        value: "",
        className: "",
        _textContent: "",
        _innerHTML: "",
        _classes: new Set(),
        classList: {
            add(...names) {
                names.forEach(name => element._classes.add(name));
            },
            remove(...names) {
                names.forEach(name => element._classes.delete(name));
            },
            contains(name) {
                return element._classes.has(name);
            }
        },
        addEventListener(event, callback) {
            this.listeners[event] = callback;
        },
        appendChild(child) {
            this.children.push(child);
            return child;
        },
        remove() {},
        click() {}
    };

    Object.defineProperty(element, "textContent", {
        get() {
            return this._textContent;
        },
        set(value) {
            this._textContent = String(value);
            this.children = [];
        }
    });

    Object.defineProperty(element, "innerHTML", {
        get() {
            return this._innerHTML;
        },
        set(value) {
            this._innerHTML = String(value);
            this.children = [];
        }
    });

    return element;
}

function createEnvironment(options = {}) {
    const elements = new Map();
    const storage = new Map();

    const document = {
        getElementById(id) {
            if (!elements.has(id)) {
                elements.set(id, createElement());
            }
            return elements.get(id);
        },
        createElement() {
            return createElement();
        },
        body: createElement()
    };

    const localStorage = {
        getItem(key) {
            return storage.has(key) ? storage.get(key) : null;
        },
        setItem(key, value) {
            if (options.failSetItem) {
                throw new Error("Storage quota exceeded");
            }
            storage.set(key, String(value));
        },
        removeItem(key) {
            storage.delete(key);
        }
    };

    const context = vm.createContext({
        document,
        localStorage,
        fetch: options.fetch,
        console: {
            error() {},
            log() {}
        },
        Date
    });

    vm.runInContext(source, context, {
        filename: "frontend/script.js"
    });

    return {
        context,
        elements,
        storage,
        historyKey: "sda_analysis_history"
    };
}

function sampleAnalysis(number) {
    return {
        word_count: number,
        character_count: number * 10,
        unique_words: number - 1,
        keywords: [
            { word: "stock", frequency: 5 },
            { word: "records", frequency: 4 },
            { word: "inventory", frequency: 3 },
            { word: "extra", frequency: 2 }
        ],
        key_phrases: [
            { phrase: "stock records", frequency: 4 },
            { phrase: "inventory control", frequency: 3 },
            { phrase: "accurate records", frequency: 2 },
            { phrase: "extra phrase", frequency: 1 }
        ]
    };
}


function mockResponse(body, options = {}) {
    return {
        ok: options.ok !== undefined ? options.ok : true,
        status: options.status || 200,
        async json() {
            if (options.invalidJson) {
                throw new SyntaxError("Invalid JSON");
            }
            return body;
        }
    };
}

async function runAnalysis(env, text = "Inventory records improve business operations.") {
    env.elements.get("textInput").value = text;
    await env.elements.get("analyzeBtn").listeners.click();
}

test("new analyses are saved first and limited to three keywords and phrases", () => {
    const env = createEnvironment();

    vm.runInContext(
        `saveHistory(${JSON.stringify(sampleAnalysis(20))}, "first.txt")`,
        env.context
    );

    const saved = JSON.parse(env.storage.get(env.historyKey));

    assert.equal(saved.length, 1);
    assert.equal(saved[0].sourceName, "first.txt");
    assert.equal(saved[0].wordCount, 20);
    assert.equal(saved[0].keywords.length, 3);
    assert.equal(saved[0].keyPhrases.length, 3);
    assert.equal(saved[0].keywords[0].word, "stock");
});

test("saveHistory rejects invalid analysis data and source names", () => {
    const env = createEnvironment();

    const existing = {
        createdAt: "2026-12-04T10:00:00.000Z",
        sourceName: "existing.txt",
        wordCount: 10,
        characterCount: 80,
        uniqueWords: 8,
        keywords: [{ word: "valid", frequency: 2 }],
        keyPhrases: []
    };

    env.storage.set(env.historyKey, JSON.stringify([existing]));

    const invalidAnalyses = [
        null,
        {},
        { ...sampleAnalysis(10), word_count: -1 },
        { ...sampleAnalysis(10), keywords: [{ word: "", frequency: 2 }] }
    ];

    for (const analysis of invalidAnalyses) {
        vm.runInContext(
            `saveHistory(${JSON.stringify(analysis)}, "invalid.txt")`,
            env.context
        );
    }

    const invalidSourceNames = ["", "   ", null, 42];

    for (const sourceName of invalidSourceNames) {
        vm.runInContext(
            `saveHistory(${JSON.stringify(sampleAnalysis(10))}, ${JSON.stringify(sourceName)})`,
            env.context
        );
    }

    const saved = JSON.parse(env.storage.get(env.historyKey));

    assert.equal(saved.length, 1);
    assert.equal(saved[0].sourceName, "existing.txt");
});

test("history retains only the ten newest analyses", () => {
    const env = createEnvironment();

    for (let number = 1; number <= 12; number += 1) {
        vm.runInContext(
            `saveHistory(${JSON.stringify(sampleAnalysis(number))}, "file-${number}.txt")`,
            env.context
        );
    }

    const saved = JSON.parse(env.storage.get(env.historyKey));

    assert.equal(saved.length, 10);
    assert.equal(saved[0].sourceName, "file-12.txt");
    assert.equal(saved[9].sourceName, "file-3.txt");
});

test("malformed and non-array stored history render the empty state safely", () => {
    const env = createEnvironment();
    const historyList = env.elements.get("historyList");
    const clearButton = env.elements.get("clearHistoryBtn");

    env.storage.set(env.historyKey, "{invalid json");
    vm.runInContext("renderHistory()", env.context);

    assert.equal(historyList.children.length, 1);
    assert.equal(historyList.children[0].textContent, "No analysis history yet.");
    assert.equal(clearButton.disabled, true);
    assert.equal(
        env.storage.get(env.historyKey),
        "[]",
        "Malformed JSON should be repaired to an empty history array."
    );

    env.storage.set(env.historyKey, JSON.stringify({ unexpected: true }));
    vm.runInContext("renderHistory()", env.context);

    assert.equal(historyList.children.length, 1);
    assert.equal(historyList.children[0].textContent, "No analysis history yet.");
    assert.equal(clearButton.disabled, true);
});

test("rendered history displays newest source and its analysis details", () => {
    const env = createEnvironment();

    vm.runInContext(
        `saveHistory(${JSON.stringify(sampleAnalysis(35))}, "warehouse.txt")`,
        env.context
    );

    const historyList = env.elements.get("historyList");
    const clearButton = env.elements.get("clearHistoryBtn");

    assert.equal(historyList.children.length, 1);
    assert.equal(clearButton.disabled, false);

    const item = historyList.children[0];
    assert.equal(item.className, "history-item");
    assert.equal(item.children[1].textContent, "warehouse.txt");
    assert.match(item.children[2].textContent, /Words: 35/);
    assert.match(item.children[3].textContent, /Top keywords: stock \(5\)/);
    assert.match(item.children[4].textContent, /Key phrases: stock records \(4\)/);
});

test("clearing history removes saved data and restores the empty state", () => {
    const env = createEnvironment();

    vm.runInContext(
        `saveHistory(${JSON.stringify(sampleAnalysis(12))}, "clear-me.txt")`,
        env.context
    );

    vm.runInContext("clearHistory()", env.context);

    assert.equal(env.storage.has(env.historyKey), false);

    const historyList = env.elements.get("historyList");
    const clearButton = env.elements.get("clearHistoryBtn");
    const message = env.elements.get("message");

    assert.equal(historyList.children.length, 1);
    assert.equal(historyList.children[0].textContent, "No analysis history yet.");
    assert.equal(clearButton.disabled, true);
    assert.equal(message.textContent, "Analysis history cleared.");
    assert.equal(message.className, "message success");
});

test("corrupted individual entries do not crash history rendering", () => {
    const env = createEnvironment();

    env.storage.set(env.historyKey, JSON.stringify([
        null,
        "invalid entry",
        42,
        {
            createdAt: "2026-12-04T10:00:00.000Z",
            sourceName: "valid.txt",
            wordCount: 10,
            characterCount: 80,
            uniqueWords: 8,
            keywords: [{ word: "valid", frequency: 2 }],
            keyPhrases: []
        }
    ]));

    assert.doesNotThrow(() => {
        vm.runInContext("renderHistory()", env.context);
    });

    const historyList = env.elements.get("historyList");
    assert.equal(historyList.children.length, 1);
    assert.equal(historyList.children[0].children[1].textContent, "valid.txt");
});

test("history skips records with missing or invalid statistics", () => {
    const env = createEnvironment();

    env.storage.set(env.historyKey, JSON.stringify([
        {
            createdAt: "2026-12-04T10:00:00.000Z",
            sourceName: "missing-stats.txt"
        },
        {
            createdAt: "2026-12-04T10:00:00.000Z",
            sourceName: "invalid-stats.txt",
            wordCount: -1,
            characterCount: 80,
            uniqueWords: 8
        },
        {
            createdAt: "2026-12-04T10:00:00.000Z",
            sourceName: "valid.txt",
            wordCount: 10,
            characterCount: 80,
            uniqueWords: 8,
            keywords: [],
            keyPhrases: []
        }
    ]));

    vm.runInContext("renderHistory()", env.context);

    const historyList = env.elements.get("historyList");

    assert.equal(historyList.children.length, 1);
    assert.equal(historyList.children[0].children[1].textContent, "valid.txt");
});

test("history ignores incomplete keyword and phrase objects", () => {
    const env = createEnvironment();

    env.storage.set(env.historyKey, JSON.stringify([{
        createdAt: "2026-12-04T10:00:00.000Z",
        sourceName: "partial-data.txt",
        wordCount: 10,
        characterCount: 80,
        uniqueWords: 8,
        keywords: [
            {},
            { word: "", frequency: 2 },
            { word: "invalid-frequency", frequency: "two" },
            { word: "valid", frequency: 2 }
        ],
        keyPhrases: [
            {},
            { phrase: "", frequency: 2 },
            { phrase: "invalid-frequency", frequency: -1 },
            { phrase: "valid phrase", frequency: 3 }
        ]
    }]));

    vm.runInContext("renderHistory()", env.context);

    const item = env.elements.get("historyList").children[0];

    assert.equal(item.children[3].textContent, "Top keywords: valid (2)");
    assert.equal(item.children[4].textContent, "Key phrases: valid phrase (3)");
});

test("history rejects records with invalid core fields and persists the cleanup", () => {
    const env = createEnvironment();
    const valid = {
        createdAt: "2026-12-04T10:00:00.000Z",
        sourceName: "valid.txt",
        wordCount: 10,
        characterCount: 80,
        uniqueWords: 8,
        keywords: [],
        keyPhrases: []
    };

    const invalidRecords = [
        { ...valid, createdAt: "not-a-date" },
        { ...valid, createdAt: undefined },
        { ...valid, sourceName: "   " },
        { ...valid, sourceName: undefined },
        { ...valid, keywords: undefined },
        { ...valid, keyPhrases: undefined },
        { ...valid, uniqueWords: 11 }
    ];

    env.storage.set(
        env.historyKey,
        JSON.stringify([...invalidRecords, valid])
    );

    vm.runInContext("renderHistory()", env.context);

    const saved = JSON.parse(env.storage.get(env.historyKey));

    assert.equal(saved.length, 1);
    assert.equal(saved[0].sourceName, "valid.txt");
    assert.equal(
        env.elements.get("historyList").children[0].children[1].textContent,
        "valid.txt"
    );
});

test("history removes invalid terms and persists only valid terms", () => {
    const env = createEnvironment();

    const entry = {
        createdAt: "2026-12-04T10:00:00.000Z",
        sourceName: "terms.txt",
        wordCount: 10,
        characterCount: 80,
        uniqueWords: 8,
        keywords: [
            { word: "valid", frequency: 2 },
            { word: "zero", frequency: 0 },
            { word: "negative", frequency: -1 },
            { word: "invalid", frequency: "two" }
        ],
        keyPhrases: [
            { phrase: "valid phrase", frequency: 3 },
            { phrase: "zero phrase", frequency: 0 }
        ]
    };

    env.storage.set(env.historyKey, JSON.stringify([entry]));

    vm.runInContext("renderHistory()", env.context);

    const saved = JSON.parse(env.storage.get(env.historyKey));

    assert.equal(saved.length, 1);
    assert.deepEqual(saved[0].keywords, [
        { word: "valid", frequency: 2 }
    ]);
    assert.deepEqual(saved[0].keyPhrases, [
        { phrase: "valid phrase", frequency: 3 }
    ]);
});

test("history still renders valid records when cleanup storage writes fail", () => {
    const env = createEnvironment({ failSetItem: true });

    const valid = {
        createdAt: "2026-12-04T10:00:00.000Z",
        sourceName: "storage-failure.txt",
        wordCount: 10,
        characterCount: 80,
        uniqueWords: 8,
        keywords: [{ word: "valid", frequency: 2 }],
        keyPhrases: []
    };

    env.storage.set(env.historyKey, JSON.stringify([valid]));

    assert.doesNotThrow(() => {
        vm.runInContext("renderHistory()", env.context);
    });

    const historyList = env.elements.get("historyList");
    assert.equal(historyList.children.length, 1);
    assert.equal(
        historyList.children[0].children[1].textContent,
        "storage-failure.txt"
    );
});

test("failed new analysis invalidates the previous export data", async () => {
    let requestCount = 0;

    const env = createEnvironment({
        fetch: async () => {
            requestCount += 1;

            if (requestCount === 1) {
                return mockResponse({
                    status: "success",
                    analysis: sampleAnalysis(20)
                });
            }

            throw new Error("Network unavailable");
        }
    });

    await runAnalysis(env, "First successful document.");
    assert.ok(vm.runInContext("lastAnalysis", env.context));

    await runAnalysis(env, "Second document that fails.");

    assert.equal(vm.runInContext("lastAnalysis", env.context), null);
    assert.equal(vm.runInContext("lastSourceName", env.context), null);
    assert.match(
        env.elements.get("message").textContent,
        /Cannot connect to the server/
    );
});

test("successful API analysis displays results and saves history", async () => {
    const analysis = sampleAnalysis(20);
    const env = createEnvironment({
        fetch: async (url, options) => {
            assert.equal(url, "/analyze");
            assert.equal(options.method, "POST");
            assert.equal(options.headers["Content-Type"], "application/json");
            assert.deepEqual(
                JSON.parse(options.body),
                { text: "Inventory records improve business operations." }
            );

            return mockResponse({
                status: "success",
                analysis
            });
        }
    });

    await runAnalysis(env);

    assert.equal(env.elements.get("wordCount").textContent, "20");
    assert.equal(env.elements.get("charCount").textContent, "200");
    assert.equal(env.elements.get("uniqueCount").textContent, "19");
    assert.equal(
        env.elements.get("message").textContent,
        "Analysis completed successfully."
    );

    const saved = JSON.parse(env.storage.get(env.historyKey));
    assert.equal(saved.length, 1);
    assert.equal(saved[0].sourceName, "Pasted text");
    assert.equal(saved[0].wordCount, 20);
});

test("successful analysis remains usable when history storage fails", async () => {
    const analysis = sampleAnalysis(20);
    const env = createEnvironment({
        failSetItem: true,
        fetch: async () => mockResponse({
            status: "success",
            analysis
        })
    });

    await runAnalysis(env);

    assert.equal(env.elements.get("wordCount").textContent, "20");
    assert.equal(env.elements.get("charCount").textContent, "200");
    assert.equal(env.elements.get("results").classList.contains("hidden"), false);
    assert.equal(
        env.elements.get("message").textContent,
        "Analysis completed successfully."
    );
    assert.equal(env.storage.has(env.historyKey), false);
});

test("successful API analysis accepts empty keyword and phrase arrays", async () => {
    const analysis = {
        word_count: 2,
        character_count: 12,
        unique_words: 2,
        keywords: [],
        key_phrases: []
    };

    const env = createEnvironment({
        fetch: async () => mockResponse({
            status: "success",
            analysis
        })
    });

    await runAnalysis(env, "Hello world");

    assert.equal(
        env.elements.get("keywordList").textContent,
        "No meaningful keywords found."
    );
    assert.equal(
        env.elements.get("phraseList").textContent,
        "No repeated key phrases found."
    );
    assert.equal(
        env.elements.get("message").textContent,
        "Analysis completed successfully."
    );
});

test("API HTTP errors display the server error and do not save history", async () => {
    const env = createEnvironment({
        fetch: async () => mockResponse(
            { error: "File exceeds the 5 MB limit" },
            { ok: false, status: 413 }
        )
    });

    await runAnalysis(env);

    assert.equal(
        env.elements.get("message").textContent,
        "File exceeds the 5 MB limit"
    );
    assert.equal(env.storage.has(env.historyKey), false);
    assert.equal(
        env.elements.get("results").classList.contains("hidden"),
        true
    );
});

test("invalid JSON responses display a safe error and do not save history", async () => {
    const env = createEnvironment({
        fetch: async () => mockResponse(
            null,
            { invalidJson: true }
        )
    });

    await runAnalysis(env);

    assert.equal(
        env.elements.get("message").textContent,
        "The server returned an invalid response. Please try again."
    );
    assert.equal(env.storage.has(env.historyKey), false);
});

test("network failures display a connection error and do not save history", async () => {
    const env = createEnvironment({
        fetch: async () => {
            throw new TypeError("Failed to fetch");
        }
    });

    await runAnalysis(env);

    assert.equal(
        env.elements.get("message").textContent,
        "Cannot connect to the server. Check that Flask is running and try again."
    );
    assert.equal(env.storage.has(env.historyKey), false);
    assert.equal(env.elements.get("analyzeBtn").disabled, false);
    assert.equal(
        env.elements.get("analyzeBtn").textContent,
        "Analyze Document"
    );
});

test("malformed successful API responses are rejected before saving history", async () => {
    const valid = sampleAnalysis(20);

    const invalidAnalyses = [
        {
            ...valid,
            word_count: undefined
        },
        {
            ...valid,
            unique_words: 25
        },
        {
            ...valid,
            keywords: {}
        },
        {
            ...valid,
            keywords: [{ word: "stock", frequency: "five" }]
        },
        {
            ...valid,
            key_phrases: [{ phrase: "", frequency: 2 }]
        }
    ];

    for (const analysis of invalidAnalyses) {
        const env = createEnvironment({
            fetch: async () => mockResponse({
                status: "success",
                analysis
            })
        });

        await runAnalysis(env);

        assert.equal(
            env.elements.get("message").textContent,
            "The server response contains invalid analysis results."
        );
        assert.equal(
            env.storage.has(env.historyKey),
            false
        );
    }
});

test("invalid API response envelopes are rejected", async () => {
    const invalidBodies = [
        null,
        [],
        {},
        { status: "error", analysis: sampleAnalysis(20) },
        { status: "success" }
    ];

    for (const body of invalidBodies) {
        const env = createEnvironment({
            fetch: async () => mockResponse(body)
        });

        await runAnalysis(env);

        assert.equal(
            env.elements.get("message").textContent,
            "The server response contains invalid analysis results."
        );
        assert.equal(env.storage.has(env.historyKey), false);
    }
});

test("unexpected programming errors are not reported as network failures", async () => {
    const env = createEnvironment({
        fetch: async () => mockResponse({
            status: "success",
            analysis: sampleAnalysis(20)
        })
    });

    const originalGetElementById = env.context.document.getElementById;

    env.context.document.getElementById = id => {
        if (id === "wordCount") {
            return null;
        }
        return originalGetElementById(id);
    };

    await runAnalysis(env);

    assert.match(
        env.elements.get("message").textContent,
        /Cannot set properties of null/
    );
    assert.doesNotMatch(
        env.elements.get("message").textContent,
        /Cannot connect to the server/
    );
    assert.equal(env.storage.has(env.historyKey), false);
});
